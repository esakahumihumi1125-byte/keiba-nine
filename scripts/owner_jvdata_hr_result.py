"""Parse local JRA-VAN JV-Data HR payouts without odds or popularity.

The layout follows the owner-licensed JV-Data 4.9.0.1 HR record (719 bytes).
This module is pure and offline: it performs no JV-Link or network call, writes
nothing, and never promotes a supplied byte string to JRA website authenticity.
It can produce a bounded reference comparison against already signed research-79
pre-start receipts.  Official JRA website verification remains separate.
"""
from datetime import datetime

from jrdb_program_preview import TRACKS
from owner_research6_draft_receipts import (
    verify_research6_draft_receipts, DraftReceiptError,
)


VERSION = "owner-jvdata-hr-result-reference-1"
RECORD_LENGTH = 719
MAX_RACES = 36
MAX_PAYOUT = 1_000_000_000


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
    as a separate status. Deletion records and non-HR rows fail closed.
    """
    if (type(raw) is not bytes or len(raw) != RECORD_LENGTH
            or raw[:2] != b"HR" or raw[-2:] != b"\r\n"):
        raise HrResultError("Unsupported HR record")
    division = _ascii(raw, 2, 3)
    if division not in ("1", "2", "9"):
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
    """Select the newest safe HR revision per race; conflicting peers HOLD."""
    day = _calendar(day)
    if not isinstance(records, (list, tuple)) or len(records) > 2000:
        raise HrResultError("Invalid HR collection")
    chosen = {}
    for raw in records:
        row = parse_hr_record(raw, day)
        key = row["track"], row["race"]
        rank = (row["recordCreatedDate"], {"9": 0, "1": 1, "2": 2}[row["dataDivision"]])
        current = chosen.get(key)
        if current is None or rank > current[0]:
            chosen[key] = (rank, row)
        elif rank == current[0] and row != current[1]:
            raise HrResultError("Conflicting HR revisions")
    if len(chosen) > MAX_RACES:
        raise HrResultError("Too many HR races")
    return [chosen[key][1] for key in sorted(chosen)]


def compare_research79_with_hr(receipts, secret, day, hr_records):
    """Reference-only 100-yen comparison; never writes official ROI or receipts."""
    try:
        predictions = verify_research6_draft_receipts(receipts, secret, day)
    except DraftReceiptError:
        raise HrResultError("Invalid signed prestart receipts") from None
    results = {(row["track"], row["race"]): row
               for row in normalize_hr_day(hr_records, day)}
    rows, gross, returned, pending_stake = [], 0, 0, 0
    for prediction in predictions:
        key = prediction["track"], prediction["race"]
        tickets = [tuple(ticket) for ticket in prediction["tickets"]]
        stake = len(tickets) * 100
        gross += stake
        result = results.get(key)
        if result is None or (result["status"] == "settled"
                              and not result["exactTrifectaReferenceReady"]):
            pending_stake += stake
            rows.append({"track": key[0], "race": key[1], "status": "pending",
                         "investedYen": None, "returnedYen": None,
                         "pendingStakeYen": stake})
            continue
        if result["status"] == "cancelled":
            candidate_return = stake
        else:
            payouts = {tuple(row["ticket"]): row["payoutYen"]
                       for row in result["trifectaPayouts"]}
            refunds = set(result["trifectaRefundHorseNumbers"])
            winning = set(tickets) & set(payouts)
            refunded = {ticket for ticket in tickets if set(ticket) & refunds}
            if winning & refunded:
                raise HrResultError("Winning and refunded HR ticket overlap")
            candidate_return = (sum(payouts[ticket] for ticket in winning)
                                + 100 * len(refunded))
        returned += candidate_return
        rows.append({"track": key[0], "race": key[1], "status": "reference_result",
                     "investedYen": stake, "returnedYen": candidate_return,
                     "pendingStakeYen": 0})
    complete = pending_stake == 0 and bool(rows)
    roi = round(returned * 100 / gross, 2) if complete and gross else None
    return {
        "version": VERSION, "date": day,
        "raceCount": len(rows), "reviewedRaces": sum(r["status"] != "pending" for r in rows),
        "pendingRaces": sum(r["status"] == "pending" for r in rows),
        "grossStakeYen": gross, "referenceReturnedYen": returned,
        "pendingStakeYen": pending_stake, "referenceRoiPercent": roi,
        "races": rows, "recordStructureVerified": True,
        "jvDataSourceAuthenticityVerified": False,
        "officialJraWebsiteVerified": False, "settlementReady": False,
        "changesExistingReceipts": False, "changesOfficialRoi": False,
        "actualPurchase": False, "oddsUsed": False, "popularityUsed": False,
    }
