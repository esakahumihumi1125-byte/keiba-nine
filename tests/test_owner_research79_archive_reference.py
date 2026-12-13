"""Synthetic server-side archive review; no provider or DB traffic."""
import copy
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_research79_archive_reference import (
    ArchiveReviewChanged, ArchiveReviewWaitingForStart, review_archived_reference_batch,
)
from jra_official_result_probe import (
    parse_public_result_candidate, JraRefundReviewRequired, JraPublicProbeError,
    JraSourceAccessDenied,
)
from jra_result_link_resolver import resolve_day_result_links
from test_jra_result_link_resolver import HOME, INDEX, MEETING, HOME_HTML, INDEX_HTML, MEETING_HTML
from test_jra_official_result_probe import DAY, URL, source

NOW = datetime.fromisoformat("2026-11-09T10:00:00+09:00")
COMPACT = DAY.replace("-", "")


def record(race=8):
    return {"snapshot": {"date": COMPACT, "track": "京都", "race": race,
                         "tickets": [[7, 8, 2], [7, 8, 5], [1, 2, 3]],
                         "capturedAt": DAY + "T12:00:00+09:00",
                         "scheduledOffAt": DAY + "T14:30:00+09:00",
                         "amountYen": 300}, "signature": "a"*64}


def resolve(day, races, *, today):
    return resolve_day_result_links(day, races, today=today,
        fetch_html={HOME: HOME_HTML, INDEX: INDEX_HTML, MEETING: MEETING_HTML}.__getitem__)


def candidate(url, day, track, race):
    result = parse_public_result_candidate(source(), url, day, track, race)
    result["sourceReadCount"] = 1
    return result


