"""Check owner-local archive coverage across fixed chronological research windows.

Example: python owner_jrdb_research_readiness.py --folder C:\\JRDB-data --from-year 2022 --to-year 2025
Provisional coverage screens, not statistical sample-size guarantees.
No predictions, scores, model fitting, odds, payouts, or external writes.
"""
import argparse
from itertools import product
import json
import sys

from owner_jrdb_bulk_audit import AuditError
from owner_jrdb_joint_research import (
    COMBINATIONS, DIMENSIONS, DISTANCE_BANDS, SURFACES, UNKNOWN, VENUES,
    _condition_bucket, local_joint_report,
)
from owner_jrdb_walkforward import _add_counts, _month_counts, _years, walkforward_plan

BANDS = tuple(f"{lo}-{hi}" for lo, hi in DISTANCE_BANDS)
CATEGORIES = {
    "venue": tuple(VENUES.values()),
    "surface": tuple(SURFACES.values()),
    "distance_band": BANDS,
    "combined": tuple("/".join(parts) for parts in product(VENUES.values(), SURFACES.values(), BANDS)),
}
LIMITS = {
    "training": {"minimum_common_races": 300, "minimum_common_months": 3},
    "validation": {"minimum_common_races": 100, "minimum_common_months": 2},
    "final_holdout": {"minimum_common_races": 100, "minimum_common_months": 2},
}


def _partition(value):
    if not isinstance(value, dict) or set(value) != set(DIMENSIONS):
        raise AuditError("invalid condition dimensions")
    clean, totals = {}, {}
    for dimension in DIMENSIONS:
        categories = value[dimension]
        if not isinstance(categories, dict) or not set(categories) <= set((*CATEGORIES[dimension], UNKNOWN)):
            raise AuditError("invalid condition category")
        clean[dimension], total = {}, _condition_bucket()
        for name, source in categories.items():
            bucket = _condition_bucket()
            _add_counts(bucket, source)
            program = bucket["program_races"]
            ambiguous = bucket["ambiguous_program_slot_races"]
            normal = bucket["normal_complete_entry_races"]
            common = bucket["all_ten_common_cohort_races"]
            models = bucket["available_races_by_model"]
            if (not program or ambiguous + normal > program or common > normal
                    or common != models["all_ten"]
                    or any(not common <= count <= normal for count in models.values())):
                raise AuditError("inconsistent condition coverage")
            clean[dimension][name] = bucket
            _add_counts(total, bucket)
        totals[dimension] = total
    if any(total != totals["venue"] for total in totals.values()):
        raise AuditError("condition dimensions disagree")
    return clean, totals["venue"]


def _condition_months(years, reports, observed):
    months = {}
    for year in years:
        section = reports[year].get("condition_coverage")
        if (not isinstance(section, dict)
                or section.get("schema") != "arc-jrdb-condition-coverage-v1"
                or section.get("model_factor_keys") != {k: list(v) for k, v in COMBINATIONS.items()}
                or section.get("distance_bands_m") != list(BANDS)
                or section.get("unknown_category") != UNKNOWN
                or section.get("comparison_denominator") != "all_ten_common_cohort_races"
                or any(section.get(k) is not True for k in (
                    "ambiguous_visible_slots_excluded", "dimensions_overlap_do_not_sum",
                    "available_cohorts_may_differ", "availability_only"))
                or any(section.get(k) is not False for k in (
                    "archive_conditions_officially_verified", "model_performance_measured"))):
            raise AuditError("invalid condition report or provenance claim")
        monthly = section.get("monthly")
        year_months = {month for month in observed if month[:4] == str(year)}
        if not isinstance(monthly, dict) or set(monthly) != year_months:
            raise AuditError("condition and joint months disagree")
        annual, _ = _partition(section.get("annual"))
        reconstructed = {d: {} for d in DIMENSIONS}
        for month, value in monthly.items():
            clean, total = _partition(value)
            base = observed[month]
            if (total["program_races"] != base["program_races"]
                    or total["normal_complete_entry_races"] > base["normal_result_and_complete_entry_races"]
                    or total["all_ten_common_cohort_races"] > base["normal_result_and_all_ten_field_groups_races"]):
                raise AuditError("condition and joint counts disagree")
            for dimension in DIMENSIONS:
                for category, source in clean[dimension].items():
                    bucket = reconstructed[dimension].setdefault(category, _condition_bucket())
                    _add_counts(bucket, source)
            months[month] = {"overall": {"all": total}, **clean}
        if reconstructed != annual:
            raise AuditError("condition annual/monthly counts disagree")
    return months


