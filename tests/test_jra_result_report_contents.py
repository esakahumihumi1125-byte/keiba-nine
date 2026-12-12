"""Test PDF text layout handling without PDFium or network access."""
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from jra_result_report_contents import ResultReportContentsError, parse_result_report_pages

DAY = "2026-11-08"


def page(race, *, time="14時00分", payout="\x02\x03\x04 42,300円"):
    return (f"31020 11月 8日 晴良 （2026年5京都） 第2日 第{race}競走\n"
            f"特別競走\n発走{time} （芝・右）\n"
            f"払戻金・\n給付金\n3連複 \x02\x03\x04 7,870円 3連単 {payout}\n"
            "票数\n3連単票数 計 1234 的中 \x02\x03\x04 63\n")


class ResultReportContentsTests(unittest.TestCase):
    def test_day_order_times_dead_heat_amounts_and_special_marker(self):
        pages = [page(r) for r in range(1, 13)]
        pages[7] = page(8, payout="\x02\x03\x04\x02\x03\x05\n26,050円 48,920円")
        pages[7] += "3着同着\n"
        pages[10] = page(11).replace("票数\n", "5重勝\n\x02\x03\x04 900円\n票数\n", 1)
        out = parse_result_report_pages(pages, DAY, "京都")
        self.assertEqual([r["race"] for r in out["races"]], list(range(1, 13)))
        self.assertEqual(out["races"][7], {
            "race": 8, "displayedPostTime": "14:00",
            "trifectaPayoutAmountsYen": [26050, 48920], "specialHandlingPossible": True,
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

    def test_missing_reordered_and_wrong_day_or_venue(self):
        pages = [page(r) for r in range(1, 13)]
        for value in (pages[:-1], [pages[1], pages[0], *pages[2:]],
                      [pages[0].replace("11月 8日", "11月 7日"), *pages[1:]],
                      [pages[0].replace("京都", "東京"), *pages[1:]],
                      [page(1, time="24時00分"), *pages[1:]]):
            with self.assertRaises(ResultReportContentsError):
                parse_result_report_pages(value, DAY, "京都")
