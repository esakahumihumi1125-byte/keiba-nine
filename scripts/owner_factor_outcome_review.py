"""Postrace research study from signed prestart grade slots and the SAME /tse read.

No source row or finish order leaves this module. Counts are exact full-roster
provisional observations, never official JRA results, payout or win probability.
"""
import hashlib
import hmac
import json
import re

from jrdb_program_preview import TRACKS
from owner_factor_observation_receipts import (
    FACTORS, OWNER_FORMAL_POLICY_VERSION, FactorCaptureError, _stamp,
    verify_factor_captures,
)

VERSION = "owner-factor-outcome-observation-1"
REPORT = "owner-factor-outcome-review-1"
DOMAIN = b"ARC-RACE/owner-factor-outcome/v1"
BANDS = ("S", "A", "B", "C", "未評価")
SOURCE = "jrdb-tse-provisional-full-roster"
# First matching reason wins; only counts leave this module. Never reclassify
# a held race as a result or change existing signed observations.
PENDING_REASONS = (
    "beforeOff", "sourceNotRead", "resultMissing", "raceIdentityConflict",
    "runnerMismatch", "finishIncomplete",
)
FIELDS = frozenset(("version", "policyVersion", "date", "track", "race",
    "prestartSignature", "runnerCount", "observedAt", "factorKeys",
    "bands", "counts", "sourceKind", "researchOnly", "officialJraVerified",
    "formalScoreReady", "actualPurchase"))


def _sign(snap, secret):
    if type(secret) is not str or len(secret) < 16:
        raise FactorCaptureError("Signing key unavailable")
    key = hmac.new(secret.encode(), DOMAIN, hashlib.sha256).digest()
    data = json.dumps(snap, sort_keys=True, ensure_ascii=False,
                      allow_nan=False, separators=(",", ":")).encode()
    return hmac.new(key, data, hashlib.sha256).hexdigest()


def _provider_groups(rows, day):
    if type(rows) is not list or len(rows) > 2160:
        raise FactorCaptureError("Invalid result rows")
    groups = {}
    for raw in rows:
        if type(raw) is not dict:
            raise FactorCaptureError("Invalid result row")
        key, number = raw.get("racekey"), raw.get("horse_number")
        if (type(key) is not str or not re.fullmatch(r"[0-9a-f]{8}", key)
                or key[:2] not in TRACKS or key[2:4] != day[2:4]
                or not key[6:].isdigit() or not 1 <= int(key[6:]) <= 12
                or raw.get("racedate") != day or type(number) is not str
                or not re.fullmatch(r"(?:0[1-9]|1[0-8])", number)):
            raise FactorCaptureError("Result identity mismatch")
        coord = TRACKS[key[:2]], int(key[6:])
        group = groups.setdefault(coord, {"keys": set(), "numbers": set(),
                                         "places": {}, "complete": True})
        n = int(number)
        group["keys"].add(key)
        if n in group["numbers"]:
            group["complete"] = False
        group["numbers"].add(n)
        finish = raw.get("order_of_finish")
        if (type(finish) is not str
                or not re.fullmatch(r"(?:0?[1-9]|1[0-8])", finish)
                or raw.get("trouble_classification") not in (None, "", "0")):
            group["complete"] = False
            continue
        place = int(finish)
        if place in group["places"]:
            group["complete"] = False
        group["places"][place] = n
    return groups


def _validate(snap, prestart, signature):
    if (type(snap) is not dict or set(snap) != FIELDS
            or snap["version"] != VERSION
            or snap["policyVersion"] != OWNER_FORMAL_POLICY_VERSION
            or snap["factorKeys"] != list(FACTORS) or snap["bands"] != list(BANDS)
            or snap["sourceKind"] != SOURCE or snap["researchOnly"] is not True
            or snap["officialJraVerified"] is not False
            or snap["formalScoreReady"] is not False or snap["actualPurchase"] is not False
            or any(snap[k] != prestart[k] for k in ("date","track","race","runnerCount"))
            or type(snap["runnerCount"]) is not int or type(snap["race"]) is not int
            or snap["prestartSignature"] != signature
            or type(snap["observedAt"]) is not str
            or _stamp(snap["observedAt"]) < _stamp(prestart["scheduledOffAt"])):
        raise FactorCaptureError("Outcome not bound to verified prestart")
    counts = snap["counts"]
    if type(counts) is not list or len(counts) != len(FACTORS):
        raise FactorCaptureError("Invalid count matrix")
    for index, factor in enumerate(counts):
        if type(factor) is not list or len(factor) != len(BANDS):
            raise FactorCaptureError("Invalid band matrix")
        for band, cell in zip(BANDS, factor):
            expected = sum(h["slots"][index][0] == band for h in prestart["horses"])
            if (type(cell) is not list or len(cell) != 4
                    or any(type(x) is not int for x in cell)
                    or cell[0] != expected or not 0 <= cell[1] <= cell[2] <= cell[3] <= cell[0]):
                raise FactorCaptureError("Invalid band counts")
        if [sum(c[col] for c in factor) for col in range(4)] != [snap["runnerCount"],1,2,3]:
            raise FactorCaptureError("Incomplete result count matrix")
    return snap["date"], snap["track"], snap["race"]


