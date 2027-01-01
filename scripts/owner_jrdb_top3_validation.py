"""Retrospective full-field top-three extraction, owner PC only."""
import argparse
from collections import defaultdict
from fractions import Fraction
from math import comb
import json
from pathlib import Path
import sys

from owner_jrdb_bulk_audit import AuditError
from owner_jrdb_opponent_signal import _bucket, _run_year, PERIODS, _local_sources, _program_rows, _pct, _pp
from owner_jrdb_opponent_validation import YEARS, PRIMARY

METRICS = {"winner_top1": "1位評価が実1着", "winner_top3": "実1着を上位3頭に含む",
           "top3_recall": "実上位3頭の平均捕捉率", "all_top3": "実上位3頭を全て含む"}
# Scores are exact rational numbers. If cutoff is tied, calculate the
# expectation over all equally likely tied selections; no random draws.
def _selection(rows, k):
    cut = sorted((score for score, _ in rows), reverse=True)[k-1]
    above = [rank for score, rank in rows if score > cut]
    tied = [rank for score, rank in rows if score == cut]
    slots = k - len(above)
    prob = Fraction(slots, len(tied))
    return above, tied, slots, prob

def _metrics(rows):
    a1,t1,s1,p1 = _selection(rows,1)
    a,t,s,p = _selection(rows,3)
    good = sum(r <= 3 for r in a)
    tied_good = sum(r <= 3 for r in t)
    remaining = 3-good
    full = Fraction(comb(len(t)-tied_good,s-remaining),comb(len(t),s)) if (
        remaining == tied_good and 0 <= s-remaining <= len(t)-tied_good
    ) else Fraction(0)
    return {
        "winner_top1": Fraction(int(1 in a1)) + p1 * int(1 in t1),
        "winner_top3": Fraction(int(1 in a)) + p * int(1 in t),
        "top3_recall": (good + p*tied_good)/3,
        "all_top3": full,
    }

def _counts():
    return {"eligible":0, "three_horse":0, "missing":0, "compared":0,
            "base":{k:Fraction(0) for k in METRICS},
            "changed":{k:Fraction(0) for k in METRICS}}

def _observe(bucket, rows, n, method=PRIMARY):
    bucket["eligible"] += 1
    if n < 4:
        bucket["three_horse"] += 1
        return
    paired = [(scores[method], rank) for scores,rank in rows
              if all(v is not None for v in scores[method])]
    if len(paired) != n:
        bucket["missing"] += 1
        return
    if sorted(r for _,r in paired) != list(range(1,n+1)):
        raise AuditError("full-field rank mismatch")
    bucket["compared"] += 1
    for name,i in (("base",0),("changed",1)):
        values = _metrics([(p[i],r) for p,r in paired])
        for k,v in values.items():
            if not 0 <= v <= 1:
                raise AuditError("metric outside valid range")
            bucket[name][k] += v

def _add(buckets):
    out = _counts()
    for b in buckets:
        for k in ("eligible","three_horse","missing","compared"):
            out[k] += b[k]
        for name in ("base","changed"):
            for k,v in b[name].items():
                out[name][k] += v
    return out

def _finish(b):
    n=b["compared"]
    if b["eligible"] != n+b["three_horse"]+b["missing"]:
        raise AuditError("coverage mismatch")
    out={k:b[k] for k in ("eligible","three_horse","missing","compared")}
    out["coverage_percent"] = 100*n/b["eligible"] if b["eligible"] else None
    out["metrics"] = {k:{"baseline_percent":float(100*b["base"][k]/n) if n else None,
                         "changed_percent":float(100*b["changed"][k]/n) if n else None,
                         "difference_pp":float(100*(b["changed"][k]-b["base"][k])/n) if n else None}
                       for k in METRICS}
    return out

def _year(y, previous,target):
    histories=defaultdict(list)
    months=defaultdict(_counts)
    annual, periods=_bucket(),{p:_bucket() for p in PERIODS}
    _run_year(y-1,previous,histories)
    _run_year(y,target,histories,annual,periods,
              race_observer=lambda today, rows, n: _observe(months[today.month],rows,n))
    total=_add(months.values())
    if total["eligible"] != annual["eligible_races"] or total["compared"] > annual["methods"][PRIMARY]["all_horses_races"]:
        raise AuditError("observer coverage mismatch")
    return total, months

