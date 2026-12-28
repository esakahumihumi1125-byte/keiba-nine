"""Prospective draw/assigned-weight study from an already fetched private day.

No raw bracket or kilogram values leave server memory. Preserve only neutral
group labels and exact race context. No grades, picks, raw provider result
rows or additional reads. Existing frozen factor and ticket receipts untouched.
"""
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from statistics import median
import hashlib
import hmac
import json
import re

from jrdb_coverage import audit_race_coverage
from owner_factor_observation_receipts import _day, _stamp, JST, TRACKS, FactorCaptureError
from owner_factor_outcome_review import _provider_groups

LOCK = "owner-draw-weight-lock-1"
RESULT = "owner-draw-weight-outcome-1"
REPORT = "owner-draw-weight-review-1"
CONTRACT = "draw-weight-cohort-1"
FRAME_BANDS = ("inner","middle","outer")
WEIGHT_BANDS = ("lighter","close","heavier")
SOURCES = ("芝","ダート")
GOINGS = ("良","稍重","重","不良","未確認")
CONTEXT = ("track","surface","distanceM","turn","going","runnerCount")
COMMON = frozenset(("version","contract","date","race",*CONTEXT,
    "researchOnly","officialJraVerified","formalScoreReady","actualPurchase"))
LOCK_FIELDS = COMMON | {"capturedAt","scheduledOffAt","runners"}
RESULT_FIELDS = COMMON | {"observedAt","prestartSignature","frameCounts","weightCounts"}


def _sign(snapshot, secret, version):
    if type(secret) is not str or len(secret) < 16:
        raise FactorCaptureError("Missing study key")
    domain = ("ARC-RACE/" + version).encode()
    key = hmac.new(secret.encode(),domain,hashlib.sha256).digest()
    blob = json.dumps(snapshot,sort_keys=True,ensure_ascii=False,
                      separators=(",",":"),allow_nan=False).encode()
    return hmac.new(key,blob,hashlib.sha256).hexdigest()


def _context(s, version):
    if (type(s) is not dict or s.get("version") != version
            or s.get("contract") != CONTRACT
            or s.get("researchOnly") is not True or s.get("officialJraVerified") is not False
            or s.get("formalScoreReady") is not False or s.get("actualPurchase") is not False
            or s.get("track") not in TRACKS or s.get("surface") not in SOURCES
            or s.get("turn") not in ("右","左","直線")
            or s.get("going") not in GOINGS
            or type(s.get("distanceM")) is not int or not 800 <= s["distanceM"] <= 3600
            or type(s.get("race")) is not int or not 1 <= s["race"] <= 12
            or type(s.get("runnerCount")) is not int or not 4 <= s["runnerCount"] <= 18):
        raise FactorCaptureError("Invalid draw/weight context")
    return _day(s.get("date"))


def _validate_lock(s):
    day = _context(s,LOCK)
    if set(s) != LOCK_FIELDS:
        raise FactorCaptureError("Invalid lock shape")
    captured, off = _stamp(s["capturedAt"]), _stamp(s["scheduledOffAt"])
    if (not captured < off or off-captured > timedelta(days=7)
            or off.astimezone(JST).date() != day
            or type(s["runners"]) is not list or len(s["runners"]) != s["runnerCount"]):
        raise FactorCaptureError("Invalid lock clock/roster")
    last, previous_band = 0, -1
    for r in s["runners"]:
        if (type(r) is not list or len(r)!=3 or type(r[0]) is not int
                or not last < r[0] <= 18 or r[1] not in FRAME_BANDS or r[2] not in WEIGHT_BANDS):
            raise FactorCaptureError("Invalid study runner")
        band=FRAME_BANDS.index(r[1])
        if band < previous_band:
            raise FactorCaptureError("Draw band order mismatch")
        last, previous_band = r[0], band
    return s["date"],s["track"],s["race"]


def _kg(value):
    if type(value) not in (str,int,float) or not re.fullmatch(r"[0-9]{2}(?:\.[05])?",str(value)):
        raise FactorCaptureError("Invalid assigned weight")
    try:
        kg=Decimal(str(value))
    except InvalidOperation:
        raise FactorCaptureError("Invalid weight") from None
    if not 44 <= kg <= 66:
        raise FactorCaptureError("Unsupported weight")
    return kg


def _going(report, p):
    ctx = report.get("raceContext")
    if (not isinstance(ctx,dict) or ctx.get("version")!="race-context-1"
            or ctx.get("date")!=report["date"] or ctx.get("conditionProviderFetchStatus")!="received"
            or not isinstance(ctx.get("races"),list)):
        return "未確認"
    rows=[r for r in ctx["races"] if isinstance(r,dict)
          and (r.get("track"),r.get("race"))==(p["track"],p["race"])]
    if len(rows)==1:
        r=rows[0]
        if (r.get("surface")==p["surface"] and r.get("conditionSnapshotPresent") is True
                and r.get("goingAvailable") is True and r.get("conditionUpdateRecorded") is True
                and r.get("conditionUpdateCutoffStatus")=="before_or_at_cutoff"
                and r.get("going") in GOINGS[:-1]):
            return r["going"]
    return "未確認"


