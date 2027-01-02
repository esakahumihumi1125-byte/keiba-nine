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
    FACTORS, OWNER_FORMAL_POLICY_VERSION, FactorCaptureError, _stamp, _day,
    verify_factor_captures, RACE_CLASSES,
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


def _accumulate_contribution(acc, original, finish, context_acc=None, categories=None):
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
        buckets = []
        if scope == "major5" and context_acc is not None:
            for dim, key in (categories or {}).items():
                bucket = context_acc[dim].setdefault(key, _context_group())
                bucket["raceCount"] += 1
                buckets.append(bucket)
        for model, factors in target["definitions"].items():
            scores = {h["number"]: sum(h["slots"][indices[k]][1] for k in factors)
                      for h in horses}
            for event, limit in (("win", 1), ("top3", 3)):
                agreement, tied = _agreement(scores, finish, limit)
                cell = target["models"][model][event]
                cell[0] += agreement
                cell[1] += tied
                for bucket in buckets:
                    bucket['models'][model][event][0] += agreement
                    bucket['models'][model][event][1] += tied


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


# Day-only anonymous aggregate, kept separate from the immutable marginal
# outcome receipts. A new HMAC domain prevents cross-purpose receipt reuse.
CONTRIBUTION_DAY_LEGACY = "owner-factor-contribution-day-1"
CONTRIBUTION_DAY_CONTEXT_LEGACY = "owner-factor-contribution-day-2"
CONTRIBUTION_DAY_VERSION = "owner-factor-contribution-day-3"
CONTEXT_BANDS = ((800, 1400), (1401, 1800), (1801, 2200), (2201, 3600))
CONTEXT_DIMENSIONS = {
    "venue": tuple(TRACKS.values()),
    "surface": ("芝", "ダート"),
    "distanceBand": tuple(f"{a}-{b}" for a, b in CONTEXT_BANDS),
}


# Keep the first three dimensions immutable for v2 receipts. The newer
# independent marginal groups reuse the exact same prestart context as the
# joint-grade study. No postrace classification or raw fields are archived.
CONTRIBUTION_CONTEXT_DIMS = {**CONTEXT_DIMENSIONS,
    "surfaceGoing": tuple(surface+"・"+going for surface in CONTEXT_DIMENSIONS["surface"]
                          for going in ("良", "稍重", "重", "不良")),
    "runnerBand": ("4-7", "8-12", "13-18"),
    "raceClass": RACE_CLASSES,
}


def _context_group():
    return {"raceCount": 0, "dayCount": 0, "models": {
        k: {"win": [0, 0], "top3": [0, 0]}
        for k in _contribution_model_keys(CONTRIBUTION_SCOPES["major5"])}}


def _context_accumulator():
    return {d: {} for d in CONTRIBUTION_CONTEXT_DIMS}


def _context_index(receipts):
    # Bad or duplicate context never prevents the existing baseline study.
    if type(receipts) is not list or len(receipts) > 36:
        return {}
    index, duplicates = {}, set()
    for r in receipts:
        snap = r.get("snapshot") if type(r) is dict else None
        if type(snap) is not dict:
            continue
        venue, race = snap.get("track"), snap.get("race")
        if type(venue) is not str or venue not in TRACKS.values() or type(race) is not int:
            continue
        coord = venue, race
        if coord in index:
            duplicates.add(coord)
        index[coord] = r
    return {k: v for k, v in index.items() if k not in duplicates}


def _context_categories(original, index, secret, *, include_going=False):
    categories = {"venue": original["track"]}
    lock = index.get((original["track"], original["race"]))
    if lock is None:
        return categories
    try:
        from owner_jra_factor_reference import _same_capture_course_context
        context = _same_capture_course_context(lock, original, secret, include_going=include_going)
        if context["surface"] not in CONTEXT_DIMENSIONS["surface"]:
            return categories
        distance = context["distanceM"]
        band = next((f"{a}-{b}" for a, b in CONTEXT_BANDS if a <= distance <= b), None)
        if band is not None:
            categories.update(surface=context["surface"], distanceBand=band)
            if include_going and context.get("going") in ("良", "稍重", "重", "不良"):
                categories["surfaceGoing"] = context["surface"] + "・" + context["going"]
    except (ValueError, TypeError, KeyError, ArithmeticError, AttributeError, IndexError):
        pass
    return categories


def _model_units(models):
    return {model: {event: [round(x * CONTRIBUTION_SCALE) for x in units]
                    for event, units in events.items()}
            for model, events in models.items()}


def _validate_model_units(models, keys, n):
    if type(models) is not dict or set(models) != _contribution_model_keys(keys):
        raise FactorCaptureError("Invalid contribution models")
    limit = n * CONTRIBUTION_SCALE
    for model in models.values():
        if type(model) is not dict or set(model) != {"win", "top3"}:
            raise FactorCaptureError("Invalid contribution model")
        for pair in model.values():
            if (type(pair) is not list or len(pair) != 2
                    or any(type(x) is not int or not 0 <= x <= limit for x in pair)
                    or 2 * pair[0] < pair[1] - 2
                    or 2 * pair[0] > 2 * limit - pair[1] + 2):
                raise FactorCaptureError("Invalid aggregate units")


