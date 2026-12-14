"""Parse local JRA-VAN JV-Data HR payouts without odds or popularity.

The layout follows the owner-licensed JV-Data 4.9.0.1 HR record (719 bytes).
This module is pure and offline: it performs no JV-Link or network call, writes
nothing, and never promotes a supplied byte string to JRA website authenticity.
It can produce a bounded reference comparison against already signed research-79
pre-start receipts.  Official JRA website verification remains separate.
"""
from datetime import datetime, timedelta, timezone

from jrdb_program_preview import TRACKS
from owner_rebound_receipts import WatchReceiptError, _timestamp
from owner_research6_draft_receipts import (
    verify_research6_draft_receipts, DraftReceiptError,
)


VERSION = "owner-jvdata-hr-result-reference-1"
RECORD_LENGTH = 719
MAX_RACES = 36
MAX_PAYOUT = 1_000_000_000
JST = timezone(timedelta(hours=9))


class HrResultError(ValueError):
    """Safe fixed error; never includes licensed record bytes or secrets."""


def _ascii(raw, start, end):
    try:
        return raw[start:end].decode("ascii")
    except (AttributeError, UnicodeDecodeError):
        raise HrResultError("Invalid HR record encoding") from None


def _calendar(compact):
    try:
        return datetime.strptime(compact, "%Y%m%d").strftime("%Y%m%d")
    except (TypeError, ValueError):
        raise HrResultError("Invalid HR calendar date") from None


def _number(value, low, high, label):
    if not value.isdigit():
        raise HrResultError("Invalid HR " + label)
    number = int(value)
    if not low <= number <= high:
        raise HrResultError("Invalid HR " + label)
    return number


def parse_hr_record(raw, expected_day=None):
    """Return only race identity, exact 3連単 payouts, and refund horse numbers.

    Popularity bytes are deliberately ignored. Data division 1 is the finalized
   速報 record and 2 is the Monday result record. A cancelled race (9) is kept
    as a separate status. A withdrawal (0) carries only identity and date.
    """
    if (type(raw) is not bytes or len(raw) != RECORD_LENGTH
            or raw[:2] != b"HR" or raw[-2:] != b"\r\n"):
        raise HrResultError("Unsupported HR record")
    division = _ascii(raw, 2, 3)
    if division not in ("0", "1", "2", "9"):
        raise HrResultError("Unusable HR data division")
    created = _calendar(_ascii(raw, 3, 11))
    day = _calendar(_ascii(raw, 11, 19))
    if expected_day is not None and day != _calendar(expected_day):
        raise HrResultError("HR day mismatch")
    if created < day:
        raise HrResultError("HR creation predates race")
    track_code = _ascii(raw, 19, 21)
    track = TRACKS.get(track_code)
    if track is None:
        raise HrResultError("Unknown central racecourse")
    race = _number(_ascii(raw, 25, 27), 1, 12, "race")
    if division == "0":
        return {"date": day, "track": track, "race": race,
                "recordCreatedDate": created, "dataDivision": division}
    registered = _number(_ascii(raw, 27, 29), 1, 28, "registered count")
    starters = _number(_ascii(raw, 29, 31), 0, registered, "starter count")
    flags = (_ascii(raw, 39, 40), _ascii(raw, 48, 49),
             _ascii(raw, 57, 58))
    if any(value not in ("0", "1") for value in flags):
        raise HrResultError("Invalid HR trifecta flags")
    unestablished, special, refund = map(lambda value: value == "1", flags)
    horse_flags = _ascii(raw, 58, 86)
    if len(horse_flags) != 28 or any(value not in "01" for value in horse_flags):
        raise HrResultError("Invalid HR refund horses")
    refund_horses = [index + 1 for index, value in enumerate(horse_flags)
                     if value == "1"]
    if refund != bool(refund_horses):
        # Some exotic refund shapes cannot be safely inferred from horse flags.
        raise HrResultError("HR refund flags are incomplete")
    payouts, seen = [], set()
    for index in range(6):
        start = 603 + index * 19
        combination = _ascii(raw, start, start + 6)
        payout_text = _ascii(raw, start + 6, start + 15)
        if combination.strip(" 0") == "" and payout_text.strip() == "":
            continue
        if (not combination.isdigit() or len(combination) != 6
                or not payout_text.strip().isdigit()):
            raise HrResultError("Invalid HR trifecta payout")
        ticket = tuple(int(combination[pos:pos + 2]) for pos in (0, 2, 4))
        payout = int(payout_text)
        if (any(not 1 <= number <= 18 for number in ticket)
                or len(set(ticket)) != 3 or ticket in seen
                or not 100 <= payout <= MAX_PAYOUT):
            raise HrResultError("Invalid HR trifecta payout")
        seen.add(ticket)
        payouts.append({"ticket": list(ticket), "payoutYen": payout})
    cancelled = division == "9"
    exact = (not cancelled and not unestablished and not special
             and bool(payouts))
    return {
        "version": VERSION, "date": day, "track": track, "race": race,
        "recordCreatedDate": created, "dataDivision": division,
        "status": "cancelled" if cancelled else "settled",
        "registeredRunnerCount": registered, "starterCount": starters,
        "trifectaPayouts": payouts,
        "trifectaRefundHorseNumbers": refund_horses,
        "trifectaUnestablished": unestablished,
        "trifectaSpecialPayout": special,
        "exactTrifectaReferenceReady": exact,
        "recordStructureVerified": True,
        "jvDataSourceAuthenticityVerified": False,
        "officialJraWebsiteVerified": False,
        "settlementReady": False,
        "oddsUsed": False, "popularityUsed": False,
    }


