"""Synthetic official index navigation. No actual web requests."""
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from jra_result_link_resolver import (
    HOME, ResultLinkError, _fetch, resolve_result_link, resolve_day_result_links,
)
from test_jra_official_result_probe import DAY, URL, source, MockResponse
from jra_official_result_probe import JraSourceAccessDenied, parse_public_result_candidate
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
    def test_legacy_charset_and_published_menu_post(self):
        page = '<meta http-equiv="Content-Type" content="text/html; charset=Shift_JIS">京都'
        for url, target, body in ((HOME, HOME, None),
                                  (INDEX, INDEX.split("?")[0], b"CNAME=pw01sli00%2FAF")):
            with self.subTest(url=url), patch("jra_result_link_resolver.build_opener") as build:
                response = MockResponse("", url=target, content_type="text/html")
                response.content = page.encode("shift_jis")
                build.return_value.open.return_value = response
                self.assertEqual(_fetch(url), page)
                req = build.return_value.open.call_args.args[0]
                self.assertEqual((req.full_url, req.data), (target, body))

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

    def test_day_links_share_index_and_keep_missing_races_pending(self):
        next_url = URL.replace("050208", "050209").replace("%2FA0", "%2F22")
        pages = {HOME: HOME_HTML, INDEX: INDEX_HTML,
                 MEETING: MEETING_HTML + f'<a href="{next_url}">9R</a>'}
        seen = []

        def get(url):
            seen.append(url)
            return pages[url]

        rows = [{"track": "京都", "race": n} for n in (8, 9, 12)]
        out = resolve_day_result_links(DAY, rows, today=TODAY, fetch_html=get)
        self.assertEqual(seen, [HOME, INDEX, MEETING])
        self.assertEqual(out["indexReadCount"], 3)
        self.assertEqual(out["linksFound"], 2)
        self.assertEqual(out["pendingRaces"], 1)
        self.assertEqual([r["officialResultUrl"] for r in out["races"]],
                         [URL, next_url, None])
        self.assertFalse(out["officialJraVerified"])
        self.assertFalse(out["settlementReady"])

    def test_day_rejects_duplicate_targets_before_read(self):
        with patch("jra_result_link_resolver._fetch") as get:
            with self.assertRaises(ResultLinkError):
                resolve_day_result_links(DAY, [{"track": "京都", "race": 8}] * 2,
                                         today=TODAY)
            get.assert_not_called()

    def test_day_does_not_retry_failed_index(self):
        seen = []

        def get(url):
            seen.append(url)
            raise ResultLinkError("Unavailable")

        out = resolve_day_result_links(
            DAY, [{"track": "京都", "race": n} for n in range(1, 13)],
            today=TODAY, fetch_html=get)
        self.assertEqual(seen, [HOME])
        self.assertEqual(out["linksFound"], 0)
        self.assertEqual(out["pendingRaces"], 12)

    def test_index_http_denial_stops_day_discovery(self):
        for status in (403, 429):
            with self.subTest(status=status), patch("jra_result_link_resolver.build_opener") as build:
                open_page = build.return_value.open
                open_page.side_effect = HTTPError(HOME, status, "Denied", None, None)
                report = resolve_day_result_links(
                    DAY, [{"track": "京都", "race": n} for n in (8, 9)], today=TODAY)
                self.assertEqual(report["officialSourceAccess"], "denied")
                self.assertEqual(report["pendingRaces"], 2)
                self.assertEqual(report["linksFound"], 0)
                open_page.assert_called_once()

    def test_future_date_does_not_read(self):
        with patch("jra_result_link_resolver._fetch") as get:
            with self.assertRaises(ResultLinkError):
                resolve_result_link("2026-11-10", "京都", 8, today=TODAY)
            get.assert_not_called()

    def test_private_day_link_route_does_not_read_payout_pages(self):
        app = create_app(settings_for())
        args = {"date": DAY, "races": [{"track": "京都", "race": 8}]}
        route = "/api/jra/day-result-links"
        report = resolve_day_result_links(
            DAY, args["races"], today=TODAY,
            fetch_html={HOME: HOME_HTML, INDEX: INDEX_HTML,
                        MEETING: MEETING_HTML}.__getitem__)
        with patch("private_service.resolve_day_result_links", return_value=report) as resolve, \
             patch("private_service.probe_official_result_page") as probe:
            self.assertEqual(call(app, route, method="POST", data=args, auth="")["status"],
                             "401 Unauthorized")
            resolve.assert_not_called()
            r = call(app, route, method="POST", data=args)
            self.assertEqual(r["status"], "200 OK")
            self.assertIn(b"link_found", r["body"])
            resolve.assert_called_once_with(DAY, args["races"])
            probe.assert_not_called()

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
        with patch("private_service.resolve_result_link", side_effect=JraSourceAccessDenied("denied")), \
             patch("private_service.probe_official_result_page") as probe:
            r = call(app, route, QUERY_STRING=query)
            self.assertEqual(r["status"], "503 Service Unavailable")
            self.assertIn(b"official_source_access_denied", r["body"])
            probe.assert_not_called()


if __name__ == "__main__":
    unittest.main()