# Fixed scopes on the saved research-6 contribution units. Never reweight
# old receipts or estimate joint performance from marginal outcome counts.
CONTRIBUTION_SCOPES = {
    "core2": ("training", "recent"),
    "major5": ("training", "recent", "course_distance", "pace", "ground"),
    "research7": ("training", "recent", "course_distance", "pace", "ground",
                  "jockey_stable", "rotation"),
}
CONTRIBUTION_MIN_RACES = 10


def _agreement(scores, finish, limit):
    """Race-equal ordering of positive vs negative runners; ties get half."""
    positives = [n for n, p in finish.items() if p <= limit]
    negatives = [n for n, p in finish.items() if p > limit]
    pairs = len(positives) * len(negatives)
    good = tied = 0
    for a in positives:
        for b in negatives:
            good += scores[a] > scores[b]
            tied += scores[a] == scores[b]
    return (good + tied / 2) / pairs, tied / pairs


def _contribution_accumulator():
    out = {}
    for scope, keys in CONTRIBUTION_SCOPES.items():
        models = {"combined": keys}
        models.update({"single_" + k: (k,) for k in keys})
        models.update({"without_" + k: tuple(x for x in keys if x != k) for k in keys})
        out[scope] = {"raceCount": 0, "gradeHoldCount": 0,
                      "models": {k: {"win": [0., 0.], "top3": [0., 0.]}
                                 for k in models}, "definitions": models}
    return out


def _accumulate_contribution(acc, original, finish):
    # Called only after signed prestart verification and exact, complete
    # provisional roster / finish validation. All scope models use the SAME R.
    horses = original["horses"]
    for scope, keys in CONTRIBUTION_SCOPES.items():
        target = acc[scope]
        indices = {key: FACTORS.index(key) for key in keys}
        if any(h["slots"][i][1] is None for h in horses for i in indices.values()):
            target["gradeHoldCount"] += 1
            continue
        target["raceCount"] += 1
        for model, factors in target["definitions"].items():
            scores = {h["number"]: sum(h["slots"][indices[k]][1] for k in factors)
                      for h in horses}
            for event, limit in (("win", 1), ("top3", 3)):
                agreement, tied = _agreement(scores, finish, limit)
                cell = target["models"][model][event]
                cell[0] += agreement
                cell[1] += tied


def _contribution_report(acc, observed_count):
    scopes = []
    for scope, keys in CONTRIBUTION_SCOPES.items():
        group = acc[scope]
        n = group["raceCount"]
        show = n >= CONTRIBUTION_MIN_RACES
        scopes.append({"scope": scope, "factorKeys": list(keys),
                       "raceCount": n, "gradeHoldCount": group["gradeHoldCount"],
                       "ratesShown": show,
                       "models": {model: {event: (
                           {"agreement": round(v[0]/n, 8), "tieRate": round(v[1]/n, 8)}
                           if show else None) for event, v in events.items()}
                           for model, events in group["models"].items()}})
    return {"version": "owner-factor-contribution-study-1",
            "policyVersion": OWNER_FORMAL_POLICY_VERSION,
            "observedRaceCount": observed_count, "minRaces": CONTRIBUTION_MIN_RACES,
            "scopeResults": scopes, "sameRaceSample": True, "equalRaceWeight": True,
            "tiesHalfCredit": True, "researchOnly": True, "officialJraVerified": False,
            "formalScoreReady": False, "additionalProviderReads": 0,
            "outcomeStorageChanged": False, "calibrated": False}


