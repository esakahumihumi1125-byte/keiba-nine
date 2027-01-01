"""Owner-local retrospective replication of the frozen opponent study.

2021 is history only, 2022 and 2023 are earlier validation years. The
2025/26 exploration does not enter this run. No coefficient or rule fitting.
No wagers, financial returns, official scores, or individual record output.
"""
import argparse
from collections import defaultdict
from datetime import date
from fractions import Fraction
import json
from pathlib import Path
import sys

from owner_jrdb_bulk_audit import AuditError
from owner_jrdb_opponent_signal import (
    METHODS, LABELS, PERIODS, _bucket, _finish, _run_year,
    _local_sources, _program_rows, _pct, _pp,
)

# Freeze before inspecting replication data. These coverage gates and
# omission diagnostics are engineering screening heuristics, not a
# significance test, estimated statistical power, or a profitability claim.
YEARS = (2022, 2023)
PRIMARY = "opponent"
MIN_RACES_PER_YEAR = 500
MIN_MONTHS_PER_YEAR = 10


def _raw(c):
    return c["races"], c["baseline_macro_sum"], c["agreement_macro_sum"]


def _sum(records):
    return tuple(sum(col) for col in zip((0, Fraction(0), Fraction(0)), *records))


def _delta(record):
    n, b, a = record
    return (a - b) * 100 / n if n else None


def _pct_pair(record):
    n, b, a = record
    return (float(b * 100 / n), float(a * 100 / n)) if n else (None, None)


def _sign(values):
    return {"positive": sum(x > 0 for x in values),
            "zero": sum(x == 0 for x in values),
            "negative": sum(x < 0 for x in values)}


def _stats(daily, method):
    observed = []
    for day, bucket in sorted(daily.items()):
        r = _raw(bucket["methods"][method])
        if r[0]:
            observed.append((day, r))
    months = defaultdict(list)
    for day, row in observed:
        months[(day.year, day.month)].append(row)
    monthly = {k: _sum(v) for k,v in months.items()}
    total = _sum([v for _,v in observed])
    # Equal race weight, retaining the paired difference within every race.
    baseline, changed = _pct_pair(total)
    d = _delta(total)
    signs = _sign([_delta(v) for _,v in observed])
    month_signs = _sign([_delta(v) for v in monthly.values()])
    # Remove an entire calendar month at a time, not an individual horse pair.
    # Descriptive sensitivity only: repeated horses/days can remain dependent.
    omitted = []
    for v in monthly.values():
        remainder = tuple(a-b for a,b in zip(total,v))
        if remainder[0]:
            omitted.append(_delta(remainder))
    return {
        "races": total[0], "days": len(observed), "months": len(monthly),
        "baseline_percent": baseline, "agreement_percent": changed,
        "difference_pp": float(d) if d is not None else None,
        "day_signs": signs, "month_signs": month_signs,
        "omit_one_month_min_pp": float(min(omitted)) if omitted else None,
        "omit_one_month_max_pp": float(max(omitted)) if omitted else None,
        # Signs are computed before output rounding (not on displayed values).
        "all_omissions_positive": bool(omitted) and min(omitted) > 0,
        "positive": d is not None and d > 0,
    }


def _year(year, previous, target):
    histories = defaultdict(list)
    annual, periods, daily = _bucket(), {p: _bucket() for p in PERIODS}, {}
    _run_year(year-1, previous, histories)
    _run_year(year, target, histories, annual, periods, daily=daily)
    # Check all additive raw fields, including exact macro-score totals, before
    # converting them to percentages or reporting the validation.
    for method in METHODS:
        fields = annual["methods"][method]
        for key, value in fields.items():
            if sum(b["methods"][method][key] for b in daily.values()) != value:
                raise AuditError("daily aggregation mismatches annual")
    for key, value in annual.items():
        if key != "methods" and sum(b[key] for b in daily.values()) != value:
            raise AuditError("daily coverage mismatches annual")
    stats = {m: _stats(daily,m) for m in METHODS}
    return _finish(annual), daily, stats


def _decision(year_stats, pooled):
    p = [v[PRIMARY] for v in year_stats.values()]
    if (len(p) != len(YEARS) or
            any(v["races"] < MIN_RACES_PER_YEAR or v["months"] < MIN_MONTHS_PER_YEAR for v in p)):
        return "資料量保留"
    if all(v["positive"] for v in p) and pooled[PRIMARY]["all_omissions_positive"]:
        return "次段階の研究候補"
    return "安定性保留"


