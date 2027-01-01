"""Owner-only ephemeral projection of already fetched pre-off /tpd presence.

No provider calls, individual weights, paddock indices, horse identifiers,
source rows, formal points, tickets, or persistent writes. The observation
clock is the server's finished-read time, not the provider's update time.
"""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from threading import RLock
import re

from jrdb_prestart_body import VERSION as AUDIT_VERSION
from jrdb_program_preview import TRACKS

VERSION = "owner-prestart-material-reference-1"
TTL = timedelta(minutes=10)
JST = timezone(timedelta(hours=9))
CLOCK = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")
COUNTS = ("matchedRows", "bodyWeight", "weightChange", "paddock", "bodyState")


def _clock(now):
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Explicit JST observation clock required")
    return now.astimezone(JST)


def _off(day, time):
    if not isinstance(time, str) or not CLOCK.fullmatch(time):
        raise ValueError("Invalid scheduled time")
    return datetime.fromisoformat(day + "T" + time + ":00+09:00")


def _strict_roster(p, entries, raw):
    """All registered numbers must resolve. Missing /tpd rows are allowed.

    A withdrawal or contradictory supplied identifier means the race is not
    comparable with the current numbered forecast. Do not guess identities.
    """
    n = p.get("headcount")
    if (type(n) is not int or not 4 <= n <= 18 or len(entries) != n
            or any(e.get("withdrawn_flag") != "0" for e in entries)):
        return False
    numbers = {e.get("horse_number"): e for e in entries}
    ids = {e["horse_id"]: e for e in entries if e.get("horse_id") not in (None, "")}
    if (set(numbers) != {f"{i:02d}" for i in range(1, n+1)}
            or len(ids) != sum(e.get("horse_id") not in (None, "") for e in entries)):
        return False
    seen = set()
    for r in raw:
        num, hid = r.get("horse_number"), r.get("horse_id")
        a, b = numbers.get(num), ids.get(hid)
        if ((num not in (None, "") and a is None)
                or (hid not in (None, "") and b is None)
                or (a is not None and b is not None and a is not b)
                or r.get("withdrawn_flag") not in (None, "", "0")):
            return False
        e = a if a is not None else b
        if e is None or e["horse_number"] in seen:
            return False
        seen.add(e["horse_number"])
    return True


def project_prestart_material(programme, entries, prestart, report, *, now):
    """Use the trusted in-process audit and exact same source roster."""
    now = _clock(now)
    day = now.date().isoformat()
    if (not isinstance(report, dict) or report.get("version") != AUDIT_VERSION
            or report.get("date") != day.replace("-", "")
            or report.get("rawHorseRecordsIncluded") is not False
            or report.get("oddsUsed") is not False
            or report.get("officialBodyWeightVerified") is not False
            or report.get("bodyConditionGraded") is not False
            or report.get("realPredictionReady") is not False
            or report.get("purchaseReady") is not False
            or not isinstance(report.get("races"), list)
            or not isinstance(programme, list) or len(programme)>36
            or report.get("raceCount") != len(programme)
            or len(report["races"]) != len(programme)):
        raise ValueError("Invalid body audit")
    audited = {(r["track"],r["race"]): r for r in report["races"]}
    programme_coords = {(r["track"],r["race"]) for r in programme}
    if len(audited)!=len(programme) or set(audited)!=programme_coords:
        raise ValueError("Body race coordinate mismatch")
    output = []
    for p in programme:
        key=(p["track"],p["race"])
        a=audited[key]
        if key[0] not in TRACKS.values() or type(key[1]) is not int or not 1 <= key[1] <= 12:
            continue
        try:
            if now >= _off(day,p.get("post_time")):
                continue
        except ValueError:
            continue
        e=[r for r in entries if r["racekey"]==p["racekey"]]
        raw=[r for r in prestart if r["racekey"]==p["racekey"]]
        if not _strict_roster(p,e,raw) or a.get("registered")!=len(e):
            continue
        counts=dict(zip(COUNTS,(a.get("prestartRowsMatched"),a.get("bodyWeightRecords"),
                                a.get("weightChangeRecords"),a.get("paddockRecords"),
                                a.get("bodyStateCodeRecords"))))
        n=len(e)
        if (any(type(v) is not int or not 0<=v<=n for v in counts.values())
                or counts["matchedRows"]!=len(raw)
                or any(counts[k]>counts["matchedRows"] for k in COUNTS[1:])
                or counts["weightChange"]>counts["bodyWeight"]
                or a.get("providerWithdrawnReports")!=0
                or a.get("sourceDataUpdatedAtVerified") is not False
                or a.get("officialBodyWeightVerified") is not False
                or a.get("bodyConditionGraded") is not False):
            continue
        output.append({"track":key[0],"race":key[1],"time":p["post_time"],
                       "field":n,"counts":counts})
    return {"version":VERSION,"date":day,"capturedAt":now.isoformat(),
            "races":output,"raceCount":len(output),"researchOnly":True,
            "sourceTimestampVerified":False,"officialJraVerified":False,
            "formalScoreReady":False,"actualPurchase":False,
            "newProviderRequests":0}


class PrestartMaterialCache:
    """One current-day, bounded in-memory snapshot; no files or memo."""
    def __init__(self):
        self._lock=RLock()
        self._snapshot=None

    def capture(self, programme, entries, prestart, report, *, now):
        item=project_prestart_material(programme,entries,prestart,report,now=now)
        with self._lock:
            prev=self._snapshot
            if prev is None or prev["capturedAt"]<=item["capturedAt"]:
                self._snapshot=item
        return item["raceCount"]

    def clear(self):
        with self._lock:
            self._snapshot=None

    def read(self, *, now):
        now=_clock(now)
        with self._lock:
            item=self._snapshot
            if item is None:
                return None
            age=now-datetime.fromisoformat(item["capturedAt"])
            if item["date"]!=now.date().isoformat() or not timedelta(0)<=age<TTL:
                self._snapshot=None
                return None
            races=[r for r in item["races"] if now<_off(item["date"],r["time"])]
            if not races:
                return None
            return deepcopy({**item,"races":races,"raceCount":len(races)})
