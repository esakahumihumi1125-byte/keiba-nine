"""Prospective relative paddock-index research using existing /tpd and /tse reads.

No raw index, horse id, odds, provided marks, grades or official result leave
server memory. Bands represent relative numeric value, not fitness or betting
advice. Exact active roster and final server clock are mandatory.
"""
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
import hmac
import re

from jrdb_prestart_body import audit_prestart_body
from owner_body_weight_study import _sign, _exact_active_rows
from owner_factor_observation_receipts import _day, _stamp, JST, TRACKS, FactorCaptureError
from owner_factor_outcome_review import _provider_groups

LOCK="owner-paddock-cohort-lock-1"
OUTCOME="owner-paddock-cohort-outcome-1"
REPORT="owner-paddock-cohort-review-1"
CONTRACT="paddock-relative-study-1"
BANDS=("lower","middle","upper")
CONTEXT=("track","surface","distanceM","turn","runnerCount")
COMMON=frozenset(("version","contract","date","race",*CONTEXT,
    "researchOnly","officialJraVerified","sourceTimestampVerified","formalScoreReady","actualPurchase"))
LOCK_FIELDS=COMMON|{"capturedAt","scheduledOffAt","runners"}
OUTCOME_FIELDS=COMMON|{"observedAt","prestartSignature","counts"}


def _context(s,version):
    if (type(s) is not dict or s.get("version")!=version or s.get("contract")!=CONTRACT
            or s.get("researchOnly") is not True or s.get("officialJraVerified") is not False
            or s.get("sourceTimestampVerified") is not False or s.get("formalScoreReady") is not False
            or s.get("actualPurchase") is not False or s.get("track") not in TRACKS
            or s.get("surface") not in ("芝","ダート") or s.get("turn") not in ("右","左","直線")
            or type(s.get("distanceM")) is not int or not 800<=s["distanceM"]<=3600
            or type(s.get("race")) is not int or not 1<=s["race"]<=12
            or type(s.get("runnerCount")) is not int or not 4<=s["runnerCount"]<=18):
        raise FactorCaptureError("Invalid paddock context")
    return _day(s.get("date"))


def _validate_lock(s):
    day=_context(s,LOCK)
    if set(s)!=LOCK_FIELDS:
        raise FactorCaptureError("Invalid paddock lock fields")
    captured,off=_stamp(s["capturedAt"]),_stamp(s["scheduledOffAt"])
    if (not captured<off or off-captured>timedelta(days=1)
            or captured.astimezone(JST).date()!=day or off.astimezone(JST).date()!=day
            or type(s["runners"]) is not list or len(s["runners"])!=s["runnerCount"]):
        raise FactorCaptureError("Invalid paddock clock/roster")
    last=0
    for r in s["runners"]:
        if (type(r) is not list or len(r)!=2 or type(r[0]) is not int
                or not last<r[0]<=18 or r[1] not in BANDS):
            raise FactorCaptureError("Invalid paddock band")
        last=r[0]
    if len({r[1] for r in s["runners"]})<2:
        raise FactorCaptureError("No informative paddock grouping")
    return s["date"],s["track"],s["race"]


def _index(value):
    # Conservative parse, not a claim about provider scale or fitness.
    # Null/blank, zero (unverified missing convention), signed/nondecimal,
    # nonfinite, and implausibly long/big values stay out of the study.
    if type(value) not in (int,float,str) or not re.fullmatch(r"[0-9]{1,4}(?:\.[0-9]{1,4})?",str(value)):
        raise FactorCaptureError("Non-numeric paddock value")
    try:
        n=Decimal(str(value))
    except InvalidOperation:
        raise FactorCaptureError("Invalid paddock index") from None
    if not 0<n<=1000:
        raise FactorCaptureError("Unconfirmed paddock numeric value")
    return n


def _bands(active):
    values=[(n,_index(raw.get("paddock_index"))) for n,raw in active]
    all_values=[v for _,v in values]
    # Midrank in empirical cumulative distribution: ties never split.
    # Strict outer thirds; boundary midranks remain middle.
    n=len(values); output=[]
    for horse,value in values:
        rank2=2*sum(v<value for v in all_values)+sum(v==value for v in all_values)
        band="lower" if 3*rank2<2*n else "upper" if 3*rank2>4*n else "middle"
        output.append([horse,band])
    return output


