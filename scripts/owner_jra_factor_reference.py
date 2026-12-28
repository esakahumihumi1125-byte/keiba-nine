"""Signed comparison of already-signed research records with a server JRA candidate.

Not an official result attestation. No requests, candidate storage, odds, names,
raw finish order, prediction, settlement or payment. Only a trusted server
handler may pass the freshly parsed candidate (never accept it from a client).
"""
import hashlib
import hmac
import json
import re

from owner_factor_observation_receipts import (
    FACTORS, FactorCaptureError, _stamp, verify_factor_captures,
)
from owner_factor_outcome_review import BANDS, verify_factor_outcomes

VERSION = "owner-jra-factor-reference-lock-1"
REPORT = "owner-jra-factor-reference-review-1"
DOMAIN = b"ARC-RACE/owner-jra-factor-reference/v1"
CATEGORIES = ("matched", "different", "hold")
FIELDS = {"version", "date", "track", "race", "prestartSignature", "outcomeSignature",
          "categories", "researchOnly", "officialJraVerified", "formalScoreReady",
          "actualPurchase"}


def _sign(snap, secret):
    if type(secret) is not str or len(secret) < 16:
        raise FactorCaptureError("Signing key unavailable")
    key = hmac.new(secret.encode(), DOMAIN, hashlib.sha256).digest()
    raw = json.dumps(snap, sort_keys=True, ensure_ascii=False, allow_nan=False,
                     separators=(",", ":")).encode()
    return hmac.new(key, raw, hashlib.sha256).hexdigest()


def _records(prestart, outcome, secret, day, track, race):
    compact = day.replace("-", "")
    p = verify_factor_captures([prestart], secret, compact)[0]
    o = verify_factor_outcomes([outcome], [prestart], secret, compact)[0]
    if p["track"] != track or p["race"] != race or type(race) is not int:
        raise FactorCaptureError("Unrelated research record")
    return p, o


def _report(status, *, reason=None, verified=False, receipt=None):
    return {"version": REPORT, "status": status, "reason": reason,
            "researchReceiptsVerified": verified, "receipt": receipt,
            "researchOnly": True, "officialJraVerified": False,
            "formalScoreReady": False, "actualPurchase": False,
            "additionalProviderReads": 0}


def _check_candidate(c, day, track, race):
    return (type(c) is dict and c.get("version") == "owner-jra-public-result-probe-1"
            and (c.get("date"), c.get("track"), c.get("race")) == (day, track, race)
            and type(c.get("sourceReadCount")) is int and c["sourceReadCount"] == 1
            and all(c.get(k) is True for k in ("sourceHostAllowlisted",
                "visibleRaceIdentityMatched", "payoutLayoutParsed", "podiumChecked",
                "payoutMatchesDisplayedPodium", "researchOnly"))
            and all(c.get(k) is False for k in ("officialJraVerified", "sourceAuthenticityAttested",
                "finalityVerified", "refundsVerified", "settlementReady", "actualPurchase",
                "changesExistingReceipts", "changesExistingRoi")))