def normalize_hr_day(records, day):
    """Select the newest HR revision per race, omitting withdrawn or disputed results.

    HR records carry dates without times. A withdrawal takes priority over
    same-date payouts because their relative order is unknown. A payout
    and cancellation dated the same day also leave the race unresolved,
    as do differing records at the highest revision rank.
    """
    day = _calendar(day)
    if not isinstance(records, (list, tuple)) or len(records) > 2000:
        raise HrResultError("Invalid HR collection")
    chosen, conflicting = {}, set()
    statuses = {}
    for raw in records:
        row = parse_hr_record(raw, day)
        key = row["track"], row["race"]
        rank = (row["recordCreatedDate"], {"9": 0, "1": 1, "2": 2, "0": 3}[row["dataDivision"]])
        if row["dataDivision"] != "0":
            statuses.setdefault((key, rank[0]), set()).add(row["status"])
        current = chosen.get(key)
        if current is None or rank > current[0]:
            chosen[key] = (rank, row)
            conflicting.discard(key)
        elif rank == current[0] and row != current[1]:
            conflicting.add(key)
    held = {key for key, (rank, _) in chosen.items()
            if len(statuses.get((key, rank[0]), ())) > 1}
    held.update(conflicting)
    if len(chosen) > MAX_RACES:
        raise HrResultError("Too many HR races")
    return [chosen[key][1] for key in sorted(chosen)
            if key not in held and chosen[key][1]["dataDivision"] != "0"]


def compare_research79_with_hr(receipts, secret, day, hr_records, *, now=None):
    """Reference-only 100-yen comparison; never writes official ROI or receipts."""
    return _compare_research79(receipts, secret, day,
                               normalize_hr_day(hr_records, day), now=now)