def issue_factor_outcomes(receipts, rows, secret, day, *, now, source_read_count):
    current = _stamp(now)
    if (type(source_read_count) is not int or source_read_count not in (0,1)
            or (source_read_count == 0 and rows)):
        raise FactorCaptureError("Unexpected result source read count")
    originals = verify_factor_captures(receipts, secret, day)
    groups = _provider_groups(rows, day)
    observations = []
    contribution = _contribution_accumulator()
    pending = dict.fromkeys(PENDING_REASONS, 0)
    for original, receipt in zip(originals, receipts):
        group = groups.get((original["track"], original["race"]))
        n = original["runnerCount"]
        # Preserve the existing admission predicates. Give every excluded
        # race exactly one reason, in a documented and deterministic order.
        if current < _stamp(original["scheduledOffAt"]):
            pending["beforeOff"] += 1
            continue
        if source_read_count == 0:
            pending["sourceNotRead"] += 1
            continue
        if group is None:
            pending["resultMissing"] += 1
            continue
        if len(group["keys"]) != 1:
            pending["raceIdentityConflict"] += 1
            continue
        if group["numbers"] != {h["number"] for h in original["horses"]}:
            pending["runnerMismatch"] += 1
            continue
        if not group["complete"] or set(group["places"]) != set(range(1,n+1)):
            pending["finishIncomplete"] += 1
            continue
        finish = {horse: place for place,horse in group["places"].items()}
        _accumulate_contribution(contribution, original, finish)
        counts = [[[0,0,0,0] for band in BANDS] for _ in FACTORS]
        for h in original["horses"]:
            place = finish[h["number"]]
            for index, slot in enumerate(h["slots"]):
                cell = counts[index][BANDS.index(slot[0])]
                cell[0] += 1
                for limit in (1,2,3):
                    cell[limit] += int(place <= limit)
        snapshot = {"version":VERSION, "policyVersion":OWNER_FORMAL_POLICY_VERSION,
            "date":day, "track":original["track"], "race":original["race"],
            "prestartSignature":receipt["signature"], "runnerCount":n,
            "observedAt":current.isoformat(), "factorKeys":list(FACTORS),
            "bands":list(BANDS), "counts":counts, "sourceKind":SOURCE,
            "researchOnly":True, "officialJraVerified":False,
            "formalScoreReady":False, "actualPurchase":False}
        _validate(snapshot, original, receipt["signature"])
        observations.append({"snapshot":snapshot,"signature":_sign(snapshot,secret)})
    return {"version":REPORT, "date":day, "status":"reviewed",
        "raceCount":len(originals), "observedRaceCount":len(observations),
        "pendingRaceCount":len(originals)-len(observations),
        "pendingReasonCounts":pending,
        "factorContributionStudy":_contribution_report(contribution, len(observations)),
        "receipts": observations, "researchOnly":True, "officialJraVerified":False,
        "formalScoreReady":False, "actualPurchase":False,
        "additionalProviderReads":0, "sourceReadCount":source_read_count}


def verify_factor_outcomes(outcomes, prestart_receipts, secret, day):
    originals = verify_factor_captures(prestart_receipts, secret, day)
    index = {(s["track"],s["race"]):(s,r["signature"])
             for s,r in zip(originals,prestart_receipts)}
    if type(outcomes) is not list or not 1 <= len(outcomes) <= len(index):
        raise FactorCaptureError("Invalid outcome list")
    seen, result = set(), []
    for row in outcomes:
        if type(row) is not dict or set(row) != {"snapshot","signature"}:
            raise FactorCaptureError("Invalid outcome receipt")
        s = row["snapshot"]
        if type(s) is not dict:
            raise FactorCaptureError("Invalid outcome snapshot")
        original = index.get((s.get("track"),s.get("race")))
        if original is None:
            raise FactorCaptureError("Missing prestart")
        coord = _validate(s,*original)
        sig = row["signature"]
        if (coord in seen or type(sig) is not str
                or not re.fullmatch(r"[a-f0-9]{64}",sig)
                or not hmac.compare_digest(sig,_sign(s,secret))):
            raise FactorCaptureError("Invalid outcome signature")
        seen.add(coord)
        result.append(s)
    return result
