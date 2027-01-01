"""One-pass owner-PC historical comparison of frozen exploratory candidates.

All inputs remain local. No data uploads, new provider requests, real wagers,
formal score changes, or future-holdout claims.
"""
import argparse
from collections import defaultdict
from fractions import Fraction
import json
from pathlib import Path
import sys

import owner_jrdb_bloodline_validation as blood
import owner_jrdb_draw_weight_validation as draw
import owner_jrdb_body_weight_validation as body
from owner_jrdb_bulk_audit import AuditError, _horses
from owner_jrdb_course_signal import _duplicate_horses, _pct, _pp
from owner_jrdb_history_candidates import (
    _course, _day, _eligible, _group, _local_sources,
)
from owner_jrdb_opponent_signal import _adjust, _form, _prior
from owner_jrdb_opponent_stability import stability_report, markdown as stability_markdown
from owner_jrdb_condition_diagnostics import ConditionDiagnostics, markdown as condition_markdown
from owner_jrdb_professional_course_validation import Study, keys as professional_keys, markdown as professional_markdown
from owner_jrdb_top3_validation import METRICS, _add, _counts, _finish, _observe

OPPONENT = "opponent"
ADDITIONS = ("bloodline","draw","weight","joint","body_weight")
METHODS = (OPPONENT,*ADDITIONS)
LABELS = {"opponent":"相手補正", "bloodline":"血統", "draw":"枠順",
          "weight":"斤量", "joint":"枠順＋斤量", "body_weight":"馬体重"}
MIN_YEAR = 2022
MAX_YEAR = 2026


def _new():
    return {"available":{m:_counts() for m in METHODS},
            "common":{m:_counts() for m in METHODS}}


def _record(bucket, rows, n, *, diagnostic=None, year=None, course=None):
    # On the common cohort, every method must have paired scores for every
    # runner. Do not compare improvement estimates from distinct populations.
    complete = n>=4 and len(rows)==n and all(
        all(None not in scores[m] for m in METHODS) for scores,_ in rows)
    paired = {}
    for method in METHODS:
        available = bucket["available"][method]
        if diagnostic is not None and method != OPPONENT:
            before = (available["compared"], available["base"]["top3_recall"],
                      available["changed"]["top3_recall"])
        _observe(available,rows,n,method)
        _observe(bucket["common"][method],rows if complete else [],n,method)
        if diagnostic is not None and method != OPPONENT:
            after = (available["compared"], available["base"]["top3_recall"],
                     available["changed"]["top3_recall"])
            paired[method] = tuple(a-b for a,b in zip(after,before))
    if diagnostic is not None:
        diagnostic.observe(year,course,n,paired,common=complete)


def _run_year(year,sources,histories,lineage,draws,weights,months=None,daily=None,diagnostic=None,professional=None):
    groups=_group(year,sources)
    by_day=defaultdict(list)
    for identity,programme,entries,late in _eligible(groups):
        results=_horses(groups["dse"][identity])
        if results is None or entries.keys()!=results.keys():
            raise AuditError("eligible race mismatch")
        by_day[identity[0]].append((identity,programme,entries,results,late))
    duplicates=_duplicate_horses(groups)
    for day in sorted(by_day):
        today=_day(day)
        if daily is not None:
            primary=months[today.month]["available"][OPPONENT]
            before_n=primary["compared"]
            before_delta=primary["changed"]["top3_recall"]-primary["base"]["top3_recall"]
        pending=[]
        for identity,programme,entries,results,late in by_day[day]:
            course=_course(identity,programme)
            draw_keys=draw._keys(course,entries)
            field=[e["horse_id"] for e in entries.values()]
            forms={h:_form(histories.get(h,()),today)
                   for h in field if h not in duplicates[day]}
            rows=[]
            professional_rows=[]
            for number,entry in entries.items():
                horse=entry["horse_id"]
                if horse in duplicates[day]:
                    continue
                prior=_prior(histories.get(horse,()),today)
                uncorrected=forms.get(horse)
                base=blood._baseline(prior,today)
                blood_keys=blood._keys(day,course,entry)
                dk=draw_keys[number]
                weight=body._weight(late[number][0])
                wk,_=body._key(day,today,course,entry,weight,prior)
                rank=results[number]["order_of_finish"]
                if months is not None:
                    bm=[lineage[k].mean(today,horse) if k in lineage else None for k in blood_keys]
                    dm=[draws[k].mean(today,horse) if k in draws else None for k in dk]
                    wm=weights[wk].mean(today,horse) if wk is not None and wk in weights else None
                    scores={OPPONENT:(uncorrected,base),"bloodline":blood._pair(base,bm),
                            **draw._pairs(base,dm),"body_weight":body._pair(base,wm)}
                    rows.append((scores,rank))
                    if professional is not None:
                        professional_rows.append((professional.pairs(today,horse,course,entry,prior,base),rank))
                raw=Fraction(len(field)-rank,len(field)-1)
                adjusted=_adjust(raw,horse,field,forms)
                residual=raw-base if base is not None else None
                pending.append((identity,horse,blood_keys,dk,wk,
                                (today,course,raw,adjusted,None,weight),residual,
                                professional_keys(today,course,entry) if professional is not None else ()))
            if months is not None:
                _record(months[today.month],rows,len(field), diagnostic=diagnostic, year=year, course=course)
                if professional is not None:
                    professional.observe(today,professional_rows,len(field))
        if daily is not None:
            daily[today]=(primary["compared"]-before_n,
                          primary["changed"]["top3_recall"]-primary["base"]["top3_recall"]-before_delta)
        # Update only after all races on the day. Same-horse records are
        # excluded in the shared rolling cohort implementation.
        for identity,horse,bk,dk,wk,record,residual,pk in pending:
            if professional is not None:
                professional.update(today,identity,horse,pk,residual)
            h=histories[horse]
            h[:]=_prior(h,today)
            h.append(record)
            for k in bk:
                if k is not None:
                    lineage[k].append(today,identity,horse,record[2])
            if residual is not None:
                for k in dk:
                    if k is not None:
                        draws[k].append(today,identity,horse,residual)
                if wk is not None:
                    weights[wk].append(today,identity,horse,residual)


