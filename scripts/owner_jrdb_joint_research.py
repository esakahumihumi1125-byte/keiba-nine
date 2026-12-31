"""Owner-PC-only yearly archive readiness report: exact same-race intersection.

Run on authorized local annual files, e.g.:
python owner_jrdb_joint_research.py --folder "C:\\JRDB-data" --year 2025

The four standard files dra_YEAR/dky_YEAR/dse_YEAR/dhj_YEAR.parquet are
required; dpd_YEAR.parquet is optional. Read each once; no network, writes,
raw values, race identifiers, keys, predictions or return calculation.
Uses the existing outcome and ten-group field availability validators.
Presence of archived fields does not establish pre-race availability or an
official ARC forecast; report is research coverage only, not a backtest.
Add --combinations for exact pair and leave-one-out coverage by month/year.
All-ten common cohort is the denominator for future fair model comparison,
not the larger and potentially different available cohort for each model.
Add --conditions for venue/surface/distance and combined condition coverage.
Unknown conditions remain explicit; no official course verification is claimed.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
from itertools import combinations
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


def _combination_definitions():
    keys = tuple(FACTORS)
    return {
        "all_ten": keys,
        **{"single:" + k: (k,) for k in keys},
        **{"pair:" + "+".join(pair): pair for pair in combinations(keys, 2)},
        **{"without:" + k: tuple(x for x in keys if x != k) for k in keys},
    }


COMBINATIONS = _combination_definitions()


def _combination_counter():
    return {
        "normal_complete_entry_races": 0,
        "all_ten_common_cohort_races": 0,
        "available_races_by_model": dict.fromkeys(COMBINATIONS, 0),
    }


def _add_combinations(counter, outcome, fields):
    # All groups must be available on EVERY horse of the same complete race.
    # A race without a consistent normal result is not eligible for any model.
    if (outcome["coverage"]["matched_normal_candidate"] != 1
            or fields["complete_entry_races"] != 1):
        return
    counter["normal_complete_entry_races"] += 1
    present = {k for k in FACTORS
               if fields["factors"][k]["all_horses_present_races"] == 1}
    counter["all_ten_common_cohort_races"] += len(present) == len(FACTORS)
    for key, required in COMBINATIONS.items():
        counter["available_races_by_model"][key] += all(k in present for k in required)


def _combination_summary(annual, monthly):
    # Infer neither accuracy nor the effect of excluding a factor. Having a
    # larger eligible cohort is a coverage difference, not improved efficacy.
    return {
        "schema": "arc-jrdb-combination-coverage-v1",
        "model_factor_keys": {k: list(v) for k, v in COMBINATIONS.items()},
        "comparison_denominator": "all_ten_common_cohort_races",
        "available_cohorts_may_differ": True,
        "availability_only": True,
        "model_performance_measured": False,
        "annual": annual,
        "monthly": {k: monthly[k] for k in sorted(monthly)},
    }


# Same venue/surface code mapping as the existing owner programme preview.
# The archived race key and programme are candidates, not JRA verification.
VENUES = {
    "01": "札幌", "02": "函館", "03": "福島", "04": "新潟", "05": "東京",
    "06": "中山", "07": "中京", "08": "京都", "09": "阪神", "10": "小倉",
}
SURFACES = {"1": "芝", "2": "ダート", "3": "障害"}
DISTANCE_BANDS = ((800, 1400), (1401, 1800), (1801, 2200),
                  (2201, 3600), (3601, 5000))
DIMENSIONS = ("venue", "surface", "distance_band", "combined")
UNKNOWN = "unknown"


def _visible_slot(identity):
    day, key = identity
    return day, key[:2], key[-2:]


def _condition_categories(identity, programs):
    venue = VENUES.get(identity[1][:2], UNKNOWN)
    surface = distance = UNKNOWN
    if len(programs) == 1:
        raw_surface = programs[0].get("track_type")
        if isinstance(raw_surface, str):
            surface = SURFACES.get(raw_surface, UNKNOWN)
        raw_distance = programs[0].get("distance")
        if (isinstance(raw_distance, str) and 1 <= len(raw_distance) <= 5
                and raw_distance.isascii() and raw_distance.isdigit()):
            raw_distance = int(raw_distance)
        if type(raw_distance) is int:
            distance = next((f"{lo}-{hi}" for lo, hi in DISTANCE_BANDS
                             if lo <= raw_distance <= hi), UNKNOWN)
    combined = ("/".join((venue, surface, distance))
                if UNKNOWN not in (venue, surface, distance) else UNKNOWN)
    return dict(zip(DIMENSIONS, (venue, surface, distance, combined)))


def _condition_counter():
    return {dimension: {} for dimension in DIMENSIONS}


def _condition_bucket():
    return {"program_races": 0, "ambiguous_program_slot_races": 0,
            **_combination_counter()}


def _add_conditions(counter, categories, ambiguous, outcome, fields):
    for dimension, category in categories.items():
        bucket = counter[dimension].setdefault(category, _condition_bucket())
        bucket["program_races"] += 1
        # Distinct archive keys can point at the same visible date/venue/R.
        # Do not allow them into the new comparison cohort.
        if ambiguous:
            bucket["ambiguous_program_slot_races"] += 1
        else:
            _add_combinations(bucket, outcome, fields)


def _condition_summary(annual, monthly):
    return {
        "schema": "arc-jrdb-condition-coverage-v1",
        "model_factor_keys": {k: list(v) for k, v in COMBINATIONS.items()},
        "distance_bands_m": [f"{lo}-{hi}" for lo, hi in DISTANCE_BANDS],
        "unknown_category": UNKNOWN,
        "comparison_denominator": "all_ten_common_cohort_races",
        "ambiguous_visible_slots_excluded": True,
        "dimensions_overlap_do_not_sum": True,
        "available_cohorts_may_differ": True,
        "archive_conditions_officially_verified": False,
        "availability_only": True,
        "model_performance_measured": False,
        "annual": annual,
        "monthly": {month: monthly[month] for month in sorted(monthly)},
    }


def joint_report(year, sources, available_columns=None, *, combination_coverage=False,
                 condition_coverage=False, field_gap_coverage=False):
    if any(type(option) is not bool for option in (combination_coverage, condition_coverage, field_gap_coverage)):
        raise AuditError("coverage options must be boolean")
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
    combined_annual = _combination_counter() if combination_coverage else None
    combined_months = defaultdict(_combination_counter)
    conditions_annual = _condition_counter()
    conditions_months = defaultdict(_condition_counter)
    slots = Counter(_visible_slot(key) for key in grouped["dra"]) if condition_coverage or field_gap_coverage else {}
    if field_gap_coverage:
        from owner_jrdb_gap_diagnostics import add_gap, gap_counter, gap_summary
        gaps = gap_counter()
    for identity in grouped["dra"]:
        outcome = audit(year, {src: grouped[src].get(identity, []) for src in FIELDS})
        fields = factor_coverage(year, {src: grouped[src].get(identity, []) for src in BASE}, columns)
        _add(year_counts, outcome, fields)
        _add(month_counts[identity[0][:6]], outcome, fields)
        if combination_coverage:
            _add_combinations(combined_annual, outcome, fields)
            _add_combinations(combined_months[identity[0][:6]], outcome, fields)
        if condition_coverage or field_gap_coverage:
            programs = grouped["dra"][identity]
            ambiguous = len(programs) != 1 or slots[_visible_slot(identity)] != 1
        if field_gap_coverage and not ambiguous and (
                outcome["coverage"]["matched_normal_candidate"] == 1 and fields["complete_entry_races"] == 1):
            add_gap(gaps, identity, grouped, sources, columns, fields)
        if condition_coverage:
            categories = _condition_categories(identity, programs)
            _add_conditions(conditions_annual, categories, ambiguous, outcome, fields)
            _add_conditions(conditions_months[identity[0][:6]], categories, ambiguous, outcome, fields)
    report = {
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

    if combination_coverage:
        report["combination_coverage"] = _combination_summary(combined_annual, combined_months)
    if condition_coverage:
        report["condition_coverage"] = _condition_summary(conditions_annual, conditions_months)
    if field_gap_coverage:
        report["field_gap_coverage"] = gap_summary(year, gaps)
    return report


def local_joint_report(year, folder, *, combination_coverage=False, condition_coverage=False, field_gap_coverage=False):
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
            return joint_report(year, sources, columns, combination_coverage=combination_coverage,
                                condition_coverage=condition_coverage, field_gap_coverage=field_gap_coverage)
        except (OSError, ValueError, TypeError) as error:
            if isinstance(error, AuditError):
                raise
            raise AuditError("local archive read or validation failed") from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--folder", required=True)
    parser.add_argument("--combinations", action="store_true",
                        help="count exact common coverage for fixed factor combinations")
    parser.add_argument("--conditions", action="store_true",
                        help="count combination coverage by archive course conditions")
    args = parser.parse_args(argv)
    try:
        report = local_joint_report(args.year, args.folder, combination_coverage=args.combinations,
                                    condition_coverage=args.conditions)
    except AuditError as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
