"""Synthetic official index navigation. No actual web requests."""
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from jra_result_link_resolver import HOME, ResultLinkError, resolve_result_link
from test_jra_official_result_probe import DAY, URL, source
from jra_official_result_probe import parse_public_result_candidate
from private_service import create_app
from test_private_service import call
from test_owner_100yen_review_private import settings_for

INDEX = "https://www.jra.go.jp/JRADB/accessS.html?CNAME=pw01sli00%2FAF"
MEETING = "https://www.jra.go.jp/JRADB/accessS.html?CNAME=pw01sde1008202605020120261108%2F12"
HOME_HTML = """<a href="#" onclick="doAction('/JRADB/accessS.html','pw01sli00/AF'); return false;">レース結果</a>"""
INDEX_HTML = f'<a href="{MEETING}">5回京都2日</a>'
MEETING_HTML = f'<a href="{URL}">8R</a>'
TODAY = date(2026, 11, 9)


class ResultLinkTests(unittest.TestCase):
    def test_navigates_exact_links_without_manual_url(self):
        pages = {HOME: HOME_HTML, INDEX: INDEX_HTML, MEETING: MEETING_HTML}
        seen = []
        def get(url):
            seen.append(url)
            return pages[url]
        self.assertEqual(resolve_result_link(DAY, "京都", 8, today=TODAY, fetch_html=get), URL)
        self.assertEqual(seen, [HOME, INDEX, MEETING])

    def test_untrusted_or_wrong_race_links_remain_pending(self):
        for bad in (URL.replace("www.jra.go.jp", "evil.test"),
                    URL.replace("20261108", "20261109"),
                    URL.replace("050208", "050209")):
            pages = {HOME: HOME_HTML, INDEX: INDEX_HTML, MEETING: f'<a href="{bad}">8R</a>'}
            with self.subTest(bad=bad), self.assertRaises(ResultLinkError):
                resolve_result_link(DAY, "京都", 8, today=TODAY, fetch_html=pages.__getitem__)

    def test_future_date_does_not_read(self):
        with patch("jra_result_link_resolver._fetch") as get:
            with self.assertRaises(ResultLinkError):
                resolve_result_link("2026-11-10", "京都", 8, today=TODAY)
            get.assert_not_called()

    def test_private_automatic_route_uses_only_discovered_url(self):
        app = create_app(settings_for())
        query = urlencode({"date": DAY, "track": "京都", "race": 8})
        route = "/api/jra/result-auto-candidate"
        result = parse_public_result_candidate(source(), URL, DAY, "京都", 8)
        result["sourceReadCount"] = 1
        with patch("private_service.resolve_result_link", return_value=URL) as resolve, \
             patch("private_service.probe_official_result_page", return_value=result) as probe:
            self.assertEqual(call(app, route, QUERY_STRING=query, auth="")["status"], "401 Unauthorized")
            resolve.assert_not_called()
            self.assertEqual(call(app, route, QUERY_STRING=query)["status"], "200 OK")
            resolve.assert_called_once_with(DAY, "京都", 8)
            probe.assert_called_once_with(URL, DAY, "京都", 8)
        with patch("private_service.resolve_result_link", side_effect=ResultLinkError("pending")), \
             patch("private_service.probe_official_result_page") as probe:
            r = call(app, route, QUERY_STRING=query)
            self.assertEqual(r["status"], "409 Conflict")
            self.assertIn(b"result_link_pending", r["body"])
            probe.assert_not_called()


if __name__ == "__main__":
    unittest.main()
