"""Verify the official annual report index without network or PDF contents."""
from datetime import date
from unittest import TestCase
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from test_jra_official_pdf_discovery import StubOpener, StubResponse
from test_private_service import SETTINGS, call
from jra_result_report_links import BASE, ResultReportError, discover_result_report_links
from private_service import create_app

DAY = "2026-12-06"
TODAY = date(2026, 12, 13)
INDEX = BASE + "2026.html"
MEET = "2026/2026-5nakayama2.pdf"
HTML = f"""<h3>12月6日（日曜）</h3><ul>
<li><a href="{MEET}">5回 中山2日<span>（PDF：686KB）</span></a></li>
<li><a href="2026/20261206-hyo-nakayama.pdf">発売票数（PDF：500KB）</a></li>
<li><a href="2026/2026-5hanshin2.pdf">5回 阪神2日（PDF：641KB）</a></li></ul>
<h3>12月5日（土曜）</h3>
<a href="2026/2026-5nakayama1.pdf">5回 中山1日（PDF：658KB）</a>"""


class ResultReportTests(TestCase):
    def test_shift_jis_list_uses_only_same_day_result_pdfs(self):
        for selected, tracks in ((DAY, ["中山", "阪神"]), ("2026-12-12", [])):
            source = StubResponse(HTML, url=INDEX, ctype="text/html; charset=Shift_JIS")
            source.content = HTML.encode("shift_jis")
            opener = StubOpener(source)
            result = discover_result_report_links(selected, today=TODAY, opener=opener)
            self.assertEqual(result["indexUrl"], INDEX)
            self.assertEqual([row["track"] for row in result["links"]], tracks)
            self.assertEqual(opener.calls, [(INDEX, 7)])
            self.assertFalse(result["pdfContentsRead"])
            self.assertFalse(result["settlementReady"])

    def test_inconsistent_duplicate_and_denied_index_fail_closed(self):
        for body in (
            HTML.replace(MEET, "https://elsewhere.test/" + MEET),
            HTML.replace(MEET, MEET + "?extra=yes"),
            HTML.replace(MEET, "2026/2026-5kyoto2.pdf"),
            HTML.replace("<h3>12月5日（土曜）</h3>", ""),
        ):
            opener = StubOpener(StubResponse(body, url=INDEX))
            with self.subTest(body=body), self.assertRaises(ResultReportError):
                discover_result_report_links(DAY, today=TODAY, opener=opener)
        for code in (403, 429):
            opener = Mock()
            opener.open.side_effect = HTTPError(INDEX, code, "", None, None)
            with self.assertRaisesRegex(ResultReportError, "access denied"):
                discover_result_report_links(DAY, today=TODAY, opener=opener)
            opener.open.assert_called_once()

    def test_private_route_and_single_read(self):
        route = "/api/jra/result-report-links"
        app = create_app(SETTINGS)
        with patch("private_service.discover_result_report_links") as discover:
            self.assertEqual(call(app, route, QUERY_STRING="date=" + DAY, auth="")[
                "status"], "401 Unauthorized")
            self.assertEqual(call(app, route, QUERY_STRING="date=" + DAY,
                                  HTTP_X_KEIBA_REQUEST="")["status"], "403 Forbidden")
            self.assertEqual(call(app, route, QUERY_STRING="date=" + DAY + "&url=x")[
                "status"], "400 Bad Request")
            discover.assert_not_called()
            discover.return_value = discover_result_report_links(
                DAY, today=TODAY, opener=StubOpener(StubResponse(HTML, url=INDEX)))
            self.assertEqual(call(app, route, QUERY_STRING="date=" + DAY)[
                "status"], "200 OK")
            discover.assert_called_once_with(DAY)
