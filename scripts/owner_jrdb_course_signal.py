"""Owner-PC-only prior-course evidence association study, no bets or scores.

Compare fixed history summaries on exactly the same within-race horse pairs.
Historical normalized finishing positions use only strictly earlier calendar
dates. Current results are labels and retrospective eligibility only. This is
not an official model, prestart snapshot verification, or a return backtest.
No network, writes, raw identifiers, individual rankings or predictions.
"""
import argparse
from collections import defaultdict
from datetime import datetime
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import sys

from owner_jrdb_bulk_audit import AuditError, _horses
from owner_jrdb_factor_coverage import _present
from owner_jrdb_history_candidates import (
    LOOKBACK_DAYS, _course, _day, _eligible, _group, _local_sources,
)

MIN_HISTORY = 2
NEAR_METRES = 200
METHODS = ("exact_venue", "near_venue", "near_surface")
LABELS = {
    "exact_venue": "同場・同馬場種別・同距離",
    "near_venue": "同場・同馬場種別・±200m",
    "near_surface": "場不問・同馬場種別・±200m",
}


def _mean(values):
    return sum(values, Fraction(0)) / len(values) if len(values) >= MIN_HISTORY else None


def _scores(history, today, course):
    prior = [p for p in history if 0 < (today - p[0]).days <= LOOKBACK_DAYS]
    scores = {"overall": _mean([p[2] for p in prior])}
    for key in METHODS:
        values = []
        if course is not None:
            for _, previous, signal in prior:
                if previous is None or previous[1] != course[1]:
                    continue
                if key != "near_surface" and previous[0] != course[0]:
                    continue
                if abs(previous[2] - course[2]) > (0 if key == "exact_venue" else NEAR_METRES):
                    continue
                values.append(signal)
        scores[key] = _mean(values)
    return scores, len(prior)


def _cell():
    return {"races": 0, "horses": 0, "pairs": 0, "all_horses_races": 0,
            "agreement_half_units": 0, "baseline_half_units": 0,
            "agreement_macro_sum": Fraction(0), "baseline_macro_sum": Fraction(0)}


def _bucket():
    return {
        "eligible_races": 0, "eligible_horses": 0,
        "no_prior_horses": 0, "one_prior_horses": 0, "ambiguous_horses": 0,
        "missing_course_code_horses": 0,
        "methods": {m: _cell() for m in METHODS},
        "common_methods": {m: _cell() for m in METHODS},
        "missing_code_methods": {m: _cell() for m in METHODS},
    }


def _half_units(x, y, rank_x, rank_y):
    # Exact rational scores avoid artificial tie breaking by horse number.
    if x == y:
        return 1
    return 2 if (x > y) == (rank_x < rank_y) else 0


def _compare(cell, rows, method, total_horses):
    # Each row is (fixed prior-only score dictionary, confirmed result rank).
    if len(rows) < 2:
        return
    pairs = good = baseline = 0
    for (a, rank_a), (b, rank_b) in combinations(rows, 2):
        good += _half_units(a[method], b[method], rank_a, rank_b)
        baseline += _half_units(a["overall"], b["overall"], rank_a, rank_b)
        pairs += 1
    cell["races"] += 1
    cell["horses"] += len(rows)
    cell["pairs"] += pairs
    cell["all_horses_races"] += len(rows) == total_horses
    cell["agreement_half_units"] += good
    cell["baseline_half_units"] += baseline
    cell["agreement_macro_sum"] += Fraction(good, 2 * pairs)
    cell["baseline_macro_sum"] += Fraction(baseline, 2 * pairs)


def _measure(bucket, rows, total_horses, ambiguous):
    bucket["eligible_races"] += 1
    bucket["eligible_horses"] += total_horses
    bucket["ambiguous_horses"] += ambiguous
    bucket["no_prior_horses"] += sum(prior == 0 for _, _, prior, _ in rows)
    bucket["one_prior_horses"] += sum(prior == 1 for _, _, prior, _ in rows)
    bucket["missing_course_code_horses"] += sum(missing for _, _, _, missing in rows)
    common = [(score, rank) for score, rank, _, _ in rows
              if score["overall"] is not None and all(score[m] is not None for m in METHODS)]
    for m in METHODS:
        matched = [(score, rank) for score, rank, _, _ in rows
                   if score["overall"] is not None and score[m] is not None]
        missing_matched = [(score, rank) for score, rank, _, missing in rows
                           if missing and score["overall"] is not None and score[m] is not None]
        _compare(bucket["methods"][m], matched, m, total_horses)
        _compare(bucket["common_methods"][m], common, m, total_horses)
        _compare(bucket["missing_code_methods"][m], missing_matched, m, total_horses)


def _duplicate_horses(groups):
    entries_by_day_horse = defaultdict(set)
    for identity, entries in groups["dky"].items():
        for entry in entries:
            horse = entry.get("horse_id")
            if isinstance(horse, str) and horse and horse == horse.strip():
                entries_by_day_horse[(identity[0], horse)].add(identity)
    duplicated = defaultdict(set)
    for (day, horse), identities in entries_by_day_horse.items():
        if len(identities) > 1:
            duplicated[day].add(horse)
    return duplicated