def _context_model_order():
    keys = CONTRIBUTION_SCOPES["major5"]
    return ["combined", *("single_"+k for k in keys), *("without_"+k for k in keys)]


def _pack_context_units(models):
    values = _model_units(models)
    return [v for model in _context_model_order() for event in ("win", "top3")
            for v in values[model][event]]


def _unpack_context_units(flat):
    order = _context_model_order()
    if type(flat) is not list or len(flat) != 4*len(order):
        raise FactorCaptureError("Invalid compact context group")
    return {model: {"win": flat[4*i:4*i+2], "top3": flat[4*i+2:4*i+4]}
            for i, model in enumerate(order)}


def _context_group_units(group, version):
    if version == CONTRIBUTION_DAY_VERSION:
        return _unpack_context_units(group["units"])
    return group["models"]


def _validate_context_dimensions(dimensions, parent, version):
    n = parent["raceCount"]
    compact = version == CONTRIBUTION_DAY_VERSION
    allowed_dims = CONTRIBUTION_CONTEXT_DIMS if compact else CONTEXT_DIMENSIONS
    if type(dimensions) is not list or len(dimensions) != len(allowed_dims):
        raise FactorCaptureError("Invalid contextual dimensions")
    holds, buckets = {}, {}
    for d, (dimension, allowed) in zip(dimensions, allowed_dims.items()):
        if (type(d) is not dict or set(d) != {"dimension", "holdCount", "groups"}
                or d["dimension"] != dimension or type(d["holdCount"]) is not int
                or not 0 <= d["holdCount"] <= n or type(d["groups"]) is not list
                or len(d["groups"]) > len(allowed)):
            raise FactorCaptureError("Invalid contextual dimension")
        seen, count = set(), 0
        total_units = _context_group()["models"]
        buckets[dimension] = {}
        for g in d["groups"]:
            if (type(g) is not dict or set(g) != {"key", "raceCount", "units" if compact else "models"}
                    or type(g["key"]) is not str or g["key"] not in allowed
                    or g["key"] in seen or type(g["raceCount"]) is not int
                    or not 1 <= g["raceCount"] <= n):
                raise FactorCaptureError("Invalid contextual group")
            seen.add(g["key"])
            count += g["raceCount"]
            buckets[dimension][g["key"]] = g["raceCount"]
            models = _context_group_units(g, version)
            _validate_model_units(models, CONTRIBUTION_SCOPES["major5"], g["raceCount"])
            if compact:
                for model, events in models.items():
                    for event, pair in events.items():
                        for i, value in enumerate(pair):
                            total_units[model][event][i] += value
        if count + d["holdCount"] != n:
            raise FactorCaptureError("Context sample mismatch")
        holds[dimension] = d["holdCount"]
        if compact:
            # Each bucket is rounded independently at eight decimal units.
            # Allow bounded rounding noise only; no dimension may add races.
            tolerance = len(d["groups"])+1
            for model, events in total_units.items():
                for event, pair in events.items():
                    for i, value in enumerate(pair):
                        ceiling = parent["models"][model][event][i]
                        if value > ceiling+tolerance or (count == n and abs(value-ceiling)>tolerance):
                            raise FactorCaptureError("Context aggregate mismatch")
    if holds["venue"] != 0 or holds["surface"] != holds["distanceBand"]:
        raise FactorCaptureError("Context hold mismatch")
    if compact:
        if holds["runnerBand"] != 0 or holds["surfaceGoing"] < holds["surface"]:
            raise FactorCaptureError("Context hold mismatch")
        for surface in CONTEXT_DIMENSIONS["surface"]:
            if sum(count for key, count in buckets["surfaceGoing"].items()
                   if key.startswith(surface+"・")) > buckets["surface"].get(surface, 0):
                raise FactorCaptureError("Surface and going mismatch")


def _context_day_dimensions(acc, n):
    return [{"dimension": dim,
             "holdCount": n-sum(g["raceCount"] for g in acc[dim].values()),
             "groups": [{"key": key, "raceCount": acc[dim][key]["raceCount"],
                         "units": _pack_context_units(acc[dim][key]["models"])}
                        for key in allowed if key in acc[dim]]}
            for dim, allowed in CONTRIBUTION_CONTEXT_DIMS.items()]


def _context_report(acc, eligible, legacy, prior_context, days):
    dimensions = []
    for dim, allowed in CONTRIBUTION_CONTEXT_DIMS.items():
        groups = []
        for key in allowed:
            if key not in acc[dim]:
                continue
            g = acc[dim][key]
            n, day_count = g["raceCount"], g["dayCount"]
            show = n >= CONTRIBUTION_MIN_RACES and day_count >= CONTRIBUTION_MIN_DAYS
            groups.append({"key": key, "raceCount": n, "dayCount": day_count,
                           "ratesShown": show, "models": {
                model: {event: ({"agreement": round(v[0]/(n*CONTRIBUTION_SCALE), 8),
                                 "tieRate": round(v[1]/(n*CONTRIBUTION_SCALE), 8)}
                                if show else None) for event, v in events.items()}
                for model, events in g["models"].items()}})
        known = sum(g["raceCount"] for g in groups)
        older = legacy + (prior_context if dim not in CONTEXT_DIMENSIONS else 0)
        dimensions.append({"dimension": dim, "knownRaceCount": known,
                           "olderFormatRaceCount": older,
                           "contextHoldCount": eligible-older-known, "groups": groups})
    return {"version": "owner-factor-contribution-context-study-2",
            "scope": "major5", "eligibleRaceCount": eligible, "legacyRaceCount": legacy,
            "contextDayCount": days, "sameRaceSample": True,
            "independentMarginalGroups": True, "prestartGoingOnly": True,
            "explicitProgrammeClassOnly": True, "signedRosterSizeOnly": True,
            "dimensions": dimensions}

