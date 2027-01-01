"""Owner-only display and integrity-sealed device memo of JRDB research points.

No provider calls, raw rows, forecasts, ticket changes, or server persistent writes.
Revalidate the existing seven-factor research gate and apply the explicitly
approved 105 -> 100 policy to the common observed factors, not missing data.
"""
from datetime import datetime, timedelta, timezone
from threading import RLock
import hashlib
import hmac
import json
import math
import re

from evaluation_policy import OWNER_APPROVED_RAW_FACTORS, OWNER_APPROVED_RAW_TOTAL, OWNER_APPROVED_POLICY_VERSION
from jrdb_coverage import CoverageError
from owner_seven_factor_coverage import seven_factor_research_coverage, CORE, OPTIONAL, GRADES
from jrdb_program_preview import TRACKS

VERSION = "owner-score-reference-1"
POLICY = OWNER_APPROVED_POLICY_VERSION
JST = timezone(timedelta(hours=9))
TTL = timedelta(hours=36)
MEMO_MAX_BYTES = 100000
MEMO_DOMAIN = b'arc-owner-score-reference-memo-v1\x00'
KEYS = tuple(k for k in OWNER_APPROVED_RAW_FACTORS if k in (*CORE, *OPTIONAL))
MATERIAL_KEYS = ("pedigree", "draw_weight")
CLOCK = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")


def _clock(value):
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Explicit timezone required")
    return value.astimezone(JST)


