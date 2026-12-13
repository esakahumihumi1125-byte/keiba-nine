"""Exercise existing prestart signatures through the offline PDF comparison."""
import copy
from datetime import datetime
import unittest

from test_owner_research6_draft_receipts import DAY, NOW, SECRET, setup
from owner_research6_draft_receipts import DraftReceiptError, issue_research6_draft_receipts
from owner_research79_pdf_reference import compare_saved_research79_to_pdf_reports

ISO_DAY = "2099-01-01"
AFTER_RACING = datetime.fromisoformat(ISO_DAY + "T18:00:00+09:00")


class Research79PDFReferenceTests(unittest.TestCase):
    def setUp(self):
        races, history = setup()
        self.receipts = issue_research6_draft_receipts(
            history, races, SECRET, DAY, now=NOW)["receipts"]
        self.saved = self.receipts[0]["snapshot"]
        self.report = {"date": ISO_DAY, "track": self.saved["track"],
                       "settlementReady": False,
                       "races": [{"race": number} for number in range(1, 13)]}
        self.row = self.report["races"][self.saved["race"] - 1]
        self.row.update(prestartComparisonCutoff="14:00", comparisonNotBefore="14:00",
                        specialHandlingPossible=False,
                        trifectaPayoutAmountsYen=[42400],
                        trifectaTicketCandidate={"ticket": self.saved["tickets"][0][:],
                                                "payoutYen": 42400})

    def compare(self, reports):
        return compare_saved_research79_to_pdf_reports(
            self.receipts, SECRET, ISO_DAY, reports, now=AFTER_RACING)

    def test_compares_existing_40_tickets_at_100_yen_each_read_only(self):
        original = copy.deepcopy((self.receipts, self.report))
        out = self.compare([self.report])
        self.assertEqual((self.receipts, self.report), original)
        self.assertEqual(out["comparedRaces"], 1)
        self.assertEqual(out["referenceStakeYen"], 4000)
        self.assertEqual(out["referenceReturnedYen"], 42400)
        self.assertEqual(out["referenceNetYen"], 38400)
        self.assertIsNone(out["officialRoiPercent"])
        self.assertFalse(out["settlementReady"])

    def test_sums_only_the_two_way_dead_heat_payouts_on_signed_tickets(self):
        tickets = self.saved["tickets"]
        self.row.update(
            trifectaTicketCandidate=None, deadHeatNoticeCount=1,
            trifectaTicketCandidates=[
                {"ticket": tickets[0][:], "payoutYen": 42400},
                {"ticket": tickets[1][:], "payoutYen": 2000},
            ],
            trifectaPayoutAmountsYen=[42400, 2000],
        )
        self.assertEqual(self.compare([self.report])["referenceReturnedYen"], 44400)
        second = self.row["trifectaTicketCandidates"][1]
        second["ticket"] = [16, 17, 18]
        self.assertNotIn(second["ticket"], tickets)
        self.assertEqual(self.compare([self.report])["referenceReturnedYen"], 42400)
        second["ticket"] = tickets[0][:]
        with self.assertRaises(ValueError):
            self.compare([self.report])

    def test_refunds_only_signed_combinations_containing_the_nonstarter(self):
        tickets = self.saved["tickets"]
        winner = tickets[0]
        number = next(n for ticket in tickets for n in ticket if n not in winner)
        count = sum(number in ticket for ticket in tickets)
        self.row.update(
            trifectaRefundedVotes=555,
            trifectaRefundCandidate={"number": number, "status": "出走取消"},
            trifectaRefundHorseNumber=number,
        )
        original = copy.deepcopy(self.receipts)
        out = self.compare([self.report])
        self.assertEqual(self.receipts, original)
        self.assertEqual(out["referenceStakeYen"], 4000)
        self.assertEqual(out["referenceRefundYen"], count * 100)
        self.assertEqual(out["referenceReturnedYen"], 42400 + count * 100)
        self.assertIsNone(out["officialRoiPercent"])
        self.row["trifectaRefundHorseNumber"] = winner[0]
        with self.assertRaises(ValueError):
            self.compare([self.report])

    def test_missing_pdf_missing_combination_late_capture_and_special_stay_pending(self):
        for changes, status in (
            ({"trifectaTicketCandidate": None}, "source_pending"),
            ({"prestartComparisonCutoff": "09:00"}, "timing_pending"),
            ({"prestartComparisonCutoff": None}, "timing_pending"),
            ({"specialHandlingPossible": True}, "special_handling_pending"),
        ):
            with self.subTest(changes=changes):
                report = copy.deepcopy(self.report)
                report["races"][self.saved["race"] - 1].update(changes)
                out = self.compare([report])
                self.assertEqual(out["races"][0]["status"], status)
                self.assertEqual(out["pendingStakeYen"], 4000)
                self.assertIsNone(out["referenceReturnedYen"])
        self.assertEqual(self.compare([])["pendingRaces"], 1)

    def test_waits_until_the_later_result_time_without_moving_signature_cutoff(self):
        self.row.update(prestartComparisonCutoff="13:59", comparisonNotBefore="14:02")
        for when, status in (("14:00:00", "timing_pending"), ("14:02:00", "timing_pending"),
                             ("14:02:01", "candidate_compared")):
            with self.subTest(when=when):
                stamp = datetime.fromisoformat(f"{ISO_DAY}T{when}+09:00")
                out = compare_saved_research79_to_pdf_reports(
                    self.receipts, SECRET, ISO_DAY, [self.report], now=stamp)
                self.assertEqual(out["races"][0]["status"], status)
        self.row["prestartComparisonCutoff"] = "09:00"
        self.assertEqual(self.compare([self.report])["races"][0]["status"], "timing_pending")

    def test_wrong_date_and_tampered_record_are_rejected(self):
        with self.assertRaises(ValueError):
            self.compare([{**self.report, "date": "2099-01-02"}])
        self.receipts[0]["signature"] = "0" * 64
        with self.assertRaises(DraftReceiptError):
            self.compare([self.report])