CONTRIBUTION_DAY_DOMAIN = b"ARC-RACE/owner-factor-contribution-day/v1"
CONTRIBUTION_EXTENDED_DOMAIN = b"ARC-RACE/owner-factor-contribution-day/v3"
CONTRIBUTION_SCALE = 100000000
CONTRIBUTION_MAX_DAYS = 180
CONTRIBUTION_MIN_DAYS = 3


def _contribution_day_sign(snapshot, secret):
    if type(secret) is not str or len(secret) < 16:
        raise FactorCaptureError("Signing key unavailable")
    domain = CONTRIBUTION_EXTENDED_DOMAIN if snapshot.get("version") == CONTRIBUTION_DAY_VERSION else CONTRIBUTION_DAY_DOMAIN
    key = hmac.new(secret.encode(), domain, hashlib.sha256).digest()
    raw = json.dumps(snapshot, sort_keys=True, ensure_ascii=False,
                     allow_nan=False, separators=(",", ":")).encode()
    return hmac.new(key, raw, hashlib.sha256).hexdigest()


def _contribution_model_keys(keys):
    return {"combined", *("single_" + k for k in keys),
            *("without_" + k for k in keys)}


def _validate_contribution_day(s):
    if (type(s) is not dict or set(s) != {
            "version", "policyVersion", "date", "requestedRaceCount",
            "observedRaceCount", "pendingRaceCount", "scopeResults", "unitScale",
            "researchOnly", "officialJraVerified", "formalScoreReady",
            "sourceKind", "additionalProviderReads"} | ({"contextDimensions"} if s.get("version") in (CONTRIBUTION_DAY_CONTEXT_LEGACY, CONTRIBUTION_DAY_VERSION) else set())
            or s["version"] not in (CONTRIBUTION_DAY_LEGACY, CONTRIBUTION_DAY_CONTEXT_LEGACY, CONTRIBUTION_DAY_VERSION)
            or s["policyVersion"] != OWNER_FORMAL_POLICY_VERSION
            or s["unitScale"] != CONTRIBUTION_SCALE
            or s["sourceKind"] != SOURCE
            or s["researchOnly"] is not True or s["officialJraVerified"] is not False
            or s["formalScoreReady"] is not False
            or type(s["additionalProviderReads"]) is not int or s["additionalProviderReads"] != 0):
        raise FactorCaptureError("Invalid contribution day")
    _day(s["date"])
    requested, observed, pending = (s[k] for k in (
        "requestedRaceCount", "observedRaceCount", "pendingRaceCount"))
    if (any(type(x) is not int for x in (requested, observed, pending))
            or not 1 <= observed <= requested <= 36 or pending != requested - observed
            or type(s["scopeResults"]) is not list
            or len(s["scopeResults"]) != len(CONTRIBUTION_SCOPES)):
        raise FactorCaptureError("Invalid day counts")
    any_scored = False
    for g, (scope, keys) in zip(s["scopeResults"], CONTRIBUTION_SCOPES.items()):
        if (type(g) is not dict or set(g) != {
                "scope", "raceCount", "gradeHoldCount", "models"}
                or g["scope"] != scope or type(g["raceCount"]) is not int
                or type(g["gradeHoldCount"]) is not int
                or not 0 <= g["raceCount"] <= observed
                or g["gradeHoldCount"] != observed - g["raceCount"]
                or type(g["models"]) is not dict
                or set(g["models"]) != _contribution_model_keys(keys)):
            raise FactorCaptureError("Invalid contribution scope")
        n = g["raceCount"]
        any_scored |= n > 0
        _validate_model_units(g["models"], keys, n)
    if s["version"] != CONTRIBUTION_DAY_LEGACY:
        _validate_context_dimensions(s["contextDimensions"], s["scopeResults"][1], s["version"])
    if not any_scored:
        raise FactorCaptureError("No comparable races")
    return s["date"]


def _issue_contribution_day(acc, day, requested, observed, pending, secret, context_acc):
    # Until every requested prestart race has reached its scheduled off,
    # do not freeze a partial early-day sample. Unresolved post-off results
    # are separately counted. This is NOT the complete official JRA card.
    if not observed or pending["beforeOff"] or not any(
            g["raceCount"] for g in acc.values()):
        return None
    snap = {
        "version": CONTRIBUTION_DAY_VERSION, "policyVersion": OWNER_FORMAL_POLICY_VERSION,
        "date": day, "requestedRaceCount": requested, "observedRaceCount": observed,
        "pendingRaceCount": requested-observed, "unitScale": CONTRIBUTION_SCALE,
        "scopeResults": [{
            "scope": scope, "raceCount": g["raceCount"], "gradeHoldCount": g["gradeHoldCount"],
            "models": {model: {event: [round(x * CONTRIBUTION_SCALE) for x in units]
                                for event, units in events.items()}
                       for model, events in g["models"].items()}
        } for scope, g in acc.items()],
        "sourceKind": SOURCE, "researchOnly": True, "officialJraVerified": False,
        "formalScoreReady": False, "additionalProviderReads": 0,
        "contextDimensions": _context_day_dimensions(context_acc, acc["major5"]["raceCount"]),
    }
    _validate_contribution_day(snap)
    return {"snapshot": snap, "signature": _contribution_day_sign(snap, secret)}


