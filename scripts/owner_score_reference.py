"""Ephemeral owner-only display of already-computed JRDB research points.

No provider calls, raw rows, forecasts, ticket changes, or persistent writes.
Revalidate the existing seven-factor research gate and apply the explicitly
approved 105 -> 100 policy to the common observed factors, not missing data.
"""
from datetime import datetime, timedelta, timezone
from threading import RLock
import re

from evaluation_policy import OWNER_APPROVED_RAW_FACTORS, OWNER_APPROVED_RAW_TOTAL, OWNER_APPROVED_POLICY_VERSION
from jrdb_coverage import CoverageError
from owner_seven_factor_coverage import seven_factor_research_coverage, CORE, OPTIONAL, GRADES
from jrdb_program_preview import TRACKS

VERSION = "owner-score-reference-1"
POLICY = OWNER_APPROVED_POLICY_VERSION
JST = timezone(timedelta(hours=9))
TTL = timedelta(hours=36)
KEYS = tuple(k for k in OWNER_APPROVED_RAW_FACTORS if k in (*CORE, *OPTIONAL))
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
        scores = []
        for n in sorted(roster):
            earned = sum(OWNER_APPROVED_RAW_FACTORS[k] *
                         (GRADES[core[n][k]] / 3 if k in CORE
                          else extra[n][k]["score"] / 100)
                         for k in common)
            scores.append({"number": n, "points": round(
                100 * earned / OWNER_APPROVED_RAW_TOTAL, 2)})
        races.append({"track": key[0], "race": key[1], "time": time,
                      "field": field, "factors": common,
                      "maximum": maximum, "horses": scores})
    if len(races) > 36:
        raise ValueError("Too many score reference races")
    return {"date": day, "capturedAt": observed.isoformat(),
            "kind": "preday" if observed.date() < selected else "daytime",
            "races": races}


class ScoreReferenceCache:
    """Bounded per-process memory: no records/credentials persisted."""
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
