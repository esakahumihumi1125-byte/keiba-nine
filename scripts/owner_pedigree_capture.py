"""Owner-private prospective anonymized pedigree cohort collection.

The owner explicitly opted in to local, keyed aliases for horse and parent
identities and aggregated lineage outcome counts. No original name, horse ID,
provider result row, exact finish order, odds, grade, ticket or added read.
The parent names are only provider string matches, not official lineage IDs.
"""
from datetime import datetime, timedelta
import hashlib
import hmac
import re
import unicodedata

from jrdb_coverage import audit_race_coverage
from jrdb_evidence_readiness import HORSE_ID
from owner_factor_observation_receipts import _day, _stamp, JST, TRACKS, FactorCaptureError
from owner_factor_outcome_review import _provider_groups
from owner_draw_weight_study import _going
from owner_body_weight_study import _sign
from owner_pedigree_cohort_study import _distance_band

LOCK="owner-pedigree-anonymous-lock-1"
OUTCOME="owner-pedigree-anonymous-outcome-1"
REPORT="owner-pedigree-anonymous-review-1"
CONTRACT="pedigree-local-cohort-1"
BANDS=("short","middle","long","extended")
GOINGS=("良","稍重","重","不良","未確認")
CONTEXT=("keyTag","track","surface","distanceBand","going","runnerCount")
COMMON=frozenset(("version","contract","date","race",*CONTEXT,"researchOnly",
    "officialJraVerified","lineageIdentityVerified","formalScoreReady","actualPurchase"))
LOCK_FIELDS=COMMON|{"capturedAt","scheduledOffAt","runners"}
OUTCOME_FIELDS=COMMON|{"observedAt","prestartSignature","sireCounts","damsireCounts"}
ALIAS=re.compile(r"[a-f0-9]{32}\Z")


def _alias(secret,role,value):
    if type(secret) is not str or len(secret)<16:
        raise FactorCaptureError("Missing study key")
    key=hmac.new(secret.encode(),b"ARC-RACE/pedigree-anonymous/key/v1",hashlib.sha256).digest()
    return hmac.new(key,(role+"\0"+value).encode(),hashlib.sha256).hexdigest()[:32]


def _name(value):
    if (type(value) is not str or not 1<=len(value)<=128
            or any(unicodedata.category(c).startswith("C") for c in value)):
        raise FactorCaptureError("Missing or invalid parent reference")
    normalized=unicodedata.normalize("NFC",value).strip()
    if (not normalized or normalized.lower() in ("不明","未登録","未確認","なし","unknown","none","null","n/a")
            or not any(c.isalpha() for c in normalized)):
        raise FactorCaptureError("Unknown parent reference")
    return normalized


def _context(s,version):
    if (type(s) is not dict or s.get("version")!=version or s.get("contract")!=CONTRACT
            or s.get("researchOnly") is not True or s.get("officialJraVerified") is not False
            or s.get("lineageIdentityVerified") is not False or s.get("formalScoreReady") is not False
            or s.get("actualPurchase") is not False or s.get("track") not in TRACKS
            or s.get("surface") not in ("芝","ダート") or s.get("distanceBand") not in BANDS
            or s.get("going") not in GOINGS or type(s.get("race")) is not int or not 1<=s["race"]<=12
            or type(s.get("runnerCount")) is not int or not 4<=s["runnerCount"]<=18
            or type(s.get("keyTag")) is not str or not ALIAS.fullmatch(s["keyTag"])):
        raise FactorCaptureError("Invalid pedigree context")
    return _day(s.get("date"))


def _validate_lock(s):
    day=_context(s,LOCK)
    if set(s)!=LOCK_FIELDS:
        raise FactorCaptureError("Invalid pedigree lock fields")
    captured,off=_stamp(s["capturedAt"]),_stamp(s["scheduledOffAt"])
    if (not captured<off or off-captured>timedelta(days=7) or off.astimezone(JST).date()!=day
            or type(s["runners"]) is not list or len(s["runners"])!=s["runnerCount"]):
        raise FactorCaptureError("Invalid pedigree clock or roster")
    last=0;horses=set()
    for r in s["runners"]:
        if (type(r) is not list or len(r)!=4 or type(r[0]) is not int or not last<r[0]<=18
                or any(type(v) is not str or not ALIAS.fullmatch(v) for v in r[1:])
                or r[1] in horses):
            raise FactorCaptureError("Invalid anonymous pedigree roster")
        last=r[0];horses.add(r[1])
    return s["date"],s["track"],s["race"]