def _combine(buckets):
    buckets=list(buckets)
    return {scope:{m:_add(b[scope][m] for b in buckets) for m in METHODS}
            for scope in ("available","common")}


def _summary(bucket):
    avail,common=bucket["available"],bucket["common"]
    reference=common[OPPONENT]
    for m in METHODS:
        if not (common[m]["compared"]<=avail[m]["compared"] and
                avail[m]["eligible"]==reference["eligible"] and
                all(common[m][k]==reference[k] for k in ("compared","eligible","missing","three_horse"))):
            raise AuditError("common cohort mismatch")
        # All additions must start from the same opponent-corrected score.
        if m!=OPPONENT and common[m]["base"]!=reference["changed"]:
            raise AuditError("common baseline mismatch")
    return {scope:{m:_finish(bucket[scope][m]) for m in METHODS}
            for scope in ("available","common")}


def _primary_screen(years):
    annual={y:_combine(ms.values())["available"][OPPONENT] for y,ms in years.items()}
    observed=[b["available"][OPPONENT] for ms in years.values() for b in ms.values()
              if b["available"][OPPONENT]["compared"]]
    omitted=[blood._delta(_add(b for b in observed if b is not skip))
             for skip in observed] if len(observed)>1 else []
    enough=all(b["compared"]>=blood.MIN_COMPARE_RACES and
               sum(m["available"][OPPONENT]["compared"]>0 for m in years[y].values())>=blood.MIN_MONTHS
               for y,b in annual.items())
    status="資料量保留"
    if enough:
        status=("次段階の研究候補" if all(blood._delta(b)>0 for b in annual.values())
                and omitted and min(omitted)>0 else "安定性保留")
    return {"screen":status,"omitted_month_range_pp":[float(min(omitted)),float(max(omitted))] if omitted else None}


def report(factory,years=(2022,2023,2024)):
    years=tuple(years)
    if years not in (tuple(range(MIN_YEAR,last+1)) for last in range(2024,MAX_YEAR+1)):
        raise AuditError("2022–2024 required; only contiguous optional 2025/2026")
    histories=defaultdict(list)
    lineage,draws,weights=(defaultdict(blood.Cohort) for _ in range(3))
    professional=Study(years)
    _run_year(2021,factory(2021),histories,lineage,draws,weights,professional=professional)
    monthly={}
    daily={}
    diagnostic=ConditionDiagnostics(years)
    for year in years:
        months=defaultdict(_new)
        daily[year]={}
        _run_year(year,factory(year),histories,lineage,draws,weights,months,daily[year],diagnostic,professional)
        monthly[year]=months
    annual={y:_combine(ms.values()) for y,ms in monthly.items()}
    for y,bucket in annual.items():
        primary=bucket["available"][OPPONENT]
        if (sum(n for n,_ in daily[y].values())!=primary["compared"] or
                sum((d for _,d in daily[y].values()),Fraction(0))!=
                primary["changed"]["top3_recall"]-primary["base"]["top3_recall"]):
            raise AuditError("Calendar-date paired totals mismatch")
    robust=stability_report(daily)
    earlier={y:monthly[y] for y in (2022,2023,2024)}
    month_screen=_primary_screen(monthly)
    combined_screen=("独立検証へ進む研究候補" if
                     month_screen["screen"]=="次段階の研究候補" and
                     robust["screen"]=="独立検証へ進む研究候補"
                     else "独立検証候補の判定保留")
    return {
        "schema":"arc-jrdb-integrated-validation-v1","years":list(years),
        "annual":{y:_summary(b) for y,b in annual.items()},
        "reference_2022_2024":_summary(_combine(annual[y] for y in earlier)),
        "pooled":_summary(_combine(annual.values())),
        "primary":OPPONENT,"reference_screen":_primary_screen(earlier),
        "opponent_stability":robust,
        "condition_diagnostics":diagnostic.summarize(annual),
        "professional_course_research":professional.summarize(annual),
        "all_year_screen":month_screen,"opponent_combined_screen":combined_screen,
        "optional_archive_years_not_used":[y for y in (2025,2026) if y not in years],
        "strictly_earlier_dates":True,"future_holdout":False,
        "prestart_snapshot_verified":False,"jra_official_verified":False,
        "official_factor_weights_changed":False,"bet_or_return_calculated":False,
    }


