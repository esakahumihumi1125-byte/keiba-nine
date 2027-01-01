"""Paired, year-stratified weekly block resampling of the fixed opponent study.

Only anonymous daily counts and exact top-three recall differences enter.
The same race contributes to both methods; preserve entire racing weeks
within each calendar year. The interval is retrospective and descriptive,
not a correction for model selection or an independent prospective test.
"""
from collections import defaultdict
from datetime import date, timedelta
from fractions import Fraction
import math
import random

from owner_jrdb_bulk_audit import AuditError

VERSION = "arc-jrdb-opponent-weekly-stability-v1"
BOOTSTRAP_REPLICATES = 2000
BOOTSTRAP_SEED = 20270101
MIN_COMPARED_RACES = 300
MIN_COMPARISON_WEEKS = 30
MIN_WEEKS_PER_YEAR = 10


def _combine(pairs):
    n = 0
    delta = Fraction(0)
    for count, difference in pairs:
        n += count
        delta += difference
    return n, delta


def _omit_range(pairs, total):
    n, delta = total
    vals = [float(100 * (delta - d) / (n - c)) for c,d in pairs if n>c]
    return [min(vals),max(vals)] if vals else None


def _sign_counts(pairs):
    return {"positive":sum(d>0 for _,d in pairs),
            "zero":sum(d==0 for _,d in pairs),
            "negative":sum(d<0 for _,d in pairs)}


def _weekly_interval(by_year):
    # All weeks in each year have equal probability of resampling; calculate
    # each replicate's improvement per R, not per week. A given week's two
    # linked methods are never resampled separately.
    rows = [[(n,float(d)) for n,d in weeks] for weeks in by_year.values()]
    rng = random.Random(BOOTSTRAP_SEED)
    samples = []
    for _ in range(BOOTSTRAP_REPLICATES):
        total_n = 0
        total_delta = 0.0
        for weeks in rows:
            for _ in range(len(weeks)):
                n, d = weeks[rng.randrange(len(weeks))]
                total_n += n
                total_delta += d
        if not total_n:
            raise AuditError("Empty bootstrap replicate")
        samples.append(100 * total_delta / total_n)
    samples.sort()
    last = len(samples)-1
    return [samples[math.floor(.025*last)],samples[math.ceil(.975*last)]]


def stability_report(daily_by_year):
    """Mapping calendar year -> date -> (compared R, sum of paired deltas)."""
    if not isinstance(daily_by_year,dict) or not daily_by_year:
        raise AuditError("Invalid opponent stability years")
    by_year={}
    days=[]
    annual={}
    for y, values in sorted(daily_by_year.items()):
        if type(y) is not int or not 2022<=y<=2026 or not isinstance(values,dict):
            raise AuditError("Invalid stability year")
        buckets=defaultdict(list)
        year_days=[]
        for day,pair in sorted(values.items()):
            if (type(day) is not date or day.year!=y or not isinstance(pair,(tuple,list))
                    or len(pair)!=2 or type(pair[0]) is not int or pair[0]<0
                    or not isinstance(pair[1],(int,Fraction)) or type(pair[1]) is bool
                    or abs(pair[1])>pair[0]):
                raise AuditError("Invalid date-cluster paired difference")
            n,delta=pair[0],Fraction(pair[1])
            if not n:
                continue
            year_days.append((n,delta))
            # Calendar year is the stratum; a week at a year boundary can be
            # split across strata. No date or per-race information is output.
            monday=day-timedelta(days=day.weekday())
            buckets[monday].append((n,delta))
        weeks=[_combine(buckets[w]) for w in sorted(buckets)]
        days.extend(year_days)
        by_year[y]=weeks
        n,delta=_combine(weeks)
        annual[y]={"compared_races":n,"comparison_days":len(year_days),
                   "comparison_weeks":len(weeks),"difference_pp":float(100*delta/n) if n else None}
    weeks=[w for rows in by_year.values() for w in rows]
    n,delta=_combine(weeks)
    if _combine(days)!=(n,delta):
        raise AuditError("Daily/weekly paired totals disagree")
    point=float(100*delta/n) if n else None
    omit_day=_omit_range(days,(n,delta))
    omit_week=_omit_range(weeks,(n,delta))
    enough=(n>=MIN_COMPARED_RACES and len(weeks)>=MIN_COMPARISON_WEEKS
            and all(len(v)>=MIN_WEEKS_PER_YEAR for v in by_year.values()))
    interval=_weekly_interval(by_year) if enough else None
    status="資料量保留"
    if enough:
        if (interval[0]>0 and omit_week and omit_week[0]>0
                and all(v["difference_pp"]>0 for v in annual.values())):
            status="独立検証へ進む研究候補"
        else:
            status="不確実性保留"
    return {
        "schema":VERSION,"metric":"top3_recall","fixed_coefficient":0.5,
        "cluster":"calendar_week_monday_within_year","stratified_by_calendar_year":True,
        "paired_same_full_field_races":True,"compared_races":n,
        "comparison_days":len(days),"comparison_weeks":len(weeks),
        "difference_pp":point,"annual":annual,"day_signs":_sign_counts(days),
        "week_signs":_sign_counts(weeks),
        "omit_day_range_pp":omit_day,"omit_week_range_pp":omit_week,
        "weekly_bootstrap_95_percentile_range_pp":interval,
        "bootstrap_replicates":BOOTSTRAP_REPLICATES if interval is not None else 0,
        "minimums":{"compared_races":MIN_COMPARED_RACES,"weeks":MIN_COMPARISON_WEEKS,
                    "weeks_per_year":MIN_WEEKS_PER_YEAR},
        "screen":status,"future_holdout":False,"formal_score_ready":False,
        "official_jra_verified":False,"prestart_snapshot_verified":False,
        "bet_or_return_calculated":False,
    }


def markdown(report):
    def signed(v):
        return f"{v:+.3f}" if v is not None else "資料不足"
    def interval(v):
        return "〜".join(signed(x) for x in v) if v is not None else "資料不足"
    out=["## 相手補正・開催週単位の安定性（同一Rの対比較）",
         f"比較 {report['compared_races']:,}R / {report['comparison_days']}日 / {report['comparison_weeks']}週",
         "上位3頭平均捕捉率差pt: "+signed(report["difference_pp"]),
         "日 +/0/-: "+"/".join(str(report["day_signs"][k]) for k in ("positive","zero","negative")),
         "週 +/0/-: "+"/".join(str(report["week_signs"][k]) for k in ("positive","zero","negative")),
         "1日除外差pt: "+interval(report["omit_day_range_pp"]),
         "1週除外差pt: "+interval(report["omit_week_range_pp"]),
         "開催週再抽出95%範囲pt（年別層化・固定2000回）: "+
           interval(report["weekly_bootstrap_95_percentile_range_pp"]),
         "研究判定: "+report["screen"],
         "最低300R・30週・各年度10週。係数0.5固定。既使用年の記述的範囲であり、選択バイアス補正・未来の独立検証・正式採点ではありません。"]
    return out