def issue_draw_locks(programme, entries, report, secret, now):
    now=_stamp(now)
    if (type(report) is not dict or report.get("version")!="jrdb-owner-auto-draft-1"
            or report.get("researchOnly") is not True or report.get("privateOwnerOnly") is not True
            or report.get("officialJraVerified") is not False
            or report.get("overallPredictionReady") is not False
            or report.get("bettingReady") is not False or report.get("autoPurchase") is not False
            or type(report.get("races")) is not list
            or report.get("raceCount")!=len(report["races"]) or len(report["races"])>36):
        raise FactorCaptureError("Untrusted draft")
    day=report["date"]; target=_day(day)
    if not now.astimezone(JST).date() <= target <= now.astimezone(JST).date()+timedelta(days=6):
        return []
    audit_race_coverage(programme,entries,day)
    programs={(p["track"],p["race"]):p for p in programme}
    drafts={(r["track"],r["race"]):r for r in report["races"]}
    if len(programs)!=len(programme) or len(drafts)!=len(report["races"]) or set(programs)!=set(drafts):
        raise FactorCaptureError("Race coordinates mismatch")
    output=[]
    for coord,p in programs.items():
        r=drafts[coord]
        if not (r.get("status")=="provisional_draft" or
                (r.get("status")=="hold" and r.get("reason") in
                 ("missing_factors","ambiguous_equal_grade_boundary"))):
            continue
        try:
            if (p["surface"] not in SOURCES or p["turn"] not in ("右","左","直線")
                    or type(p["distance_m"]) is not int or not 800<=p["distance_m"]<=3600
                    or p["post_time"]!=r.get("postTime") or not isinstance(p["post_time"],str)
                    or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",p["post_time"])):
                continue
            off=datetime.fromisoformat(target.isoformat()+"T"+p["post_time"]+":00+09:00")
            if now>=off:
                continue
            all_rows=[e for e in entries if e["racekey"]==p["racekey"]]
            if type(p["headcount"]) is not int or len(all_rows)!=p["headcount"] or any(
                    e.get("withdrawn_flag") not in ("0","1") for e in all_rows):
                continue
            active=sorted((e for e in all_rows if e["withdrawn_flag"]=="0"),
                          key=lambda e:e["horse_number"])
            visible=r["runners"]
            numbers=[int(e["horse_number"]) for e in active]
            if not 4<=len(active)<=18 or sorted(h["number"] for h in visible)!=numbers:
                continue
            pairs=[]
            for e in active:
                frame=e.get("bracket_number")
                if type(frame) is not str or frame not in "12345678" or len(frame)!=1:
                    raise FactorCaptureError("Unknown frame")
                pairs.append((int(frame),_kg(e.get("weight_to_carry"))))
            center=median(w for _,w in pairs)
            # Same untuned grouping as the existing support-factor cohort study.
            runners=[[n,"inner" if f<=2 else "middle" if f<=6 else "outer",
                      "lighter" if w<center-1 else "heavier" if w>center+1 else "close"]
                     for n,(f,w) in zip(numbers,pairs)]
            snap={"version":LOCK,"contract":CONTRACT,"date":day,"track":coord[0],"race":coord[1],
                  "surface":p["surface"],"distanceM":p["distance_m"],"turn":p["turn"],
                  "going":_going(report,p),"runnerCount":len(active),
                  "capturedAt":now.isoformat(),"scheduledOffAt":off.isoformat(),"runners":runners,
                  "researchOnly":True,"officialJraVerified":False,"formalScoreReady":False,
                  "actualPurchase":False}
            _validate_lock(snap)
            output.append({"snapshot":snap,"signature":_sign(snap,secret,LOCK)})
        except (ValueError,TypeError,KeyError,ArithmeticError):
            continue
    return output


def verify_draw_locks(receipts,secret,day):
    _day(day)
    if type(receipts) is not list or not 1<=len(receipts)<=36:
        raise FactorCaptureError("Invalid draw receipt count")
    seen=set(); output=[]
    for row in receipts:
        if type(row) is not dict or set(row)!={"snapshot","signature"}:
            raise FactorCaptureError("Invalid draw receipt")
        s=row["snapshot"]; coord=_validate_lock(s); sig=row["signature"]
        if (coord[0]!=day or coord in seen or type(sig) is not str
                or not re.fullmatch(r"[a-f0-9]{64}",sig)
                or not hmac.compare_digest(sig,_sign(s,secret,LOCK))):
            raise FactorCaptureError("Invalid draw signature")
        seen.add(coord); output.append(s)
    return output


def _validate_result(s,p,signature):
    _context(s,RESULT)
    if (set(s)!=RESULT_FIELDS or any(s[k]!=p[k] for k in ("date","race",*CONTEXT))
            or s["prestartSignature"]!=signature
            or _stamp(s["observedAt"])<_stamp(p["scheduledOffAt"])):
        raise FactorCaptureError("Outcome and lock differ")
    for field,index,bands in (("frameCounts",1,FRAME_BANDS),("weightCounts",2,WEIGHT_BANDS)):
        rows=s[field]
        if type(rows) is not list or len(rows)!=3:
            raise FactorCaptureError("Invalid count matrix")
        for band,cell in zip(bands,rows):
            n=sum(r[index]==band for r in p["runners"])
            if (type(cell) is not list or len(cell)!=4 or any(type(x) is not int for x in cell)
                    or cell[0]!=n or not 0<=cell[1]<=cell[2]<=cell[3]<=n):
                raise FactorCaptureError("Invalid group counts")
        if [sum(row[k] for row in rows) for k in range(4)]!=[p["runnerCount"],1,2,3]:
            raise FactorCaptureError("Incomplete race outcome")
    return s["date"],s["track"],s["race"]


def issue_draw_outcomes(receipts,rows,secret,day,*,now,source_read_count):
    now=_stamp(now)
    if type(source_read_count) is not int or source_read_count not in (0,1) or (not source_read_count and rows):
        raise FactorCaptureError("Invalid shared read")
    originals=verify_draw_locks(receipts,secret,day); groups=_provider_groups(rows,day)
    output=[]
    for p,receipt in zip(originals,receipts):
        g=groups.get((p["track"],p["race"])); n=p["runnerCount"]
        if not (now>=_stamp(p["scheduledOffAt"]) and g is not None and g["complete"]
                and len(g["keys"])==1 and g["numbers"]=={r[0] for r in p["runners"]}
                and set(g["places"])==set(range(1,n+1))):
            continue
        finish={n:place for place,n in g["places"].items()}
        snap={k:p[k] for k in COMMON if k!="version"}
        snap.update(version=RESULT,observedAt=now.isoformat(),prestartSignature=receipt["signature"])
        for field,index,bands in (("frameCounts",1,FRAME_BANDS),("weightCounts",2,WEIGHT_BANDS)):
            counts=[[0,0,0,0] for _ in bands]
            for r in p["runners"]:
                cell=counts[bands.index(r[index])]; cell[0]+=1
                for limit in (1,2,3): cell[limit]+=int(finish[r[0]]<=limit)
            snap[field]=counts
        _validate_result(snap,p,receipt["signature"])
        output.append({"snapshot":snap,"signature":_sign(snap,secret,RESULT)})
    return {"version":REPORT,"date":day,"status":"reviewed","raceCount":len(originals),
            "observedRaceCount":len(output),"pendingRaceCount":len(originals)-len(output),
            "additionalProviderReads":0,"sourceReadCount":source_read_count,"receipts":output,
            "researchOnly":True,"officialJraVerified":False,"formalScoreReady":False,"actualPurchase":False}


def verify_draw_outcomes(outcomes,receipts,secret,day):
    originals=verify_draw_locks(receipts,secret,day)
    by={(p["track"],p["race"]):(p,r["signature"]) for p,r in zip(originals,receipts)}
    if type(outcomes) is not list or not 1<=len(outcomes)<=len(by):
        raise FactorCaptureError("Invalid outcome count")
    seen=set(); output=[]
    for row in outcomes:
        if type(row) is not dict or set(row)!={"snapshot","signature"}:
            raise FactorCaptureError("Invalid outcome receipt")
        s=row["snapshot"]; sig=row["signature"]
        pair=by.get((s.get("track"),s.get("race")))
        if pair is None:
            raise FactorCaptureError("No matching draw lock")
        coord=_validate_result(s,*pair)
        if (coord in seen or type(sig) is not str or not re.fullmatch(r"[a-f0-9]{64}",sig)
                or not hmac.compare_digest(sig,_sign(s,secret,RESULT))):
            raise FactorCaptureError("Draw outcome signature mismatch")
        seen.add(coord); output.append(s)
    return output


# Fixed forward-only diagnostic for the neutral frame/weight cohorts. Neither
# thresholds nor context are selected after seeing results. The broad layout
# study ignores going deliberately and is separate from exact-known-going.
CALIBRATION_VERSION = "owner-draw-weight-calibration-1"
_CALIBRATION_CONTEXTS = (
    ("layout", ("track", "surface", "distanceM", "turn", "runnerCount")),
    ("known_going", CONTEXT),
)
_CALIBRATION_FIELDS = ("frameCounts", "weightCounts")


def _draw_forward_metric(cases, field, mode, context):
    tested_days = set()
    tested = varied = history_hold = support_hold = late_hold = unknown = 0
    win_loss = win_base = top_loss = top_base = 0.0
    for p, o, captured, observed in cases:
        if mode == "known_going" and p["going"] == "未確認":
            unknown += 1
            continue
        coord = tuple(p[k] for k in context)
        # Availability is stricter than event date: old results retrieved late
        # must not be learned from by a historically earlier prediction.
        history = [(q, r, seen) for q, r, _, seen in cases
                   if q["date"] < p["date"]
                   and tuple(q[k] for k in context) == coord]
        prior = [(q, r) for q, r, seen in history if seen < captured]
        if not prior:
            history_hold += 1
            late_hold += bool(history)
            continue
        # Each category must have support across prior races and dates, not
        # merely a large number of runners in a single meeting.
        bands = []
        for i in range(3):
            samples = [(q["date"], r[field][i]) for q, r in prior if r[field][i][0]]
            bands.append((sum(c[0] for _, c in samples), sum(c[1] for _, c in samples),
                          sum(c[3] for _, c in samples), len(samples),
                          len({d for d, _ in samples})))
        cells = o[field]
        if any(c[0] and (b[0] < 12 or b[3] < 5 or b[4] < 2)
               for c, b in zip(cells, bands)):
            support_hold += 1
            late_hold += len(prior) < len(history)
            continue
        n = p["runnerCount"]
        # Marginal 1st / top-3 probabilities are diagnostic rates (not a
        # joint forecast or normalized race probability). Equal race weight.
        base1, base3 = 1/n, 3/n
        w = wb = t = tb = 0.0
        for cell, band in zip(cells, bands):
            count, first, _, top3 = cell
            heads, prior_first, prior_top3, _, _ = band
            if not count:
                continue
            a = (prior_first + 12*base1)/(heads+12)
            b = (prior_top3 + 12*base3)/(heads+12)
            w += first*(1-a)**2 + (count-first)*a*a
            wb += first*(1-base1)**2 + (count-first)*base1*base1
            t += top3*(1-b)**2 + (count-top3)*b*b
            tb += top3*(1-base3)**2 + (count-top3)*base3*base3
        tested += 1
        tested_days.add(p["date"])
        varied += sum(c[0] > 0 for c in cells) > 1
        win_loss += w/n
        win_base += wb/n
        top_loss += t/n
        top_base += tb/n
    days = len(tested_days)
    show = tested >= 10 and days >= 3
    return dict(field=field, context=mode, tested=tested, days=days, varied=varied,
                historyHold=history_hold, supportHold=support_hold,
                lateHold=late_hold, unknownGoing=unknown, show=show,
                sampleTargetMet=tested >= 30 and days >= 5 and varied >= 20,
                winLoss=win_loss/tested if show else None,
                winBaseline=win_base/tested if show else None,
                top3Loss=top_loss/tested if show else None,
                top3Baseline=top_base/tested if show else None)


def calibrate_draw_history(records, secret):
    """Verify existing stored pairs and return aggregate-only diagnostic loss.

    No source fetch, new identifiers, persistence or change to any existing
    signed records; neither model nor results are promoted to formal grades.
    """
    if type(records) is not list or not 1 <= len(records) <= 360:
        raise FactorCaptureError("Invalid study pair count")
    _sign({}, secret, LOCK)
    verified, seen = [], set()
    for entry in records:
        if type(entry) is not dict or set(entry) != {"prestart", "outcome"}:
            raise FactorCaptureError("Invalid study pair shape")
        lock, outcome = entry["prestart"], entry["outcome"]
        try:
            day = lock["snapshot"]["date"]
            p = verify_draw_locks([lock], secret, day)[0]
            o = verify_draw_outcomes([outcome], [lock], secret, day)[0]
            captured, observed = _stamp(p["capturedAt"]), _stamp(o["observedAt"])
        except (ValueError, TypeError, KeyError, ArithmeticError, AttributeError):
            continue
        coord = p["date"], p["track"], p["race"]
        if coord in seen:
            raise FactorCaptureError("Duplicate authenticated race")
        seen.add(coord)
        verified.append((p, o, captured, observed))
    verified.sort(key=lambda r: (r[0]["date"], r[0]["track"], r[0]["race"]))
    comparisons = [_draw_forward_metric(verified, field, mode, context)
                   for field in _CALIBRATION_FIELDS
                   for mode, context in _CALIBRATION_CONTEXTS]
    return dict(version=CALIBRATION_VERSION, received=len(records),
                verified=len(verified), comparisons=comparisons,
                researchOnly=True, officialJraVerified=False, formalScoreReady=False,
                actualPurchase=False, additionalProviderReads=0)
