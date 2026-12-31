"""Owner-PC local audit of archived fields for ARC's ten factor groups.

This is availability research, NOT scoring, predictive accuracy, or official
verification. Archive fields and updated_at do not establish a pre-race snapshot.
Prior-result keys are references, not evidence of the referred result. Index
semantics and code ranges still require calibration. No outcome or odds fields
are read; no raw values, race/horse IDs, or keys are returned or persisted.
Example:
python owner_jrdb_factor_coverage.py --year 2025 --dra dra.parquet --dky dky.parquet --dpd dpd.parquet
The optional dpd file provides archived body-weight and paddock fields. Keep
provider files on the owner PC, outside version control. Requires pyarrow.
Public field definitions:
https://api.jrdb.com/docs/endpoints/history/dra
https://api.jrdb.com/docs/endpoints/history/dky
https://api.jrdb.com/docs/endpoints/history/dpd
"""
import argparse
from collections import defaultdict
from datetime import date
import json
from pathlib import Path
import re
import sys

from owner_jrdb_bulk_audit import AuditError, IDENTITY, HORSE, _horses, _race

# These are deliberately narrow field-presence proxies, not the official ARC
# factor formulas. Avoid provider composite indices, odds and post-race columns.
FACTORS = {
    "training": (("dky", "training_index", "decimal"),),
    "recent": (("dky", "lastrace_resultkey1", "prior_key"),),
    "course_distance": (("dra", "distance", "positive"),
                        ("dra", "track_type", "track"),
                        ("dky", "distance_aptitude_cd1", "code")),
    "pace_style": (("dky", "foottype_cd", "style"),
                   ("dky", "est_ten_index_rank", "positive"),
                   ("dky", "est_pace_index_rank", "positive"),
                   ("dky", "est_agari_index_rank", "positive")),
    "going": (("dky", "mudder_cd", "code"), ("dpd", "turf_condition_cd", "code")),
    "bloodline": (("dky", "sireline_cd", "code"), ("dky", "mare_sireline_cd", "code")),
    "draw_weight": (("dky", "bracket_number", "positive"),
                    ("dky", "weight_to_carry", "positive")),
    "jockey_stable": (("dky", "jockey_cd", "code"), ("dky", "trainer_cd", "code"),
                      ("dky", "jockey_index", "decimal"), ("dky", "stable_index", "decimal")),
    "rotation": (("dky", "rotation", "positive"),),
    "body_weight": (("dpd", "horse_weight", "positive"), ("dpd", "weight_cycling", "decimal")),
}
SUPPLEMENTAL = {"paddock": (("dpd", "paddock_index", "decimal"),)}
GROUPS = {**FACTORS, **SUPPLEMENTAL}
BASE = {"dra": IDENTITY + ("headcount",), "dky": HORSE + ("withdrawn_flag",),
        "dpd": HORSE + ("withdrawn_flag",)}
ALLOWED = {
    source: tuple(dict.fromkeys((*fields, *(field for specs in GROUPS.values()
                                         for src, field, _ in specs if src == source))))
    for source, fields in BASE.items()
}


def _present(value, kind, day):
    if isinstance(value, bool) or value is None:
        return False
    if kind == "prior_key":
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]{16}", value):
            return False
        try:
            d = date(int(value[-8:-4]), int(value[-4:-2]), int(value[-2:]))
        except ValueError:
            return False
        return d.strftime("%Y%m%d") < day
    if kind in ("code", "track", "style"):
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]+", value):
            return False
        return value in ("1", "2", "3") if kind == "track" else (
            value in ("1", "2", "3", "4") if kind == "style" else int(value) > 0)
    if not isinstance(value, (str, int, float)) or not re.fullmatch(
            r"-?[0-9]+(?:\.[0-9]+)?", str(value)):
        return False
    if kind == "decimal":
        return True
    return float(value) > 0


def _counts():
    return {name: {"present_horses": 0, "all_horses_present_races": 0}
            for name in GROUPS}