def verify_contribution_days(records, secret):
    """Verify and aggregate *day* receipts only; no outcome/provider read.

    Duplicates fail closed, rather than quietly inflating the sample. Each
    eligible race has equal weight, even if the daily race counts differ.
    Nothing here implies causality, optimal weights, or official results.
    """
    if type(records) is not list or not 1 <= len(records) <= CONTRIBUTION_MAX_DAYS:
        raise FactorCaptureError("Invalid contribution day collection")
    seen = set()
    totals = _contribution_accumulator()
    days_by_scope = dict.fromkeys(CONTRIBUTION_SCOPES, 0)
    observed = requested = 0
    context_totals = _context_accumulator()
    legacy = prior_context = context_days = 0
    for row in records:
        if type(row) is not dict or set(row) != {"snapshot", "signature"}:
            raise FactorCaptureError("Invalid contribution receipt")
        snap, sig = row["snapshot"], row["signature"]
        day = _validate_contribution_day(snap)
        if (day in seen or type(sig) is not str or not re.fullmatch(r"[a-f0-9]{64}", sig)
                or not hmac.compare_digest(sig, _contribution_day_sign(snap, secret))):
            raise FactorCaptureError("Invalid or duplicate contribution day")
        seen.add(day)
        observed += snap["observedRaceCount"]
        requested += snap["requestedRaceCount"]
        if snap["version"] == CONTRIBUTION_DAY_LEGACY:
            legacy += snap["scopeResults"][1]["raceCount"]
        else:
            context_days += 1
            if snap["version"] == CONTRIBUTION_DAY_CONTEXT_LEGACY:
                prior_context += snap["scopeResults"][1]["raceCount"]
            for d in snap["contextDimensions"]:
                for group in d["groups"]:
                    target = context_totals[d["dimension"]].setdefault(group["key"], _context_group())
                    target["raceCount"] += group["raceCount"]
                    target["dayCount"] += 1
                    for model, events in _context_group_units(group, snap["version"]).items():
                        for event, units in events.items():
                            for i, value in enumerate(units):
                                target["models"][model][event][i] += value
        for scope in snap["scopeResults"]:
            key = scope["scope"]
            target = totals[key]
            target["raceCount"] += scope["raceCount"]
            target["gradeHoldCount"] += scope["gradeHoldCount"]
            days_by_scope[key] += int(scope["raceCount"] > 0)
            for model, events in scope["models"].items():
                for event, units in events.items():
                    cell = target["models"][model][event]
                    for i, value in enumerate(units):
                        cell[i] += value
    scopes = []
    for scope, keys in CONTRIBUTION_SCOPES.items():
        g = totals[scope]
        n, days = g["raceCount"], days_by_scope[scope]
        show = n >= CONTRIBUTION_MIN_RACES and days >= CONTRIBUTION_MIN_DAYS
        scopes.append({
            "scope": scope, "factorKeys": list(keys), "raceCount": n,
            "gradeHoldCount": g["gradeHoldCount"], "dayCount": days, "ratesShown": show,
            "models": {model: {event: (
                {"agreement": round(v[0]/(n*CONTRIBUTION_SCALE), 8),
                 "tieRate": round(v[1]/(n*CONTRIBUTION_SCALE), 8)} if show else None)
                for event, v in events.items()} for model, events in g["models"].items()},
        })
    return {"version": "owner-factor-contribution-archive-verify-1",
            "policyVersion": OWNER_FORMAL_POLICY_VERSION,
            "verifiedDayCount": len(seen), "periodStart": min(seen), "periodEnd": max(seen),
            "requestedRaceCount": requested, "observedRaceCount": observed,
            "pendingRaceCount": requested-observed, "scopeResults": scopes,
            "contextStudy": _context_report(context_totals, totals["major5"]["raceCount"], legacy, prior_context, context_days),
            "minRaces": CONTRIBUTION_MIN_RACES, "minDays": CONTRIBUTION_MIN_DAYS,
            "sameRaceSample": True, "equalRaceWeight": True, "tiesHalfCredit": True,
            "researchOnly": True, "officialJraVerified": False, "formalScoreReady": False,
            "providerCalls": 0, "changesExistingReceipts": False, "calibrated": False}


