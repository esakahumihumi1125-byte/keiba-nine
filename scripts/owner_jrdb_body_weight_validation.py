"""Owner-local incremental archived body-weight change research.

No network, raw provider data output, bets, or official scoring changes.
Fixed conditional residual associations do not establish causality or timestamps.
"""
import argparse
from collections import defaultdict
from fractions import Fraction
import json
from pathlib import Path
import sys

from owner_jrdb_bloodline_validation import (
    Cohort, HISTORY_YEAR, YEARS, MIN_STARTS, MIN_RACES, MIN_HORSES,
    MIN_COMPARE_RACES, MIN_MONTHS, _baseline, _delta,
)
from owner_jrdb_bulk_audit import AuditError, _horses
from owner_jrdb_course_signal import _duplicate_horses, _pct, _pp
from owner_jrdb_draw_weight_validation import _positive
from owner_jrdb_history_candidates import (
    LOOKBACK_DAYS, _course, _day, _eligible, _group, _local_sources,
    _reference_state,
)
from owner_jrdb_opponent_signal import _adjust, _form, _prior
from owner_jrdb_top3_validation import METRICS, _add, _counts, _finish, _observe

PRIMARY = "body_weight"
COEFFICIENT = Fraction(1, 10)
CHANGE_THRESHOLD = Fraction(2, 100)


def _weight(late):
    # Research-only sanity band, assuming the archived field is in kg.
    # Do not infer a different unit or silently fill missing weights.
    value = _positive(late.get("horse_weight"))
    return value if value is not None and 200 <= value <= 800 else None


def _key(day, today, course, entry, weight, prior):
    if course is None or weight is None or not prior:
        return None, "missing"
    previous = prior[-1]
    rest = (today - previous[0]).days
    if not 0 < rest <= LOOKBACK_DAYS:
        return None, "missing"
    state = _reference_state(entry, day, previous[0])
    if state == "conflict_or_invalid":
        return None, "reference_conflict"
    old_weight = previous[5]
    # Do not skip over a previous record without a body weight.
    if old_weight is None:
        return None, "missing"
    change = (weight-old_weight)/old_weight
    category = -1 if change <= -CHANGE_THRESHOLD else 1 if change >= CHANGE_THRESHOLD else 0
    rest_band = 0 if rest <= 28 else 1 if rest <= 90 else 2
    return (course[1], rest_band, category), state


def _pair(base, residual):
    return base, None if base is None or residual is None else base + COEFFICIENT*residual


def _new():
    return {"comparison": _counts(), "baseline_ready": 0, "weight_pair_ready": 0,
            "cohort_ready": 0, "reference_agrees_horses": 0,
            "reference_absent_horses": 0, "reference_conflict_horses": 0}


def _record(bucket, rows, field):
    # rows: pair, actual rank, reference state, valid cohort
    bucket["baseline_ready"] += field >= 4 and len(rows) == field and all(
        pair[0] is not None for pair, _, _, _ in rows)
    bucket["weight_pair_ready"] += field >= 4 and len(rows) == field and all(
        state in ("agrees","absent") for _, _, state, _ in rows)
    bucket["cohort_ready"] += field >= 4 and len(rows) == field and all(
        ready for _, _, _, ready in rows)
    for state, key in (("agrees","reference_agrees_horses"),
                       ("absent","reference_absent_horses"),
                       ("reference_conflict","reference_conflict_horses")):
        bucket[key] += sum(row[2] == state for row in rows)
    _observe(bucket["comparison"], [({PRIMARY:pair},rank) for pair,rank,_,_ in rows],
             field, PRIMARY)


