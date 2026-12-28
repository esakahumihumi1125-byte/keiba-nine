"""Owner-private prospective horse-body-weight research, no formal grades.

Uses the already fetched /tra, /tky and /tpd response at the final server
clock. Only coarse measured-weight and previous-run-change bands leave
memory. No raw weight, delta, source row, names, odds, paddock index,
new provider request, ticket creation or official JRA claim.
"""
from datetime import datetime, timedelta
import hashlib
import hmac
import json
import re

from jrdb_prestart_body import audit_prestart_body
from owner_factor_observation_receipts import _day, _stamp, JST, TRACKS, FactorCaptureError
from owner_factor_outcome_review import _provider_groups

LOCK = "owner-body-cohort-lock-1"
OUTCOME = "owner-body-cohort-outcome-1"
REPORT = "owner-body-cohort-review-1"
CONTRACT = "body-change-study-1"
BODY_BANDS = ("under400","400to449","450to499","500plus")
CHANGE_BANDS = ("minus10plus","minus2to9","near_zero","plus2to9","plus10plus","unknown")
CONTEXT = ("track","surface","distanceM","turn","runnerCount")
COMMON = frozenset(("version","contract","date","race",*CONTEXT,
    "researchOnly","officialJraVerified","sourceTimestampVerified","formalScoreReady","actualPurchase"))
LOCK_FIELDS = COMMON | {"capturedAt","scheduledOffAt","runners"}
OUTCOME_FIELDS = COMMON | {"observedAt","prestartSignature","bodyCounts","changeCounts"}


