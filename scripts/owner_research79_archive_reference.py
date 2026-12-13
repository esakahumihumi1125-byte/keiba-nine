"""Bounded server-side reference review of verified archived research receipts.

No browser-provided receipts or URLs, no new licensed provider requests,
no database writes or promotion of source candidates to settled outcomes.
Run in small batches so a future worker can process one day incrementally.
"""
from datetime import datetime, timedelta
from hashlib import sha256
import re

from owner_research79_archive import read_research79_day
from jra_result_link_resolver import resolve_day_result_links, ResultLinkError
from jra_official_result_probe import (
    JST, VERSION as PROBE_VERSION, probe_official_result_page, _safe_identity,
    JraPublicProbeError, JraRefundReviewRequired, JraSourceAccessDenied,
)
from owner_rebound_receipts import _day, _timestamp

VERSION = "owner-research79-archive-reference-batch-1"
BATCH_SIZE = 4


class ArchiveReviewWaitingForStart(ValueError):
    """None of the signed races has passed its scheduled start."""


class ArchiveReviewChanged(ValueError):
    """The signed archive differs from the first comparison batch."""


def _precedes_displayed_post_time(snapshot, day, displayed_time, now):
    if not isinstance(displayed_time, str) or not re.fullmatch(
            r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", displayed_time):
        return False
    displayed_off = datetime.fromisoformat(day + "T" + displayed_time + ":00+09:00")
    return _timestamp(snapshot["capturedAt"]) < displayed_off < now


def _comparison(candidate, day, track, race, picks):
    if (not isinstance(candidate, dict) or candidate.get("version") != PROBE_VERSION
            or (candidate.get("date"), candidate.get("track"), candidate.get("race")) != (day, track, race)
            or candidate.get("officialJraVerified") is not False
            or candidate.get("settlementReady") is not False
            or candidate.get("finalityVerified") is not False
            or candidate.get("refundsVerified") is not False
            or candidate.get("podiumChecked") is not True
            or candidate.get("payoutMatchesDisplayedPodium") is not True
            or candidate.get("visibleRaceIdentityMatched") is not True
            or candidate.get("sourceReadCount") != 1
            or candidate.get("officialRoiPercent") is not None):
        raise JraPublicProbeError("Inconsistent reference candidate")
    rows = candidate.get("trifectaCandidates")
    if (not isinstance(rows, list) or not 1 <= len(rows) <= 18
            or candidate.get("matchingTrifectaCount") != len(rows)):
        raise JraPublicProbeError("Invalid reference combinations")
    seen = set()
    matching, returned = 0, 0
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"ticket", "payoutYen"}:
            raise JraPublicProbeError("Invalid reference row")
        ticket, amount = row["ticket"], row["payoutYen"]
        if (not isinstance(ticket, list) or len(ticket) != 3
                or any(type(n) is not int or not 1 <= n <= 18 for n in ticket)
                or len(set(ticket)) != 3 or tuple(ticket) in seen
                or type(amount) is not int or not 100 <= amount <= 1000000000):
            raise JraPublicProbeError("Invalid reference payout")
        seen.add(tuple(ticket))
        if tuple(ticket) in picks:
            matching += 1
            returned += amount
    return matching, returned