def _validate_normalized_report(report, day):
    """Accept only the exact sanitized JSON emitted by the local reader."""
    day = _calendar(day)
    if (not isinstance(report, dict)
            or report.get("version") != "owner-jvlink-local-hr-day-reference-1"
            or report.get("date") != day
            or report.get("privateOwnerOnly") is not True
            or report.get("localJvLinkRead") is not True
            or report.get("recordStructureVerified") is not True
            or report.get("jvDataSourceAuthenticityVerified") is not False
            or report.get("officialJraWebsiteVerified") is not False
            or report.get("settlementReady") is not False
            or report.get("oddsUsed") is not False
            or report.get("popularityUsed") is not False
            or report.get("actualPurchase") is not False
            or report.get("changesExistingReceipts") is not False
            or report.get("changesOfficialRoi") is not False
            or type(report.get("raceCount")) is not int
            or not 0 <= report["raceCount"] <= MAX_RACES
            or not isinstance(report.get("races"), list)
            or len(report["races"]) != report["raceCount"]):
        raise HrResultError("Invalid sanitized HR report")
    keys = {
        "version", "date", "track", "race", "recordCreatedDate",
        "dataDivision", "status", "registeredRunnerCount", "starterCount",
        "trifectaPayouts", "trifectaRefundHorseNumbers",
        "trifectaUnestablished", "trifectaSpecialPayout",
        "exactTrifectaReferenceReady", "recordStructureVerified",
        "jvDataSourceAuthenticityVerified", "officialJraWebsiteVerified",
        "settlementReady", "oddsUsed", "popularityUsed",
    }
    clean, seen_races = [], set()
    for row in report["races"]:
        if not isinstance(row, dict) or set(row) != keys:
            raise HrResultError("Invalid sanitized HR race")
        try:
            created = _calendar(row["recordCreatedDate"])
        except (KeyError, TypeError):
            raise HrResultError("Invalid sanitized HR race") from None
        track, race, division = row.get("track"), row.get("race"), row.get("dataDivision")
        if (row.get("version") != VERSION or row.get("date") != day
                or track not in set(TRACKS.values())
                or type(race) is not int or not 1 <= race <= 12
                or (track, race) in seen_races or created < day
                or division not in ("1", "2", "9")
                or row.get("status") != ("cancelled" if division == "9" else "settled")
                or type(row.get("registeredRunnerCount")) is not int
                or not 1 <= row["registeredRunnerCount"] <= 28
                or type(row.get("starterCount")) is not int
                or not 0 <= row["starterCount"] <= row["registeredRunnerCount"]
                or any(row.get(flag) is not False for flag in (
                    "jvDataSourceAuthenticityVerified", "officialJraWebsiteVerified",
                    "settlementReady", "oddsUsed", "popularityUsed"))
                or row.get("recordStructureVerified") is not True
                or type(row.get("trifectaUnestablished")) is not bool
                or type(row.get("trifectaSpecialPayout")) is not bool
                or type(row.get("exactTrifectaReferenceReady")) is not bool):
            raise HrResultError("Invalid sanitized HR race")
        payouts, tickets = row.get("trifectaPayouts"), set()
        if not isinstance(payouts, list) or len(payouts) > 6:
            raise HrResultError("Invalid sanitized HR payouts")
        for payout in payouts:
            if (not isinstance(payout, dict) or set(payout) != {"ticket", "payoutYen"}
                    or not isinstance(payout["ticket"], list) or len(payout["ticket"]) != 3
                    or any(type(n) is not int or not 1 <= n <= 18 for n in payout["ticket"])
                    or len(set(payout["ticket"])) != 3
                    or tuple(payout["ticket"]) in tickets
                    or type(payout["payoutYen"]) is not int
                    or not 100 <= payout["payoutYen"] <= MAX_PAYOUT):
                raise HrResultError("Invalid sanitized HR payouts")
            tickets.add(tuple(payout["ticket"]))
        refunds = row.get("trifectaRefundHorseNumbers")
        if (not isinstance(refunds, list) or len(refunds) > 28
                or any(type(n) is not int or not 1 <= n <= 28 for n in refunds)
                or len(set(refunds)) != len(refunds)):
            raise HrResultError("Invalid sanitized HR refunds")
        exact = (division != "9" and not row["trifectaUnestablished"]
                 and not row["trifectaSpecialPayout"] and bool(payouts))
        if row["exactTrifectaReferenceReady"] != exact:
            raise HrResultError("Invalid sanitized HR readiness")
        seen_races.add((track, race)); clean.append(row)
    return clean


