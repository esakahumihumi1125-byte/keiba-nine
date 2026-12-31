"""Plan fixed chronological research windows from owner-local annual archives.
Example:
python owner_jrdb_walkforward.py --folder "C:\\JRDB-data" --from-year 2023 --to-year 2025

The calendar, not results or coverage, defines the splits: first six months
for initial study, expanding earlier months versus each next three-month
validation period, last three months reserved as final holdout. Counts only;
no training, scores, prediction, return calculation, or provider data output.
Archive presence does not establish pre-race provenance. Local read only.
"""
import argparse
from datetime import datetime, timedelta, timezone
import json
import sys

from owner_jrdb_bulk_audit import AuditError
from owner_jrdb_joint_research import _counter, local_joint_report

JST = timezone(timedelta(hours=9))


def _years(first, last):
    current = datetime.now(JST).year
    if (type(first) is not int or type(last) is not int
            or not 1999 <= first <= last < current or last - first >= 5):
        raise AuditError("choose 1 to 5 consecutive completed calendar years")
    return list(range(first, last + 1))


def _months(year):
    return [f"{year:04d}{month:02d}" for month in range(1, 13)]


def _add_counts(dest, source):
    if (not isinstance(source, dict) or set(source) != set(dest)):
        raise AuditError("unexpected coverage keys")
    for key, value in dest.items():
        other = source[key]
        if isinstance(value, dict):
            _add_counts(value, other)
        elif type(other) is not int or not 0 <= other <= 10_000_000:
            raise AuditError("invalid aggregate count")
        else:
            dest[key] += other


def _validate_count(candidate):
    c = _counter()
    _add_counts(c, candidate)
    total = c["program_races"]
    normal = c["normal_result_candidate_races"]
    complete = c["complete_entry_races"]
    joint = c["normal_result_and_complete_entry_races"]
    group = c["normal_result_and_factor_fields_races"]
    if (
        sum(c["result_status"].values()) != total
        or normal != c["result_status"]["matched_normal_candidate"]
        or max(normal, complete) > total
        or joint > min(normal, complete)
        or joint < max(0, normal + complete - total)
        or any(value > joint for value in group.values())
        or c["normal_result_and_all_ten_field_groups_races"] > min(group.values())
        or c["normal_result_and_paddock_fields_races"] > joint
    ):
        raise AuditError("inconsistent coverage counts")
    return c


def _month_counts(years, reports):
    if not isinstance(reports, dict) or set(reports) != set(years):
        raise AuditError("one report for every requested year is required")
    result = {}
    for year in years:
        report = reports[year]
        if (not isinstance(report, dict)
                or report.get("schema") != "arc-jrdb-joint-research-coverage-v1"
                or report.get("year") != year
                or any(report.get(key) is not False for key in (
                    "prestart_snapshot_verified", "jra_official_verified",
                    "factor_values_calibrated", "prediction_or_roi_calculated"))):
            raise AuditError("unexpected annual report or provenance claim")
        monthly = report.get("monthly")
        if not isinstance(monthly, dict) or not set(monthly) <= set(_months(year)):
            raise AuditError("unexpected report month")
        annual = _validate_count(report.get("annual"))
        reconstructed = _counter()
        for month, counts in monthly.items():
            c = _validate_count(counts)
            if not c["program_races"]:
                raise AuditError("an observed month must contain program records")
            _add_counts(reconstructed, c)
            result[month] = c
        if annual != reconstructed:
            raise AuditError("annual/monthly coverage mismatch")
    return result


def _window(months, observed):
    counts = _counter()
    missing = []
    for month in months:
        if month not in observed:
            missing.append(month)
        else:
            _add_counts(counts, observed[month])
    return {
        "start_month": months[0], "end_month": months[-1],
        "calendar_months": len(months),
        "observed_months": len(months) - len(missing),
        "months_without_program_records": missing,
        "observed_coverage": counts,
        "coverage_complete_calendar": not missing,
    }


def walkforward_plan(first, last, reports):
    years = _years(first, last)
    months = [month for year in years for month in _months(year)]
    observed = _month_counts(years, reports)
    # Fixed independently of coverage. Each validation month belongs to exactly
    # one fold. The final holdout never occurs in any tuning or training window.
    holdout_start = len(months) - 3
    folds = []
    for end_train in range(6, holdout_start, 3):
        end_validation = min(end_train + 3, holdout_start)
        folds.append({
            "training": _window(months[:end_train], observed),
            "validation": _window(months[end_train:end_validation], observed),
        })
    return {
        "schema": "arc-jrdb-chronological-coverage-plan-v1",
        "from_year": first, "to_year": last,
        "split_rule": "fixed_6_month_initial_3_month_forward_3_month_final_holdout",
        "folds": folds,
        "final_training": _window(months[:holdout_start], observed),
        "final_holdout": _window(months[holdout_start:], observed),
        "training_windows_overlap_do_not_sum": True,
        "prestart_snapshot_verified": False,
        "factor_values_calibrated": False,
        "model_trained": False,
        "holdout_performance_measured": False,
        "prediction_or_roi_calculated": False,
    }


def local_plan(first, last, folder):
    years = _years(first, last)
    # Only aggregate annual reports survive each iteration.
    reports = {year: local_joint_report(year, folder) for year in years}
    return walkforward_plan(first, last, reports)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", required=True)
    parser.add_argument("--from-year", type=int, required=True)
    parser.add_argument("--to-year", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        report = local_plan(args.from_year, args.to_year, args.folder)
    except AuditError as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