def review_archived_reference_batch(settings, day, offset=0, *, expected_revision=None, now=None,
                                    read=None, resolve=None, probe=None):
    """Read one stable ordered slice of a signed archive day.

    Missing/unavailable sources and refunds remain pending. Reference
    amounts only cover parsed ordinary races; no official ROI is computed.
    """
    day = _day(day)
    stamp = _timestamp(datetime.now(JST) if now is None else now)
    today = stamp.astimezone(JST).date()
    selected = datetime.strptime(day, "%Y%m%d").date()
    if (not today - timedelta(days=7) <= selected <= today
            or type(offset) is not int or not 0 <= offset < 36
            or offset % BATCH_SIZE):
        raise ValueError("Invalid archive reference batch")
    records = (read or read_research79_day)(settings, day)
    ordered = sorted(records, key=lambda row: (row["snapshot"]["track"], row["snapshot"]["race"]))
    revision = sha256((day + ":" + ":".join(row["signature"] for row in ordered))
                      .encode("ascii")).hexdigest()
    if expected_revision is not None and expected_revision != revision:
        raise ArchiveReviewChanged("Archive changed between comparison batches")
    snapshots = [entry["snapshot"] for entry in ordered]
    started = {(p["track"], p["race"]) for p in snapshots
               if _timestamp(p["scheduledOffAt"]) < stamp}
    if snapshots and not started:
        raise ArchiveReviewWaitingForStart("No saved race has passed its scheduled start")
    if offset and offset >= len(snapshots):
        raise ValueError("Archive offset out of range")
    batch = snapshots[offset:offset+BATCH_SIZE]
    iso = selected.isoformat()
    targets = [{"track": p["track"], "race": p["race"]} for p in batch
               if (p["track"], p["race"]) in started]
    index_reads = result_reads = 0
    links = {}
    source_access_denied = False
    if targets:
        report = (resolve or resolve_day_result_links)(iso, targets, today=today)
        if (not isinstance(report, dict) or report.get("date") != iso
                or report.get("raceCount") != len(targets)
                or not isinstance(report.get("races"), list)
                or len(report["races"]) != len(targets)
                or type(report.get("indexReadCount")) is not int
                or not 0 <= report["indexReadCount"] <= 8):
            raise ResultLinkError("Invalid archived result links")
        index_reads = report["indexReadCount"]
        source_access_denied = report.get("officialSourceAccess") == "denied"
        expected = {(r["track"], r["race"]) for r in targets}
        for row in report["races"]:
            key = row["track"], row["race"]
            if key not in expected or key in links:
                raise ResultLinkError("Archive link identity differs")
            url = row.get("officialResultUrl")
            if row.get("status") == "pending" and url is None:
                links[key] = None
            elif row.get("status") == "link_found" and isinstance(url, str):
                _safe_identity(iso, *key, url)
                links[key] = url
            else:
                raise ResultLinkError("Archive result link invalid")
    rows = []
    for p in batch:
        track, race = p["track"], p["race"]
        row = {"track": track, "race": race,
               "status": "source_access_pending" if source_access_denied else "result_pending",
               "fixedStakeYen": p["amountYen"], "candidateReturnedYen": None,
               "matchingCandidateCount": None, "refundAffectedPoints": None,
               "displayedRefundYen": None, "refundRaceCandidatePayoutYen": None}
        rows.append(row)
        if (track, race) not in started:
            row["status"] = "race_not_started"
            continue
        url = links.get((track, race))
        if not url or source_access_denied:
            continue
        result_reads += 1
        picks = {tuple(t) for t in p["tickets"]}
        try:
            candidate = (probe or probe_official_result_page)(url, iso, track, race)
            matched, amount = _comparison(candidate, iso, track, race, picks)
            if not _precedes_displayed_post_time(
                    p, iso, candidate.get("displayedPostTime"), stamp):
                row["status"] = "timing_pending"
                continue
        except JraSourceAccessDenied:
            source_access_denied = True
            row["status"] = "source_access_pending"
            continue
        except JraRefundReviewRequired as exc:
            if not _precedes_displayed_post_time(p, iso, exc.displayed_post_time, stamp):
                row["status"] = "timing_pending"
                continue
            row["status"] = "refund_pending"
            numbers = exc.nonstarters
            if (isinstance(numbers, tuple) and 1 <= len(numbers) <= 18
                    and all(type(n) is int and 1 <= n <= 18 for n in numbers)
                    and len(set(numbers)) == len(numbers)):
                row["refundAffectedPoints"] = sum(
                    bool(set(ticket).intersection(numbers)) for ticket in picks)
                if exc.refund_numbers == numbers:
                    row["displayedRefundYen"] = row["refundAffectedPoints"] * 100
                    if exc.trifecta_candidates is not None:
                        row["refundRaceCandidatePayoutYen"] = sum(
                            item["payoutYen"] for item in exc.trifecta_candidates
                            if tuple(item["ticket"]) in picks)
            continue
        except JraPublicProbeError:
            continue
        row.update(status="candidate_compared", candidateReturnedYen=amount,
                   matchingCandidateCount=matched)
    checked = [r for r in rows if r["status"] == "candidate_compared"]
    compared_stake = sum(r["fixedStakeYen"] for r in checked)
    fixed_stake = sum(r["fixedStakeYen"] for r in rows)
    return {
        "version": VERSION, "date": day, "offset": offset, "archiveRevision": revision,
        "archiveRaceCount": len(snapshots), "batchRaceCount": len(batch),
        "nextOffset": offset + len(batch) if offset + len(batch) < len(snapshots) else None,
        "comparedRaces": len(checked), "pendingRaces": len(batch) - len(checked),
        "candidateHitRaces": sum(r["matchingCandidateCount"] > 0 for r in checked),
        "batchFixedStakeYen": fixed_stake, "comparedStakeYen": compared_stake,
        "pendingStakeYen": fixed_stake - compared_stake,
        "candidateReturnedYen": sum(r["candidateReturnedYen"] for r in checked) if checked else None,
        "displayedRefundYen": sum(
            r["displayedRefundYen"] for r in rows if r["displayedRefundYen"] is not None),
        "refundRaceCandidatePayoutYen": sum(
            r["refundRaceCandidatePayoutYen"] for r in rows
            if r["refundRaceCandidatePayoutYen"] is not None),
        "officialSourceAccess": "denied" if source_access_denied else "available_or_unchecked",
        "indexReadCount": index_reads, "resultReadAttempts": result_reads,
        "races": rows, "researchOnly": True, "officialJraVerified": False,
        "settlementReady": False, "officialRoiPercent": None,
        "actualPurchase": False, "newJrdbRequests": 0,
        "changesExistingReceipts": False, "changesExistingRoi": False,
    }