class ArchiveReferenceBatchTests(unittest.TestCase):
    def test_matched_dead_heat_and_pending_are_separate(self):
        data = [record(9), record()]
        original = copy.deepcopy(data)
        read = Mock(return_value=data)
        probe = Mock(side_effect=candidate)
        report = review_archived_reference_batch({}, COMPACT, now=NOW,
                    read=read, resolve=resolve, probe=probe)
        self.assertEqual(data, original)
        self.assertEqual(report["archiveRaceCount"], 2)
        self.assertEqual(report["comparedRaces"], 1)
        self.assertEqual(report["candidateHitRaces"], 1)
        self.assertEqual(report["pendingRaces"], 1)
        self.assertEqual(report["batchFixedStakeYen"], 600)
        self.assertEqual(report["comparedStakeYen"], 300)
        self.assertEqual(report["pendingStakeYen"], 300)
        self.assertEqual(report["candidateReturnedYen"], 74970)
        self.assertEqual(report["races"][0]["matchingCandidateCount"], 2)
        self.assertIsNone(report["races"][1]["candidateReturnedYen"])
        self.assertFalse(report["settlementReady"])
        self.assertIsNone(report["officialRoiPercent"])
        self.assertFalse(report["changesExistingReceipts"])
        self.assertEqual(report["newJrdbRequests"], 0)
        probe.assert_called_once_with(URL, DAY, "京都", 8)

    def test_verified_comparison_without_a_hit_keeps_stake_in_denominator(self):
        frozen = record()
        frozen["snapshot"]["tickets"] = [[1, 2, 3]]
        frozen["snapshot"]["amountYen"] = 100
        report = review_archived_reference_batch(
            {}, COMPACT, now=NOW, read=lambda *_: [frozen], resolve=resolve, probe=candidate)
        self.assertEqual((report["comparedRaces"], report["candidateHitRaces"],
                          report["comparedStakeYen"], report["candidateReturnedYen"]),
                         (1, 0, 100, 0))
        self.assertIsNone(report["officialRoiPercent"])

    def test_refunds_and_probe_errors_never_count_as_losses(self):
        for error in (JraRefundReviewRequired("refund", (7, 8),
                                              displayed_post_time="14:00"),
                      JraPublicProbeError("unavailable")):
            report = review_archived_reference_batch({}, COMPACT, now=NOW,
                        read=lambda *_: [record()], resolve=resolve,
                        probe=Mock(side_effect=error))
            row = report["races"][0]
            self.assertEqual(row["status"], "refund_pending" if
                             isinstance(error, JraRefundReviewRequired) else "result_pending")
            self.assertEqual(row["refundAffectedPoints"], 2 if
                             isinstance(error, JraRefundReviewRequired) else None)
            self.assertIsNone(report["candidateReturnedYen"])
            self.assertEqual(report["pendingStakeYen"], 300)

    def test_displayed_refund_counts_each_frozen_ticket_once(self):
        report = review_archived_reference_batch(
            {}, COMPACT, now=NOW, read=lambda *_: [record()], resolve=resolve,
            probe=Mock(side_effect=JraRefundReviewRequired(
                "refund", (7, 8), (7, 8), displayed_post_time="14:00")),
        )
        self.assertEqual(report["displayedRefundYen"], 200)
        self.assertEqual(report["pendingStakeYen"], 300)
        self.assertIsNone(report["candidateReturnedYen"])

    def test_refund_race_compares_payout_separately_without_settling(self):
        html = source().replace("</table>", "<tr><td>除外</td><td>1</td></tr></table>", 1)
        html = html.replace("<h2>勝馬の紹介",
                            "<div>返還</div><div>返還馬番　1番</div><h2>勝馬の紹介")
        for page, expected in ((html, 74970), (html.replace("7-8-2", "1-8-2"), 0)):
            with self.subTest(expected=expected):
                report = review_archived_reference_batch(
                    {}, COMPACT, now=NOW, read=lambda *_: [record()], resolve=resolve,
                    probe=lambda *args: parse_public_result_candidate(page, *args))
                self.assertEqual(report["pendingRaces"], 1)
                self.assertEqual(report["pendingStakeYen"], 300)
                self.assertEqual(report["displayedRefundYen"], 100)
                self.assertEqual(report["refundRaceCandidatePayoutYen"], expected)
                self.assertIsNone(report["candidateReturnedYen"])
                self.assertIsNone(report["officialRoiPercent"])

    def test_access_denial_stops_remaining_result_reads_in_batch(self):
        probe = Mock(side_effect=JraSourceAccessDenied("denied"))
        report = review_archived_reference_batch(
            {}, COMPACT, now=NOW, read=lambda *_: [record(8), record(9)],
            resolve=resolve, probe=probe,
        )
        self.assertEqual(report["officialSourceAccess"], "denied")
        self.assertEqual(report["resultReadAttempts"], 1)
        self.assertEqual(report["pendingRaces"], 2)
        self.assertEqual(report["pendingStakeYen"], 600)
        self.assertEqual(report["races"][0]["status"], "source_access_pending")
        probe.assert_called_once()

    def test_absent_or_earlier_displayed_off_keeps_payouts_and_refunds_pending(self):
        for result_time in ("12:00", "11:59", None):
            for refund in (False, True):
                if refund:
                    probe = Mock(side_effect=JraRefundReviewRequired(
                        "refund", (7,), (7,), displayed_post_time=result_time))
                else:
                    probe = Mock(return_value={
                        **candidate(URL, DAY, "京都", 8),
                        "displayedPostTime": result_time,
                    })
                with self.subTest(result_time=result_time, refund=refund):
                    report = review_archived_reference_batch(
                        {}, COMPACT, now=NOW, read=lambda *_: [record()],
                        resolve=resolve, probe=probe)
                    row = report["races"][0]
                    self.assertEqual(row["status"], "timing_pending")
                    self.assertIsNone(row["displayedRefundYen"])
                    self.assertIsNone(row["candidateReturnedYen"])
                    self.assertEqual(report["comparedRaces"], 0)
                    self.assertEqual(report["pendingStakeYen"], 300)

    def test_change_in_stewards_notes_keeps_late_signature_out_of_profit(self):
        html = source().replace(
            "</main>", "<p>発走時刻を13時58分に変更。</p></main>")
        report = parse_public_result_candidate(html, URL, DAY, "京都", 8)
        report["sourceReadCount"] = 1
        entry = record()
        entry["snapshot"]["capturedAt"] = DAY + "T13:59:00+09:00"
        result = review_archived_reference_batch(
            {}, COMPACT, now=NOW, read=lambda *_: [entry], resolve=resolve,
            probe=Mock(return_value=report))
        self.assertEqual(result["races"][0]["status"], "timing_pending")
        self.assertEqual(result["comparedStakeYen"], 0)
        self.assertEqual(result["pendingStakeYen"], 300)
        self.assertIsNone(result["candidateReturnedYen"])

    def test_index_denial_keeps_even_previously_found_links_pending(self):
        def denied_after_first(day, targets, *, today):
            return {**resolve(day, targets, today=today), "officialSourceAccess": "denied"}

        probe = Mock()
        report = review_archived_reference_batch(
            {}, COMPACT, now=NOW, read=lambda *_: [record(8), record(9)],
            resolve=denied_after_first, probe=probe)
        self.assertEqual(report["officialSourceAccess"], "denied")
        self.assertEqual(report["resultReadAttempts"], 0)
        self.assertEqual(report["pendingStakeYen"], 600)
        self.assertIsNone(report["candidateReturnedYen"])
        probe.assert_not_called()

    def test_same_day_limits_lookup_to_saved_races_after_scheduled_start(self):
        early, late = record(8), record(9)
        early["snapshot"]["scheduledOffAt"] = DAY + "T13:00:00+09:00"
        late["snapshot"]["scheduledOffAt"] = DAY + "T15:30:00+09:00"
        read = Mock(return_value=[early, late])
        index = Mock(side_effect=resolve)
        probe = Mock(side_effect=candidate)
        with self.assertRaises(ArchiveReviewWaitingForStart):
            review_archived_reference_batch(
                {}, COMPACT, now=datetime.fromisoformat(DAY + "T13:00:00+09:00"),
                read=read, resolve=index, probe=probe)
        index.assert_not_called()
        probe.assert_not_called()

        report = review_archived_reference_batch(
            {}, COMPACT, now=datetime.fromisoformat(DAY + "T15:30:00+09:00"),
            read=read, resolve=index, probe=probe)
        self.assertEqual((report["comparedRaces"], report["pendingRaces"]), (1, 1))
        self.assertEqual(report["pendingStakeYen"], 300)
        self.assertEqual(report["races"][1]["status"], "race_not_started")
        self.assertIsNone(report["races"][1]["candidateReturnedYen"])
        self.assertEqual(index.call_args.args[1], [{"track": "京都", "race": 8}])
        probe.assert_called_once_with(URL, DAY, "京都", 8)
        self.assertFalse(report["settlementReady"])
        self.assertIsNone(report["officialRoiPercent"])

    def test_batch_with_only_upcoming_races_does_not_access_jra(self):
        saved = [record(n) for n in range(1, 6)]
        saved[0]["snapshot"]["scheduledOffAt"] = DAY + "T13:00:00+09:00"
        index, probe = Mock(), Mock()
        report = review_archived_reference_batch(
            {}, COMPACT, 4, now=datetime.fromisoformat(DAY + "T14:00:00+09:00"),
            read=lambda *_: saved, resolve=index, probe=probe)
        self.assertEqual(report["archiveRaceCount"], 5)
        self.assertEqual(report["batchRaceCount"], 1)
        self.assertEqual(report["pendingRaces"], 1)
        self.assertEqual(report["races"][0]["status"], "race_not_started")
        self.assertIsNone(report["nextOffset"])
        index.assert_not_called()
        probe.assert_not_called()

    def test_later_batch_detects_same_count_receipt_change_before_jra_requests(self):
        saved = [record(n) for n in range(4, 9)]
        read = Mock(return_value=saved)
        index = Mock(side_effect=resolve)
        probe = Mock(side_effect=candidate)
        first = review_archived_reference_batch(
            {}, COMPACT, now=NOW, read=read, resolve=index, probe=probe)
        revision = first["archiveRevision"]
        second = review_archived_reference_batch(
            {}, COMPACT, first["nextOffset"], expected_revision=revision,
            now=NOW, read=read, resolve=index, probe=probe)
        self.assertEqual(second["archiveRevision"], revision)
        self.assertEqual(second["batchRaceCount"], 1)
        index.reset_mock()
        probe.reset_mock()
        saved[-1]["signature"] = "b" * 64
        with self.assertRaises(ArchiveReviewChanged):
            review_archived_reference_batch(
                {}, COMPACT, first["nextOffset"], expected_revision=revision,
                now=NOW, read=read, resolve=index, probe=probe)
        index.assert_not_called()
        probe.assert_not_called()

    def test_batch_limit_and_no_source_read_for_invalid_or_empty_day(self):
        read = Mock(return_value=[record(n) for n in range(1, 13)])
        pending = Mock(side_effect=lambda day, targets, today: {
            "date": day, "raceCount": len(targets), "indexReadCount": 0,
            "races": [dict(r, status="pending", officialResultUrl=None) for r in targets]})
        probe = Mock()
        for offset, next_offset in ((0, 4), (4, 8), (8, None)):
            report = review_archived_reference_batch({}, COMPACT, offset, now=NOW,
                        read=read, resolve=pending, probe=probe)
            self.assertEqual(report["batchRaceCount"], 4)
            self.assertEqual(report["nextOffset"], next_offset)
        probe.assert_not_called()
        invalid_read = Mock()
        for day, offset in (("20261110", 0), ("20261101", 0), (COMPACT, 2)):
            with self.assertRaises(ValueError):
                review_archived_reference_batch({}, day, offset, now=NOW, read=invalid_read)
        invalid_read.assert_not_called()
        no_resolver = Mock()
        report = review_archived_reference_batch({}, COMPACT, now=NOW,
                    read=lambda *_: [], resolve=no_resolver)
        self.assertEqual(report["archiveRaceCount"], 0)
        self.assertIsNone(report["nextOffset"])
        no_resolver.assert_not_called()


if __name__ == "__main__":
    unittest.main()
