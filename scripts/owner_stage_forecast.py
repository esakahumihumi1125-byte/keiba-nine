"""Private stage projections from already received JRDB mail.

Early names are derived from the explicit pre-evaluation marks; final marks
come from the mini mail's total/paddock columns. An optional same-edition
HOT candidate-only percentile may accompany them. No raw scores or odds retained.
"""
import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from owner_mail_bridge import (BridgeUnavailable, bridge_enabled, BRIDGE_URL,
    BRIDGE_TOKEN, TRACKS, _check_preday_window, validate_preday_mail_calendar,
    PREDAY_CALENDAR_SCHEMA)

SCHEMA="arc-owner-stage-forecast-v1"
PREFIX="KEIBA_OWNER_STAGE_FORECAST_"
JST=ZoneInfo("Asia/Tokyo")
CLOCK=re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d")
STAMP=re.compile(r"20\d{2}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z")
NAME=re.compile(r"[ァ-ヶー・]{1,24}")

def configured(settings):
    return (settings.get("KEIBA_RENDER_PRIVATE_ONLY")=="1"
        and settings.get("KEIBA_RENDER_PREVIEW_ONLY")!="1"
        and settings.get("GITHUB_ACTIONS")!="true"
        and (bridge_enabled(settings) or any(isinstance(k,str) and re.fullmatch(PREFIX+r"20\d{6}",k) for k in settings)))

def _formation(lead, nxt, third, support):
    first=[lead,nxt]
    second=[lead,nxt,third]+support
    last=second[:]
    def count():
        return sum(len({a,b,c})==3 for a in first for b in second for c in last)
    if count()>48:second=second[:3]
    if count()>48:first=first[:1]
    points=count()
    if not 1<=points<=48:raise BridgeUnavailable("Stage points")
    return {"first":first,"second":second,"third":last,"points":points}

def _final_index(r, values, received, off, selected, local):
    """Validate optional candidate-only rank projection independently.
    Bad optional input cannot remove the verified mini formation.
    """
    p=r.get("finalIndex")
    if (type(p) is not dict or set(p)!={"method","field","receivedAt","horses"}
        or p["method"]!="final-total-midrank-percentile-v1"
        or type(p["field"]) is not int or not 3<=p["field"]<=18
        or any(n>p["field"] for n in values+r["paddock"])
        or type(p["receivedAt"]) is not str or not STAMP.fullmatch(p["receivedAt"])
        or type(p["horses"]) is not list or len(p["horses"])!=len(values)):
        return None
    try:
        stamp=datetime.fromisoformat(p["receivedAt"].replace("Z","+00:00")).astimezone(JST)
    except ValueError:
        return None
    if (stamp.date()!=selected or stamp>local or not 2<=(off-stamp).total_seconds()/60<=30
        or abs((stamp-received).total_seconds())>120):
        return None
    for n,h in zip(sorted(values),p["horses"]):
        if (type(h) is not dict or set(h)!={"number","index"} or type(h["number"]) is not int
            or h["number"]!=n or type(h["index"]) is not int or not 0<=h["index"]<=100):
            return None
    return {"method":p["method"],"field":p["field"],"receivedAt":p["receivedAt"],
            "horses":[dict(h) for h in p["horses"]]}

