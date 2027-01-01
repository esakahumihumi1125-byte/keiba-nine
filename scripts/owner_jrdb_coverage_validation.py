"""Owner-local retrospective coverage study: preserve actual prior data."""
import argparse
from collections import defaultdict
from pathlib import Path
import sys
import json

from owner_jrdb_bulk_audit import AuditError
from owner_jrdb_opponent_signal import _bucket, _run_year, PERIODS, _local_sources, _program_rows, _pct, _pp, _prior, _scores
from owner_jrdb_opponent_validation import YEARS, PRIMARY
from owner_jrdb_top3_validation import METRICS, _counts, _observe, _add, _finish
from owner_jrdb_course_signal import _mean

HYBRID="hybrid"
COHORTS=("strict","expanded","common","additional")
LABELS={"strict":"従来の厳格条件","expanded":"対象拡張方式",
        "common":"うち従来も比較可","additional":"うち新たに比較可"}

def _score_builder(history,today,course,group):
    values=_scores(history,today,course,group)
    prior=_prior(history,today)
    base=_mean([p[2] for p in prior])
    # A missing correction never replaces an observed result with a
    # fabricated value. Require two adjusted starts before changing a score.
    corrected=sum(p[3] is not None for p in prior)
    if base is not None and corrected >= 2:
        candidate=_mean([p[3] if p[3] is not None else p[2] for p in prior])
    else:
        candidate=base
    values[HYBRID]=(base,candidate)
    return values

def _new():
    return {**{k:_counts() for k in COHORTS},"changed_score_races":0}

def _complete(rows,n,method):
    return len(rows)==n and all(all(v is not None for v in scores[method]) for scores,_ in rows)

def _measure(b,rows,n):
    _observe(b["strict"],rows,n,PRIMARY)
    _observe(b["expanded"],rows,n,HYBRID)
    if n < 4:
        return
    strict=_complete(rows,n,PRIMARY)
    expanded=_complete(rows,n,HYBRID)
    if strict and not expanded:
        raise AuditError("strict cohort not subset of expanded")
    if expanded:
        _observe(b["common" if strict else "additional"],rows,n,HYBRID)
        b["changed_score_races"] += any(s[HYBRID][0]!=s[HYBRID][1] for s,_ in rows)

def _validate(b):
    a,c,d,e=(b[k] for k in COHORTS)
    if not (a["eligible"]==c["eligible"] and
            a["compared"]==d["compared"] and
            c["compared"]==d["compared"]+e["compared"] and
            0<=b["changed_score_races"]<=c["compared"]):
        raise AuditError("coverage partition mismatch")
    for name in ("base","changed"):
        for k in METRICS:
            if c[name][k]!=d[name][k]+e[name][k]:
                raise AuditError("metric partition mismatch")

def _combine(buckets):
    out={k:_add([b[k] for b in buckets]) for k in COHORTS}
    out["changed_score_races"]=sum(b["changed_score_races"] for b in buckets)
    _validate(out)
    return out

def _year(y,previous,target):
    histories=defaultdict(list)
    stats=_new()
    annual,periods=_bucket(),{p:_bucket() for p in PERIODS}
    _run_year(y-1,previous,histories)
    _run_year(y,target,histories,annual,periods,
              race_observer=lambda day,rows,n:_measure(stats,rows,n),
              score_builder=_score_builder)
    _validate(stats)
    if stats["expanded"]["eligible"]!=annual["eligible_races"]:
        raise AuditError("race count mismatch")
    return stats

def _summary(b):
    return {**{k:_finish(b[k]) for k in COHORTS},
            "changed_score_races":b["changed_score_races"]}

def report(factory):
    years={y:_year(y,factory(y-1),factory(y)) for y in YEARS}
    return {"schema":"arc-jrdb-coverage-expansion-v1","years":list(YEARS),
            "annual":{y:_summary(b) for y,b in years.items()},
            "pooled":_summary(_combine(list(years.values()))),
            "fixed_coefficient":0.5,"minimum_prior_starts":2,
            "minimum_adjusted_starts":2,"unavailable_history_filled":False,
            "future_holdout":False,"official_factor_weights_changed":False,
            "prestart_snapshot_verified":False,"jra_official_verified":False,
            "bet_or_return_calculated":False}

