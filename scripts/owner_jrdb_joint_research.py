"""Owner-PC-only yearly archive readiness report: exact same-race intersection.

Run on authorized local annual files, e.g.:
python owner_jrdb_joint_research.py --folder "C:\\JRDB-data" --year 2025

The four standard files dra_YEAR/dky_YEAR/dse_YEAR/dhj_YEAR.parquet are
required; dpd_YEAR.parquet is optional. Read each once; no network, writes,
raw values, race identifiers, keys, predictions or return calculation.
Uses the existing outcome and ten-group field availability validators.
Presence of archived fields does not establish pre-race availability or an
official ARC forecast; report is research coverage only, not a backtest.
"""
import argparse
from collections import defaultdict
from contextlib import ExitStack
import json
from pathlib import Path
import sys

from owner_jrdb_bulk_audit import AuditError, FIELDS, STATUS, _race, audit
from owner_jrdb_factor_coverage import ALLOWED, BASE, FACTORS, factor_coverage

SOURCES = ("dra", "dky", "dse", "dhj", "dpd")
REQUIRED = {source: tuple(dict.fromkeys((*FIELDS.get(source, ()), *BASE.get(source, ()))))
            for source in SOURCES}
PROJECT = {source: tuple(dict.fromkeys((*REQUIRED[source], *ALLOWED.get(source, ()))))
           for source in SOURCES}


def _counter():
    return {
        "program_races": 0,
        "normal_result_candidate_races": 0,
        "complete_entry_races": 0,
        "normal_result_and_complete_entry_races": 0,
        "normal_result_and_all_ten_field_groups_races": 0,
        "normal_result_and_paddock_fields_races": 0,
        "normal_result_and_factor_fields_races": dict.fromkeys(FACTORS, 0),
        "result_status": dict.fromkeys(STATUS, 0),
    }


def _add(counter, outcome, fields):
    counter["program_races"] += 1
    status = next(key for key in STATUS if outcome["coverage"][key] == 1)
    counter["result_status"][status] += 1
    normal = status == "matched_normal_candidate"
    complete = fields["complete_entry_races"] == 1
    counter["normal_result_candidate_races"] += normal
    counter["complete_entry_races"] += complete
    counter["normal_result_and_complete_entry_races"] += normal and complete
    if not (normal and complete):
        return
    counter["normal_result_and_all_ten_field_groups_races"] += (
        fields["all_ten_field_groups_present_races"] == 1)
    counter["normal_result_and_paddock_fields_races"] += (
        fields["supplemental"]["paddock"]["all_horses_present_races"] == 1)
    for name in FACTORS:
        counter["normal_result_and_factor_fields_races"][name] += (
            fields["factors"][name]["all_horses_present_races"] == 1)


def joint_report(year, sources, available_columns=None):
    if type(year) is not int or not 1999 <= year <= 9999:
        raise AuditError("invalid year")
    if not set(FIELDS) <= set(sources) <= set(SOURCES):
        raise AuditError("four required archive sources, optionally dpd")
    grouped = {source: defaultdict(list) for source in SOURCES}
    observed = {source: set() for source in SOURCES}
    dates = defaultdict(set)
    for source, rows in sources.items():
        for row in rows:
            if any(name not in row for name in REQUIRED[source]):
                raise AuditError(f"{source}: missing required columns")
            identity = _race(row, year)
            dates[identity[1]].add(identity[0])
            observed[source].update(set(row).intersection(PROJECT[source]))
            grouped[source][identity].append({name: row.get(name) for name in PROJECT[source]})
    # Detect contradictory identities across ALL inputs including late-only and
    # result-only rows, not merely inside each independent audit.
    if any(len(days) > 1 for days in dates.values()):
        raise AuditError("race key has conflicting dates")
    year_counts = _counter()
    month_counts = defaultdict(_counter)
    columns = available_columns if available_columns is not None else observed
    for identity in grouped["dra"]:
        outcome = audit(year, {src: grouped[src].get(identity, []) for src in FIELDS})
        fields = factor_coverage(year, {src: grouped[src].get(identity, []) for src in BASE}, columns)
        _add(year_counts, outcome, fields)
        _add(month_counts[identity[0][:6]], outcome, fields)
    return {
        "schema": "arc-jrdb-joint-research-coverage-v1",
        "year": year,
        "annual": year_counts,
        "monthly": {month: month_counts[month] for month in sorted(month_counts)},
        "optional_late_file_present": "dpd" in sources,
        "missing_optional_columns": {
            source: [col for col in PROJECT[source] if col not in REQUIRED[source]
                     and col not in columns.get(source, ())]
            for source in SOURCES
        },
        "orphan_races": {src: len(grouped[src].keys() - grouped["dra"].keys())
                         for src in SOURCES if src != "dra"},
        "prestart_snapshot_verified": False,
        "jra_official_verified": False,
        "factor_values_calibrated": False,
        "prediction_or_roi_calculated": False,
    }


def local_joint_report(year, folder):
    if type(year) is not int or not 1999 <= year <= 9999:
        raise AuditError("invalid year")
    if not isinstance(folder, str) or "://" in folder or not Path(folder).is_dir():
        raise AuditError("use a local folder with authorized parquet files")
    try:
        import pyarrow.parquet as pq
    except ImportError:
        raise AuditError("pyarrow is required on the owner PC") from None
    with ExitStack() as stack:
        sources, columns = {}, {}
        for source in SOURCES:
            path = Path(folder) / f"{source}_{year}.parquet"
            if source == "dpd" and not path.exists():
                continue
            if not path.is_file():
                raise AuditError(f"{source}: annual parquet missing")
            try:
                stream = stack.enter_context(path.open("rb"))
                file = pq.ParquetFile(stream)
                names = set(file.schema_arrow.names)
                if not set(REQUIRED[source]) <= names:
                    raise AuditError(f"{source}: required columns missing")
                selected = [name for name in PROJECT[source] if name in names]
                columns[source] = selected
                sources[source] = (row for batch in file.iter_batches(columns=selected, batch_size=8192)
                                   for row in batch.to_pylist())
            except (OSError, ValueError, TypeError) as error:
                if isinstance(error, AuditError):
                    raise
                raise AuditError(f"{source}: parquet open failed") from None
        try:
            return joint_report(year, sources, columns)
        except (OSError, ValueError, TypeError) as error:
            if isinstance(error, AuditError):
                raise
            raise AuditError("local archive read or validation failed") from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--folder", required=True)
    args = parser.parse_args(argv)
    try:
        report = local_joint_report(args.year, args.folder)
    except AuditError as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