def validate_stage_feed(raw,day,*,now):
    selected=_check_preday_window(day,now,max_lead=3)
    if (type(raw) is not dict or set(raw)!={"ok","schema","date","early","final"}
        or raw["ok"] is not True or raw["schema"]!=SCHEMA or raw["date"]!=day
        or any(not isinstance(raw[k],list) or len(raw[k])>36 for k in ("early","final"))):
        raise BridgeUnavailable("Invalid stage feed")
    early=[];final=[];seen=set();basic=[]
    local=now.astimezone(JST)
    for r in raw["early"]:
        if (type(r) is not dict or set(r)!={"track","race","time","field","receivedAt","lead","next","third","support"}
            or not isinstance(r["support"],list) or len(r["support"])>15
            or type(r["field"]) is not int):
            raise BridgeUnavailable("Early record")
        values=[r["lead"],r["next"],r["third"]]+r["support"]
        if (any(not isinstance(n,str) or not NAME.fullmatch(n) for n in values)
            or len(set(values))!=len(values) or len(values)>r["field"]
            or r["support"]!=sorted(r["support"])):
            raise BridgeUnavailable("Early candidates")
        basic.append({k:r[k] for k in ("track","race","time","field","receivedAt")})
        early.append({**basic[-1],"formation":_formation(*values[:3],values[3:])})
    validate_preday_mail_calendar({"ok":True,"schema":PREDAY_CALENDAR_SCHEMA,
        "date":day,"races":basic},day,now=now,lead_days=(1,2,3))
    for r in raw["final"]:
        base={"track","race","time","receivedAt","lead","next","third","support","paddock"}
        if (type(r) is not dict or set(r) not in (base,base|{"finalIndex"})
            or r["track"] not in TRACKS or type(r["race"]) is not int or not 1<=r["race"]<=12
            or not isinstance(r["time"],str) or not CLOCK.fullmatch(r["time"])
            or not isinstance(r["receivedAt"],str) or not STAMP.fullmatch(r["receivedAt"])
            or not isinstance(r["support"],list) or len(r["support"])>15
            or not isinstance(r["paddock"],list) or len(r["paddock"])!=3):
            raise BridgeUnavailable("Final record")
        key=(r["track"],r["race"])
        if key in seen:raise BridgeUnavailable("Duplicate final")
        seen.add(key)
        values=[r["lead"],r["next"],r["third"]]+r["support"]
        if (any(type(n) is not int or not 1<=n<=18 for n in values+r["paddock"])
            or len(set(values))!=len(values) or len(set(r["paddock"]))!=3
            or r["support"]!=sorted(r["support"])):
            raise BridgeUnavailable("Final candidates")
        try:
            received=datetime.fromisoformat(r["receivedAt"].replace("Z","+00:00")).astimezone(JST)
            off=datetime.fromisoformat(day+"T"+r["time"]+":00+09:00")
        except ValueError:raise BridgeUnavailable("Final timestamp") from None
        if (received.date()!=selected or received>local or not 2<=(off-received).total_seconds()/60<=30):
            raise BridgeUnavailable("Final timestamp")
        if local<off:
            item={"track":r["track"],"race":r["race"],"time":r["time"],
                "receivedAt":r["receivedAt"],"observedAt":received.strftime("%H:%M"),
                "paddock":r["paddock"][:],"formation":_formation(*values[:3],values[3:])}
            index=_final_index(r,values,received,off,selected,local)
            if index is not None:
                item["finalIndex"]=index
            final.append(item)
    if len({r["track"] for r in early+final})>3:raise BridgeUnavailable("Too many venues")
    return {"schema":SCHEMA,"date":day,"early":early,"final":final,
       "earlyCount":len(early),"finalCount":len(final),"referenceOnly":True,
       "formalScoreReady":False,"officialJraVerified":False,"actualPurchase":False,
       "existingReceiptsChanged":False,"newJrdbApiRequests":0}

def _archived_final_report(settings, day, *, now, opener):
    """Read already sealed pre-off final editions via the same private GAS bridge.
    An unavailable archive must not prevent the original live mail route.
    Never reconstruct a missing receipt or expose it after the scheduled off.
    """
    from owner_mail_reference_review import validate_archive_reply, MailReferenceUnavailable
    req=Request(settings[BRIDGE_URL],data=json.dumps({"action":"archive_read","token":settings[BRIDGE_TOKEN],
        "kind":"referenceFinal","date":day}).encode("utf-8"),
        headers={"Content-Type":"text/plain; charset=utf-8","Accept":"application/json"},method="POST")
    try:
        with opener(req,timeout=8) as resp:
            raw=resp.read(250001)
        if len(raw)>250000:raise BridgeUnavailable("Oversize final archive")
        doc=json.loads(raw.decode("utf-8"))
        checked=validate_archive_reply(doc,"final",day,now=now)
        current={(r["track"],r["race"]):r for r in checked if now<r["off"]}
        final=[]
        for receipt in doc["receipts"]:
            s=receipt["snapshot"]
            item=current.get((s["track"],s["race"]))
            if item is None:continue
            r={"track":s["track"],"race":s["race"],"time":item["off"].strftime("%H:%M"),
               "receivedAt":s["receivedAt"],"observedAt":datetime.fromisoformat(
                   s["receivedAt"].replace("Z","+00:00")).astimezone(JST).strftime("%H:%M"),
               "paddock":s["paddock"][:],"formation":s["formation"]}
            if "index" in s:r["finalIndex"]={**s["index"],"field":s["field"]}
            final.append(r)
        return final
    except (MailReferenceUnavailable,BridgeUnavailable,ValueError,TypeError,KeyError,
            UnicodeError,HTTPError,URLError,OSError):
        return None

