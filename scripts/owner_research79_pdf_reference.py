"""Compare existing signed research tickets with local JRA PDF candidates."""
import argparse
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path

from jra_result_report_contents import ResultReportContentsError, read_result_report_pdf
from jra_result_report_links import VENUES
from owner_receipt_archive import SIGNING_KEY
from owner_research6_draft_receipts import verify_research6_draft_receipts
from owner_research79_archive_reference import _precedes_displayed_post_time
from owner_rebound_receipts import _timestamp

MAX_RECEIPT_BYTES = 300_000


def _reference_payout(row, saved_tickets, candidates):
    refund_number = row.get("trifectaRefundHorseNumber")
    votes = row.get("trifectaRefundedVotes")
    if ((votes is not None or refund_number is not None)
            and (type(votes) is not int or votes <= 0
                 or type(refund_number) is not int or not 1 <= refund_number <= 18
                 or row.get("trifectaRefundCandidate", {}).get("number") != refund_number)):
        raise ValueError("Invalid PDF refund candidate")
    if (row["specialHandlingPossible"] is not False
            or not isinstance(candidates, list) or len(candidates) not in (1, 2)):
        raise ValueError("Invalid PDF payout candidate")
    if len(candidates) == 2 and not row.get("deadHeatNoticeCount"):
        raise ValueError("Missing PDF dead-heat evidence")
    seen, amounts = set(), []
    returned = 0
    for candidate in candidates:
        ticket, amount = candidate["ticket"], candidate["payoutYen"]
        if (not isinstance(ticket, list) or len(ticket) != 3
                or any(type(n) is not int or not 1 <= n <= 18 for n in ticket)
                or len(set(ticket)) != 3 or tuple(ticket) in seen or refund_number in ticket
                or type(amount) is not int or not 100 <= amount <= 1_000_000_000):
            raise ValueError("Invalid PDF payout candidate")
        seen.add(tuple(ticket))
        amounts.append(amount)
        if ticket in saved_tickets:
            returned += amount
    if row.get("trifectaPayoutAmountsYen") != amounts:
        raise ValueError("Invalid PDF payout candidate")
    refund = 100 * sum(refund_number in ticket for ticket in saved_tickets)
    return returned + refund, refund


def compare_saved_research79_to_pdf_reports(receipts, secret, day, reports, *, now=None):
    """Research comparison only. PDF reports must come from the internal parser."""
    if date.fromisoformat(day).isoformat() != day:
        raise ValueError("Invalid comparison date")
    snapshots = verify_research6_draft_receipts(receipts, secret, day.replace("-", ""))
    now = _timestamp(now if now is not None else datetime.now(timezone.utc))
    index = {}
    for report in reports:
        track = report["track"]
        rows = report["races"]
        if (report["date"] != day or track not in VENUES or track in index
                or report["settlementReady"] is not False
                or [r["race"] for r in rows] != list(range(1, 13))):
            raise ValueError("PDF meeting or date mismatch")
        index[track] = rows
    results = []
    for saved in snapshots:
        track, race = saved["track"], saved["race"]
        row = index[track][race - 1] if track in index else {}
        cutoff = row.get("prestartComparisonCutoff")
        candidate = row.get("trifectaTicketCandidate")
        candidates = row.get("trifectaTicketCandidates")
        if candidate is not None:
            if candidates is not None:
                raise ValueError("Ambiguous PDF payout candidates")
            candidates = [candidate]
        status = "source_pending"
        received, refund = None, None
        if row and (not _precedes_displayed_post_time(saved, day, cutoff, now)
                    or not _precedes_displayed_post_time(
                        saved, day, row.get("comparisonNotBefore"), now)
                    or _timestamp(saved["scheduledOffAt"]) >= now):
            status = "timing_pending"
        elif row.get("specialHandlingPossible") is True:
            status = "special_handling_pending"
        elif candidates is not None:
            received, refund = _reference_payout(row, saved["tickets"], candidates)
            status = "candidate_compared"
        results.append({
            "track": track, "race": race, "status": status,
            "fixedStakeYen": saved["amountYen"], "referenceReturnedYen": received,
            "referenceRefundYen": refund,
        })
    compared = [row for row in results if row["status"] == "candidate_compared"]
    pending_stake = sum(row["fixedStakeYen"] for row in results
                        if row["status"] != "candidate_compared")
    stake = sum(row["fixedStakeYen"] for row in compared)
    returned = sum(row["referenceReturnedYen"] for row in compared)
    return {
        "date": day, "races": results, "comparedRaces": len(compared),
        "pendingRaces": len(results) - len(compared), "pendingStakeYen": pending_stake,
        "referenceStakeYen": stake, "referenceReturnedYen": returned if compared else None,
        "referenceNetYen": returned - stake if compared else None,
        "referenceRefundYen": sum(row["referenceRefundYen"] for row in compared)
        if compared else None,
        "officialRoiPercent": None, "settlementReady": False, "actualPurchase": False,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("date", help="YYYY-MM-DD")
    cli.add_argument("receipts", type=Path, help="existing signed receipt JSON")
    cli.add_argument("--report", action="append", nargs=2, metavar=("TRACK", "PDF"),
                     required=True)
    args = cli.parse_args()
    with args.receipts.open("rb") as source:
        body = source.read(MAX_RECEIPT_BYTES + 1)
    if len(body) > MAX_RECEIPT_BYTES or not 1 <= len(args.report) <= 3:
        cli.error("Unexpected receipt file size or number of reports")
    tracks = [track for track, _ in args.report]
    if len(set(tracks)) != len(tracks) or any(track not in VENUES for track in tracks):
        cli.error("Invalid or duplicate report venue")
    receipts = json.loads(body)
    if isinstance(receipts, dict):
        receipts = receipts.get("receipts")
    secret = os.environ.get(SIGNING_KEY)
    if not secret:
        cli.error(f"Set {SIGNING_KEY} to the existing receipt key")
    reports, unavailable = [], []
    for track, path in args.report:
        try:
            reports.append(read_result_report_pdf(
                path, args.date, track, verify_combinations=True))
        except (ResultReportContentsError, OSError):
            unavailable.append(track)
    result = compare_saved_research79_to_pdf_reports(receipts, secret, args.date, reports)
    result["unavailableReportTracks"] = unavailable
    print(json.dumps(result, ensure_ascii=False, indent=2))
