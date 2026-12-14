"""Test PDF text layout handling without PDFium or network access."""
import unittest
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from jra_result_report_contents import (
    MAX_FILE_BYTES, ResultReportContentsError, parse_result_report_pages,
    read_result_report_pdf,
)
from jra_result_report_combinations import (
    _dead_heat_rows, _expected_trifectas, _verified_candidates,
    add_legacy_trifecta_candidates,
)

DAY = "2026-11-08"


def page(race, *, time="14時00分", payout="\x02\x03\x04 42,300円"):
    return (f"31020 11月 8日 晴良 （2026年5京都） 第2日 第{race}競走\n"
            f"特別競走\n発走{time} （芝・右）\n"
            f"払戻金・\n給付金\n3連複 \x02\x03\x04 7,870円 3連単 {payout}\n"
            "票数\n3連単票数 計 1234 的中 \x02\x03\x04 63\n")


class ResultReportContentsTests(unittest.TestCase):
    def test_binary_decode_failure_marks_only_the_report_unavailable(self):
        class PdfiumError(RuntimeError):
            pass

        class FileDataError(RuntimeError):
            pass

        pdfium = SimpleNamespace(PdfDocument=Mock(side_effect=PdfiumError),
                                  PdfiumError=PdfiumError)
        fitz = SimpleNamespace(FileDataError=FileDataError)
        with TemporaryDirectory() as directory, patch.dict(
                sys.modules, pypdfium2=pdfium, fitz=fitz):
            path = Path(directory) / "report.pdf"
            path.write_bytes(b"%PDF-1.7\n%%EOF")
            with self.assertRaisesRegex(ResultReportContentsError, "race text"):
                read_result_report_pdf(path, DAY, "京都")
            pdfium.PdfDocument.side_effect = None
            pdfium.PdfDocument.return_value = MagicMock()
            pdf = pdfium.PdfDocument.return_value.__enter__.return_value
            pdf.__len__.return_value = 1
            with patch("jra_result_report_contents.parse_result_report_pages",
                       return_value={"races": []}), patch(
                           "jra_result_report_combinations.add_legacy_trifecta_candidates",
                           side_effect=FileDataError):
                with self.assertRaisesRegex(ResultReportContentsError, "ticket combinations"):
                    read_result_report_pdf(path, DAY, "京都", verify_combinations=True)

    def test_published_report_size_passes_but_oversize_stops_before_decoding(self):
        class PdfiumError(RuntimeError):
            pass

        decoder = Mock(side_effect=PdfiumError)
        pdfium = SimpleNamespace(PdfDocument=decoder, PdfiumError=PdfiumError)
        with TemporaryDirectory() as directory, patch.dict(sys.modules, pypdfium2=pdfium):
            path = Path(directory) / "report.pdf"
            header = b"%PDF-1.7\n"
            with path.open("wb") as stream:
                stream.write(header)
                stream.truncate(2_062_352)
            with self.assertRaisesRegex(ResultReportContentsError, "race text"):
                read_result_report_pdf(path, DAY, "京都")
            self.assertEqual(len(decoder.call_args.args[0]), 2_062_352)
            decoder.reset_mock()
            with path.open("r+b") as stream:
                stream.truncate(MAX_FILE_BYTES + 1)
            with self.assertRaisesRegex(ResultReportContentsError, "size limit"):
                read_result_report_pdf(path, DAY, "京都")
            decoder.assert_not_called()

    def test_combination_requires_podium_and_independent_payout_agreement(self):
        expected = {(2, 17, 18)}
        self.assertEqual(_verified_candidates([(2, 17, 18)], expected, [42300], [42300]),
                         [{"ticket": [2, 17, 18], "payoutYen": 42300}])
        for tickets, podium, amounts in (
            ([(2, 18, 17)], expected, [42300]),
            ([(2, 17, 18)], expected, [42200]),
            ([(2, None, 18)], {(2, None, 18)}, [42300]),
            ([(2, 17, 17)], {(2, 17, 17)}, [42300]),
        ):
            self.assertIsNone(_verified_candidates(tickets, podium, amounts, [42300]))

    def test_pdf_payout_columns_require_unique_matching_race_headings(self):
        def heading(x, number, y=58):
            return {
                "bbox": (x, y, x + 28, y + 10),
                "spans": [
                    {"bbox": (x + offset, y, x + offset + 8, y + 10), "text": text}
                    for offset, text in enumerate(("第", str(number), "競走"))
                ],
            }

        page = Mock(rect=SimpleNamespace(width=842, height=595))
        page.get_fonts.return_value = []
        other_pages = [Mock(rect=SimpleNamespace(width=800, height=595))] * 5
        payout = [{"ticket": [1, 2, 3], "payoutYen": 42300}]
        pdf_open = MagicMock()
        pdf_open.return_value.__enter__.return_value = [page, *other_pages]
        fitz = SimpleNamespace(open=pdf_open, TEXTFLAGS_TEXT=0)
        with patch.dict(sys.modules, fitz=fitz), patch(
                "jra_result_report_combinations._check_column", return_value=payout):
            for lines, expected in (
                ([heading(208, 1, 108), heading(618, 2)], (payout[0], payout[0])),
                ([heading(208, 2), heading(618, 1)], (None, None)),
                ([heading(208, 1), heading(208, 1), heading(618, 2)], (None, payout[0])),
                ([heading(618, 2)], (None, payout[0])),
            ):
                page.get_text.return_value = {"blocks": [{"lines": lines}]}
                report = {"races": [{"race": race, "prestartComparisonCutoff": "14:00"}
                                    for race in range(1, 13)]}
                add_legacy_trifecta_candidates(b"%PDF-", report)
                self.assertEqual(tuple(row["trifectaTicketCandidate"]
                                       for row in report["races"][:2]), expected)

    def test_two_way_dead_heat_maps_to_two_distinct_payoffs(self):
        rows = list(zip(range(100, 170, 10), range(1, 8)))
        for marks, tickets in (
            ([110.4], {(1, 2, 3), (2, 1, 3)}),
            ([120.4], {(1, 2, 3), (1, 3, 2)}),
            ([130.4], {(1, 2, 3), (1, 2, 4)}),
            ([140.4, 150.4], {(1, 2, 3)}),
            ([130.4, 140.4], set()),
        ):
            with self.subTest(marks=marks):
                tied = _dead_heat_rows(rows, marks, len(marks))
                self.assertEqual(_expected_trifectas(rows, tied), tickets)
        for marks, count in (([100.4], 1), ([140.4], 2), ([143], 1), ([140, 140.4], 2)):
            with self.subTest(marks=marks, count=count):
                self.assertIsNone(_dead_heat_rows(rows, marks, count))
        expected = {(1, 2, 3), (1, 2, 4)}
        self.assertIsNone(_verified_candidates([(1, 2, 3), (1, 2, 3)],
                                               expected, [1000, 2000], [1000, 2000]))
        self.assertIsNone(_verified_candidates([(1, 2, 3), (1, 2, 4)],
                                               expected, [2000, 1000], [1000, 2000]))

    def test_duplicate_payout_blocks_cannot_supply_a_reference_amount(self):
        other_pages = [page(r) for r in range(2, 13)]
        original = page(1)
        for text in (
            original + "払戻金・給付金\n3連単 \x02\x03\x04 44,000円\n",
            original.replace("3連複 ", "3連単 "),
        ):
            with self.subTest(text=text):
                result = parse_result_report_pages([text, *other_pages], DAY, "京都")
                self.assertEqual(result["races"][0]["trifectaPayoutAmountsYen"], [])
                self.assertEqual(result["races"][1]["trifectaPayoutAmountsYen"], [42300])
                self.assertFalse(result["settlementReady"])

    def test_unreadable_report_is_distinct_from_missing_races(self):
        with self.assertRaisesRegex(ResultReportContentsError, "could not be decoded"):
            parse_result_report_pages(["\ufffd" * 40], DAY, "京都")

    def test_day_order_times_dead_heat_amounts_and_special_marker(self):
        pages = [page(r) for r in range(1, 13)]
        pages[7] = page(8, payout="\x02\x03\x04\x02\x03\x05\n26,050円 48,920円")
        pages[7] += "3着同着\n"
        pages[10] = page(11).replace("票数\n", "5重勝\n\x02\x03\x04 900円\n票数\n", 1)
        out = parse_result_report_pages(pages, DAY, "京都")
        self.assertEqual([r["race"] for r in out["races"]], list(range(1, 13)))
        self.assertEqual(out["races"][7], {
            "race": 8, "displayedPostTime": "14:00",
            "prestartComparisonCutoff": "14:00", "comparisonNotBefore": "14:00",
            "trifectaRefundedVotes": None,
            "postTimeNoticeStatus": "no_adjustment_notice",
            "trifectaPayoutAmountsYen": [26050, 48920], "specialHandlingPossible": True,
            "deadHeatNoticeCount": 1,
        })
        self.assertEqual(out["races"][10]["trifectaPayoutAmountsYen"], [42300])
        self.assertFalse(out["ticketCombinationsVerified"])
        self.assertFalse(out["refundsVerified"])
        self.assertFalse(out["settlementReady"])

    def test_unexpected_payout_does_not_become_zero(self):
        for payout in ("\x02\x03 100円", "\x02\x03\x04 42,30円", "特払 70円"):
            pages = [page(1, payout=payout), *(page(r) for r in range(2, 13))]
            with self.subTest(payout=payout):
                out = parse_result_report_pages(pages, DAY, "京都")
                self.assertEqual(out["races"][0]["trifectaPayoutAmountsYen"], [])

    def test_adjustments_use_earliest_time_and_leave_ambiguous_notices_pending(self):
        for note, cutoff, not_before in (
            ("〔発走時刻の変更〕 発走時刻を13時58分に変更。", "13:58", "14:00"),
            ("〔発走時刻の変更〕\n発走時刻を14時01分に変更。", "14:00", "14:01"),
            ("発走時刻2分遅延。", "14:00", "14:02"),
            ("〔発走時刻の変更〕", None, None),
            ("発走時刻は別掲。", None, None),
            ("発走時刻1分遅延。 発走時刻2分遅延。", None, None),
            ("発走時刻を24時00分に変更。", None, None),
        ):
            with self.subTest(note=note):
                pages = [page(1) + note, *(page(r) for r in range(2, 13))]
                row = parse_result_report_pages(pages, DAY, "京都")["races"][0]
                self.assertEqual(row["displayedPostTime"], "14:00")
                self.assertEqual(row["prestartComparisonCutoff"], cutoff)
                self.assertEqual(row["comparisonNotBefore"], not_before)
                self.assertEqual(row["postTimeNoticeStatus"], "recognized_adjustment"
                                 if cutoff else "unresolved_adjustment")

    def test_time_over_eligibility_exemption_does_not_mean_race_exclusion(self):
        note = "〔その他〕 「タイムオーバーによる出走制限」の適用を除外。"
        other_pages = [page(r) for r in range(2, 13)]
        for refund, held in (
            ("", False),
            (" 〔競走除外〕 8番は疾病のため競走除外。", True),
            ("\n3連単票数 差引計 1234(返還計 55)", True),
            ("\n同着\n3連単票数 差引計 1234(返還計 55)", True),
        ):
            with self.subTest(refund=refund):
                out = parse_result_report_pages(
                    [page(1) + note + refund, *other_pages], DAY, "京都")
                row = out["races"][0]
                self.assertIs(row["specialHandlingPossible"], held)
                self.assertEqual(row["trifectaPayoutAmountsYen"], [42300])
                self.assertFalse(out["settlementReady"])
                self.assertNotIn("deadHeatNoticeCount", row)

    def test_refund_votes_are_market_specific_and_do_not_settle_the_race(self):
        summary = ("馬単票数 差引計 1234(返還計 55) 的中\n"
                   "3連単票数 差引計 8985847(返還計 136270) 的中\n")
        pages = [page(1) + summary, *(page(r) for r in range(2, 13))]
        out = parse_result_report_pages(pages, DAY, "京都")
        self.assertEqual(out["races"][0]["trifectaRefundedVotes"], 136270)
        self.assertTrue(out["races"][0]["specialHandlingPossible"])
        self.assertFalse(out["refundsVerified"])

    def test_refund_candidate_needs_matching_horse_row_notice_and_votes(self):
        entries = "4 8 競走馬A 牡3鹿 55 その他 (競走除外)\n"
        note = "〔競走除外〕 競走馬A号は、疾病のため競走除外。\n"
        votes = "3連単票数 差引計 1234(返還計 55) 的中\n"
        for text, expected in (
            (entries + note + votes, {"number": 8, "status": "競走除外"}),
            (entries + note.replace("競走馬A", "競走馬B") + votes, None),
            (entries + note + votes.replace("55", "0"), None),
            (note + votes, None),
            (entries + note + votes + "特払\n", None),
        ):
            with self.subTest(expected=expected, text=text):
                pages = [page(1) + text, *(page(r) for r in range(2, 13))]
                report = parse_result_report_pages(pages, DAY, "京都")
                self.assertEqual(report["races"][0].get("trifectaRefundCandidate"), expected)
                self.assertTrue(report["races"][0]["specialHandlingPossible"])
                self.assertFalse(report["refundsVerified"])

    def test_missing_or_ambiguous_start_time_only_holds_the_affected_race(self):
        for first in (page(1, time="24時00分"), page(1) + "発走14時10分 (芝)\n"):
            with self.subTest(first=first):
                report = parse_result_report_pages(
                    [first, *(page(race) for race in range(2, 13))], DAY, "京都")
                rows = report["races"]
                self.assertEqual(len(rows), 12)
                self.assertIsNone(rows[0]["displayedPostTime"])
                self.assertIsNone(rows[0]["prestartComparisonCutoff"])
                self.assertIsNone(rows[0]["comparisonNotBefore"])
                self.assertEqual(rows[1]["prestartComparisonCutoff"], "14:00")
                self.assertEqual(rows[1]["trifectaPayoutAmountsYen"], [42300])
                self.assertFalse(report["settlementReady"])

    def test_missing_reordered_and_wrong_day_or_venue(self):
        pages = [page(r) for r in range(1, 13)]
        for value in (pages[:-1], [pages[1], pages[0], *pages[2:]],
                      [pages[0].replace("11月 8日", "11月 7日"), *pages[1:]],
                      [pages[0].replace("京都", "東京"), *pages[1:]]):
            with self.assertRaises(ResultReportContentsError):
                parse_result_report_pages(value, DAY, "京都")