def _screen(window, phase, months, dimension, category):
    selected = [
        groups.get(dimension, {}).get(category, _condition_bucket())
        for month, groups in months.items()
        if window["start_month"] <= month <= window["end_month"]
    ]
    common = sum(b["all_ten_common_cohort_races"] for b in selected)
    supported = sum(b["all_ten_common_cohort_races"] > 0 for b in selected)
    limit = LIMITS[phase]
    reasons = []
    if category == UNKNOWN:
        reasons.append("unknown_condition")
    if not window["coverage_complete_calendar"]:
        reasons.append("calendar_months_without_program_records")
    if common < limit["minimum_common_races"]:
        reasons.append("insufficient_common_races")
    if supported < limit["minimum_common_months"]:
        reasons.append("insufficient_common_months")
    return {
        "common_races": common,
        "months_with_common_races": supported,
        "program_races": sum(b["program_races"] for b in selected),
        "ambiguous_program_slot_races": sum(b["ambiguous_program_slot_races"] for b in selected),
        "status": "coverage_candidate" if not reasons else "hold",
        "reasons": reasons,
    }


def _window_report(window, phase, months):
    # Fixed categories: do not create/select groups from future holdout data.
    # Unknown buckets are diagnostic only, never condition candidates.
    categories = {"overall": ("all",), **{d: (*cats, UNKNOWN) for d, cats in CATEGORIES.items()}}
    return {
        "start_month": window["start_month"], "end_month": window["end_month"],
        "months_without_program_records": window["months_without_program_records"],
        "coverage": {
            dim: {category: _screen(window, phase, months, dim, category) for category in cats}
            for dim, cats in categories.items()
        },
    }


def readiness_plan(first, last, reports):
    years = _years(first, last)
    plan = walkforward_plan(first, last, reports)
    observed = _month_counts(years, reports)
    months = _condition_months(years, reports, observed)
    return {
        "schema": "arc-jrdb-research-readiness-v1",
        "from_year": first, "to_year": last,
        "split_rule": plan["split_rule"],
        "provisional_coverage_thresholds": {key: dict(value) for key, value in LIMITS.items()},
        "comparison_denominator": "all_ten_common_cohort_races",
        "dimensions_overlap_do_not_sum": True,
        "training_windows_overlap_do_not_sum": True,
        "coverage_only_not_statistical_power_or_accuracy": True,
        "folds": [{
            "training": _window_report(fold["training"], "training", months),
            "validation": _window_report(fold["validation"], "validation", months),
        } for fold in plan["folds"]],
        "final_training": _window_report(plan["final_training"], "training", months),
        "reserved_final_holdout_coverage": _window_report(plan["final_holdout"], "final_holdout", months),
        "holdout_coverage_is_diagnostic_only": True,
        "prestart_snapshot_verified": False,
        "jra_official_verified": False,
        "factor_values_calibrated": False,
        "model_trained": False,
        "model_selected": False,
        "holdout_performance_measured": False,
        "prediction_or_roi_calculated": False,
    }


def local_readiness(first, last, folder):
    years = _years(first, last)
    reports = {year: local_joint_report(year, folder, condition_coverage=True) for year in years}
    return readiness_plan(first, last, reports)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", required=True)
    parser.add_argument("--from-year", type=int, required=True)
    parser.add_argument("--to-year", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        report = local_readiness(args.from_year, args.to_year, args.folder)
    except AuditError as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
