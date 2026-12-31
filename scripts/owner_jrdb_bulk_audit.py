"""Owner-PC-only, read-only historical coverage audit; no network or predictions.

Official JRDB bulk and endpoint documentation describes the fields used here:
https://api.jrdb.com/docs/bulk
https://api.jrdb.com/docs/endpoints/history/dra
https://api.jrdb.com/docs/endpoints/history/dky
https://api.jrdb.com/docs/endpoints/history/dse
https://api.jrdb.com/docs/endpoints/history/dhj
Bulk files themselves have not yet been inspected. Unexpected schemas fail closed.
Run locally with pyarrow installed; keep provider data outside version control.
Example (file paths are local placeholders):
python owner_jrdb_bulk_audit.py --year 2025 --dra dra.parquet --dky dky.parquet --dse dse.parquet --dhj dhj.parquet
Only aggregate coverage is printed. Do not upload raw files or keys.
A matched normal candidate does not prove that the archived inputs existed before
the race, and must not be used as a frozen ARC forecast or official JRA result.
"""
import argparse
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path
import re
import sys

IDENTITY = ("racedate", "racekey")
HORSE = IDENTITY + ("horse_number", "horse_id")
PAYOUT = tuple(f"trifecta_{kind}_{i}" for i in range(1, 7)
               for kind in ("number", "payoff"))
REFUND = tuple(f"refund_number_{i}" for i in range(1, 6))
FIELDS = {
    "dra": IDENTITY + ("headcount",),
    "dky": HORSE,
    "dse": HORSE + ("order_of_finish", "trouble_classification"),
    "dhj": IDENTITY + PAYOUT + REFUND,
}
STATUS = (
    "duplicate", "missing", "field_mismatch", "abnormal_or_tied",
    "refund_or_payout_unclear", "matched_normal_candidate",
)


class AuditError(ValueError):
    pass


def _race(row, year):
    day, key = (row.get(k) for k in IDENTITY)
    if not isinstance(day, str) or not re.fullmatch(r"[0-9]{8}", day):
        raise AuditError("invalid race date; no report")
    try:
        parsed = date(int(day[:4]), int(day[4:6]), int(day[6:]))
    except ValueError:
        raise AuditError("invalid race date; no report") from None
    if (parsed.year != year or not isinstance(key, str)
            or not re.fullmatch(r"(?:0[1-9]|10)[0-9]{2}[0-9a-f]{2}(?:0[1-9]|1[012])", key)
            or key[2:4] != day[2:4]):
        raise AuditError("invalid race key or year; no report")
    return day, key


def _number(value):
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,2}", value):
        value = int(value)
    return value if type(value) is int and 1 <= value <= 99 else None


def _horses(rows):
    out = {}
    ids = set()
    for row in rows:
        number = _number(row["horse_number"])
        identity = row["horse_id"]
        if (number is None or not isinstance(identity, str)
                or not identity.strip() or identity != identity.strip()
                or number in out or identity in ids):
            return None
        out[number] = row
        ids.add(identity)
    return out


def _classify(groups):
    race, entries, results, payouts = groups
    if len(race) > 1 or len(payouts) > 1:
        return "duplicate"
    if not all(groups):
        return "missing"
    e, r = _horses(entries), _horses(results)
    if e is None or r is None:
        return "duplicate"
    declared = race[0]["headcount"]
    if (type(declared) is not int or declared < 3 or declared > 99
            or len(e) != declared or e.keys() != r.keys()
            or any(e[n]["horse_id"] != r[n]["horse_id"] for n in e)):
        return "field_mismatch"
    ranks = [row["order_of_finish"] for row in r.values()]
    if (any(row["trouble_classification"] not in ("0", 0) for row in r.values())
            or any(type(rank) is not int for rank in ranks)
            or sorted(ranks) != list(range(1, declared + 1))):
        return "abnormal_or_tied"
    p = payouts[0]
    if any(p[col] is not None for col in REFUND):
        return "refund_or_payout_unclear"
    expected = "".join(f"{number:02d}" for number, _ in sorted(
        r.items(), key=lambda item: item[1]["order_of_finish"])[:3])
    if (p["trifecta_number_1"] != expected
            or type(p["trifecta_payoff_1"]) is not int or p["trifecta_payoff_1"] <= 0
            or any(p[col] is not None for col in PAYOUT[2:])):
        return "refund_or_payout_unclear"
    return "matched_normal_candidate"


def audit(year, sources):
    if type(year) is not int or not 1999 <= year <= 9999 or set(sources) != set(FIELDS):
        raise AuditError("four sources and a valid year required")
    grouped = {name: defaultdict(list) for name in FIELDS}
    dates = defaultdict(set)
    for name, rows in sources.items():
        for row in rows:
            if any(col not in row for col in FIELDS[name]):
                raise AuditError(f"{name}: required fields missing")
            identity = _race(row, year)
            dates[identity[1]].add(identity[0])
            grouped[name][identity].append({col: row[col] for col in FIELDS[name]})
    if any(len(days) > 1 for days in dates.values()):
        raise AuditError("race key has conflicting dates; no report")
    counts, months = Counter(), defaultdict(Counter)
    for identity in grouped["dra"]:
        status = _classify([grouped[name].get(identity, []) for name in FIELDS])
        counts[status] += 1
        months[identity[0][:6]][status] += 1
    def summary(counter):
        return {status: counter[status] for status in STATUS}
    return {
        "schema": "arc-jrdb-bulk-coverage-audit-v1",
        "year": year,
        "program_races": len(grouped["dra"]),
        "coverage": summary(counts),
        "monthly": {month: summary(months[month]) for month in sorted(months)},
        "orphan_races": {name: len(grouped[name].keys() - grouped["dra"].keys())
                         for name in ("dky", "dse", "dhj")},
        "prestart_snapshot_verified": False,
        "jra_official_verified": False,
        "prediction_or_roi_calculated": False,
    }


def _parquet_rows(path, source):
    try:
        import pyarrow.parquet as pq
    except ImportError:
        raise AuditError("pyarrow is required on the owner PC") from None
    if "://" in path or not Path(path).is_file() or Path(path).suffix.lower() != ".parquet":
        raise AuditError(f"{source}: local parquet file required")
    try:
        with Path(path).open("rb") as stream:
            file = pq.ParquetFile(stream)
            if any(col not in file.schema_arrow.names for col in FIELDS[source]):
                raise AuditError(f"{source}: required columns missing")
            for batch in file.iter_batches(columns=list(FIELDS[source]), batch_size=8192):
                yield from batch.to_pylist()
    except AuditError:
        raise
    except (OSError, ValueError, TypeError):
        raise AuditError(f"{source}: parquet read failed") from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, required=True)
    for name in FIELDS:
        parser.add_argument(f"--{name}", required=True)
    args = parser.parse_args(argv)
    try:
        report = audit(args.year, {name: _parquet_rows(getattr(args, name), name)
                                   for name in FIELDS})
    except AuditError as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
