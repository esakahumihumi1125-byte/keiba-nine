"""Owner-only prospective rotation interval research.

Reuses the existing /tky and /tze day reads and /tse comparison. Only coarse
interval buckets and neutral aggregate counts are stored. No raw prior dates,
horse IDs, predicted grades, final result rows, tickets or added provider reads.
"""
from datetime import datetime, timedelta
import hmac
import re

from jrdb_evidence_readiness import audit_evidence_coverage, _missing_previous_date, _valid_date
from jrdb_entry_rotation_materials import _previous_index, _rotation, BUCKETS
from owner_factor_observation_receipts import _day, _stamp, JST, TRACKS, FactorCaptureError
from owner_factor_outcome_review import _provider_groups
from owner_draw_weight_study import _going, _sign
from owner_pedigree_cohort_study import _distance_band

LOCK="owner-rotation-cohort-lock-1"
OUTCOME="owner-rotation-cohort-outcome-1"
REPORT="owner-rotation-cohort-review-1"
CONTRACT="rotation-interval-cohort-1"
BANDS=("short","middle","long","extended")
GOINGS=("良","稍重","重","不良","未確認")
CONTEXT=("track","surface","distanceBand","turn","going","runnerCount")
COMMON=frozenset(("version","contract","date","race",*CONTEXT,"researchOnly",
                  "officialJraVerified","formalScoreReady","actualPurchase"))
LOCK_FIELDS=COMMON|{"capturedAt","scheduledOffAt","runners"}
OUTCOME_FIELDS=COMMON|{"observedAt","prestartSignature","counts"}


def _context(s,version):
    if (type(s) is not dict or s.get("version")!=version or s.get("contract")!=CONTRACT
            or s.get("researchOnly") is not True or s.get("officialJraVerified") is not False
            or s.get("formalScoreReady") is not False or s.get("actualPurchase") is not False
            or s.get("track") not in TRACKS or s.get("surface") not in ("芝","ダート")
            or s.get("distanceBand") not in BANDS or s.get("turn") not in ("右","左","直線")
            or s.get("going") not in GOINGS or type(s.get("race")) is not int or not 1<=s["race"]<=12
            or type(s.get("runnerCount")) is not int or not 4<=s["runnerCount"]<=18):
        raise FactorCaptureError("Invalid rotation context")
    return _day(s.get("date"))


def _validate_lock(s):
    day=_context(s,LOCK)
    if set(s)!=LOCK_FIELDS:
        raise FactorCaptureError("Invalid rotation lock fields")
    capture,off=_stamp(s["capturedAt"]),_stamp(s["scheduledOffAt"])
    if (not timedelta(0)<off-capture<=timedelta(days=7) or off.astimezone(JST).date()!=day
            or type(s["runners"]) is not list or len(s["runners"])!=s["runnerCount"]):
        raise FactorCaptureError("Invalid rotation lock clock or roster")
    last=0
    for row in s["runners"]:
        if (type(row) is not list or len(row)!=2 or type(row[0]) is not int
                or not last<row[0]<=18 or row[1] not in BUCKETS):
            raise FactorCaptureError("Invalid rotation bucket")
        last=row[0]
    return s["date"],s["track"],s["race"]


def _bucket(row,day):
    """Missing first slot is unknown, not debut or a long layoff.
    If dates are contradictory, do not assign any interval."""
    if row is None:
        return "unknown"
    values=[row.get("race_back_"+str(i)+"_racedate") for i in range(1,6)]
    dates=[v for v in values if not _missing_previous_date(v)]
    if (any(not _valid_date(v) or v>=day for v in dates)
            or any(a<=b for a,b in zip(dates,dates[1:]))):
        raise FactorCaptureError("Invalid rotation history order")
    if _missing_previous_date(values[0]):
        return "unknown"
    return _rotation(values[0],day) or "unknown"