def _can_use_archive_without_live_mail(stored, archived, day, now):
    """Only skip the live scan if all known imminent early races are covered.

    The early feed is a reference, NOT an official day schedule. A single
    archived race is not evidence that other races have no new final mail.
    Use a maximum 30-minute window, consistent with validate_stage_feed.
    """
    if not archived or not all("finalIndex" in r for r in archived):
        return False
    expected = set()
    for r in stored["early"]:
        off = datetime.fromisoformat(day + "T" + r["time"] + ":00+09:00")
        if 0 < (off - now).total_seconds() <= 30 * 60:
            expected.add((r["track"], r["race"], r["time"]))
    captured = {(r["track"], r["race"], r["time"]) for r in archived}
    # Equality also rejects stale scheduled times and unexpected coordinates.
    return bool(expected) and expected == captured


def _with_archived_final(report, archived):
    """Keep valid first captures; withhold a conflicting current off time.

    The old fixed receipt stays intact. Never display its old scheduled time
    as a current final when a newly received edition reports a different one.
    No ticket recalculation or storage mutation.
    """
    if not archived:
        return report
    final = {(r["track"], r["race"]): r for r in report["final"]}
    for r in archived:
        key = (r["track"], r["race"])
        live = final.get(key)
        if live is not None and live["time"] != r["time"]:
            del final[key]
            continue
        final[key] = r
    if len(final) > 36 or len({r["track"] for r in list(final.values()) + report["early"]}) > 3:
        # Preserve the previously validated live report rather than merge
        # unrelated/oversized material.
        return report
    return {**report, "final": list(final.values()), "finalCount": len(final)}


def fetch_stage_forecasts(settings,day,*,now,opener=urlopen):
    selected=_check_preday_window(day,now,max_lead=3)
    if not configured(settings):return None
    stored=None
    key=PREFIX+selected.strftime("%Y%m%d")
    if key in settings:
        try:
            val=settings[key]
            if not isinstance(val,str) or len(val.encode("utf-8"))>40000:raise ValueError()
            obj=json.loads(val)
            if obj.get("final")!=[]:raise ValueError()
            stored=validate_stage_feed(obj,day,now=now)
        except (BridgeUnavailable,ValueError,TypeError,AttributeError,UnicodeError):pass
    if bridge_enabled(settings):
        archived=None
        # When the day has a validated early fallback, the already recorded
        # final archive avoids waiting for an expensive live Gmail scan.
        if selected==now.astimezone(JST).date() and stored is not None:
            archived=_archived_final_report(settings,day,now=now,opener=opener)
            if _can_use_archive_without_live_mail(stored, archived, day, now):
                return _with_archived_final(stored,archived)
        req=Request(settings[BRIDGE_URL],data=json.dumps({"action":"stage_forecasts","token":settings[BRIDGE_TOKEN],"date":day}).encode("utf-8"),
          headers={"Content-Type":"text/plain; charset=utf-8","Accept":"application/json"},method="POST")
        try:
            with opener(req,timeout=5) as resp:raw=resp.read(40001)
            if len(raw)>40000:raise BridgeUnavailable("Oversize stage")
            report=validate_stage_feed(json.loads(raw.decode("utf-8")),day,now=now)
            if selected==now.astimezone(JST).date() and not report["final"]:
                if archived is None:archived=_archived_final_report(settings,day,now=now,opener=opener)
            return _with_archived_final(report,archived)
        except (BridgeUnavailable,ValueError,TypeError,UnicodeError,HTTPError,URLError,OSError):
            if selected==now.astimezone(JST).date() and archived is None:
                archived=_archived_final_report(settings,day,now=now,opener=opener)
            if archived:
                base=stored or validate_stage_feed({"ok":True,"schema":SCHEMA,"date":day,"early":[],"final":[]},day,now=now)
                return _with_archived_final(base,archived)
            if stored is None:raise BridgeUnavailable("Stage mail unavailable") from None
    return stored