def local_report(folder):
    if not isinstance(folder,str) or "://" in folder or not Path(folder).is_dir():
        raise AuditError("データフォルダを確認してください。")
    try:
        from owner_jrdb_archive_preflight import local_preflight
        if not local_preflight(2021,2023,folder)["all_requested_years_joint_audit_metadata_candidate"]:
            raise AuditError("2021〜2023年の必要ファイルを確認してください。")
        def factory(y):
            s=dict(_local_sources(y,folder))
            s["dra"]=_program_rows(y,folder)
            return s
        return report(factory)
    except AuditError:
        raise
    except Exception:
        raise AuditError("データ形式・Python・pyarrowを確認してください。") from None

def markdown(r):
    lines=["# ARC RACE 評価対象拡張の検証",
           "係数0.5固定。過去走2走以上で比較、補正済み2走未満なら実績平均をそのまま使用。",
           "補正可能な過去走だけを補正し、それ以外の過去走は実績値のまま使用。",
           "| 年 | 対象R | 従来比較R | 拡張比較R | 新規R | 拡張率 | 変更R |",
           "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    rows=list(r["annual"].items())+[("合計",r["pooled"])]
    for y,s in rows:
        a,b=s["strict"],s["expanded"]
        lines.append(f"| {y} | {b['eligible']:,} | {a['compared']:,} | {b['compared']:,} | {s['additional']['compared']:,} | {_pct(b['coverage_percent'])} | {s['changed_score_races']:,} |")
    lines+=["| 年 | 拡張方式の指標 | 基準 | 補正後 | 差pt |",
            "| --- | --- | ---: | ---: | ---: |"]
    for y,s in rows:
        for k,label in METRICS.items():
            c=s["expanded"]["metrics"][k]
            lines.append(f"| {y} | {label} | {_pct(c['baseline_percent'])} | {_pct(c['changed_percent'])} | {_pp(c['difference_pp'])} |")
    lines+=["## 比較範囲別・合計結果",
            "| 範囲 | 比較R | 上位3頭平均捕捉率 基準→補正後 | 差pt |",
            "| --- | ---: | ---: | ---: |"]
    for k,label in LABELS.items():
        b=r["pooled"][k]; m=b["metrics"]["top3_recall"]
        lines.append(f"| {label} | {b['compared']:,} | {_pct(m['baseline_percent'])}→{_pct(m['changed_percent'])} | {_pp(m['difference_pp'])} |")
    lines+=["変更Rは拡張方式で1頭以上の評価値が変化したR。比較Rには変化なしも含む。",
            "厳格方式と拡張方式の基準は異なる。範囲が異なる行の精度を直接比較しない。",
            "同点は均等選択の期待値。全頭評価が揃う4頭以上Rのみ。履歴不足は補完しない。",
            "過去の同年度再解析で独立検証ではない。発走前取得時刻・JRA公式照合未確認。",
            "正式採点、本番予想、馬券・回収率は未評価。"]
    return "\n".join(lines)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder",required=True)
    p.add_argument("--format",choices=("markdown","json"),default="markdown")
    try:
        raw=sys.argv[1:] if argv is None else argv
        if raw:
            a=p.parse_args(raw); folder,fmt=a.folder,a.format
        else:
            print("ARC RACE 本人PC 評価対象拡張の検証")
            folder=input("データフォルダのパス [Downloads]: ").strip().strip('"') or str(Path.home()/"Downloads")
            fmt="markdown"
        print("2022・2023年を集計中...",file=sys.stderr)
        r=local_report(folder)
        print(markdown(r) if fmt=="markdown" else json.dumps(r,ensure_ascii=False,indent=2))
        return 0
    except (AuditError,ValueError,OSError,TypeError,EOFError,KeyboardInterrupt) as exc:
        print(str(exc) if isinstance(exc,AuditError) else "設定・データを確認してください。",file=sys.stderr)
        return 2

if __name__=="__main__":
    raise SystemExit(main())