def _run_year(year, sources, histories, cohorts, months=None):
    groups = _group(year,sources)
    by_day = defaultdict(list)
    for identity,programme,entries,late in _eligible(groups):
        results = _horses(groups["dse"][identity])
        if results is None or entries.keys() != results.keys():
            raise AuditError("eligible race mismatch")
        by_day[identity[0]].append((identity,programme,entries,results,late))
    duplicates = _duplicate_horses(groups)
    for day in sorted(by_day):
        today = _day(day)
        pending = []
        for identity,programme,entries,results,late in by_day[day]:
            course = _course(identity,programme)
            field = [entry["horse_id"] for entry in entries.values()]
            forms = {h:_form(histories.get(h,()),today)
                     for h in field if h not in duplicates[day]}
            rows = []
            for number,entry in entries.items():
                horse = entry["horse_id"]
                if horse in duplicates[day]:
                    continue
                prior = _prior(histories.get(horse,()),today)
                base = _baseline(prior,today)
                weight = _weight(late[number][0])
                key,state = _key(day,today,course,entry,weight,prior)
                rank = results[number]["order_of_finish"]
                if months is not None:
                    mean = cohorts[key].mean(today,horse) if key is not None and key in cohorts else None
                    rows.append((_pair(base,mean),rank,state,mean is not None))
                raw = Fraction(len(field)-rank,len(field)-1)
                adjusted = _adjust(raw,horse,field,forms)
                residual = raw-base if base is not None else None
                pending.append((identity,horse,key,(today,course,raw,adjusted,None,weight),residual))
            if months is not None:
                _record(months[today.month],rows,len(field))
        # No outcome or cohort observation from the current date is used
        # until every race on that date has been evaluated.
        for identity,horse,key,record,residual in pending:
            h = histories[horse]
            h[:] = _prior(h,today)
            h.append(record)
            if key is not None and residual is not None:
                cohorts[key].append(today,identity,horse,residual)


def _combine(buckets):
    buckets=list(buckets)
    result=_new()
    result["comparison"]=_add(b["comparison"] for b in buckets)
    for key in result.keys()-{"comparison"}:
        result[key]=sum(b[key] for b in buckets)
    return result


def _summary(b):
    c=_finish(b["comparison"])
    if not (c["compared"] <= b["baseline_ready"] <= c["eligible"]
            and c["compared"] <= b["cohort_ready"] <= b["weight_pair_ready"] <= c["eligible"]):
        raise AuditError("body weight coverage mismatch")
    return {**{key:v for key,v in b.items() if key!="comparison"},**c}


def _assemble(years):
    annual = {y:_combine(months.values()) for y,months in years.items()}
    pooled = _combine(annual.values())
    observed = [b["comparison"] for months in years.values() for b in months.values()
                if b["comparison"]["compared"]]
    deltas = [_delta(b) for b in observed]
    omitted = [_delta(_add(b for b in observed if b is not skip))
               for skip in observed] if len(observed)>1 else []
    enough = all(b["comparison"]["compared"]>=MIN_COMPARE_RACES and
                 sum(m["comparison"]["compared"]>0 for m in years[y].values())>=MIN_MONTHS
                 for y,b in annual.items())
    screen = "資料量保留"
    if enough:
        screen = ("次段階の研究候補" if all(_delta(b["comparison"])>0 for b in annual.values())
                  and omitted and min(omitted)>0 else "安定性保留")
    return {
        "schema":"arc-jrdb-body-weight-residual-v1", "years":list(years),
        "history_year":HISTORY_YEAR, "coefficient":float(COEFFICIENT),
        "change_threshold_percent":float(CHANGE_THRESHOLD*100),
        "lookback_days":LOOKBACK_DAYS,"minimum_cohort_starts":MIN_STARTS,
        "minimum_cohort_races":MIN_RACES,"minimum_cohort_horses":MIN_HORSES,
        "annual":{y:_summary(b) for y,b in annual.items()},"pooled":_summary(pooled),
        "months":{f"{y}-{m:02}":_summary(b) for y,ms in years.items() for m,b in sorted(ms.items())},
        "month_signs":{"positive":sum(d>0 for d in deltas),"zero":sum(d==0 for d in deltas),
                       "negative":sum(d<0 for d in deltas)},
        "omitted_month_range_pp":[float(min(omitted)),float(max(omitted))] if omitted else None,
        "screen":screen,"strictly_earlier_dates":True,"same_full_field_comparison":True,
        "own_starts_excluded":True,"parameters_fitted":False,"future_holdout":False,
        "prestart_snapshot_verified":False,"actual_previous_race_verified":False,
        "jra_official_verified":False,"official_factor_weights_changed":False,"bet_or_return_calculated":False,
    }