# Current admitted result read only: pairwise high-grade group counts.
# The current report stays ephemeral; only a separate anonymous day receipt may be saved by explicit choice.
JOINT_PAIRS = ((0, 1), (2, 3), (3, 4))
JOINT_GROUPS = ("both", "one", "neither")
JOINT_MIN_RACES = 10
JOINT_MIN_DAYS = 3
JOINT_SCALE = 12252240  # lcm(1..18), exact per-race fractions
JOINT_DAY_LEGACY = 'owner-factor-joint-day-1'
JOINT_DAY_CONTEXT_LEGACY = 'owner-factor-joint-day-2'
JOINT_DAY_VERSION = 'owner-factor-joint-day-3'
JOINT_DAY_DOMAIN = b'ARC-RACE/owner-factor-joint-day/v1'
JOINT_CONTEXT_DOMAIN = b'ARC-RACE/owner-factor-joint-day/v2'
JOINT_CLASS_DOMAIN = b'ARC-RACE/owner-factor-joint-day/v3'
JOINT_CONTEXT_DIMS_V2 = {**CONTEXT_DIMENSIONS, "surfaceGoing":
    tuple(surface+"・"+going for surface in CONTEXT_DIMENSIONS["surface"]
          for going in ("良", "稍重", "重", "不良"))}
JOINT_SIZE_BANDS = ((4, 7), (8, 12), (13, 18))
JOINT_CONTEXT_DIMS = {**JOINT_CONTEXT_DIMS_V2,
    "runnerBand": tuple(f"{a}-{b}" for a, b in JOINT_SIZE_BANDS),
    "raceClass": RACE_CLASSES}


def _joint_accumulator():
    return [{
        "gradeHoldCount": 0, "groupHoldCount": 0, "raceCount": 0,
        "overlap": dict.fromkeys(("both", "left", "right", "neither"), 0),
        "groups": {g: {"heads": 0, "wins": 0, "top3": 0,
                       "winSum": 0., "top3Sum": 0., "winUnits": 0, "top3Units": 0} for g in JOINT_GROUPS},
    } for _ in JOINT_PAIRS]


def _accumulate_joint(acc, original, finish, context_acc=None, categories=None):
    # The caller has verified the prestart signature and full provisional
    # roster/finish. Only the anonymous group counters are accumulated.
    for i, (indices, pair) in enumerate(zip(JOINT_PAIRS, acc)):
        cells = {g: {"heads": 0, "wins": 0, "top3": 0} for g in JOINT_GROUPS}
        overlap = dict.fromkeys(pair["overlap"], 0)
        horses = original["horses"]
        if any(h["slots"][i][0] not in BANDS[:4] for h in horses for i in indices):
            pair["gradeHoldCount"] += 1
            continue
        for h in horses:
            left, right = (h["slots"][i][0] in ("S", "A") for i in indices)
            key = ("both" if right else "left") if left else ("right" if right else "neither")
            overlap[key] += 1
            group = cells["one" if key in ("left", "right") else key]
            place = finish[h["number"]]
            group["heads"] += 1
            group["wins"] += int(place == 1)
            group["top3"] += int(place <= 3)
        for key, count in overlap.items():
            pair["overlap"][key] += count
        if any(c["heads"] == 0 for c in cells.values()):
            pair["groupHoldCount"] += 1
            continue
        pair["raceCount"] += 1
        targets = [pair]
        if context_acc is not None:
            for dim, key in (categories or {}).items():
                bucket = context_acc[i][dim].setdefault(key, _joint_context_group())
                bucket["raceCount"] += 1
                targets.append(bucket)
        for target in targets:
            for key, cell in cells.items():
                group = target["groups"][key]
                for field, count in cell.items():
                    group[field] += count
                group["winSum"] += cell["wins"] / cell["heads"]
                group["top3Sum"] += cell["top3"] / cell["heads"]
                group["winUnits"] += cell["wins"] * JOINT_SCALE // cell["heads"]
                group["top3Units"] += cell["top3"] * JOINT_SCALE // cell["heads"]


def _joint_context_group():
    return {"raceCount": 0, "dayCount": 0,
            "groups": {g: {"heads": 0, "wins": 0, "top3": 0,
                           "winSum": 0., "top3Sum": 0.,
                           "winUnits": 0, "top3Units": 0} for g in JOINT_GROUPS}}


def _joint_context_accumulator():
    return [{dim: {} for dim in JOINT_CONTEXT_DIMS} for _ in JOINT_PAIRS]


def _joint_report(acc, observed_count):
    results = []
    for indices, pair in zip(JOINT_PAIRS, acc):
        n = pair["raceCount"]
        show = n >= JOINT_MIN_RACES
        results.append({
            "factorKeys": [FACTORS[i] for i in indices],
            "gradeHoldCount": pair["gradeHoldCount"],
            "groupHoldCount": pair["groupHoldCount"], "raceCount": n,
            "overlap": dict(pair["overlap"]), "ratesShown": show,
            "groups": {g: {"heads": v["heads"], "wins": v["wins"], "top3": v["top3"],
                           "meanWin": round(v["winSum"] / n, 8) if show else None,
                           "meanTop3": round(v["top3Sum"] / n, 8) if show else None}
                       for g, v in pair["groups"].items()},
        })
    return {"version": "owner-factor-joint-daily-study-1",
            "policyVersion": OWNER_FORMAL_POLICY_VERSION,
            "observedRaceCount": observed_count, "minRaces": JOINT_MIN_RACES,
            "pairResults": results, "sameRaceSample": True, "equalRaceWeight": True,
            "researchOnly": True, "officialJraVerified": False, "formalScoreReady": False,
            "actualPurchase": False, "additionalProviderReads": 0, "stored": False}