def issue_jra_factor_reference(prestart, outcome, candidate, secret, day, track, race, *, now):
    """Verify both HMACs then compare one source-bound candidate.

    Holds never issue a completed receipt. The user's existing candidate payout
    response still stands on its own. A match is a grade-band count match,
    not proof of individual finish order, JRA authenticity, or formal grading.
    """
    try:
        p, o = _records(prestart, outcome, secret, day, track, race)
    except (ValueError, KeyError, TypeError, ArithmeticError):
        return _report("record_unverified", reason="record_signature")
    if not _check_candidate(candidate, day, track, race):
        return _report("held", reason="candidate_contract", verified=True)
    r = candidate.get("researchRosterCandidate")
    tickets = candidate.get("trifectaCandidates")
    mask = sum(1 << (h["number"] - 1) for h in p["horses"])
    if (candidate.get("podiumShape") != "single_third_place"
            or type(r) is not dict or set(r) != {"runnerCount", "horseNumberMask"}
            or type(r["runnerCount"]) is not int or type(r["horseNumberMask"]) is not int
            or r["runnerCount"] != p["runnerCount"] or r["horseNumberMask"] != mask
            or type(tickets) is not list or len(tickets) != 1
            or type(tickets[0]) is not dict):
        return _report("held", reason="roster", verified=True)
    ticket = tickets[0].get("ticket")
    if (type(ticket) is not list or len(ticket) != 3
            or any(type(n) is not int or not 1 <= n <= 18 or not mask & (1 << (n-1))
                   for n in ticket) or len(set(ticket)) != 3):
        return _report("held", reason="roster", verified=True)
    time = candidate.get("displayedPostTime")
    try:
        if type(time) is not str or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", time):
            raise FactorCaptureError("Missing candidate post time")
        off = _stamp(day + "T" + time + ":00+09:00")
        if not (_stamp(p["capturedAt"]) < off == _stamp(p["scheduledOffAt"])
                < _stamp(now) and off <= _stamp(o["observedAt"]) <= _stamp(now)):
            raise FactorCaptureError("Inconsistent observation time")
    except (ValueError, TypeError):
        return _report("held", reason="timing", verified=True)
    positions = {number: pos for pos, number in enumerate(ticket, 1)}
    categories = []
    for i in range(len(FACTORS)):
        if any(h["slots"][i][0] == "未評価" for h in p["horses"]):
            categories.append("hold")
            continue
        counts = [[0,0,0,0] for _ in BANDS]
        for h in p["horses"]:
            cell = counts[BANDS.index(h["slots"][i][0])]
            place = positions.get(h["number"], 4)
            cell[0] += 1
            for limit in (1,2,3):
                cell[limit] += int(place <= limit)
        categories.append("matched" if counts == o["counts"][i] else "different")
    if all(c == "hold" for c in categories):
        return _report("held", reason="unassessed", verified=True)
    snap = {"version": VERSION, "date": p["date"], "track": track, "race": race,
            "prestartSignature": prestart["signature"], "outcomeSignature": outcome["signature"],
            "categories": categories, "researchOnly": True, "officialJraVerified": False,
            "formalScoreReady": False, "actualPurchase": False}
    return _report("compared", verified=True, receipt={"snapshot": snap, "signature": _sign(snap, secret)})


def verify_jra_factor_reference(row, prestart, outcome, secret, day, track, race):
    """Revalidate a stored classification against its exact original pair.

    This verifies the research signature only, never JRA finality.
    """
    p, _ = _records(prestart, outcome, secret, day, track, race)
    if type(row) is not dict or set(row) != {"snapshot", "signature"}:
        raise FactorCaptureError("Invalid reference receipt")
    s, sig = row["snapshot"], row["signature"]
    if (type(s) is not dict or set(s) != FIELDS or s["version"] != VERSION
            or (s["date"], s["track"], s["race"]) != (p["date"], track, race)
            or type(s["race"]) is not int or s["prestartSignature"] != prestart["signature"]
            or s["outcomeSignature"] != outcome["signature"]
            or s["researchOnly"] is not True or s["officialJraVerified"] is not False
            or s["formalScoreReady"] is not False or s["actualPurchase"] is not False
            or type(s["categories"]) is not list or len(s["categories"]) != len(FACTORS)
            or any(c not in CATEGORIES for c in s["categories"])
            or all(c == "hold" for c in s["categories"])
            or any((c == "hold") != any(h["slots"][i][0] == "未評価" for h in p["horses"])
                   for i,c in enumerate(s["categories"]))
            or type(sig) is not str or not re.fullmatch(r"[a-f0-9]{64}",sig)
            or not hmac.compare_digest(sig, _sign(s,secret))):
        raise FactorCaptureError("Invalid research reference signature or binding")
    return s