def issue_rotation_locks(programme,entries,previous,report,secret,now):
    now=_stamp(now)
    if (type(report) is not dict or report.get("version")!="jrdb-owner-auto-draft-1"
            or report.get("researchOnly") is not True or report.get("privateOwnerOnly") is not True
            or report.get("officialJraVerified") is not False
            or report.get("overallPredictionReady") is not False or report.get("bettingReady") is not False
            or report.get("autoPurchase") is not False or type(report.get("races")) is not list
            or report.get("raceCount")!=len(report["races"]) or len(report["races"])>36):
        raise FactorCaptureError("Untrusted draft")
    day=report["date"];target=_day(day)
    if not now.astimezone(JST).date()<=target<=now.astimezone(JST).date()+timedelta(days=6):
        return []
    audit_evidence_coverage(programme,entries,[],previous,day)
    index=_previous_index(entries,previous)
    programs={(p["track"],p["race"]):p for p in programme}
    drafts={(r["track"],r["race"]):r for r in report["races"]}
    if len(programs)!=len(programme) or len(drafts)!=len(report["races"]) or set(programs)!=set(drafts):
        raise FactorCaptureError("Rotation race coordinates mismatch")
    out=[]
    for coord,p in programs.items():
        r=drafts[coord]
        if not (r.get("status")=="provisional_draft" or (r.get("status")=="hold" and
                r.get("reason") in ("missing_factors","ambiguous_equal_grade_boundary"))):
            continue
        try:
            post=p.get("post_time")
            if (p.get("surface") not in ("芝","ダート") or p.get("turn") not in ("右","左","直線")
                    or type(p.get("distance_m")) is not int or not 800<=p["distance_m"]<=4000
                    or type(post) is not str or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",post)
                    or post!=r.get("postTime")):
                continue
            off=datetime.fromisoformat(target.isoformat()+"T"+post+":00+09:00")
            if now>=off:
                continue
            all_rows=[e for e in entries if e["racekey"]==p["racekey"]]
            if (type(p.get("headcount")) is not int or len(all_rows)!=p["headcount"]
                    or any(e.get("withdrawn_flag") not in ("0","1") for e in all_rows)):
                continue
            active=sorted((e for e in all_rows if e["withdrawn_flag"]=="0"),key=lambda x:x["horse_number"])
            numbers=[int(e["horse_number"]) for e in active]
            if not 4<=len(active)<=18 or sorted(h["number"] for h in r["runners"])!=numbers:
                continue
            runners=[[number,_bucket(index.get((p["racekey"],e["horse_number"])),day)]
                     for number,e in zip(numbers,active)]
            snap={"version":LOCK,"contract":CONTRACT,"date":day,"track":coord[0],"race":coord[1],
                  "surface":p["surface"],"distanceBand":_distance_band(p["distance_m"]),"turn":p["turn"],
                  "going":_going(report,p),"runnerCount":len(runners),
                  "capturedAt":now.isoformat(),"scheduledOffAt":off.isoformat(),"runners":runners,
                  "researchOnly":True,"officialJraVerified":False,"formalScoreReady":False,"actualPurchase":False}
            _validate_lock(snap)
            out.append({"snapshot":snap,"signature":_sign(snap,secret,LOCK)})
        except (ValueError,TypeError,KeyError,ArithmeticError):
            continue
    return out


def verify_rotation_locks(receipts,secret,day):
    _day(day)
    if type(receipts) is not list or not 1<=len(receipts)<=36:
        raise FactorCaptureError("Invalid rotation lock count")
    seen=set();out=[]
    for row in receipts:
        if type(row) is not dict or set(row)!={"snapshot","signature"}:
            raise FactorCaptureError("Invalid rotation lock")
        s=row["snapshot"];coord=_validate_lock(s);sig=row["signature"]
        if (coord[0]!=day or coord in seen or type(sig) is not str
                or not re.fullmatch(r"[a-f0-9]{64}",sig) or not hmac.compare_digest(sig,_sign(s,secret,LOCK))):
            raise FactorCaptureError("Invalid rotation lock signature")
        seen.add(coord);out.append(s)
    return out