def _joint_day_sign(snap, secret):
    if type(secret) is not str or len(secret) < 16:
        raise FactorCaptureError("Signing key unavailable")
    domain = {JOINT_DAY_CONTEXT_LEGACY: JOINT_CONTEXT_DOMAIN,
              JOINT_DAY_VERSION: JOINT_CLASS_DOMAIN}.get(snap.get("version"), JOINT_DAY_DOMAIN)
    key = hmac.new(secret.encode(), domain, hashlib.sha256).digest()
    raw = json.dumps(snap, sort_keys=True, ensure_ascii=False,
                     allow_nan=False, separators=(",", ":")).encode()
    return hmac.new(key, raw, hashlib.sha256).hexdigest()


_JOINT_DAY_FLAGS = {"version": JOINT_DAY_LEGACY, "policyVersion": OWNER_FORMAL_POLICY_VERSION,
                    "unitScale": JOINT_SCALE, "researchOnly": True,
                    "officialJraVerified": False, "formalScoreReady": False,
                    "actualPurchase": False, "additionalProviderReads": 0,
                    "sourceKind": SOURCE}
_JOINT_FIELDS = ("heads", "wins", "top3", "winUnits", "top3Units")


def _joint_require(ok):
    if not ok:
        raise FactorCaptureError("Invalid joint day")


def _validate_joint_groups(groups, n):
    require = _joint_require
    require(type(groups) is dict and set(groups) == set(JOINT_GROUPS))
    for g in groups.values():
        require(type(g) is dict and set(g) == set(_JOINT_FIELDS)
                and all(type(v) is int and v >= 0 for v in g.values()))
        h, w, t, wu, tu = (g[k] for k in _JOINT_FIELDS)
        require(n <= h <= 18*n and w <= n and w <= t <= min(h, 3*n)
                and 0 <= wu <= tu <= n*JOINT_SCALE
                and w*JOINT_SCALE <= 18*wu <= 18*w*JOINT_SCALE
                and t*JOINT_SCALE <= 18*tu <= 18*t*JOINT_SCALE)
    require(sum(g["wins"] for g in groups.values()) == n
            and sum(g["top3"] for g in groups.values()) == 3*n
            and 3*n <= sum(g["heads"] for g in groups.values()) <= 18*n)


def _joint_context_daily(acc):
    # Compact anonymous marginal buckets: [category, common R, 3 groups x 5 counts].
    # No race coordinate, horse identifiers or result ordering.
    return [[{"dimension": dim, "groups": [
        [key, bucket["raceCount"], [bucket["groups"][g][k]
         for g in JOINT_GROUPS for k in _JOINT_FIELDS]]
        for key in allowed if (bucket := by_dim[dim].get(key)) is not None]}
        for dim, allowed in JOINT_CONTEXT_DIMS.items()] for by_dim in acc]


def _joint_unpack_groups(units):
    _joint_require(type(units) is list and len(units) == len(JOINT_GROUPS)*len(_JOINT_FIELDS))
    return {g: dict(zip(_JOINT_FIELDS, units[i*len(_JOINT_FIELDS):(i+1)*len(_JOINT_FIELDS)]))
            for i, g in enumerate(JOINT_GROUPS)}


def _validate_joint_context(context, parents, dimensions):
    require = _joint_require
    require(type(context) is list and len(context) == len(JOINT_PAIRS))
    for dims, parent in zip(context, parents):
        require(type(dims) is list and len(dims) == len(dimensions))
        known = {}
        slices = {}
        for entry, (dim, allowed) in zip(dims, dimensions.items()):
            require(type(entry) is dict and set(entry) == {"dimension", "groups"}
                    and entry["dimension"] == dim and type(entry["groups"]) is list
                    and len(entry["groups"]) <= len(allowed))
            seen, n_total = set(), 0
            units = _joint_context_group()["groups"]
            slices[dim] = {}
            for row in entry["groups"]:
                require(type(row) is list and len(row) == 3)
                key, n, flat = row
                require(type(key) is str and key in allowed and key not in seen
                        and type(n) is int and 1 <= n <= parent["raceCount"])
                seen.add(key)
                n_total += n
                groups = _joint_unpack_groups(flat)
                _validate_joint_groups(groups, n)
                if dim == "runnerBand":
                    low, high = map(int, key.split("-"))
                    total_heads = sum(g["heads"] for g in groups.values())
                    require(low*n <= total_heads <= high*n)
                slices[dim][key] = n
                for g in JOINT_GROUPS:
                    for field in _JOINT_FIELDS:
                        units[g][field] += groups[g][field]
            require(n_total <= parent["raceCount"])
            known[dim] = n_total
            for g in JOINT_GROUPS:
                for field in _JOINT_FIELDS:
                    v, ceiling = units[g][field], parent["groups"][g][field]
                    require(v <= ceiling and (n_total != parent["raceCount"] or v == ceiling))
        require(known["venue"] == parent["raceCount"]
                and known["surface"] == known["distanceBand"]
                and known["surfaceGoing"] <= known["surface"])
        if "runnerBand" in dimensions:
            require(known["runnerBand"] == parent["raceCount"])
        for surface in CONTEXT_DIMENSIONS["surface"]:
            require(sum(n for key, n in slices["surfaceGoing"].items() if key.startswith(surface+"・"))
                    <= slices["surface"].get(surface, 0))