def report(factory):
    results={y:_year(y,factory(y-1),factory(y)) for y in YEARS}
    pooled=_add([b for b,_ in results.values()])
    month_deltas=[]
    for _,months in results.values():
        for b in months.values():
            if b["compared"]:
                n=pooled["compared"]-b["compared"]
                if n:
                    delta=(pooled["changed"]["top3_recall"]-pooled["base"]["top3_recall"]-
                           b["changed"]["top3_recall"]+b["base"]["top3_recall"])
                    month_deltas.append(float(100*delta/n))
    return {"schema":"arc-jrdb-full-field-top3-v1","years":list(YEARS),
            "fixed_coefficient":0.5,"annual":{y:_finish(b) for y,(b,_) in results.items()},
            "pooled":_finish(pooled),
            "omitted_month_range_pp":[min(month_deltas),max(month_deltas)] if month_deltas else None,
            "future_holdout":False,"official_factor_weights_changed":False,
            "jra_official_verified":False,"prestart_snapshot_verified":False,
            "bet_or_return_calculated":False}

def local_report(folder):
    if not isinstance(folder,str) or "://" in folder or not Path(folder).is_dir():
        raise AuditError("データフォルダを確認してください。")
    try:
        from owner_jrdb_archive_preflight import local_preflight
        if not local_preflight(2021,2023,folder)["all_requested_years_joint_audit_metadata_candidate"]:
            raise AuditError("2021〜2023年の必要ファイルを確認してください。")
        def factory(y):
            sources=dict(_local_sources(y,folder))
            sources["dra"]=_program_rows(y,folder)
            return sources
        return report(factory)
    except AuditError:
        raise
    except Exception:
        raise AuditError("データ形式・Python・pyarrowを確認してください。") from None

def markdown(r):
    lines=["# ARC RACE 上位3頭の抽出検証",
           "2022・2023年、係数0.5固定。4頭以上、全出走馬の補正前後の評価が揃うRのみ。",
           "| 年 | 対象R | 評価不足R | 3頭R | 比較R | 比較率 |",
           "| --- | ---: | ---: | ---: | ---: | ---: |"]
    yearly=list(r["annual"].items())+[("合計",r["pooled"])]
    for y,b in yearly:
        lines.append(f"| {y} | {b['eligible']:,} | {b['missing']:,} | {b['three_horse']:,} | {b['compared']:,} | {_pct(b['coverage_percent'])} |")
    lines+=["| 年 | 評価指標 | 基準 | 補正後 | 差pt |",
            "| --- | --- | ---: | ---: | ---: |"]
    for y,b in yearly:
        for k,label in METRICS.items():
            m=b["metrics"][k]
            lines.append(f"| {y} | {label} | {_pct(m['baseline_percent'])} | {_pct(m['changed_percent'])} | {_pp(m['difference_pp'])} |")
    rng=r["omitted_month_range_pp"]
    lines+=["上位3頭平均捕捉率の1か月除外差pt: "+("〜".join(_pp(v) for v in rng) if rng else "資料不足"),
            "同点は均等選択の期待値。実購入・馬券的中率・回収率ではない。",
            "全頭評価可能なRだけの比較。全レースへの一般化不可。既使用年度の追加指標であり独立検証ではない。",
            "正式採点・本番予想は未変更。発走前取得時刻・JRA公式照合は未確認。"]
    return "\n".join(lines)

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder",required=True)
    parser.add_argument("--format",choices=("markdown","json"),default="markdown")
    try:
        raw=sys.argv[1:] if argv is None else argv
        if raw:
            args=parser.parse_args(raw)
            folder,fmt=args.folder,args.format
        else:
            print("ARC RACE 本人PC 上位3頭の抽出検証（元データ外部送信なし）")
            entered=input("データフォルダのパス [Downloads]: ").strip().strip('"')
            folder,fmt=entered or str(Path.home()/"Downloads"),"markdown"
        print("2022・2023年の全頭比較を集計中...",file=sys.stderr)
        r=local_report(folder)
        print(markdown(r) if fmt=="markdown" else json.dumps(r,ensure_ascii=False,indent=2))
        return 0
    except (AuditError,ValueError,OSError,TypeError,EOFError,KeyboardInterrupt) as exc:
        print(str(exc) if isinstance(exc,AuditError) else "設定・データを確認してください。",file=sys.stderr)
        return 2

if __name__=="__main__":
    raise SystemExit(main())
