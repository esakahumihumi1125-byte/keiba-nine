"""Freeze per-runner experimental factor observations before provisional off.

Only grades and derived contribution units from the existing server-side
research pipeline are retained. Missing slots remain missing. No licensed
source rows, formal score, final result, purchase, provider read or archive
mutation. The new HMAC domain is deliberately separate from ticket receipts.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import re
import unicodedata

from evaluation_policy import OWNER_FORMAL_FACTORS, OWNER_FORMAL_POLICY_VERSION
from jrdb_coverage import CoverageError
from owner_seven_factor_coverage import (
    seven_factor_research_coverage, CORE, OPTIONAL, MISSING_MODEL, GRADES,
)

VERSION = "owner-factor-observation-lock-1"  # original immutable receipt
CLASS_VERSION = "owner-factor-observation-lock-2"
DOMAIN = b"ARC-RACE/owner-factor-observation/v1"
CLASS_DOMAIN = b"ARC-RACE/owner-factor-observation/v2"
RACE_CLASSES = ("新馬", "未勝利", "1勝クラス", "2勝クラス", "3勝クラス", "オープン", "L", "G3", "G2", "G1")
JST = timezone(timedelta(hours=9))
FACTORS = tuple(OWNER_FORMAL_FACTORS)
WEIGHTS = OWNER_FORMAL_FACTORS
TRACKS = frozenset(("札幌","函館","福島","新潟","東京","中山","中京","京都","阪神","小倉"))
FIELDS = frozenset(("version","policyVersion","date","track","race","capturedAt",
    "scheduledOffAt","sourceKind","status","factorKeys","runnerCount","horses",
    "researchOnly","formalScoreReady","officialJraVerified","actualPurchase"))
MAX_RACES = 36


class FactorCaptureError(ValueError):
    pass


def _day(value):
    if type(value) is not str or not re.fullmatch(r"20\d{6}", value):
        raise FactorCaptureError("Invalid target day")
    try:
        return datetime.strptime(value, "%Y%m%d").date()
    except ValueError:
        raise FactorCaptureError("Invalid calendar day") from None


def _stamp(value):
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            raise FactorCaptureError("Invalid timestamp") from None
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise FactorCaptureError("Server clock must be zoned")
    return value.astimezone(timezone.utc)


def _sign(snapshot, secret):
    if not isinstance(secret, str) or len(secret) < 16:
        raise FactorCaptureError("Signing key unavailable")
    domain = CLASS_DOMAIN if type(snapshot) is dict and snapshot.get("version") == CLASS_VERSION else DOMAIN
    key = hmac.new(secret.encode("utf-8"), domain, hashlib.sha256).digest()
    raw = json.dumps(snapshot, sort_keys=True, ensure_ascii=False,
                     allow_nan=False, separators=(",", ":")).encode()
    return hmac.new(key, raw, hashlib.sha256).hexdigest()


def _validate(s):
    if type(s) is not dict or s.get("version") not in (VERSION, CLASS_VERSION):
        raise FactorCaptureError("Unexpected observation version")
    class_capture = s["version"] == CLASS_VERSION
    if (set(s) != FIELDS | ({"raceClass"} if class_capture else set())
            or (class_capture and s["raceClass"] not in RACE_CLASSES)
            or s["policyVersion"] != OWNER_FORMAL_POLICY_VERSION
            or s["factorKeys"] != list(FACTORS)
            or s["sourceKind"] != "same-request-seven-factor-research"
            or s["status"] not in ("partial","partial_held")
            or s["researchOnly"] is not True or s["formalScoreReady"] is not False
            or s["officialJraVerified"] is not False or s["actualPurchase"] is not False):
        raise FactorCaptureError("Unexpected observation contract")
    day = _day(s["date"])
    if (s["track"] not in TRACKS or type(s["race"]) is not int or not 1 <= s["race"] <= 12
            or type(s["runnerCount"]) is not int or not 4 <= s["runnerCount"] <= 18
            or type(s["horses"]) is not list or len(s["horses"]) != s["runnerCount"]):
        raise FactorCaptureError("Invalid runner roster")
    if type(s["capturedAt"]) is not str or type(s["scheduledOffAt"]) is not str:
        raise FactorCaptureError("Invalid timestamp shape")
    captured, off = _stamp(s["capturedAt"]), _stamp(s["scheduledOffAt"])
    if (not captured < off or off.astimezone(JST).date() != day
            or off - captured > timedelta(days=7)):
        raise FactorCaptureError("Not a prestart observation")
    last = 0
    for horse in s["horses"]:
        if (type(horse) is not dict or set(horse) != {"number","slots"}
                or type(horse["number"]) is not int or not last < horse["number"] <= 18
                or type(horse["slots"]) is not list or len(horse["slots"]) != len(FACTORS)):
            raise FactorCaptureError("Invalid observation runner")
        last = horse["number"]
        assessed = 0
        for k, slot in zip(FACTORS, horse["slots"]):
            if type(slot) is not list or len(slot) != 2:
                raise FactorCaptureError("Invalid observation slot")
            grade, units = slot
            if grade == "未評価":
                if units is not None:
                    raise FactorCaptureError("Unknown must stay unknown")
                continue
            if (k in MISSING_MODEL or type(grade) is not str or grade not in GRADES
                    or type(units) is not int or not 0 <= units <= WEIGHTS[k]*10000):
                raise FactorCaptureError("Invalid research grade or units")
            if k in CORE and units != (GRADES[grade]*WEIGHTS[k]//3)*10000:
                raise FactorCaptureError("Core contribution mismatch")
            assessed += WEIGHTS[k]
        if not 30 <= assessed <= 90:
            raise FactorCaptureError("Invalid observed coverage")
    return s["date"], s["track"], s["race"]


def explicit_programme_class(name):
    """Conservative fixed labels from the already fetched /tra name only.
    Do not infer class from a named race, race number, age, history or result.
    The label is provisional JRDB programme evidence, not JRA verification.
    """
    if type(name) is not str or len(name) > 100:
        return None
    name = re.sub(r"\s+", "", unicodedata.normalize("NFKC", name))
    match = re.fullmatch(r"(?:サラ系)?(?:(?:2歳|3歳|4歳)(?:以上)?)?(新馬|未勝利|[123]勝クラス|オープン|OP|リステッド|L|G[123]|GIII|GII|GI)", name)
    if match is None:
        # Named special races count only when an explicit grade is appended in
        # parentheses. No lookup by the name and no substring classification.
        match = re.fullmatch(r"[^()]+\((G[123]|GIII|GII|GI|L|リステッド|OP|オープン)\)", name)
    if match is None:
        return None
    label = {"OP":"オープン","リステッド":"L","GI":"G1","GII":"G2","GIII":"G3"}.get(match[1], match[1])
    return label if label in RACE_CLASSES else None


def _programme_class_index(programme, day):
    if type(programme) is not list or len(programme) > MAX_RACES:
        return {}
    index, duplicate = {}, set()
    for row in programme:
        if type(row) is not dict or row.get("racedate") != day:
            continue
        track, race = row.get("track"), row.get("race")
        if type(track) is not str or track not in TRACKS or type(race) is not int or not 1 <= race <= 12:
            continue
        coord = track, race
        if coord in index:
            duplicate.add(coord)
        index[coord] = row
    return {k: v for k, v in index.items() if k not in duplicate}


def issue_factor_captures(report, secret, now, *, programme=None):
    """Only called with the freshly generated private server report."""
    now = _stamp(now)
    if (type(report) is not dict or not isinstance(report.get("races"), list)
            or report.get("raceCount") != len(report["races"])
            or len(report["races"]) > MAX_RACES):
        raise FactorCaptureError("Invalid day report")
    day = _day(report.get("date"))
    if not now.astimezone(JST).date() <= day <= now.astimezone(JST).date()+timedelta(days=6):
        return []
    # Re-run the existing stringent source/roster/point reconciliation.
    # No browser-supplied grades reach this issuer.
    coverage = seven_factor_research_coverage(report, now=now)
    drafts = {(r["track"],r["race"]):r for r in report["races"]}
    ten = {(r["track"],r["race"]):r for r in report["tenFactorPreview"]["races"]}
    extra = {(r["track"],r["race"]):r for r in report["automaticFactorScores"]["races"]}
    receipts = []
    class_index = _programme_class_index(programme, report["date"])
    for r in coverage["races"]:
        if r["status"] not in ("partial","partial_held"):
            continue
        coord = r["track"],r["race"]
        draft = drafts[coord]
        post = draft.get("postTime")
        if type(post) is not str or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",post):
            continue
        off = datetime.fromisoformat(day.isoformat()+"T"+post+":00+09:00")
        if now >= off:
            continue
        prior = {h["number"]:h for h in ten[coord]["horses"]}
        optional = {h["number"]:h for h in extra[coord]["horses"]}
        horses = []
        for h in sorted(r["horses"],key=lambda x:x["number"]):
            n = h["number"]
            slots = []
            for key in FACTORS:
                if key in h["unassessedFactors"]:
                    slots.append(["未評価",None])
                elif key in CORE:
                    grade = prior[n]["grades"][key]
                    slots.append([grade,(GRADES[grade]*WEIGHTS[key]//3)*10000])
                elif key in OPTIONAL:
                    item = optional[n]["factors"][key]
                    slots.append([item["grade"],round(item["points"]*10000)])
                else:
                    raise FactorCaptureError("Unknown grade source")
            assessed = sum(WEIGHTS[k] for k,slot in zip(FACTORS,slots) if slot[1] is not None)
            points = sum(slot[1] for slot in slots if slot[1] is not None)/10000
            if assessed != h["assessedWeight"] or abs(points-h["researchSubtotal"]) > .005001:
                raise FactorCaptureError("Observation subtotal mismatch")
            horses.append({"number":n,"slots":slots})
        snap = {"version":VERSION,"policyVersion":OWNER_FORMAL_POLICY_VERSION,
            "date":report["date"],"track":coord[0],"race":coord[1],
            "capturedAt":now.isoformat(),"scheduledOffAt":off.isoformat(),
            "sourceKind":"same-request-seven-factor-research","status":r["status"],
            "factorKeys":list(FACTORS),"runnerCount":len(horses),"horses":horses,
            "researchOnly":True,"formalScoreReady":False,"officialJraVerified":False,
            "actualPurchase":False}
        prog = class_index.get(coord)
        if (prog is not None and prog.get("post_time") == post
                and prog.get("surface") in ("芝","ダート")
                and type(prog.get("headcount")) is int
                and len(horses) <= prog["headcount"] <= 18):
            label = explicit_programme_class(prog.get("race_name"))
            if label is not None:
                snap.update(version=CLASS_VERSION, raceClass=label)
        _validate(snap)
        receipts.append({"snapshot":snap,"signature":_sign(snap,secret)})
    return receipts


def verify_factor_captures(receipts, secret, day):
    _day(day)
    if type(receipts) is not list or not 1 <= len(receipts) <= MAX_RACES:
        raise FactorCaptureError("Invalid receipt count")
    seen, verified = set(), []
    for item in receipts:
        if type(item) is not dict or set(item) != {"snapshot","signature"}:
            raise FactorCaptureError("Invalid receipt")
        snap = item["snapshot"]
        identity = _validate(snap)
        sig = item["signature"]
        if (identity[0] != day or identity in seen or type(sig) is not str
                or not re.fullmatch(r"[a-f0-9]{64}",sig)
                or not hmac.compare_digest(sig,_sign(snap,secret))):
            raise FactorCaptureError("Invalid signature or race identity")
        seen.add(identity)
        verified.append(snap)
    return verified
