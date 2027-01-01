"""Owner-PC-only fixed draw and carried-weight residual study.

No network, raw record export, odds, purchases, or formal score changes.
The conditional associations are exploratory, not causal handicapping effects.
"""
import argparse
from collections import defaultdict
from fractions import Fraction
import json
from pathlib import Path
import re
import sys

from owner_jrdb_bloodline_validation import (
    Cohort, HISTORY_YEAR, YEARS, MIN_STARTS, MIN_RACES, MIN_HORSES,
    MIN_COMPARE_RACES, MIN_MONTHS, _baseline, _delta,
)
from owner_jrdb_bulk_audit import AuditError, _horses
from owner_jrdb_course_signal import _duplicate_horses, _pct, _pp
from owner_jrdb_history_candidates import (
    LOOKBACK_DAYS, _course, _day, _eligible, _group, _local_sources,
)
from owner_jrdb_opponent_signal import _adjust, _form, _prior
from owner_jrdb_top3_validation import METRICS, _add, _counts, _finish, _observe

METHODS = ("draw", "weight", "joint")
LABELS = {"draw": "枠順のみ", "weight": "斤量のみ", "joint": "枠順＋斤量"}
PRIMARY = "joint"
COEFFICIENT = Fraction(1, 10)


def _positive(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    s = str(value)
    if not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,6})?", s):
        return None
    n = Fraction(s)
    return n if n > 0 else None


