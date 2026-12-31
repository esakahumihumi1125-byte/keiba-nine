"""Owner-local Japanese coverage summary for the ten ARC research factors.

Example: python owner_jrdb_research_summary.py --folder C:\\JRDB-data --from-year 2021 --to-year 2025
Default: readable Markdown on stdout; --format json for aggregate counts.
This checks archived field availability, not scores, accuracy, or performance.
Never export race/horse identifiers, provider values, odds or credentials.
"""
import argparse
import json
import sys

from owner_jrdb_bulk_audit import AuditError
from owner_jrdb_factor_coverage import FACTORS
from owner_jrdb_joint_research import COMBINATIONS, _condition_bucket, local_joint_report
from owner_jrdb_research_readiness import _condition_months
from owner_jrdb_walkforward import _add_counts, _month_counts, _months, _years

LABELS = {
    "training": "調教", "recent": "近走", "course_distance": "コース・距離",
    "pace_style": "展開・脚質", "going": "馬場", "bloodline": "血統",
    "draw_weight": "枠・斤量", "jockey_stable": "騎手・厩舎",
    "rotation": "ローテーション", "body_weight": "馬体重",
}


def _check_subset_counts(bucket, base):
    n = bucket["normal_complete_entry_races"]
    ambiguous = bucket["ambiguous_program_slot_races"]
    counts = bucket["available_races_by_model"]
    # Only ambiguous visible slots distinguish these exact source cohorts.
    for selected, original in [
        (n, base["normal_result_and_complete_entry_races"]),
        (counts["all_ten"], base["normal_result_and_all_ten_field_groups_races"]),
        *((counts["single:" + name], value)
          for name, value in base["normal_result_and_factor_fields_races"].items()),
    ]:
        if not 0 <= original - selected <= ambiguous:
            raise AuditError("ambiguous-slot exclusion counts disagree")
    singles = {name: counts["single:" + name] for name in FACTORS}
    # Intersection bounds and subset order are necessary consistency checks;
    # they do not establish that the underlying factors are correctly scored.
    sets = {key: frozenset(names) for key, names in COMBINATIONS.items()}
    for key, names in sets.items():
        lower = max(0, sum(singles[name] for name in names) - (len(names) - 1) * n)
        upper = min(singles[name] for name in names)
        if not lower <= counts[key] <= upper:
            raise AuditError("factor intersection bounds disagree")
        if any(counts[key] > counts[other] for other in sets if sets[other] < names):
            raise AuditError("factor subset counts disagree")


def _coverage(count, denominator):
    return {
        "available_races": count,
        "missing_from_eligible_races": denominator - count,
        "coverage_percent": round(100 * count / denominator, 1) if denominator else None,
    }


def _period(calendar, observed):
    total = _condition_bucket()
    missing = []
    for month in calendar:
        if month not in observed:
            missing.append(month)
        else:
            _add_counts(total, observed[month]["overall"]["all"])
    n = total["normal_complete_entry_races"]
    common = total["all_ten_common_cohort_races"]
    return {
        "calendar_months": len(calendar),
        "months_with_program_records": len(calendar) - len(missing),
        "months_without_program_records": missing,
        "program_races": total["program_races"],
        "ambiguous_program_slot_races": total["ambiguous_program_slot_races"],
        "eligible_races": n,
        "all_ten": _coverage(common, n),
        "factors": {
            name: _coverage(total["available_races_by_model"]["single:" + name], n)
            for name in FACTORS
        },
        "status": "no_program_records" if len(calendar) == len(missing) else (
            "no_eligible_races" if not n else (
                "partial_calendar" if missing else "observed_calendar")),
    }