def _assemble(results):
    annual, daily, stats = {}, {}, {}
    for year, (a, days, s) in results.items():
        if set(daily) & set(days):
            raise AuditError("duplicate validation day")
        annual[year] = a
        daily.update(days)
        stats[year] = s
    pooled = {m: _stats(daily,m) for m in METHODS}
    for m, c in pooled.items():
        if c["races"] != sum(s[m]["races"] for s in stats.values()):
            raise AuditError("pooled race count mismatch")
    return {
        "schema": "arc-jrdb-opponent-replication-v1",
        "years": list(YEARS), "history_years": [2021, 2022],
        "exploratory_years_excluded": [2025,2026],
        "fixed_coefficient": 0.5, "primary": PRIMARY, "parameters_fitted": False,
        "minimum_races_per_year": MIN_RACES_PER_YEAR, "minimum_months_per_year": MIN_MONTHS_PER_YEAR,
        "all_horses_coverage": {y: {m: annual[y]["methods"][m]["all_horses_races"] for m in METHODS}
                               for y in annual},
        "eligible_races": {y: annual[y]["eligible_races"] for y in annual},
        "annual": stats, "pooled": pooled, "primary_screen": _decision(stats, pooled),
        "statistical_significance_test": False, "independent_future_holdout": False,
        "jra_official_verified": False, "prestart_snapshot_verified": False,
        "official_factor_weights_changed": False, "bet_or_return_calculated": False,
    }


def report(source_factory):
    # Reload 2022 separately as warm-up for 2023 so that each test starts
    # with the same one-year initialization as the frozen exploration.
    return _assemble({y: _year(y, source_factory(y-1), source_factory(y)) for y in YEARS})


def local_report(folder):
    if not isinstance(folder,str) or "://" in folder or not Path(folder).is_dir():
        raise AuditError("use local authorized archive folder")
    try:
        from owner_jrdb_archive_preflight import local_preflight
        check = local_preflight(2021,2023,folder)
        if not check["all_requested_years_joint_audit_metadata_candidate"]:
            raise AuditError("2021・2022・2023年の必要ファイルを確認してください。")
        def source_factory(y):
            s = dict(_local_sources(y,folder))
            s["dra"] = _program_rows(y,folder)
            return s
        return report(source_factory)
    except AuditError:
        raise
    except Exception:
        raise AuditError("local archive or schema validation failed; check files and pyarrow") from None


def markdown(r):
    lines = [
        "# ARC RACE 固定相手補正の別年度検証",
        "2022年・2023年（各前年を履歴準備のみ使用）。2025・2026年の探索結果は混ぜない。",
        "固定係数0.5、過去365日、同一馬ペア、レース均等。的中率ではありません。",
        "| 年 | 方式 | 比較R | 基準 | 変更案 | 差pt |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for year, methods in list(r["annual"].items())+[("合計",r["pooled"])]:
        for m,c in methods.items():
            lines.append(f'| {year} | {LABELS[m]} | {c["races"]:,} | {_pct(c["baseline_percent"])} | '
                         f'{_pct(c["agreement_percent"])} | {_pp(c["difference_pp"])} |')
    lines += ["", "## 主評価：過去対戦相手補正の安定性",
              "| 年 | 比較日 | 日＋/0/− | 月＋/0/− | 1か月除外時の差pt範囲 |",
              "| --- | ---: | --- | --- | --- |"]
    for y, s in list(r["annual"].items())+[("合計",r["pooled"])]:
        c=s[PRIMARY]
        d=c["day_signs"]
        m=c["month_signs"]
        lines.append(f'| {y} | {c["days"]} | {d["positive"]}/{d["zero"]}/{d["negative"]} | '
                     f'{m["positive"]}/{m["zero"]}/{m["negative"]} | '
                     f'{_pp(c["omit_one_month_min_pp"])}〜{_pp(c["omit_one_month_max_pp"])} |')
    lines += [f'判定: {r["primary_screen"]}',
              "仮の資料量基準：各年500R以上・10か月以上。両年プラス、合計の1か月除外がすべてプラスで次段階の研究候補。",
              "判定は研究上の目安。日や月、馬ペアは独立サンプルではない。統計的有意性や将来の精度・収益を保証しない。",
              "過去の別年度であり未来の独立検証ではない。取得時刻・JRA公式照合未確認。正式配点変更、馬券・回収率評価なし。",
              ""]
    return "\n".join(lines)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder",required=True)
    parser.add_argument("--format",choices=("markdown","json"),default="markdown")
    try:
        args_list=sys.argv[1:] if argv is None else argv
        if args_list:
            args=parser.parse_args(args_list)
            folder,fmt=args.folder,args.format
        else:
            print("ARC RACE 本人PC 別年度の固定検証（元資料の外部送信なし）")
            print("2021年・2022年・2023年のファイルが必要です。")
            folder=input("フォルダのパス: ").strip().strip('"')
            fmt="markdown"
        print("2022年・2023年を別々に集計中...",file=sys.stderr)
        r=local_report(folder)
        print(markdown(r) if fmt=="markdown" else json.dumps(r,ensure_ascii=False,indent=2))
        return 0
    except AuditError as error:
        print(str(error),file=sys.stderr)
    except (ValueError,OSError,TypeError,EOFError,KeyboardInterrupt):
        print("設定・データを確認してください。",file=sys.stderr)
    return 2


if __name__=="__main__":
    raise SystemExit(main())