def report(factory):
    histories,cohorts=defaultdict(list),defaultdict(Cohort)
    _run_year(HISTORY_YEAR,factory(HISTORY_YEAR),histories,cohorts)
    years={}
    for y in YEARS:
        months=defaultdict(_new)
        _run_year(y,factory(y),histories,cohorts,months)
        years[y]=months
    return _assemble(years)


def local_report(folder):
    if not isinstance(folder,str) or "://" in folder or not Path(folder).is_dir():
        raise AuditError("データフォルダを確認してください。")
    try:
        from owner_jrdb_archive_preflight import local_preflight
        if not local_preflight(HISTORY_YEAR,YEARS[-1],folder)["all_requested_years_joint_audit_metadata_candidate"]:
            raise AuditError("2021〜2024年のdra/dky/dse/dhjのparquetを確認してください。")
        # Missing dpd is reflected as no weight evidence, never guessed.
        return report(lambda y:dict(_local_sources(y,folder)))
    except AuditError:
        raise
    except Exception:
        raise AuditError("データ形式・Python・pyarrowを確認してください。") from None


def markdown(r):
    lines=[
        "# ARC RACE 馬体重追加効果検証",
        "2021年履歴準備、2022〜2024年評価。相手補正を基準（血統・枠斤量なし）。",
        "現在と直前の確認済み過去走の馬体重（200〜800kgの資料のみ）を比較。",
        "増減±2%で3群、芝ダ等・間隔28日以内/29〜90日/91〜365日で分離。",
        "各群30走・10R・異なる20頭以上、本人馬を除外、残差×0.1固定。",
        "| 年 | 対象R | 基準全頭R | 現前体重全頭R | 群全頭R | 比較R |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    rows=list(r["annual"].items())+[("合計",r["pooled"])]
    for y,b in rows:
        lines.append(f"| {y} | {b['eligible']:,} | {b['baseline_ready']:,} | {b['weight_pair_ready']:,} | {b['cohort_ready']:,} | {b['compared']:,} |")
    lines += ["| 年 | 指標 | 基準 | 馬体重追加 | 差pt |","| --- | --- | ---: | ---: | ---: |"]
    for y,b in rows:
        for metric,label in METRICS.items():
            v=b["metrics"][metric]
            lines.append(f"| {y} | {label} | {_pct(v['baseline_percent'])} | {_pct(v['changed_percent'])} | {_pp(v['difference_pp'])} |")
    b=r["pooled"]
    lines.append(f"前走参照日一致/空欄/矛盾保留（頭数）: {b['reference_agrees_horses']:,}/{b['reference_absent_horses']:,}/{b['reference_conflict_horses']:,}")
    rng=r["omitted_month_range_pp"]; s=r["month_signs"]
    lines += [f"月 +/0/-: {s['positive']}/{s['zero']}/{s['negative']}",
              "1か月除外差pt: "+("〜".join(_pp(x) for x in rng) if rng else "資料不足"),
              "判定: "+r["screen"]+"（各年300R・8か月以上、各年と月除外の改善）",
              "4頭以上全頭評価Rのみ。同点は均等選択期待値。資料欠落や前走参照矛盾は補完しない。",
              "参照日一致は前走確定でない。空欄は直前確認済み過去走。既使用年度で独立未来検証でない。",
              "発走前取得時刻・JRA公式照合未確認。正式1点・本番予想・馬券・回収率は未変更。"]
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
            print("ARC RACE 本人PC 馬体重追加検証（外部送信なし）")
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