def issue_paddock_locks(programme,entries,prestart,day,secret,now):
    now=_stamp(now);target=_day(day)
    if now.astimezone(JST).date()!=target:
        return []
    audit=audit_prestart_body(programme,entries,prestart,day)
    if audit["raceCount"]>36:
        raise FactorCaptureError("Paddock research race limit")
    output=[]
    for p in programme:
        try:
            post=p.get("post_time")
            if (p.get("surface") not in ("芝","ダート") or p.get("turn") not in ("右","左","直線")
                    or type(p.get("distance_m")) is not int or not 800<=p["distance_m"]<=3600
                    or type(post) is not str or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",post)):
                continue
            off=datetime.fromisoformat(target.isoformat()+"T"+post+":00+09:00")
            if now>=off:
                continue
            e=[r for r in entries if r["racekey"]==p["racekey"]]
            raw=[r for r in prestart if r["racekey"]==p["racekey"]]
            if type(p.get("headcount")) is not int or p["headcount"]!=len(e):
                continue
            runners=_bands(_exact_active_rows(e,raw))
            snap={"version":LOCK,"contract":CONTRACT,"date":day,"track":p["track"],"race":p["race"],
                  "surface":p["surface"],"turn":p["turn"],"distanceM":p["distance_m"],
                  "runnerCount":len(runners),"capturedAt":now.isoformat(),"scheduledOffAt":off.isoformat(),
                  "runners":runners,"researchOnly":True,"officialJraVerified":False,
                  "sourceTimestampVerified":False,"formalScoreReady":False,"actualPurchase":False}
            _validate_lock(snap)
            output.append({"snapshot":snap,"signature":_sign(snap,secret,LOCK)})
        except (ValueError,TypeError,KeyError,ArithmeticError):
            continue
    return output


def verify_paddock_locks(receipts,secret,day):
    _day(day)
    if type(receipts) is not list or not 1<=len(receipts)<=36:
        raise FactorCaptureError("Invalid paddock lock count")
    seen=set();out=[]
    for r in receipts:
        if type(r) is not dict or set(r)!={"snapshot","signature"}:
            raise FactorCaptureError("Invalid lock")
        s=r["snapshot"];coord=_validate_lock(s);sig=r["signature"]
        if (coord[0]!=day or coord in seen or type(sig) is not str
                or not re.fullmatch(r"[a-f0-9]{64}",sig)
                or not hmac.compare_digest(sig,_sign(s,secret,LOCK))):
            raise FactorCaptureError("Invalid paddock lock signature")
        seen.add(coord);out.append(s)
    return out


def _validate_outcome(s,p,sig):
    _context(s,OUTCOME)
    if (set(s)!=OUTCOME_FIELDS or any(s[k]!=p[k] for k in ("date","race",*CONTEXT))
            or s["prestartSignature"]!=sig or _stamp(s["observedAt"])<_stamp(p["scheduledOffAt"])):
        raise FactorCaptureError("Paddock result not tied to prestart")
    counts=s["counts"]
    if type(counts) is not list or len(counts)!=len(BANDS):
        raise FactorCaptureError("Invalid paddock counts")
    for band,c in zip(BANDS,counts):
        n=sum(r[1]==band for r in p["runners"])
        if (type(c) is not list or len(c)!=4 or any(type(x) is not int for x in c)
                or c[0]!=n or not 0<=c[1]<=c[2]<=c[3]<=n):
            raise FactorCaptureError("Invalid paddock band result")
    if [sum(c[i] for c in counts) for i in range(4)]!=[p["runnerCount"],1,2,3]:
        raise FactorCaptureError("Incomplete result")
    return s["date"],s["track"],s["race"]


def issue_paddock_outcomes(receipts,rows,secret,day,*,now,source_read_count):
    now=_stamp(now)
    if type(source_read_count) is not int or source_read_count not in (0,1) or (not source_read_count and rows):
        raise FactorCaptureError("Invalid shared result read")
    originals=verify_paddock_locks(receipts,secret,day);groups=_provider_groups(rows,day)
    out=[]
    for p,r in zip(originals,receipts):
        g=groups.get((p["track"],p["race"]));n=p["runnerCount"]
        if not (now>=_stamp(p["scheduledOffAt"]) and g is not None and g["complete"]
                and len(g["keys"])==1 and g["numbers"]=={x[0] for x in p["runners"]}
                and set(g["places"])==set(range(1,n+1))):
            continue
        finish={horse:place for place,horse in g["places"].items()}
        snap={k:p[k] for k in COMMON if k!="version"}
        snap.update(version=OUTCOME,observedAt=now.isoformat(),prestartSignature=r["signature"])
        counts=[[0,0,0,0] for _ in BANDS]
        for horse,band in p["runners"]:
            c=counts[BANDS.index(band)];c[0]+=1
            for limit in (1,2,3):c[limit]+=int(finish[horse]<=limit)
        snap["counts"]=counts
        _validate_outcome(snap,p,r["signature"])
        out.append({"snapshot":snap,"signature":_sign(snap,secret,OUTCOME)})
    return {"version":REPORT,"date":day,"status":"reviewed","raceCount":len(originals),
            "observedRaceCount":len(out),"pendingRaceCount":len(originals)-len(out),
            "receipts":out,"sourceReadCount":source_read_count,"additionalProviderReads":0,
            "researchOnly":True,"officialJraVerified":False,"sourceTimestampVerified":False,
            "formalScoreReady":False,"actualPurchase":False}


def verify_paddock_outcomes(outcomes,locks,secret,day):
    originals=verify_paddock_locks(locks,secret,day)
    by={(s["track"],s["race"]):(s,r["signature"]) for s,r in zip(originals,locks)}
    if type(outcomes) is not list or not 1<=len(outcomes)<=len(by):
        raise FactorCaptureError("Invalid outcome count")
    seen=set();out=[]
    for r in outcomes:
        if type(r) is not dict or set(r)!={"snapshot","signature"}:
            raise FactorCaptureError("Invalid outcome shape")
        s=r["snapshot"];sig=r["signature"]
        if type(s) is not dict:
            raise FactorCaptureError("Invalid outcome")
        pair=by.get((s.get("track"),s.get("race")))
        if pair is None:
            raise FactorCaptureError("No matching paddock lock")
        coord=_validate_outcome(s,*pair)
        if (coord in seen or type(sig) is not str or not re.fullmatch(r"[a-f0-9]{64}",sig)
                or not hmac.compare_digest(sig,_sign(s,secret,OUTCOME))):
            raise FactorCaptureError("Paddock outcome signature mismatch")
        seen.add(coord);out.append(s)
    return out