def _run_year(year, sources, histories, annual=None, periods=None):
    groups = _group(year, sources)
    by_day = defaultdict(list)
    for identity, program, entries, _ in _eligible(groups):
        result = _horses(groups["dse"][identity])
        if result is None or result.keys() != entries.keys():
            raise AuditError("eligible result mismatch")
        by_day[identity[0]].append((identity, program, entries, result))
    duplicates = _duplicate_horses(groups)
    for day in sorted(by_day):
        today = _day(day)
        # No history additions until *all* evaluation races on this date finish.
        if annual is not None:
            for identity, program, entries, result in by_day[day]:
                rows, ambiguous = [], 0
                course = _course(identity, program)
                for n, entry in entries.items():
                    horse = entry["horse_id"]
                    if horse in duplicates[day]:
                        ambiguous += 1
                        continue
                    scores, count = _scores(histories.get(horse, ()), today, course)
                    missing = not _present(entry.get("distance_aptitude_cd1"), "code", day)
                    rows.append((scores, result[n]["order_of_finish"], count, missing))
                _measure(annual, rows, len(entries), ambiguous)
                period = "01-06" if today.month <= 6 else "07-09" if today.month <= 9 else "10-12"
                _measure(periods[period], rows, len(entries), ambiguous)
        for identity, program, entries, results in by_day[day]:
            course = _course(identity, program)
            for n, entry in entries.items():
                horse = entry["horse_id"]
                if horse in duplicates[day]:
                    continue
                history = histories[horse]
                history[:] = [p for p in history if (today - p[0]).days <= LOOKBACK_DAYS]
                # Normal finish positions are 1..headcount, all distinct.
                # Percentile 1 = first, 0 = last. No class adjustment.
                rank = results[n]["order_of_finish"]
                history.append((today, course, Fraction(len(entries) - rank, len(entries) - 1)))


def _finish(bucket):
    n, h = bucket["eligible_races"], bucket["eligible_horses"]
    if (bucket["no_prior_horses"] + bucket["one_prior_horses"] + bucket["ambiguous_horses"] > h
            or not 0 <= bucket["missing_course_code_horses"] <= h - bucket["ambiguous_horses"]):
        raise AuditError("history count mismatch")
    common_sizes = set()
    for family in ("methods", "common_methods", "missing_code_methods"):
        for name, c in bucket[family].items():
            pairs, races = c["pairs"], c["races"]
            if not (0 <= c["all_horses_races"] <= races <= n
                    and 2 * races <= c["horses"] <= h and pairs >= races
                    and 0 <= c["agreement_half_units"] <= 2 * pairs
                    and 0 <= c["baseline_half_units"] <= 2 * pairs
                    and 0 <= c["agreement_macro_sum"] <= races
                    and 0 <= c["baseline_macro_sum"] <= races):
                raise AuditError("pair comparison count mismatch")
            if family != "methods":
                larger = bucket["methods"][name]
                if (races > larger["races"] or pairs > larger["pairs"]
                        or c["horses"] > larger["horses"]):
                    raise AuditError("common cohort count mismatch")
                if family == "common_methods":
                    common_sizes.add((races, c["horses"], pairs, c["all_horses_races"],
                                      c["baseline_half_units"]))
                elif c["horses"] > bucket["missing_course_code_horses"]:
                    raise AuditError("missing code cohort count mismatch")
            # Percentage by equally weighted race, not by number of pairs.
            a, b = c.pop("agreement_macro_sum"), c.pop("baseline_macro_sum")
            c["agreement_percent"] = float(a * 100 / races) if races else None
            c["baseline_percent"] = float(b * 100 / races) if races else None
            c["difference_pp"] = float((a - b) * 100 / races) if races else None
    if len(common_sizes) != 1:
        raise AuditError("different common cohort across methods")
    return bucket


def report(year, sources_by_year):
    if type(year) is not int or not 2000 <= year <= 9999 or set(sources_by_year) != {year - 1, year}:
        raise AuditError("target year and immediately preceding year required")
    histories = defaultdict(list)
    full, periods = _bucket(), {p: _bucket() for p in ("01-06", "07-09", "10-12")}
    _run_year(year - 1, sources_by_year[year - 1], histories)
    _run_year(year, sources_by_year[year], histories, full, periods)
    return {
        "schema": "arc-jrdb-prior-course-association-v1", "year": year,
        "history_start_year": year - 1, "lookback_days": LOOKBACK_DAYS,
        "min_history_records": MIN_HISTORY, "distance_tolerance_m": NEAR_METRES,
        "strictly_earlier_dates": True, "equal_race_weight": True,
        "same_pairs_per_comparison": True, "parameters_fitted": False,
        "retrospective_outcome_eligible_cohort": True,
        "prestart_snapshot_verified": False, "jra_official_verified": False,
        "official_factor_weights_changed": False, "bet_or_return_calculated": False,
        "annual": _finish(full), "periods": {p: _finish(x) for p, x in periods.items()},
    }