def _sign(s,secret,version):
    if type(secret) is not str or len(secret)<16:
        raise FactorCaptureError("Missing study key")
    key=hmac.new(secret.encode(),("ARC-RACE/"+version).encode(),hashlib.sha256).digest()
    raw=json.dumps(s,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()
    return hmac.new(key,raw,hashlib.sha256).hexdigest()


def _context(s,version):
    if (type(s) is not dict or s.get("version")!=version or s.get("contract")!=CONTRACT
            or s.get("researchOnly") is not True or s.get("officialJraVerified") is not False
            or s.get("sourceTimestampVerified") is not False or s.get("formalScoreReady") is not False
            or s.get("actualPurchase") is not False or s.get("track") not in TRACKS
            or s.get("surface") not in ("芝","ダート") or s.get("turn") not in ("右","左","直線")
            or type(s.get("distanceM")) is not int or not 800<=s["distanceM"]<=3600
            or type(s.get("race")) is not int or not 1<=s["race"]<=12
            or type(s.get("runnerCount")) is not int or not 4<=s["runnerCount"]<=18):
        raise FactorCaptureError("Invalid body study context")
    return _day(s.get("date"))


def _validate_lock(s):
    day=_context(s,LOCK)
    if set(s)!=LOCK_FIELDS:
        raise FactorCaptureError("Invalid body lock fields")
    captured,off=_stamp(s["capturedAt"]),_stamp(s["scheduledOffAt"])
    if (not captured<off or off-captured>timedelta(days=1)
            or captured.astimezone(JST).date()!=day or off.astimezone(JST).date()!=day
            or type(s["runners"]) is not list or len(s["runners"])!=s["runnerCount"]):
        raise FactorCaptureError("Invalid body lock time/roster")
    last=0
    for r in s["runners"]:
        if (type(r) is not list or len(r)!=3 or type(r[0]) is not int or not last<r[0]<=18
                or r[1] not in BODY_BANDS or r[2] not in CHANGE_BANDS):
            raise FactorCaptureError("Invalid body band")
        last=r[0]
    if all(r[2]=="unknown" for r in s["runners"]):
        raise FactorCaptureError("No previous-run comparison evidence")
    return s["date"],s["track"],s["race"]


def _measured_band(weight,change):
    # Bounds are conservative source-quality guardrails, not fitness cutoffs.
    if type(weight) is not int or not 250<=weight<=650:
        raise FactorCaptureError("Missing or unsupported measured weight")
    body=("under400" if weight<400 else "400to449" if weight<450
          else "450to499" if weight<500 else "500plus")
    if change is None:
        return body,"unknown"
    if type(change) is not int or not -100<=change<=100 or not 250<=weight-change<=650:
        raise FactorCaptureError("Implausible previous measurement")
    band=("minus10plus" if change<=-10 else "minus2to9" if change<=-2 else
          "near_zero" if change<=1 else "plus2to9" if change<=9 else "plus10plus")
    return body,band


def _exact_active_rows(entries,prestart):
    # The legacy presence audit may join by one identifier. For a frozen
    # study every supplied nonempty identifier must independently resolve.
    if any(e.get("withdrawn_flag") not in ("0","1") for e in entries):
        raise FactorCaptureError("Unknown entry withdrawal state")
    by_number={e["horse_number"]:e for e in entries}
    by_id={e["horse_id"]:e for e in entries if e.get("horse_id") not in (None,"")}
    if len(by_number)!=len(entries) or len(by_id)!=sum(e.get("horse_id") not in (None,"") for e in entries):
        raise FactorCaptureError("Ambiguous body roster")
    matched={}
    for raw in prestart:
        n,hid=raw.get("horse_number"),raw.get("horse_id")
        a=by_number.get(n) if n not in (None,"") else None
        b=by_id.get(hid) if hid not in (None,"") else None
        if ((n not in (None,"") and a is None) or (hid not in (None,"") and b is None)
                or (a is not None and b is not None and a is not b)):
            raise FactorCaptureError("Body identity conflict")
        e=a if a is not None else b
        if e is None or e["horse_number"] in matched:
            raise FactorCaptureError("Missing or duplicate identity")
        if raw.get("withdrawn_flag") not in (None,"","0","1"):
            raise FactorCaptureError("Unknown withdrawal report")
        if raw.get("withdrawn_flag") in ("0","1") and raw["withdrawn_flag"]!=e["withdrawn_flag"]:
            raise FactorCaptureError("Withdrawal source disagreement")
        matched[e["horse_number"]]=raw
    active=sorted((e["horse_number"] for e in entries if e["withdrawn_flag"]=="0"))
    if not 4<=len(active)<=18 or any(n not in matched for n in active):
        raise FactorCaptureError("Incomplete active body roster")
    return [(int(n),matched[n]) for n in active]


def _exact_active_pairs(entries,prestart):
    result=[]
    for n,raw in _exact_active_rows(entries,prestart):
        body,change=_measured_band(raw.get("horse_weight"),raw.get("weight_cycling"))
        result.append([n,body,change])
    return result


def issue_body_locks(programme,entries,prestart,day,secret,now):
    now=_stamp(now); target=_day(day)
    if now.astimezone(JST).date()!=target:
        return []
    audit=audit_prestart_body(programme,entries,prestart,day)
    if audit["raceCount"]>36:
        raise FactorCaptureError("Body research race limit")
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
            runners=_exact_active_pairs(e,raw)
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


def verify_body_locks(receipts,secret,day):
    _day(day)
    if type(receipts) is not list or not 1<=len(receipts)<=36:
        raise FactorCaptureError("Invalid body lock count")
    seen=set();out=[]
    for r in receipts:
        if type(r) is not dict or set(r)!={"snapshot","signature"}:
            raise FactorCaptureError("Invalid lock")
        s=r["snapshot"];coord=_validate_lock(s);sig=r["signature"]
        if (coord[0]!=day or coord in seen or type(sig) is not str
                or not re.fullmatch(r"[a-f0-9]{64}",sig)
                or not hmac.compare_digest(sig,_sign(s,secret,LOCK))):
            raise FactorCaptureError("Invalid body lock signature")
        seen.add(coord);out.append(s)
    return out


def _validate_outcome(s,p,sig):
    _context(s,OUTCOME)
    if (set(s)!=OUTCOME_FIELDS or any(s[k]!=p[k] for k in ("date","race",*CONTEXT))
            or s["prestartSignature"]!=sig or _stamp(s["observedAt"])<_stamp(p["scheduledOffAt"])):
        raise FactorCaptureError("Body results not tied to prestart")
    for field,index,bands in (("bodyCounts",1,BODY_BANDS),("changeCounts",2,CHANGE_BANDS)):
        counts=s[field]
        if type(counts) is not list or len(counts)!=len(bands):
            raise FactorCaptureError("Invalid body group counts")
        for band,c in zip(bands,counts):
            n=sum(r[index]==band for r in p["runners"])
            if (type(c) is not list or len(c)!=4 or any(type(x) is not int for x in c)
                    or c[0]!=n or not 0<=c[1]<=c[2]<=c[3]<=n):
                raise FactorCaptureError("Invalid band result")
        if [sum(c[i] for c in counts) for i in range(4)]!=[p["runnerCount"],1,2,3]:
            raise FactorCaptureError("Incomplete result")
    return s["date"],s["track"],s["race"]


def issue_body_outcomes(receipts,rows,secret,day,*,now,source_read_count):
    now=_stamp(now)
    if type(source_read_count) is not int or source_read_count not in (0,1) or (not source_read_count and rows):
        raise FactorCaptureError("Invalid shared result read")
    originals=verify_body_locks(receipts,secret,day);groups=_provider_groups(rows,day)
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
        for field,index,bands in (("bodyCounts",1,BODY_BANDS),("changeCounts",2,CHANGE_BANDS)):
            counts=[[0,0,0,0] for _ in bands]
            for horse in p["runners"]:
                c=counts[bands.index(horse[index])];c[0]+=1
                for limit in (1,2,3):c[limit]+=int(finish[horse[0]]<=limit)
            snap[field]=counts
        _validate_outcome(snap,p,r["signature"])
        out.append({"snapshot":snap,"signature":_sign(snap,secret,OUTCOME)})
    return {"version":REPORT,"date":day,"status":"reviewed","raceCount":len(originals),
            "observedRaceCount":len(out),"pendingRaceCount":len(originals)-len(out),
            "receipts":out,"sourceReadCount":source_read_count,"additionalProviderReads":0,
            "researchOnly":True,"officialJraVerified":False,"sourceTimestampVerified":False,
            "formalScoreReady":False,"actualPurchase":False}


def verify_body_outcomes(outcomes,locks,secret,day):
    originals=verify_body_locks(locks,secret,day)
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
            raise FactorCaptureError("No matching body lock")
        coord=_validate_outcome(s,*pair)
        if (coord in seen or type(sig) is not str or not re.fullmatch(r"[a-f0-9]{64}",sig)
                or not hmac.compare_digest(sig,_sign(s,secret,OUTCOME))):
            raise FactorCaptureError("Body outcome signature mismatch")
        seen.add(coord);out.append(s)
    return out