def summary(first, last, reports):
    years = _years(first, last)
    base = _month_counts(years, reports)
    observed = _condition_months(years, reports, base)
    for month, groups in observed.items():
        _check_subset_counts(groups["overall"]["all"], base[month])
    calendar = [month for year in years for month in _months(year)]
    return {
        "schema": "arc-jrdb-ten-factor-coverage-summary-v1",
        "from_year": first,
        "to_year": last,
        "factor_labels": dict(LABELS),
        "coverage_denominator": "normal_result_complete_entry_races_excluding_ambiguous_slots",
        "all_ten_is_exact_same_race_intersection": True,
        "coverage_percent_is_not_accuracy": True,
        "cross_period_percentages_weighted_by_races": True,
        "archive_presence_does_not_verify_prestart_snapshot": True,
        "final_holdout_months": calendar[-3:],
        "holdout_coverage_diagnostic_only": True,
        "overall": _period(calendar, observed),
        "annual": {str(year): _period(_months(year), observed) for year in years},
        "monthly": {month: _period([month], observed) for month in calendar},
        "prestart_snapshot_verified": False,
        "jra_official_verified": False,
        "factor_values_calibrated": False,
        "model_performance_measured": False,
        "prediction_or_roi_calculated": False,
    }


def local_summary(first, last, folder):
    years = _years(first, last)
    reports = {year: local_joint_report(year, folder, condition_coverage=True) for year in years}
    return summary(first, last, reports)


def _cell(item, available):
    if not item["eligible_races"]:
        return "対象なし"
    c = available["available_races"]
    return f'{c:,}/{item["eligible_races"]:,} ({available["coverage_percent"]:.1f}%)'


def _line(values):
    return "| " + " | ".join(str(value) for value in values) + " |"


def markdown(report):
    # All displayed labels and dates are fixed or validated by summary().
    years = report["annual"]
    periods = [*years.values(), report["overall"]]
    out = [
        "# ARC RACE 10項目・資料充足度（本人PC研究用）",
        "",
        "資料の有無のみ。的中率・評価点・回収率ではありません。",
        "対象Rは正常結果候補かつ全頭資料が整合し、重複疑いを除外したレースです。",
        "発走前の取得時刻・JRA公式結果との照合・正式採点は未確認です。",
        "",
        "## 年度別（件数/対象R）",
        _line(["項目", *years, "全期間"]),
        _line(["---"] * (len(periods) + 1)),
        _line(["番組記録R", *(f'{p["program_races"]:,}' for p in periods)]),
        _line(["重複疑い除外R", *(f'{p["ambiguous_program_slot_races"]:,}' for p in periods)]),
        _line(["対象R", *(f'{p["eligible_races"]:,}' for p in periods)]),
        _line(["資料のある月", *(f'{p["months_with_program_records"]}/{p["calendar_months"]}' for p in periods)]),
        *[_line([LABELS[name], *(_cell(p, p["factors"][name]) for p in periods)]) for name in FACTORS],
        _line(["全10項目共通", *(_cell(p, p["all_ten"]) for p in periods)]),
        "",
        "全期間の割合はR数で集計。個別項目の件数は重複するため足し合わせません。",
        "不足数は対象R内の資料不足であり、不的中数ではありません。",
        "",
        "## 月別の不足箇所",
        _line(["年月", "番組R", "対象R", "10項目共通R", "不足項目（対象R内）"]),
        _line(["---"] * 5),
    ]
    for month, p in report["monthly"].items():
        date = month[:4] + "/" + month[4:]
        if month in report["final_holdout_months"]:
            date += "（最終枠）"
        if p["status"] == "no_program_records":
            out.append(_line([date, "未確認", "未確認", "未確認", "番組記録なし"]))
            continue
        n = p["eligible_races"]
        deficits = [
            f'{LABELS[name]}: {v["missing_from_eligible_races"]:,}R'
            for name, v in p["factors"].items() if v["missing_from_eligible_races"]
        ]
        detail = "対象Rなし" if not n else ("、".join(deficits) if deficits else "なし")
        out.append(_line([date, f'{p["program_races"]:,}', f"{n:,}",
                          f'{p["all_ten"]["available_races"]:,}', detail]))
    out.extend(["", "最終3か月は最終検証用。ここで表示するのは資料の量のみで、モデル選択には使用しません。"])
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", required=True)
    parser.add_argument("--from-year", type=int, required=True)
    parser.add_argument("--to-year", type=int, required=True)
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)
    try:
        report = local_summary(args.from_year, args.to_year, args.folder)
    except AuditError as error:
        print(str(error), file=sys.stderr)
        return 2
    print(markdown(report) if args.format == "markdown" else json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
