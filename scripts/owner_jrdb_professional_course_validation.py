"""Fixed retrospective jockey, trainer and course candidates. Owner PC only."""
from collections import defaultdict
from fractions import Fraction as F

from owner_jrdb_bloodline_validation import Cohort
from owner_jrdb_bulk_audit import AuditError
from owner_jrdb_course_signal import _pct, _pp
from owner_jrdb_factor_coverage import _present
from owner_jrdb_opponent_signal import _prior
from owner_jrdb_top3_validation import _add, _counts, _finish, _observe

PROFESSIONAL = ("jockey", "trainer", "jockey_trainer")
METHODS = (*PROFESSIONAL, "course_distance")
LABELS = dict(zip(METHODS, ("騎手", "厩舎", "騎手＋厩舎", "コース距離")))
COEFFICIENT = F(1, 10)
PRO_SHRINK = 30
COURSE_SHRINK = 4
MIN_YEAR_RACES = 300
MIN_MONTHS = 8


class ResidualCohort(Cohort):
    def effect(self, today, horse):
        mean = self.mean(today, horse)
        if mean is None:
            return None
        n = len(self.rows) - len(self.horses.get(horse, {}))
        return mean * F(n, n + PRO_SHRINK)


def keys(today, course, entry):
    if course is None:
        return None, None
    return tuple((role, int(entry[field]), course[1])
                 if _present(entry.get(field), "code", today.strftime("%Y%m%d"))
                 else None
                 for role, field in (("jockey", "jockey_cd"), ("trainer", "trainer_cd")))


def course_effect(today, course, prior):
    """Compare own earlier corrected form on same surface/near distance vs other."""
    if course is None:
        return None
    match, other = [], []
    for record in _prior(prior, today):
        previous_course, adjusted = record[1], record[3]
        if previous_course is None or adjusted is None:
            continue
        close = previous_course[1] == course[1] and abs(previous_course[2] - course[2]) <= 200
        (match if close else other).append(adjusted)
    if min(len(match), len(other)) < 2:
        return None
    n = min(len(match), len(other))
    return (sum(match, F(0))/len(match) - sum(other, F(0))/len(other)) * F(n, n+COURSE_SHRINK)


def _pair(base, effect):
    return base, None if base is None or effect is None else base + COEFFICIENT*effect


def _new():
    return {m:_counts() for m in METHODS}


def _combine(buckets):
    buckets = list(buckets)
    return {m:_add(b[m] for b in buckets) for m in METHODS}


def _delta(b):
    return (100*(b["changed"]["top3_recall"]-b["base"]["top3_recall"])/b["compared"]
            if b["compared"] else None)


class Study:
    def __init__(self, years):
        self.years=tuple(years)
        self.cohorts=defaultdict(ResidualCohort)
        self.monthly={y:defaultdict(_new) for y in self.years}

    def pairs(self, today, horse, course, entry, prior, base):
        j,t = [self.cohorts[k].effect(today,horse) if k in self.cohorts else None
               for k in keys(today,course,entry)]
        # Identical eligible field for all professional-only methods.
        if j is None or t is None:
            j=t=combined=None
        else:
            combined=(j+t)/2
        return {"jockey":_pair(base,j), "trainer":_pair(base,t),
                "jockey_trainer":_pair(base,combined),
                "course_distance":_pair(base,course_effect(today,course,prior))}

    def update(self,today,race,horse,group_keys,residual):
        if residual is not None:
            for k in group_keys:
                if k is not None:
                    self.cohorts[k].append(today,race,horse,residual)

    def observe(self,today,rows,n):
        bucket=self.monthly[today.year][today.month]
        for m in METHODS:
            _observe(bucket[m],rows,n,m)

    def summarize(self,annual_reference):
        annual={y:_combine(ms.values()) for y,ms in self.monthly.items()}
        for y,b in annual.items():
            for m in METHODS:
                if b[m]["eligible"]!=annual_reference[y]["available"]["opponent"]["eligible"]:
                    raise AuditError("professional/course eligible mismatch")
            ref=b[PROFESSIONAL[0]]
            for m in PROFESSIONAL[1:]:
                if any(b[m][k]!=ref[k] for k in ("eligible","compared","missing","three_horse","base")):
                    raise AuditError("professional comparison sample mismatch")
        pooled=_combine(annual.values())
        screens={}
        for m in METHODS:
            months=[b[m] for ms in self.monthly.values() for b in ms.values() if b[m]["compared"]]
            omitted=[_delta(_add(b for b in months if b is not skip)) for skip in months] if len(months)>1 else []
            sufficient=all(b[m]["compared"]>=MIN_YEAR_RACES and
                           sum(v[m]["compared"]>0 for v in self.monthly[y].values())>=MIN_MONTHS
                           for y,b in annual.items())
            positive=sufficient and all(_delta(b[m])>0 for b in annual.values()) and omitted and min(omitted)>0
            screens[m]={"screen":"独立検証候補" if positive else ("安定性保留" if sufficient else "資料量保留"),
                        "omitted_month_range_pp":[float(min(omitted)),float(max(omitted))] if omitted else None}
        return {"schema":"arc-jrdb-professional-course-v1","coefficient":float(COEFFICIENT),
                "professional_shrink_starts":PRO_SHRINK,"course_shrink_starts":COURSE_SHRINK,
                "annual":{y:{m:_finish(b[m]) for m in METHODS} for y,b in annual.items()},
                "pooled":{m:_finish(pooled[m]) for m in METHODS},"screens":screens,
                "strictly_earlier_dates":True,"future_holdout":False,"formal_score_ready":False}


def markdown(r):
    lines=["## 騎手・厩舎・コース距離（新規固定候補）",
           "相手補正のみを基準。係数0.1固定、少標本の補正幅を縮小。騎手・厩舎3方式は同一R。",
           "| 年 | 方式 | 比較R | 基準 | 追加後 | 捕捉率差pt |",
           "| --- | --- | ---: | ---: | ---: | ---: |"]
    for y,b in [*r["annual"].items(),("合計",r["pooled"])]:
        for m in METHODS:
            v=b[m]["metrics"]["top3_recall"]
            lines.append(f"| {y} | {LABELS[m]} | {b[m]['compared']:,} | {_pct(v['baseline_percent'])} | {_pct(v['changed_percent'])} | {_pp(v['difference_pp'])} |")
    for m in METHODS:
        s=r["screens"][m]
        rng=s["omitted_month_range_pp"]
        lines.append(f"{LABELS[m]}: {s['screen']} / 1か月除外差pt: "+("〜".join(_pp(x) for x in rng) if rng else "資料不足"))
    lines.extend(["騎手・厩舎: 同馬場の過去365日、本人馬を除く30走・10R・20頭以上。",
                  "距離: 同馬場±200mとその他の補正済み履歴が各2走以上（過去365日）。",
                  "各年300R・8か月以上、各年と月除外の改善が必要。既調査年度で正式採用なし。"])
    return lines