def compare_research79_with_sanitized_hr(receipts, secret, day, report, *, now=None):
    """Compare a local sanitized export; uploaded values remain non-official."""
    rows = _validate_normalized_report(report, day)
    captured = report.get("capturedAt")
    if type(captured) is not str:
        raise HrResultError("Missing HR export time")
    try:
        exported_at = _timestamp(captured)
    except WatchReceiptError:
        raise HrResultError("Invalid HR export time") from None
    return _compare_research79(receipts, secret, day, rows, now=now,
                               exported_at=exported_at)


def _reference_result_usable(result):
    payouts = result["trifectaPayouts"]
    if result["status"] == "cancelled":
        return not payouts
    if not result["exactTrifectaReferenceReady"]:
        return False
    refunds = set(result["trifectaRefundHorseNumbers"])
    return all(refunds.isdisjoint(payout["ticket"]) for payout in payouts)


def _compare_research79(receipts, secret, day, normalized_results, *, now,
                       exported_at=None):
    stamp = _timestamp(datetime.now(timezone.utc) if now is None else now)
    if exported_at is not None and exported_at > stamp:
        raise HrResultError("HR export time is ahead of the server clock")
    # An export time can only narrow the reference window. It does not
    # authenticate the uploaded source or prove the actual race start.
    cutoff = stamp if exported_at is None else exported_at
    last_possible_revision = cutoff.astimezone(JST).strftime("%Y%m%d")
    try:
        predictions = verify_research6_draft_receipts(receipts, secret, day)
    except DraftReceiptError:
        raise HrResultError("Invalid signed prestart receipts") from None
    results = {(row["track"], row["race"]): row for row in normalized_results}
    rows, gross, payout_total, refund_total, pending_stake = [], 0, 0, 0, 0
    for prediction in predictions:
        key = prediction["track"], prediction["race"]
        tickets = [tuple(ticket) for ticket in prediction["tickets"]]
        stake = len(tickets) * 100
        gross += stake
        result = results.get(key)
        if (result is None or _timestamp(prediction["scheduledOffAt"]) >= cutoff
                or result["recordCreatedDate"] > last_possible_revision
                or not _reference_result_usable(result)):
            pending_stake += stake
            rows.append({"track": key[0], "race": key[1], "status": "pending",
                         "investedYen": None, "returnedYen": None,
                         "payoutYen": None, "refundYen": None,
                         "pendingStakeYen": stake})
            continue
        if result["status"] == "cancelled":
            payout, refund = 0, stake
        else:
            payouts = {tuple(row["ticket"]): row["payoutYen"]
                       for row in result["trifectaPayouts"]}
            refunds = set(result["trifectaRefundHorseNumbers"])
            winning = set(tickets) & set(payouts)
            refunded = {ticket for ticket in tickets if set(ticket) & refunds}
            payout = sum(payouts[ticket] for ticket in winning)
            refund = 100 * len(refunded)
        payout_total += payout
        refund_total += refund
        rows.append({"track": key[0], "race": key[1], "status": "reference_result",
                     "investedYen": stake, "returnedYen": payout + refund,
                     "payoutYen": payout, "refundYen": refund,
                     "pendingStakeYen": 0})
    returned = payout_total + refund_total
    complete = pending_stake == 0 and bool(rows)
    roi = round(returned * 100 / gross, 2) if complete and gross else None
    return {
        "version": VERSION, "date": day,
        "raceCount": len(rows), "reviewedRaces": sum(r["status"] != "pending" for r in rows),
        "pendingRaces": sum(r["status"] == "pending" for r in rows),
        "grossStakeYen": gross, "referenceReturnedYen": returned,
        "referencePayoutYen": payout_total, "referenceRefundYen": refund_total,
        "pendingStakeYen": pending_stake, "referenceRoiPercent": roi,
        "races": rows, "recordStructureVerified": True,
        "jvDataSourceAuthenticityVerified": False,
        "officialJraWebsiteVerified": False, "settlementReady": False,
        "changesExistingReceipts": False, "changesOfficialRoi": False,
        "actualPurchase": False, "oddsUsed": False, "popularityUsed": False,
    }