def _validate_outcome(s,p,sig):
    _context(s,OUTCOME)
    if (set(s)!=OUTCOME_FIELDS or any(s[k]!=p[k] for k in ("date","race",*CONTEXT))
            or s["prestartSignature"]!=sig or _stamp(s["observedAt"])<_stamp(p["scheduledOffAt"])):
        raise FactorCaptureError("Rotation outcome not bound to prestart")
    cells=s["counts"]
    if type(cells) is not list or len(cells)!=len(BUCKETS):
        raise FactorCaptureError("Invalid rotation counts")
    for bucket,c in zip(BUCKETS,cells):
        n=sum(row[1]==bucket for row in p["runners"])
        if (type(c) is not list or len(c)!=4 or any(type(x) is not int for x in c)
                or c[0]!=n or not 0<=c[1]<=c[2]<=c[3]<=n):
            raise FactorCaptureError("Invalid rotation group counts")
    if [sum(c[i] for c in cells) for i in range(4)]!=[p["runnerCount"],1,2,3]:
        raise FactorCaptureError("Incomplete rotation counts")
    return s["date"],s["track"],s["race"]


def issue_rotation_outcomes(receipts,rows,secret,day,*,now,source_read_count):
    now=_stamp(now)
    if type(source_read_count) is not int or source_read_count not in (0,1) or (not source_read_count and rows):
        raise FactorCaptureError("Invalid shared result read")
    originals=verify_rotation_locks(receipts,secret,day);groups=_provider_groups(rows,day)
    out=[]
    for p,r in zip(originals,receipts):
        g=groups.get((p["track"],p["race"]));n=p["runnerCount"]
        if not (now>=_stamp(p["scheduledOffAt"]) and g is not None and g["complete"]
                and len(g["keys"])==1 and g["numbers"]=={x[0] for x in p["runners"]}
                and set(g["places"])==set(range(1,n+1))):
            continue
        finish={horse:place for place,horse in g["places"].items()}
        counts=[[0,0,0,0] for _ in BUCKETS]
        for number,bucket in p["runners"]:
            cell=counts[BUCKETS.index(bucket)]
            cell[0]+=1
            for limit in (1,2,3):cell[limit]+=int(finish[number]<=limit)
        snap={k:p[k] for k in COMMON if k!="version"}
        snap.update(version=OUTCOME,observedAt=now.isoformat(),prestartSignature=r["signature"],counts=counts)
        _validate_outcome(snap,p,r["signature"])
        out.append({"snapshot":snap,"signature":_sign(snap,secret,OUTCOME)})
    return {"version":REPORT,"date":day,"status":"reviewed","raceCount":len(originals),
            "observedRaceCount":len(out),"pendingRaceCount":len(originals)-len(out),"receipts":out,
            "sourceReadCount":source_read_count,"additionalProviderReads":0,
            "researchOnly":True,"officialJraVerified":False,"formalScoreReady":False,"actualPurchase":False}


def verify_rotation_outcomes(outcomes,locks,secret,day):
    originals=verify_rotation_locks(locks,secret,day)
    by={(s["track"],s["race"]):(s,r["signature"]) for s,r in zip(originals,locks)}
    if type(outcomes) is not list or not 1<=len(outcomes)<=len(by):
        raise FactorCaptureError("Invalid rotation outcome count")
    seen=set();out=[]
    for row in outcomes:
        if type(row) is not dict or set(row)!={"snapshot","signature"}:
            raise FactorCaptureError("Invalid rotation outcome shape")
        s=row["snapshot"];sig=row["signature"]
        if type(s) is not dict:
            raise FactorCaptureError("Invalid rotation outcome")
        pair=by.get((s.get("track"),s.get("race")))
        if pair is None:
            raise FactorCaptureError("No matching rotation lock")
        coord=_validate_outcome(s,*pair)
        if (coord in seen or type(sig) is not str or not re.fullmatch(r"[a-f0-9]{64}",sig)
                or not hmac.compare_digest(sig,_sign(s,secret,OUTCOME))):
            raise FactorCaptureError("Invalid rotation outcome signature")
        seen.add(coord);out.append(s)
    return out