def local_report(folder):
    if not isinstance(folder,str) or "://" in folder or not Path(folder).is_dir():
        raise AuditError("データフォルダを確認してください。")
    try:
        from owner_jrdb_archive_preflight import local_preflight
        check=local_preflight(2021,2024,folder)["years"]
        check.update(local_preflight(2025,MAX_YEAR,folder)["years"])
        if not all(check[str(y)]["joint_audit_metadata_candidate"] for y in range(2021,2025)):
            raise AuditError("2021〜2024年のdra/dky/dse/dhjのparquetを確認してください。")
        last=2024
        for y in (2025,2026):
            if not check[str(y)]["joint_audit_metadata_candidate"]:
                break
            last=y
        return report(lambda y:dict(_local_sources(y,folder)),range(2022,last+1))
    except AuditError:
        raise
    except Exception:
        raise AuditError("データ形式・Python・pyarrowを確認してください。") from None


def _row(label,result):
    v=result["metrics"]["top3_recall"]
    return f"| {label} | {result['compared']:,} | {_pct(v['baseline_percent'])} | {_pct(v['changed_percent'])} | {_pp(v['difference_pp'])} |"


def markdown(r):
    lines=["# ARC RACE 総合検証（本人PC・全方式一括）",
           f"2021年履歴準備、{r['years'][0]}〜{r['years'][-1]}年評価。未採用補正は正式採点に入れない。",
           "相手補正は過去着順基準との比較、他方式は相手補正のみを基準。",
           "## 相手補正・年度別（評価可能な全頭R）",
           "| 年 | 比較R | 基準 | 補正後 | 上位3頭捕捉率差pt |",
           "| --- | ---: | ---: | ---: | ---: |"]
    for y,annual in r["annual"].items():
        lines.append(_row(y,annual["available"][OPPONENT]))
    lines.append(_row("合計",r["pooled"]["available"][OPPONENT]))
    lines += ["相手補正の判定（全対象年）: "+r["all_year_screen"]["screen"],
              "## 方式別・利用可能な対象R（比較Rが異なる）",
              "| 方式 | 比較R | 基準 | 追加後 | 上位3頭捕捉率差pt |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for m in METHODS:
        lines.append(_row(LABELS[m],r["pooled"]["available"][m]))
    lines += ["## 全方式共通R（公平な比較、資料量に注意）",
              "| 方式 | 比較R | 基準 | 追加後 | 上位3頭捕捉率差pt |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for m in METHODS:
        lines.append(_row(LABELS[m],r["pooled"]["common"][m]))
    lines.extend(stability_markdown(r["opponent_stability"]))
    lines.extend(condition_markdown(r["condition_diagnostics"]))
    lines.extend(professional_markdown(r["professional_course_research"]))
    lines.append("月次・週次の両条件による判定: "+r["opponent_combined_screen"])
    rng=r["all_year_screen"]["omitted_month_range_pp"]
    lines += ["相手補正・1か月除外差pt: "+("〜".join(_pp(v) for v in rng) if rng else "資料不足"),
              "全方式共通は各方式の効果を合算した予想ではない。小標本で優劣を確定しない。",
              "追加方式をこの結果から選び直さない。2025/26も既調査年度で独立検証ではない。",
              "未利用追加年度: "+("・".join(map(str,r["optional_archive_years_not_used"])) or "なし"),
              "JRA公式照合・発走前取得未確認。正式採点・本番予想・馬券・回収率は変更なし。"]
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
            print("ARC RACE 本人PC 総合検証（外部送信なし）")
            folder=input("データフォルダのパス [Downloads]: ").strip().strip('"') or str(Path.home()/"Downloads")
            fmt="markdown"
        print("2021年履歴・2022〜2026年の利用可能年度を一括集計中...",file=sys.stderr)
        r=local_report(folder)
        print(markdown(r) if fmt=="markdown" else json.dumps(r,ensure_ascii=False,indent=2))
        return 0
    except (AuditError,ValueError,OSError,TypeError,EOFError,KeyboardInterrupt) as exc:
        print(str(exc) if isinstance(exc,AuditError) else "設定・データを確認してください。",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