def factor_coverage(year, sources, available_columns=None):
    if type(year) is not int or not 1999 <= year <= 9999:
        raise AuditError("invalid year")
    if not {"dra", "dky"} <= set(sources) <= set(BASE):
        raise AuditError("program and entry sources required; pre-race archive optional")
    grouped = {source: defaultdict(list) for source in BASE}
    key_days = defaultdict(set)
    observed = {source: set() for source in BASE}
    for source, rows in sources.items():
        for row in rows:
            if any(col not in row for col in BASE[source]):
                raise AuditError(f"{source}: required identity columns missing")
            identity = _race(row, year)
            key_days[identity[1]].add(identity[0])
            observed[source].update(set(row).intersection(ALLOWED[source]))
            grouped[source][identity].append({col: row.get(col) for col in ALLOWED[source]})
    if any(len(days) != 1 for days in key_days.values()):
        raise AuditError("race key has conflicting dates")
    columns = available_columns if available_columns is not None else observed
    counts = _counts()
    complete_races = eligible_horses = held_races = all_factor_rows_races = 0
    late_matched_horses = 0
    for identity, programs in grouped["dra"].items():
        entries = _horses(grouped["dky"].get(identity, []))
        if (len(programs) != 1 or not entries
                or type(programs[0]["headcount"]) is not int
                or programs[0]["headcount"] != len(entries)
                or len(entries) < 3
                or any(row["withdrawn_flag"] not in ("0", 0) for row in entries.values())):
            held_races += 1
            continue
        complete_races += 1
        eligible_horses += len(entries)
        # Duplicate, wrong-identity or cancelled late rows do not supply a
        # factor. The entry-only factors remain eligible for availability checks.
        late = _horses(grouped["dpd"].get(identity, [])) or {}
        per_race = dict.fromkeys(GROUPS, 0)
        for number, entry in entries.items():
            candidate = late.get(number, {})
            if (candidate.get("horse_id") != entry["horse_id"]
                    or candidate.get("withdrawn_flag") not in ("0", 0)):
                candidate = {}
            if candidate:
                late_matched_horses += 1
            row = {"dra": programs[0], "dky": entry, "dpd": candidate}
            for name, specs in GROUPS.items():
                if all(_present(row[src].get(field), kind, identity[0])
                       for src, field, kind in specs):
                    counts[name]["present_horses"] += 1
                    per_race[name] += 1
        for name in GROUPS:
            counts[name]["all_horses_present_races"] += per_race[name] == len(entries)
        all_factor_rows_races += all(per_race[name] == len(entries) for name in FACTORS)
    return {
        "schema": "arc-jrdb-factor-field-coverage-v1", "year": year,
        "program_races": len(grouped["dra"]), "complete_entry_races": complete_races,
        "held_entry_races": held_races, "eligible_horses": eligible_horses,
        "late_matched_horses": late_matched_horses,
        "all_ten_field_groups_present_races": all_factor_rows_races,
        "factors": {name: counts[name] for name in FACTORS},
        "supplemental": {name: counts[name] for name in SUPPLEMENTAL},
        "missing_columns": {source: [col for col in ALLOWED[source]
                                     if col not in columns.get(source, ())]
                            for source in BASE},
        "orphan_races": {source: len(grouped[source].keys() - grouped["dra"].keys())
                         for source in ("dky", "dpd")},
        "prestart_snapshot_verified": False,
        "factor_values_calibrated": False,
        "prediction_or_roi_calculated": False,
    }


def local_report(year, paths):
    try:
        import pyarrow.parquet as pq
    except ImportError:
        raise AuditError("pyarrow is required on the owner PC") from None
    from contextlib import ExitStack
    with ExitStack() as stack:
        sources, columns = {}, {}
        for source, value in paths.items():
            if source not in BASE or "://" in value or not Path(value).is_file() or Path(value).suffix.lower() != ".parquet":
                raise AuditError("local parquet file required")
            try:
                stream = stack.enter_context(Path(value).open("rb"))
                file = pq.ParquetFile(stream)
                names = set(file.schema_arrow.names)
                if not set(BASE[source]) <= names:
                    raise AuditError(f"{source}: required columns missing")
                selected = [name for name in ALLOWED[source] if name in names]
                columns[source] = selected
                sources[source] = (row for batch in file.iter_batches(columns=selected, batch_size=8192)
                                   for row in batch.to_pylist())
            except (OSError, ValueError, TypeError) as error:
                if isinstance(error, AuditError):
                    raise
                raise AuditError(f"{source}: parquet open failed") from None
        try:
            return factor_coverage(year, sources, columns)
        except (OSError, ValueError, TypeError) as error:
            if isinstance(error, AuditError):
                raise
            raise AuditError("local parquet or schema validation failed") from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--year", required=True, type=int)
    for source in BASE:
        parser.add_argument(f"--{source}", required=source != "dpd")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(local_report(args.year, {src: getattr(args, src) for src in BASE
                                                  if getattr(args, src)}), indent=2))
    except AuditError as error:
        print(str(error), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