def _validate_joint_day(s):
    require = _joint_require
    require(type(s) is dict and s.get("version") in (JOINT_DAY_LEGACY, JOINT_DAY_CONTEXT_LEGACY, JOINT_DAY_VERSION))
    contextual = s["version"] != JOINT_DAY_LEGACY
    flags = {**_JOINT_DAY_FLAGS, "version": s["version"]}
    require(set(s) == set(flags) | {
        "date", "requestedRaceCount", "observedRaceCount", "pendingRaceCount", "pairResults"}
        | ({"contextPairs"} if contextual else set()))
    require(all(type(s[k]) is type(v) and s[k] == v for k, v in flags.items()))
    _day(s["date"])
    req, obs, pending = (s[k] for k in ("requestedRaceCount", "observedRaceCount", "pendingRaceCount"))
    require(all(type(x) is int for x in (req, obs, pending)) and
            1 <= obs <= req <= 36 and pending == req - obs)
    require(type(s["pairResults"]) is list and len(s["pairResults"]) == len(JOINT_PAIRS))
    for idx, p in zip(JOINT_PAIRS, s["pairResults"]):
        require(type(p) is dict and set(p) == {"factorKeys", "raceCount",
                "gradeHoldCount", "groupHoldCount", "groups"})
        require(p["factorKeys"] == [FACTORS[i] for i in idx])
        n, grade, hold = (p[k] for k in ("raceCount", "gradeHoldCount", "groupHoldCount"))
        require(all(type(x) is int and 0 <= x <= obs for x in (n, grade, hold)) and n+grade+hold == obs)
        _validate_joint_groups(p["groups"], n)
    require(any(p["raceCount"] for p in s["pairResults"]))
    if contextual:
        _validate_joint_context(s["contextPairs"], s["pairResults"],
                                JOINT_CONTEXT_DIMS if s["version"] == JOINT_DAY_VERSION else JOINT_CONTEXT_DIMS_V2)
    return s["date"]


def _issue_joint_day(acc, day, requested, observed, pending, secret, source_read_count, context_acc):
    if source_read_count != 1 or not observed or pending["beforeOff"] or not any(p["raceCount"] for p in acc):
        return None
    snap = {**_JOINT_DAY_FLAGS, "version": JOINT_DAY_VERSION,
            "contextPairs": _joint_context_daily(context_acc),
            "date": day, "requestedRaceCount": requested,
            "observedRaceCount": observed, "pendingRaceCount": requested-observed,
            "pairResults": [{"factorKeys": [FACTORS[i] for i in idx],
                **{k: p[k] for k in ("raceCount", "gradeHoldCount", "groupHoldCount")},
                "groups": {g: {k: v[k] for k in _JOINT_FIELDS} for g, v in p["groups"].items()}}
                for idx, p in zip(JOINT_PAIRS, acc)]}
    _validate_joint_day(snap)
    return {"snapshot": snap, "signature": _joint_day_sign(snap, secret)}


def _joint_context_report(contexts, totals, legacy, prior_context, context_days):
    results = []
    for i, (indices, by_dim) in enumerate(zip(JOINT_PAIRS, contexts)):
        eligible = totals[i]["raceCount"]
        dims = []
        for dim, allowed in JOINT_CONTEXT_DIMS.items():
            groups = []
            for key in allowed:
                bucket = by_dim[dim].get(key)
                if bucket is None:
                    continue
                n, days = bucket["raceCount"], bucket["dayCount"]
                show = n >= JOINT_MIN_RACES and days >= JOINT_MIN_DAYS
                groups.append({"key": key, "raceCount": n, "dayCount": days, "ratesShown": show,
                    "groups": {g: {"heads": counts["heads"], "wins": counts["wins"], "top3": counts["top3"],
                        "meanWin": round(counts["winUnits"]/(JOINT_SCALE*n), 8) if show else None,
                        "meanTop3": round(counts["top3Units"]/(JOINT_SCALE*n), 8) if show else None}
                        for g, counts in bucket["groups"].items()}})
            known = sum(row["raceCount"] for row in groups)
            older = legacy[i] + (prior_context[i] if dim not in JOINT_CONTEXT_DIMS_V2 else 0)
            dims.append({"dimension": dim, "knownRaceCount": known,
                         "olderFormatRaceCount": older,
                         "contextHoldCount": eligible-older-known, "groups": groups})
        results.append({"factorKeys": [FACTORS[j] for j in indices],
                        "eligibleRaceCount": eligible, "legacyRaceCount": legacy[i],
                        "contextDayCount": context_days[i], "dimensions": dims})
    return {"version": "owner-factor-joint-context-study-2", "sameRaceSample": True,
            "independentMarginalGroups": True, "prestartGoingOnly": True,
            "explicitProgrammeClassOnly": True, "signedRosterSizeOnly": True, "pairResults": results}