def issue_pedigree_locks(programme,entries,report,secret,now):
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
    audit_race_coverage(programme,entries,day)
    programs={(p["track"],p["race"]):p for p in programme}
    drafts={(r["track"],r["race"]):r for r in report["races"]}
    if len(programs)!=len(programme) or len(drafts)!=len(report["races"]) or set(programs)!=set(drafts):
        raise FactorCaptureError("Pedigree race coordinates mismatch")
    tag=_alias(secret,"epoch","v1")
    output=[]
    for coord,p in programs.items():
        r=drafts[coord]
        if not (r.get("status")=="provisional_draft" or (r.get("status")=="hold" and
                r.get("reason") in ("missing_factors","ambiguous_equal_grade_boundary"))):
            continue
        try:
            post=p.get("post_time")
            if (p.get("surface") not in ("芝","ダート") or type(p.get("distance_m")) is not int
                    or not 800<=p["distance_m"]<=4000 or type(post) is not str
                    or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",post) or post!=r.get("postTime")):
                continue
            off=datetime.fromisoformat(target.isoformat()+"T"+post+":00+09:00")
            if now>=off:
                continue
            all_rows=[e for e in entries if e["racekey"]==p["racekey"]]
            if (type(p.get("headcount")) is not int or len(all_rows)!=p["headcount"] or
                    any(e.get("withdrawn_flag") not in ("0","1") for e in all_rows)):
                continue
            active=sorted((e for e in all_rows if e["withdrawn_flag"]=="0"),key=lambda e:e["horse_number"])
            numbers=[int(e["horse_number"]) for e in active]
            if not 4<=len(active)<=18 or sorted(h["number"] for h in r["runners"])!=numbers:
                continue
            runners=[]
            for number,e in zip(numbers,active):
                hid=e.get("horse_id")
                if type(hid) is not str or not HORSE_ID.fullmatch(hid) or hid=="0"*12:
                    raise FactorCaptureError("Missing horse reference")
                runners.append([number,_alias(secret,"horse",hid),
                    _alias(secret,"sire",_name(e.get("sire_name"))),
                    _alias(secret,"damsire",_name(e.get("mare_sire_name")))])
            snap={"version":LOCK,"contract":CONTRACT,"date":day,"track":coord[0],"race":coord[1],
                  "surface":p["surface"],"distanceBand":_distance_band(p["distance_m"]),
                  "going":_going(report,p),"keyTag":tag,"runnerCount":len(runners),
                  "capturedAt":now.isoformat(),"scheduledOffAt":off.isoformat(),"runners":runners,
                  "researchOnly":True,"officialJraVerified":False,"lineageIdentityVerified":False,
                  "formalScoreReady":False,"actualPurchase":False}
            _validate_lock(snap)
            output.append({"snapshot":snap,"signature":_sign(snap,secret,LOCK)})
        except (ValueError,TypeError,KeyError,ArithmeticError):
            continue
    return output


def verify_pedigree_locks(receipts,secret,day):
    _day(day)
    if type(receipts) is not list or not 1<=len(receipts)<=36:
        raise FactorCaptureError("Invalid pedigree lock count")
    seen=set();out=[];tag=_alias(secret,"epoch","v1")
    for r in receipts:
        if type(r) is not dict or set(r)!={"snapshot","signature"}:
            raise FactorCaptureError("Invalid pedigree lock")
        s=r["snapshot"];coord=_validate_lock(s);sig=r["signature"]
        if (coord[0]!=day or coord in seen or s["keyTag"]!=tag or type(sig) is not str
                or not re.fullmatch(r"[a-f0-9]{64}",sig) or not hmac.compare_digest(sig,_sign(s,secret,LOCK))):
            raise FactorCaptureError("Invalid pedigree lock signature")
        seen.add(coord);out.append(s)
    return out


def _validate_outcome(s,p,sig):
    _context(s,OUTCOME)
    if (set(s)!=OUTCOME_FIELDS or any(s[k]!=p[k] for k in ("date","race",*CONTEXT))
            or s["prestartSignature"]!=sig or _stamp(s["observedAt"])<_stamp(p["scheduledOffAt"])):
        raise FactorCaptureError("Pedigree counts not tied to prestart")
    for field,j in (("sireCounts",2),("damsireCounts",3)):
        expected={}
        for r in p["runners"]:expected[r[j]]=expected.get(r[j],0)+1
        counts=s[field]
        if type(counts) is not list or len(counts)!=len(expected):
            raise FactorCaptureError("Invalid lineage group count")
        for ref,c in zip(sorted(expected),counts):
            if (type(c) is not list or len(c)!=4 or c[0]!=ref or any(type(x) is not int for x in c[1:])
                    or c[1]!=expected[ref] or not 0<=c[2]<=c[3]<=c[1]):
                raise FactorCaptureError("Invalid lineage aggregate")
        if [sum(c[i] for c in counts) for i in (1,2,3)]!=[p["runnerCount"],1,3]:
            raise FactorCaptureError("Incomplete lineage result")
    return s["date"],s["track"],s["race"]


def issue_pedigree_outcomes(receipts,rows,secret,day,*,now,source_read_count):
    now=_stamp(now)
    if type(source_read_count) is not int or source_read_count not in (0,1) or (not source_read_count and rows):
        raise FactorCaptureError("Invalid shared result read")
    originals=verify_pedigree_locks(receipts,secret,day);groups=_provider_groups(rows,day)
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
        for field,j in (("sireCounts",2),("damsireCounts",3)):
            grouped={}
            for runner in p["runners"]:
                c=grouped.setdefault(runner[j],[runner[j],0,0,0])
                c[1]+=1;c[2]+=int(finish[runner[0]]==1);c[3]+=int(finish[runner[0]]<=3)
            snap[field]=[grouped[k] for k in sorted(grouped)]
        _validate_outcome(snap,p,r["signature"])
        out.append({"snapshot":snap,"signature":_sign(snap,secret,OUTCOME)})
    return {"version":REPORT,"date":day,"status":"reviewed","raceCount":len(originals),
            "observedRaceCount":len(out),"pendingRaceCount":len(originals)-len(out),
            "receipts":out,"sourceReadCount":source_read_count,"additionalProviderReads":0,
            "researchOnly":True,"officialJraVerified":False,"lineageIdentityVerified":False,
            "formalScoreReady":False,"actualPurchase":False}


def verify_pedigree_outcomes(outcomes,locks,secret,day):
    originals=verify_pedigree_locks(locks,secret,day)
    by={(s["track"],s["race"]):(s,r["signature"]) for s,r in zip(originals,locks)}
    if type(outcomes) is not list or not 1<=len(outcomes)<=len(by):
        raise FactorCaptureError("Invalid lineage outcome count")
    seen=set();out=[]
    for r in outcomes:
        if type(r) is not dict or set(r)!={"snapshot","signature"}:
            raise FactorCaptureError("Invalid outcome shape")
        s=r["snapshot"];sig=r["signature"]
        if type(s) is not dict:
            raise FactorCaptureError("Invalid outcome")
        pair=by.get((s.get("track"),s.get("race")))
        if pair is None:
            raise FactorCaptureError("No matching pedigree lock")
        coord=_validate_outcome(s,*pair)
        if (coord in seen or type(sig) is not str or not re.fullmatch(r"[a-f0-9]{64}",sig)
                or not hmac.compare_digest(sig,_sign(s,secret,OUTCOME))):
            raise FactorCaptureError("Invalid pedigree outcome signature")
        seen.add(coord);out.append(s)
    return out