def _date(value):
    if not isinstance(value, str) or not re.fullmatch(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Invalid race date")
    day = datetime.strptime(value, "%Y-%m-%d").date()
    if day.isoformat() != value:
        raise ValueError("Invalid race date")
    return day


def _off(day, value):
    if not isinstance(value, str) or not CLOCK.fullmatch(value):
        raise ValueError("Invalid race time")
    return datetime.fromisoformat(day + "T" + value + ":00+09:00")


def _index(rows):
    return {(r["track"], r["race"]): r for r in rows}


def _material_coverage(roster):
    """Return anonymous field-presence counts, only for a fully checked roster.

    An unchecked source audit must remain absent, not zero.  This is not
    empirical evidence of performance; never feed it into the score.
    """
    counts = {}
    for k in MATERIAL_KEYS:
        states = [h.get("remainingMaterialReadiness", {}).get(k)
                  for h in roster.values()]
        if any(state not in ("fields_observed", "fields_missing") for state in states):
            return None
        counts[k] = states.count("fields_observed")
    return counts


def _valid_material_coverage(value, field):
    return (isinstance(value, dict) and set(value) == set(MATERIAL_KEYS)
            and all(type(v) is int and 0 <= v <= field for v in value.values()))


def build_score_snapshot(report, *, now):
    """Only trusted in-process output from the existing owner data request."""
    now = _clock(now)
    compact = report.get("date")
    if not isinstance(compact, str) or not re.fullmatch(r"20[0-9]{6}", compact):
        raise ValueError("Invalid source day")
    day = f"{compact[:4]}-{compact[4:6]}-{compact[6:]}"
    selected = _date(day)
    observed = _clock(datetime.fromisoformat(report["automaticFactorScores"]["capturedAt"]))
    if (observed > now or now - observed > TTL
            or (selected - observed.date()).days not in (0, 1, 2)
            or (selected - now.date()).days not in (0, 1, 2)):
        raise ValueError("Source outside prestart reference window")
    # Recompute existing gate, which validates the exact three joined rosters,
    # each source grade and calculation. Never accept a supplied subtotal.
    coverage = seven_factor_research_coverage(report, now=now)
    primary = _index(report["races"])
    ten = _index(report["tenFactorPreview"]["races"])
    optional = _index(report["automaticFactorScores"]["races"])
    races = []
    for row in coverage["races"]:
        if row["status"] not in ("partial", "partial_held"):
            continue
        key = (row["track"], row["race"])
        if key[0] not in TRACKS.values() or type(key[1]) is not int or not 1 <= key[1] <= 12:
            continue
        time = primary[key]["postTime"]
        if not observed <= now < _off(day, time):
            continue
        roster = {h["number"]: h for h in row["horses"]}
        # An incomplete or cancellation-altered roster cannot be joined to
        # a numbered mail merely by matching the remaining candidates.
        field = len(roster)
        if not 4 <= field <= 18 or set(roster) != set(range(1, field + 1)):
            continue
        common = [k for k in KEYS if all(k not in h["unassessedFactors"]
                                        for h in roster.values())]
        raw_weight = sum(OWNER_APPROVED_RAW_FACTORS[k] for k in common)
        if raw_weight < 30:
            continue
        core = {h["number"]: h["grades"] for h in ten[key]["horses"]}
        extra = {h["number"]: h["factors"] for h in optional[key]["horses"]}
        maximum = round(100 * raw_weight / OWNER_APPROVED_RAW_TOTAL, 2)
        scores, factor_points = [], []
        for n in sorted(roster):
            contributions = [OWNER_APPROVED_RAW_FACTORS[k] *
                             (GRADES[core[n][k]] / 3 if k in CORE
                              else extra[n][k]["score"] / 100)
                             for k in common]
            earned = sum(contributions)
            scores.append({"number": n, "points": round(
                100 * earned / OWNER_APPROVED_RAW_TOTAL, 2)})
            # In-memory only, derived normalized point hundredths. No raw
            # grade, source index, or evidence strings. Same exact common
            # factor order and same ascending numbers as the subtotal.
            factor_points.append([round(10000 * v / OWNER_APPROVED_RAW_TOTAL)
                                  for v in contributions])
        race = {"track": key[0], "race": key[1], "time": time,
                "field": field, "factors": common,
                "maximum": maximum, "horses": scores,
                "factorPoints": factor_points}
        materials = _material_coverage(roster)
        if materials is not None:
            race["materialCoverage"] = materials
        races.append(race)
    if len(races) > 36:
        raise ValueError("Too many score reference races")
    return {"date": day, "capturedAt": observed.isoformat(),
            "kind": "preday" if observed.date() < selected else "daytime",
            "races": races}


def _signature(key, payload):
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError("Invalid memo signing key")
    return hmac.new(key, MEMO_DOMAIN + payload, hashlib.sha256).hexdigest()


def seal_score_memo(reference, key):
    """A display-only receipt, never a bearer credential or forecast record."""
    if not reference["available"]:
        return None
    # Maintain the pre-existing device receipt schema and size limit.
    # The new factor-level contributions are live-only, never written to
    # localStorage, restored from a signed memo, or sent to an external store.
    memo_reference = dict(reference)
    for stage in ("preday", "daytime"):
        item = reference[stage]
        if item is not None:
            memo_reference[stage] = {**item, "races": [
                {k: v for k, v in race.items() if k != "factorPoints"}
                for race in item["races"]]}
    raw = json.dumps(memo_reference, ensure_ascii=False, separators=(",", ":"),
                     sort_keys=True, allow_nan=False)
    data = raw.encode("utf-8")
    if len(data) > MEMO_MAX_BYTES:
        raise ValueError("Memo too large")
    return {"payload": raw, "signature": _signature(key, data)}


def _open_score_memo(memo, key, day, now):
    if (not isinstance(memo, dict) or set(memo) != {"payload", "signature"}
            or not isinstance(memo["payload"], str)
            or not isinstance(memo["signature"], str)
            or not re.fullmatch(r"[0-9a-f]{64}", memo["signature"])):
        raise ValueError("Invalid score memo")
    data = memo["payload"].encode("utf-8")
    if (len(data) > MEMO_MAX_BYTES
            or not hmac.compare_digest(_signature(key, data), memo["signature"])):
        raise ValueError("Invalid score memo signature")
    obj = json.loads(data)
    expected = {"version": VERSION, "policyVersion": POLICY, "date": day,
                "researchOnly": True, "formalScoreReady": False,
                "officialJraVerified": False, "actualPurchase": False,
                "newProviderRequests": 0, "available": True}
    if (not isinstance(obj, dict) or any(obj.get(k) != v for k, v in expected.items())
            or set(obj) != {*expected, "preday", "daytime"}):
        raise ValueError("Invalid score memo reference")
    selected = _date(day)
    if (selected - now.date()).days not in (0, 1, 2):
        raise ValueError("Memo outside reference window")
    restored = []
    for kind in ("preday", "daytime"):
        item = obj[kind]
        if item is None:
            continue
        if (not isinstance(item, dict) or set(item) != {"capturedAt", "races"}
                or not isinstance(item["races"], list) or not 1 <= len(item["races"]) <= 36):
            raise ValueError("Invalid score memo snapshot")
        observed = _clock(datetime.fromisoformat(item["capturedAt"]))
        lead = (selected - observed.date()).days
        if observed > now or (kind == "preday" and lead not in (1, 2)) or (kind == "daytime" and lead != 0):
            raise ValueError("Invalid score memo date")
        if now - observed > TTL:
            continue
        valid, seen = [], set()
        for r in item["races"]:
            base_fields = {"track", "race", "time", "field", "factors", "maximum", "horses"}
            if (not isinstance(r, dict) or set(r) not in (base_fields, base_fields | {"materialCoverage"})
                    or r["track"] not in TRACKS.values() or type(r["race"]) is not int or not 1 <= r["race"] <= 12
                    or type(r["field"]) is not int or not 4 <= r["field"] <= 18
                    or not isinstance(r["factors"], list) or not r["factors"]
                    or any(k not in KEYS for k in r["factors"])
                    or len(set(r["factors"])) != len(r["factors"])):
                raise ValueError("Invalid score memo race")
            if ("materialCoverage" in r
                    and not _valid_material_coverage(r["materialCoverage"], r["field"])):
                raise ValueError("Invalid score memo material coverage")
            coord = (r["track"], r["race"])
            if coord in seen:
                raise ValueError("Duplicate score memo race")
            seen.add(coord)
            off = _off(day, r["time"])
            raw_weight = sum(OWNER_APPROVED_RAW_FACTORS[k] for k in r["factors"])
            maximum = round(100 * raw_weight / OWNER_APPROVED_RAW_TOTAL, 2)
            if (observed >= off or raw_weight < 30 or r["maximum"] != maximum
                    or not isinstance(r["horses"], list) or len(r["horses"]) != r["field"]):
                raise ValueError("Invalid score memo range")
            for n, h in enumerate(r["horses"], 1):
                if (not isinstance(h, dict) or set(h) != {"number", "points"}
                        or type(h["number"]) is not int or h["number"] != n
                        or type(h["points"]) not in (int, float) or not math.isfinite(h["points"])
                        or not 0 <= h["points"] <= maximum):
                    raise ValueError("Invalid score memo horse")
            if now < off:
                valid.append(r)
        if valid:
            restored.append({"date": day, "kind": kind, "capturedAt": item["capturedAt"], "races": valid})
    return restored


class ScoreReferenceCache:
    """Bounded memory; a verified device memo may rehydrate before off."""
    def __init__(self):
        self._data = {}
        self._lock = RLock()

    def _prune(self, now):
        for key, item in list(self._data.items()):
            captured = _clock(datetime.fromisoformat(item["capturedAt"]))
            if (now - captured > TTL or captured > now
                    or (_date(key[0]) - now.date()).days not in (0, 1, 2)):
                del self._data[key]

    def capture(self, report, *, now):
        now = _clock(now)
        item = build_score_snapshot(report, now=now)
        with self._lock:
            self._prune(now)
            key = item["date"], item["kind"]
            old = self._data.get(key)
            if not old or datetime.fromisoformat(old["capturedAt"]) <= datetime.fromisoformat(item["capturedAt"]):
                self._data[key] = item
        return len(item["races"])

    def restore(self, memo, key, day, *, now):
        """Accept only authentic existing points; never replace newer live data."""
        now = _clock(now)
        selected = _date(day)
        if (selected - now.date()).days not in (0, 1, 2):
            raise ValueError("Date outside reference window")
        items = _open_score_memo(memo, key, day, now)
        with self._lock:
            self._prune(now)
            for item in items:
                coord = (item["date"], item["kind"])
                old = self._data.get(coord)
                if old is None or datetime.fromisoformat(old["capturedAt"]) < datetime.fromisoformat(item["capturedAt"]):
                    self._data[coord] = item
        return self.read(day, now=now)

    def has_snapshot(self):
        """Capability hint only when there is an actual retained score."""
        with self._lock:
            return any(item["races"] for item in self._data.values())

    def read(self, day, *, now):
        now = _clock(now)
        selected = _date(day)
        if (selected - now.date()).days not in (0, 1, 2):
            raise ValueError("Date outside reference window")
        result = {"version": VERSION, "policyVersion": POLICY, "date": day,
                  "researchOnly": True, "formalScoreReady": False,
                  "officialJraVerified": False, "actualPurchase": False,
                  "newProviderRequests": 0, "preday": None, "daytime": None}
        with self._lock:
            self._prune(now)
            for kind in ("preday", "daytime"):
                item = self._data.get((day, kind))
                if item:
                    races = [r for r in item["races"] if now < _off(day, r["time"])]
                    if races:
                        result[kind] = {"capturedAt": item["capturedAt"], "races": races}
        result["available"] = bool(result["preday"] or result["daytime"])
        return result