def _same_capture_course_context(lock, prestart, secret, *, include_going=False):
    """Verify a previously issued neutral context lock, not client metadata.

    Both receipt types are issued at the same final server gate. Different
    captures of a repeated race coordinate are deliberately NOT joined.
    Return only the course fields required for this diagnostic.
    """
    from owner_draw_weight_study import verify_draw_locks
    c = verify_draw_locks([lock], secret, prestart["date"])[0]
    if (any(c[k] != prestart[k] for k in ("date", "track", "race", "runnerCount"))
            or _stamp(c["capturedAt"]) != _stamp(prestart["capturedAt"])
            or _stamp(c["scheduledOffAt"]) != _stamp(prestart["scheduledOffAt"])
            or [r[0] for r in c["runners"]] != [h["number"] for h in prestart["horses"]]):
        raise FactorCaptureError("Course context not bound to the same capture")
    fields = ("surface", "distanceM", "turn", "going") if include_going else ("surface", "distanceM", "turn")
    return {k: c[k] for k in fields}


def verify_calibration_batch(records, secret):
    """Recheck bounded existing receipts; never fetch, store, or attest results.

    The client uses verified pairs for time-ordered historical training. A
    verified reference classification selects retrospective evaluation targets
    only; it has no issuance timestamp and must not select training samples.
    """
    if type(records) is not list or not 1 <= len(records) <= 12:
        raise FactorCaptureError("Invalid verification batch")
    _sign({}, secret)  # fail closed for an unavailable signing key
    checked, seen = [], set()
    for i, item in enumerate(records):
        if type(item) is not dict or set(item) not in ({"prestart", "outcome", "reference"},
                {"prestart", "outcome", "reference", "courseContext"},
                {"prestart", "outcome", "reference", "courseContext", "includeGoing"}):
            raise FactorCaptureError("Invalid verification item")
        with_context = "courseContext" in item
        with_going = "includeGoing" in item
        if with_going and item["includeGoing"] is not True:
            raise FactorCaptureError("Invalid going opt-in")
        row = dict(index=i, pairVerified=False, referenceStatus="invalid",
                   prestartSignature=None, outcomeSignature=None,
                   referenceSignature=None, categories=None)
        if with_context:
            row.update(courseContextStatus="invalid", courseContextSignature=None,
                       courseContext=None)
        p, o, ref = item["prestart"], item["outcome"], item["reference"]
        try:
            s = p["snapshot"]
            d, track, race = s["date"], s["track"], s["race"]
            if type(d) is not str or not re.fullmatch(r"20[0-9]{6}", d):
                raise FactorCaptureError("Invalid race date")
            day = d[:4] + "-" + d[4:6] + "-" + d[6:]
            prestart, _ = _records(p, o, secret, day, track, race)
        except (ValueError, KeyError, TypeError, ArithmeticError, AttributeError):
            checked.append(row)
            continue
        identity = (d, track, race)
        if identity in seen:
            raise FactorCaptureError("Duplicate verified race")
        seen.add(identity)
        row.update(pairVerified=True, prestartSignature=p["signature"],
                   outcomeSignature=o["signature"],
                   referenceStatus="missing" if ref is None else "invalid")
        if ref is not None:
            try:
                verified = verify_jra_factor_reference(ref, p, o, secret, day, track, race)
                row.update(referenceStatus="verified", referenceSignature=ref["signature"],
                           categories=verified["categories"][:])
            except (ValueError, KeyError, TypeError, ArithmeticError, AttributeError):
                pass
        if with_context:
            lock = item["courseContext"]
            if lock is None:
                row["courseContextStatus"] = "missing"
            else:
                try:
                    context = _same_capture_course_context(lock, prestart, secret, include_going=with_going)
                    row.update(courseContextStatus="verified",
                               courseContextSignature=lock["signature"], courseContext=context)
                except (ValueError, KeyError, TypeError, ArithmeticError, AttributeError):
                    pass
        checked.append(row)
    return dict(version="owner-jra-calibration-verification-1", records=checked,
                researchOnly=True, officialJraVerified=False, formalScoreReady=False,
                actualPurchase=False, additionalProviderReads=0)