def verify_joint_days(records, secret):
    # Only anonymous day receipts; distinct dates and race-equal aggregation.
    if type(records) is not list or not 1 <= len(records) <= 180:
        raise FactorCaptureError("Invalid joint day collection")
    seen, requested, observed = set(), 0, 0
    totals, days = _joint_accumulator(), [0]*len(JOINT_PAIRS)
    contexts = _joint_context_accumulator()
    legacy = [0]*len(JOINT_PAIRS)
    prior_context = [0]*len(JOINT_PAIRS)
    context_days = [0]*len(JOINT_PAIRS)
    for row in records:
        if type(row) is not dict or set(row) != {"snapshot", "signature"}:
            raise FactorCaptureError("Invalid joint day receipt")
        snap, sig = row["snapshot"], row["signature"]
        day = _validate_joint_day(snap)
        if (day in seen or type(sig) is not str or not re.fullmatch(r"[a-f0-9]{64}", sig)
                or not hmac.compare_digest(sig, _joint_day_sign(snap, secret))):
            raise FactorCaptureError("Invalid or duplicate joint day")
        seen.add(day)
        requested += snap["requestedRaceCount"]
        observed += snap["observedRaceCount"]
        for i, p in enumerate(snap["pairResults"]):
            if snap["version"] == JOINT_DAY_LEGACY:
                legacy[i] += p["raceCount"]
            else:
                if snap["version"] == JOINT_DAY_CONTEXT_LEGACY:
                    prior_context[i] += p["raceCount"]
                context_days[i] += int(p["raceCount"] > 0)
                for d in snap["contextPairs"][i]:
                    for key, count, flat in d["groups"]:
                        target = contexts[i][d["dimension"]].setdefault(key, _joint_context_group())
                        target["raceCount"] += count
                        target["dayCount"] += 1
                        for g, values in _joint_unpack_groups(flat).items():
                            for field, value in values.items():
                                target["groups"][g][field] += value
            target = totals[i]
            days[i] += int(p["raceCount"] > 0)
            for k in ("raceCount", "gradeHoldCount", "groupHoldCount"):
                target[k] += p[k]
            for g in JOINT_GROUPS:
                for k in _JOINT_FIELDS:
                    target["groups"][g][k] += p["groups"][g][k]
    pairs = []
    for i, (idx, p) in enumerate(zip(JOINT_PAIRS, totals)):
        n = p["raceCount"]
        show = n >= JOINT_MIN_RACES and days[i] >= JOINT_MIN_DAYS
        pairs.append({"factorKeys": [FACTORS[j] for j in idx],
            **{k: p[k] for k in ("raceCount", "gradeHoldCount", "groupHoldCount")},
            "dayCount": days[i], "ratesShown": show,
            "groups": {g: {"heads": v["heads"], "wins": v["wins"], "top3": v["top3"],
                       "meanWin": round(v["winUnits"]/(JOINT_SCALE*n), 8) if show else None,
                       "meanTop3": round(v["top3Units"]/(JOINT_SCALE*n), 8) if show else None}
                       for g, v in p["groups"].items()}})
    return {"version": "owner-factor-joint-archive-verify-1",
            "policyVersion": OWNER_FORMAL_POLICY_VERSION, "verifiedDayCount": len(seen),
            "periodStart": min(seen), "periodEnd": max(seen), "requestedRaceCount": requested,
            "observedRaceCount": observed, "pendingRaceCount": requested-observed,
            "pairResults": pairs, "contextStudy": _joint_context_report(contexts, totals, legacy, prior_context, context_days),
            "minRaces": JOINT_MIN_RACES, "minDays": JOINT_MIN_DAYS,
            "sameRaceSample": True, "equalRaceWeight": True, "researchOnly": True,
            "officialJraVerified": False, "formalScoreReady": False, "actualPurchase": False,
            "providerCalls": 0, "changesExistingReceipts": False}


def issue_factor_outcomes(receipts, rows, secret, day, *, now, source_read_count, course_context_receipts=None):
    current = _stamp(now)
    if (type(source_read_count) is not int or source_read_count not in (0,1)
            or (source_read_count == 0 and rows)):
        raise FactorCaptureError("Unexpected result source read count")
    originals = verify_factor_captures(receipts, secret, day)
    groups = _provider_groups(rows, day)
    observations = []
    contribution = _contribution_accumulator()
    joint = _joint_accumulator()
    joint_context = _joint_context_accumulator()
    context_acc = _context_accumulator()
    context_index = _context_index(course_context_receipts)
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
        categories = _context_categories(original, context_index, secret, include_going=True)
        categories["runnerBand"] = next(f"{lo}-{hi}" for lo, hi in JOINT_SIZE_BANDS if lo <= n <= hi)
        if original.get("raceClass") in RACE_CLASSES:
            categories["raceClass"] = original["raceClass"]
        _accumulate_contribution(contribution, original, finish, context_acc,
                                 {k: v for k, v in categories.items() if k in CONTRIBUTION_CONTEXT_DIMS})
        _accumulate_joint(joint, original, finish, joint_context, categories)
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
        "factorJointDailyStudy":_joint_report(joint, len(observations)),
        "factorJointDayReceipt":_issue_joint_day(joint, day, len(originals), len(observations), pending, secret, source_read_count, joint_context),
        "factorContributionDayReceipt":_issue_contribution_day(
            contribution, day, len(originals), len(observations), pending, secret, context_acc),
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