def local_report(year, folder):
    if type(year) is not int or not 2000 <= year <= 9999:
        raise AuditError("invalid year")
    if not isinstance(folder, str) or "://" in folder or not Path(folder).is_dir():
        raise AuditError("use local authorized archive folder")
    try:
        from owner_jrdb_archive_preflight import local_preflight
        check = local_preflight(year - 1, year, folder)
        if not check["all_requested_years_joint_audit_metadata_candidate"]:
            raise AuditError("前年・対象年の必要ファイルを確認してください。")
        return report(year, {y: dict(_local_sources(y, folder)) for y in (year - 1, year)})
    except AuditError:
        raise
    except Exception:
        raise AuditError("local archive or schema validation failed; check files and pyarrow") from None


def _pct(x):
    return "—" if x is None else f"{x:.1f}%"


def _pp(x):
    return "—" if x is None else f"{x:+.1f}"


def _table(bucket, family):
    lines = ["| 条件 | 比較R | 比較組数 | 全頭R | 過去全成績 | 条件別 | 差pt |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for key in METHODS:
        c = bucket[family][key]
        lines.append(f'| {LABELS[key]} | {c["races"]:,} | {c["pairs"]:,} | {c["all_horses_races"]:,} | '
                     f'{_pct(c["baseline_percent"])} | {_pct(c["agreement_percent"])} | {_pp(c["difference_pp"])} |')
    return lines


def markdown(r):
    a = r["annual"]
    lines = [
        "# ARC RACE コース・距離 過去成績の関連性検証",
        f'対象年: {r["year"]} / 履歴開始年: {r["history_start_year"]}',
        f'対象R: {a["eligible_races"]:,} / 延べ頭数: {a["eligible_horses"]:,}',
        "当日より前365日以内、同馬の正常結果候補2走以上。距離の近さは±200m。",
        "着順を頭数に合わせて正規化（1着=1、最下位=0）、過去成績の平均を比較。",
        "着順の組合せ一致率（同点は0.5、レース均等の平均）であり的中率ではありません。",
        "同じ馬ペアで過去全成績と条件別成績を比較。各行の対象は異なる場合があります。",
        "",
        "## 期間別（最初から固定した条件）",
    ]
    for p, b in r["periods"].items():
        lines.extend([f"### {p}月", *_table(b, "methods")])
    lines.extend([
        "",
        "## 年間・3条件共通の同一馬ペア比較",
        *_table(a, "common_methods"),
        "",
        "## 年間・距離適性原指標不足馬のみ（両馬とも）",
        f'原指標不足: {a["missing_course_code_horses"]:,}頭（同日重複保留を除く延べ）',
        *_table(a, "missing_code_methods"),
        "",
        f'使える履歴なし: {a["no_prior_horses"]:,}頭 / 1走のみ: {a["one_prior_horses"]:,}頭 / '
        f'同日ID重複保留: {a["ambiguous_horses"]:,}頭（延べ）',
        "",
        "## 年間・条件別の比較（全対象）",
        *_table(a, "methods"),
    ])
    lines.extend([
        "",
        "比較R=比較可能な馬が2頭以上。全頭R=全出走馬を比較可能。組数は独立サンプルではありません。",
        "同じ条件の過去成績がない馬は無評価。新馬・地方歴・未収録の区別はできません。",
        "過去全成績にも条件別の過去走を含みます。コース形状・クラス・相手強度の補正は未実施。",
        "現結果は対象抽出と着順ラベルだけに使用。各日測定後に履歴を追加します。",
        "元データ取得時刻・JRA公式照合は未確認。正式採点や馬券的中率・回収率は評価していません。",
        "期間結果は参考。ここから条件選択する場合は別の未使用期間で再検証が必要です。",
    ])
    return "\n".join(lines)


def main(argv=None):
    from owner_jrdb_walkforward import JST
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", required=True)
    parser.add_argument("--year", required=True, type=int)
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args_list = sys.argv[1:] if argv is None else argv
    try:
        if args_list:
            args = parser.parse_args(args_list)
            folder, year, fmt = args.folder, args.year, args.format
        else:
            print("ARC RACE 本人PC コース・距離関連性検証（元データ外部送信なし）")
            folder = input("フォルダのパス: ").strip().strip('"')
            default = datetime.now(JST).year - 1
            raw = input(f"対象年 [{default}]: ").strip()
            year, fmt = int(raw) if raw else default, "markdown"
        result = local_report(year, folder)
        print(markdown(result) if fmt == "markdown" else json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except AuditError as error:
        print(str(error), file=sys.stderr)
    except (ValueError, OSError, TypeError, EOFError, KeyboardInterrupt):
        print("設定・データを確認してください。", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