def _keys(course, entries):
    """Full-field relative categories. No assumed kg scaling or missing fill."""
    n = len(entries)
    missing = {number: (None, None) for number in entries}
    if course is None or not 4 <= n <= 18:
        return missing
    venue, surface, distance = course
    size_band = 0 if n <= 9 else 1 if n <= 13 else 2
    band = distance // 400
    numbers = sorted(entries)
    brackets = [_positive(entries[number].get("bracket_number")) for number in numbers]
    max_bracket = min(n, 8)
    draw_ok = (
        all(v is not None and v.denominator == 1 and v <= max_bracket for v in brackets)
        and brackets == sorted(brackets)
        and set(brackets) == set(range(1, max_bracket + 1))
    )
    weights = [_positive(entries[number].get("weight_to_carry")) for number in numbers]
    weight_ok = all(v is not None for v in weights)
    median = None
    if weight_ok:
        ordered = sorted(weights)
        median = (ordered[(n-1)//2] + ordered[n//2])/2
    result = {}
    for number, bracket, weight in zip(numbers, brackets, weights):
        draw_key = weight_key = None
        if draw_ok:
            # Divide bracket positions into three equal ordinal bands.
            tier = min(2, int(3 * (bracket-1) / max_bracket))
            draw_key = ("draw", venue, surface, band, size_band, tier)
        if weight_ok:
            # Relative to the median of the entire field, invariant to units.
            tier = (weight > median) - (weight < median)
            weight_key = ("weight", surface, band, size_band, tier)
        result[number] = (draw_key, weight_key)
    return result


def _pairs(base, means):
    d, w = means
    if base is None or d is None or w is None:
        return {m: (base, None) for m in METHODS}
    # All three comparisons must use EXACTLY the same complete races.
    # Prior residuals are centered against the opponent-corrected reference.
    return {"draw": (base, base + COEFFICIENT*d),
            "weight": (base, base + COEFFICIENT*w),
            "joint": (base, base + COEFFICIENT*(d+w))}


def _new():
    return {"comparisons": {m: _counts() for m in METHODS},
            "baseline_ready": 0, "draw_ready": 0, "weight_ready": 0}


def _record(bucket, rows, n):
    bucket["baseline_ready"] += n >= 4 and len(rows) == n and all(
        scores[PRIMARY][0] is not None for scores, _, _ in rows)
    for i, name in enumerate(("draw_ready", "weight_ready")):
        bucket[name] += n >= 4 and len(rows) == n and all(
            ready[i] for _, _, ready in rows)
    for method in METHODS:
        _observe(bucket["comparisons"][method],
                 [(scores, rank) for scores, rank, _ in rows], n, method)


def _run_year(year, sources, histories, cohorts, months=None):
    groups = _group(year, sources)
    by_day = defaultdict(list)
    for identity, programme, entries, _ in _eligible(groups):
        results = _horses(groups["dse"][identity])
        if results is None or entries.keys() != results.keys():
            raise AuditError("eligible race mismatch")
        by_day[identity[0]].append((identity, programme, entries, results))
    duplicates = _duplicate_horses(groups)
    for day in sorted(by_day):
        today = _day(day)
        pending = []
        for identity, programme, entries, results in by_day[day]:
            course = _course(identity, programme)
            keys = _keys(course, entries)
            field = [e["horse_id"] for e in entries.values()]
            forms = {h: _form(histories.get(h, ()), today)
                     for h in field if h not in duplicates[day]}
            rows = []
            for number, entry in entries.items():
                horse = entry["horse_id"]
                if horse in duplicates[day]:
                    continue
                rank = results[number]["order_of_finish"]
                base = _baseline(histories.get(horse, ()), today)
                if months is not None:
                    means = [cohorts[k].mean(today, horse) if k in cohorts else None
                             for k in keys[number]]
                    rows.append((_pairs(base, means), rank,
                                 tuple(m is not None for m in means)))
                raw = Fraction(len(field)-rank, len(field)-1)
                adjusted = _adjust(raw, horse, field, forms)
                # Residual is only available if the horse had a prior reference.
                # Its current outcome is NEVER used to score the current day.
                residual = raw-base if base is not None else None
                pending.append((identity, horse, keys[number],
                                (today, course, raw, adjusted, None), residual))
            if months is not None:
                _record(months[today.month], rows, len(field))
        for identity, horse, keys, record, residual in pending:
            history = histories[horse]
            history[:] = _prior(history, today)
            history.append(record)
            if residual is not None:
                for key in keys:
                    if key is not None:
                        cohorts[key].append(today, identity, horse, residual)


def _combine(buckets):
    buckets = list(buckets)
    return {
        "comparisons": {m: _add(b["comparisons"][m] for b in buckets) for m in METHODS},
        **{k: sum(b[k] for b in buckets) for k in
           ("baseline_ready", "draw_ready", "weight_ready")},
    }


def _summary(bucket):
    comps = bucket["comparisons"]
    primary = comps[PRIMARY]
    for m in METHODS:
        if any(comps[m][k] != primary[k] for k in
               ("eligible", "three_horse", "missing", "compared", "base")):
            raise AuditError("common-cohort comparison mismatch")
    ready = {k: bucket[k] for k in ("baseline_ready", "draw_ready", "weight_ready")}
    if any(not primary["compared"] <= v <= primary["eligible"] for v in ready.values()):
        raise AuditError("coverage mismatch")
    return {**ready, "comparisons": {m: _finish(comps[m]) for m in METHODS}}


def _assemble(years):
    annual = {y: _combine(months.values()) for y, months in years.items()}
    pooled = _combine(annual.values())
    observed = [
        b["comparisons"][PRIMARY] for months in years.values() for b in months.values()
        if b["comparisons"][PRIMARY]["compared"]
    ]
    deltas = [_delta(b) for b in observed]
    omitted = [_delta(_add(b for b in observed if b is not skip))
               for skip in observed] if len(observed) > 1 else []
    enough = all(
        b["comparisons"][PRIMARY]["compared"] >= MIN_COMPARE_RACES
        and sum(m["comparisons"][PRIMARY]["compared"] > 0 for m in years[y].values()) >= MIN_MONTHS
        for y, b in annual.items()
    )
    screen = "資料量保留"
    if enough:
        screen = ("次段階の研究候補" if
                  all(_delta(b["comparisons"][PRIMARY]) > 0 for b in annual.values())
                  and omitted and min(omitted) > 0 else "安定性保留")
    return {
        "schema": "arc-jrdb-draw-weight-residual-v1", "years": list(years),
        "history_year": HISTORY_YEAR, "coefficient_each": float(COEFFICIENT),
        "lookback_days": LOOKBACK_DAYS, "minimum_cohort_starts": MIN_STARTS,
        "minimum_cohort_races": MIN_RACES, "minimum_cohort_horses": MIN_HORSES,
        "annual": {y: _summary(b) for y,b in annual.items()}, "pooled": _summary(pooled),
        "months": {f"{y}-{m:02}": _summary(b) for y,ms in years.items() for m,b in sorted(ms.items())},
        "month_signs": {"positive":sum(d>0 for d in deltas), "zero":sum(d==0 for d in deltas),
                        "negative":sum(d<0 for d in deltas)},
        "omitted_month_range_pp": [float(min(omitted)),float(max(omitted))] if omitted else None,
        "screen": screen, "primary": PRIMARY, "minimum_compare_races_each_year": MIN_COMPARE_RACES,
        "minimum_months_each_year": MIN_MONTHS, "strictly_earlier_dates": True,
        "same_full_field_for_all_methods": True, "own_starts_excluded": True,
        "parameters_fitted": False, "future_holdout": False,
        "prestart_snapshot_verified": False, "jra_official_verified": False,
        "official_factor_weights_changed": False, "bet_or_return_calculated": False,
    }


def report(factory):
    histories, cohorts = defaultdict(list), defaultdict(Cohort)
    _run_year(HISTORY_YEAR, factory(HISTORY_YEAR), histories, cohorts)
    years = {}
    for y in YEARS:
        months = defaultdict(_new)
        _run_year(y, factory(y), histories, cohorts, months)
        years[y] = months
    return _assemble(years)


def local_report(folder):
    if not isinstance(folder,str) or "://" in folder or not Path(folder).is_dir():
        raise AuditError("データフォルダを確認してください。")
    try:
        from owner_jrdb_archive_preflight import local_preflight
        if not local_preflight(HISTORY_YEAR, YEARS[-1], folder)["all_requested_years_joint_audit_metadata_candidate"]:
            raise AuditError("2021〜2024年のdra/dky/dse/dhjのparquetを確認してください。")
        return report(lambda y: {name: rows for name,rows in _local_sources(y,folder) if name != "dpd"})
    except AuditError:
        raise
    except Exception:
        raise AuditError("データ形式・Python・pyarrowを確認してください。") from None


def markdown(r):
    lines = [
        "# ARC RACE 枠順・斤量追加効果検証",
        "2021年履歴準備、2022〜2024年評価。相手補正基準（血統補正なし）。",
        "枠順: 同競馬場・芝ダ等・400m距離帯・頭数帯・枠の内中外。",
        "斤量: 同芝ダ等・距離帯・頭数帯・全頭中央値より軽/同/重。",
        "各群30走・10R・異なる20頭以上、過去365日、同馬除外、過去の基準との残差×0.1ずつ。",
        "| 年 | 対象R | 基準全頭R | 枠全頭R | 斤量全頭R | 共通比較R |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    rows = list(r["annual"].items())+[("合計",r["pooled"])]
    for y,b in rows:
        c = b["comparisons"][PRIMARY]
        lines.append(f"| {y} | {c['eligible']:,} | {b['baseline_ready']:,} | {b['draw_ready']:,} | {b['weight_ready']:,} | {c['compared']:,} |")
    lines += ["| 年 | 上位3頭平均捕捉率 | 基準 | 追加後 | 差pt |",
              "| --- | --- | ---: | ---: | ---: |"]
    for y,b in rows:
        for m in METHODS:
            v=b["comparisons"][m]["metrics"]["top3_recall"]
            lines.append(f"| {y} | {LABELS[m]} | {_pct(v['baseline_percent'])} | {_pct(v['changed_percent'])} | {_pp(v['difference_pp'])} |")
    lines += ["| 合計・枠順＋斤量 | 基準 | 追加後 | 差pt |","| --- | ---: | ---: | ---: |"]
    for metric,label in METRICS.items():
        v=r["pooled"]["comparisons"][PRIMARY]["metrics"][metric]
        lines.append(f"| {label} | {_pct(v['baseline_percent'])} | {_pct(v['changed_percent'])} | {_pp(v['difference_pp'])} |")
    rng=r["omitted_month_range_pp"]; s=r["month_signs"]
    lines += [f"月 +/0/-: {s['positive']}/{s['zero']}/{s['negative']}",
              "1か月除外差pt: "+("〜".join(_pp(x) for x in rng) if rng else "資料不足"),
              "判定: "+r["screen"]+"（主指標は枠順＋斤量、各年300R・8か月、各年と月除外の改善）",
              "全方式が同一の4頭以上全頭評価R。同点は均等選択期待値。",
              "斤量差は能力や条件による交絡があり因果ではない。既使用年度で独立未来検証ではない。",
              "発走前取得時刻・JRA公式照合未確認。正式5点・本番予想・馬券・回収率は未変更。"]
    return "\n".join(lines)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder",required=True)
    parser.add_argument("--format",choices=("markdown","json"),default="markdown")
    try:
        raw=sys.argv[1:] if argv is None else argv
        if raw:
            args=parser.parse_args(raw); folder,fmt=args.folder,args.format
        else:
            print("ARC RACE 本人PC 枠順・斤量追加検証（外部送信なし）")
            folder=input("データフォルダのパス [Downloads]: ").strip().strip('"') or str(Path.home()/"Downloads")
            fmt="markdown"
        print("2021年履歴・2022〜2024年比較を集計中...",file=sys.stderr)
        r=local_report(folder)
        print(markdown(r) if fmt=="markdown" else json.dumps(r,ensure_ascii=False,indent=2))
        return 0
    except (AuditError,ValueError,OSError,TypeError,EOFError,KeyboardInterrupt) as exc:
        print(str(exc) if isinstance(exc,AuditError) else "設定・データを確認してください。",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
