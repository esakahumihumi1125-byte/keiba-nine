"""Synthetic single-page JRA prestart candidate: no live fetch or JRDB charges."""
import sys
import unittest
from unittest.mock import patch
from urllib.parse import urlencode
from datetime import date
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from jra_prestart_card_candidate import (
    MAX_BYTES, JraPrestartCardError, parse_prestart_card_candidate,
    probe_prestart_card, validate_racecard_url,
)
from jra_official_result_probe import JraSourceAccessDenied

DAY = "2026-11-14"
MOBILE = ("https://sp.jra.jp/JRADB/accessD.html?"
          "CNAME=sw01ddd0108202605030120261114%2F91")
DESKTOP = ("https://www.jra.go.jp/JRADB/accessD.html?"
           "CNAME=pw01dde0105202605030820261114%2FDF")
MOBILE_HTML = """<!doctype html><html lang="ja"><title>JRA</title><body>
<h1>開催・レース選択</h1>
<p>2026年11月14日（土曜） 5回京都3日</p><h2>1レース</h2>
<p>発走時刻：10時00分</p><h3>2歳未勝利</h3>
<p>コース： 1,400メートル （ダート・右）</p>
<div>枠 馬番 馬名 オッズ 馬体重</div>
<script>発走時刻：21時00分 コース：2,000メートル（芝）</script>
</body></html>"""
DESKTOP_HTML = """<!doctype html><html><body>
<h1>出馬表</h1><p>2026年11月14日（土曜） 5回東京3日
発走時刻：13時45分 8レース</p>
<h2>秋陽ジャンプステークス</h2>
<p>コース：3,110メートル（障害）</p>
</body></html>"""


class StubResponse:
    def __init__(self, body, url=MOBILE, content_type="text/html; charset=utf-8"):
        self.raw = body.encode("utf-8")
        self.url = url
        self.headers = Message()
        self.headers["Content-Type"] = content_type
        self.read_sizes = []

    def geturl(self):
        return self.url

    def read(self, n):
        self.read_sizes.append(n)
        return self.raw[:n]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class StubOpener:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def open(self, request, timeout):
        self.calls.append((request.full_url, timeout))
        return self.response


class JraPrestartCardCandidateTests(unittest.TestCase):
    def test_mobile_header_only_no_formal_verification(self):
        result = parse_prestart_card_candidate(
            MOBILE_HTML, MOBILE, DAY, "京都", 1)
        self.assertEqual(result["postTimeCandidate"], "10:00")
        self.assertEqual(result["courseSurfaceCandidate"], "ダート")
        self.assertEqual(result["distanceMCandidate"], 1400)
        self.assertIsNone(result["goingCandidate"])
        self.assertIs(result["goingCandidatePresent"], False)
        self.assertTrue(result["visibleRaceHeaderMatched"])
        for flag in ("independentSourceAuthenticated", "officialStartersVerified",
                     "officialScratchesVerified", "officialGoingVerified",
                     "officialPostTimeVerified", "formalTenFactorReady",
                     "bettingReady", "changesExistingReceipts",
                     "changesExistingTickets"):
            self.assertIs(result[flag], False)
        self.assertEqual(result["newJrdbProviderRequests"], 0)
        self.assertNotIn("オッズ", repr(result))

    def test_displayed_going_is_optional_surface_specific_and_unverified(self):
        # Actual JRA header style can display both the weather and the
        # condition for this surface before the current race marker.
        header = MOBILE_HTML.replace(
            "<h2>1レース</h2>",
            "<p>天候小雨 芝良 ダート不良</p><h2>1レース</h2>")
        result = parse_prestart_card_candidate(
            header, MOBILE, DAY, "京都", 1)
        self.assertEqual(result["goingCandidate"], "不良")
        self.assertTrue(result["goingCandidatePresent"])
        self.assertFalse(result["officialGoingVerified"])
        self.assertFalse(result["independentSourceAuthenticated"])
        self.assertFalse(result["bettingReady"])
        self.assertNotIn("天候", repr(result))
        # Never guess 良 when only another surface appears in the header.
        only_turf = MOBILE_HTML.replace(
            "<h2>1レース</h2>", "<p>芝良</p><h2>1レース</h2>")
        missing = parse_prestart_card_candidate(
            only_turf, MOBILE, DAY, "京都", 1)
        self.assertIsNone(missing["goingCandidate"])
        self.assertFalse(missing["goingCandidatePresent"])
        # A prior-run field, below the real heading, is not today's going.
        past = MOBILE_HTML.replace(
            "<div>枠 馬番 馬名 オッズ 馬体重</div>",
            "<p>本賞金（万円）</p><div>前4走 ダート重</div>"
            "<div>枠 馬番 馬名 オッズ 馬体重</div>")
        no_history_guess = parse_prestart_card_candidate(
            past, MOBILE, DAY, "京都", 1)
        self.assertIsNone(no_history_guess["goingCandidate"])
        for label in ("ダート不良 ダート重",
                      "ダート良 ダート稍重"):
            contradictory = MOBILE_HTML.replace(
                "<h2>1レース</h2>",
                f"<p>{label}</p><h2>1レース</h2>")
            with self.subTest(label=label), self.assertRaises(JraPrestartCardError):
                parse_prestart_card_candidate(
                    contradictory, MOBILE, DAY, "京都", 1)

    def test_desktop_off_time_can_precede_race_number(self):
        result = parse_prestart_card_candidate(
            DESKTOP_HTML, DESKTOP, DAY, "東京", 8)
        self.assertEqual(result["postTimeCandidate"], "13:45")
        self.assertEqual(result["courseSurfaceCandidate"], "障害")
        self.assertEqual(result["distanceMCandidate"], 3110)

    def test_actual_mobile_style_off_time_and_metres(self):
        # Current JRA iPhone pages use "コース 1400m 芝・右 外 発走16:25",
        # rather than the long desktop labels. The marker must bind to this
        # race and never use navigation or last-run rows.
        mobile = """<!doctype html><html><body><h1>出馬表</h1>
        <p>11月14日(土曜) 東京 京都 福島</p>
        <h2>2026年11月14日(土曜) 5回京都3日</h2>
        <h3>1R 2歳未勝利</h3>
        <p>コース 1400m ダート・右 発走10:00</p>
        <p>前4走 2026年11月3日 芝1800 発走16:25</p>
        </body></html>"""
        result = parse_prestart_card_candidate(
            mobile, MOBILE, DAY, "京都", 1)
        self.assertEqual(result["postTimeCandidate"], "10:00")
        self.assertEqual(result["courseSurfaceCandidate"], "ダート")
        self.assertEqual(result["distanceMCandidate"], 1400)
        self.assertFalse(result["officialPostTimeVerified"])
        self.assertFalse(result["formalTenFactorReady"])

    def test_desktop_race_number_in_strict_alt_attribute_only(self):
        desktop = """<html><body><h1>出馬表</h1>
        2026年11月14日（土曜） 5回東京3日
        発走時刻：13時45分 <img alt="8レース" src="race.png">
        <h2>秋陽ジャンプステークス</h2>
        コース：3,110メートル（障害）
        <script>発走時刻：09時99分</script>
        </body></html>"""
        out = parse_prestart_card_candidate(
            desktop, DESKTOP, DAY, "東京", 8)
        self.assertEqual(out["postTimeCandidate"], "13:45")
        self.assertEqual(out["distanceMCandidate"], 3110)
        # Arbitrary alt attributes must not be allowed to forge a race.
        alt = desktop.replace('alt="8レース"', 'alt="8レース：外部の広告"')
        with self.assertRaises(JraPrestartCardError):
            parse_prestart_card_candidate(alt, DESKTOP, DAY, "東京", 8)

    def test_ambiguous_mobile_headers_are_rejected(self):
        original = """<html><body><h1>出馬表</h1>
        <p>2026年11月14日（土曜）5回京都3日</p><h2>1R</h2>
        <p>コース 1400m ダート・右 発走10:00</p>
        </body></html>"""
        for modified in (
            original.replace("</body>", "<p>発走10:10</p></body>"),
            original.replace("</body>", "<p>コース 1200m 芝・右</p></body>"),
            original.replace("発走10:00", "時刻不詳"),
        ):
            with self.subTest(modified=modified), self.assertRaises(JraPrestartCardError):
                parse_prestart_card_candidate(modified, MOBILE, DAY, "京都", 1)

    def test_identity_and_ssrf_hosts_fail_closed(self):
        for changed in (
            "http://sp.jra.jp/JRADB/accessD.html?CNAME=sw01ddd0108202605030120261114%2F91",
            MOBILE.replace("sp.jra.jp", "sp.jra.jp.evil.test"),
            MOBILE.replace("sp.jra.jp", "127.0.0.1"),
            MOBILE.replace("/JRADB/accessD.html", "/robots.txt"),
            MOBILE+"&other=1",
            MOBILE+"#fragment",
            MOBILE.replace("20261114", "20261115"),
            MOBILE.replace("%2F91", "%2F91%0D%0AHeader:1"),
            MOBILE.replace("sp.jra.jp", "user@sp.jra.jp"),
        ):
            with self.subTest(url=changed), self.assertRaises(JraPrestartCardError):
                validate_racecard_url(changed, DAY, "京都", 1)
        for bad_day in ("2026-11-13", "20261114", "2026-11-31"):
            with self.assertRaises(JraPrestartCardError):
                validate_racecard_url(MOBILE, bad_day, "京都", 1)
        with self.assertRaises(JraPrestartCardError):
            validate_racecard_url(MOBILE, DAY, "京都", True)

    def test_mobile_official_app_hosts_are_explicitly_allowed(self):
        for official_host in ("sp.jra.jp", "app.jra.jp", "jra.jp"):
            link = MOBILE.replace("sp.jra.jp", official_host)
            result = parse_prestart_card_candidate(
                MOBILE_HTML, link, DAY, "京都", 1)
            self.assertEqual(result["postTimeCandidate"], "10:00")
            self.assertFalse(result["officialStartersVerified"])
        for injected_host in ("app.jra.jp.evil.example", "untrusted.jra.jp"):
            with self.assertRaises(JraPrestartCardError):
                validate_racecard_url(MOBILE.replace("sp.jra.jp", injected_host),
                                      DAY, "京都", 1)

    def test_wrong_day_venue_race_or_ambiguous_time_hold(self):
        for day, track, race in ((DAY, "東京", 1), (DAY, "京都", 2)):
            with self.subTest(track=track, race=race):
                with self.assertRaises(JraPrestartCardError):
                    parse_prestart_card_candidate(MOBILE_HTML, MOBILE, day, track, race)
        duplicate = MOBILE_HTML.replace(
            "<h3>2歳未勝利</h3>",
            "<h3>2歳未勝利</h3><p>発走時刻：11時00分</p>")
        # Duplicates in the same header window are not arbitrary choices.
        with self.assertRaises(JraPrestartCardError):
            parse_prestart_card_candidate(duplicate, MOBILE, DAY, "京都", 1)
        missing = MOBILE_HTML.replace("コース： 1,400メートル", "競走距離： 1,400メートル")
        with self.assertRaises(JraPrestartCardError):
            parse_prestart_card_candidate(missing, MOBILE, DAY, "京都", 1)

    def test_url_identity_must_match_exact_selected_venue_and_race(self):
        # Same-day JRA host is not enough: reject different track/race even
        # when the HTML misleadingly contains the requested visible header.
        # ddd and dde desktop/mobile prefixes are both known legitimate shapes.
        self.assertEqual(
            validate_racecard_url(MOBILE, DAY, "京都", 1), date(2026, 11, 14))
        self.assertEqual(
            validate_racecard_url(DESKTOP, DAY, "東京", 8), date(2026, 11, 14))
        for candidate, track, race in (
            (MOBILE, "東京", 1),
            (MOBILE, "京都", 2),
            (MOBILE.replace("01082026", "01052026", 1), "京都", 1),
            (MOBILE.replace("030120261114", "030220261114"), "京都", 1),
            (MOBILE.replace("20260503", "20250503"), "京都", 1),
            (MOBILE.replace("20261114", "20261115"), "京都", 1),
            (MOBILE.replace("%2F91", "%2FXX"), "京都", 1),
        ):
            with self.subTest(candidate=candidate, track=track, race=race):
                with self.assertRaises(JraPrestartCardError):
                    validate_racecard_url(candidate, DAY, track, race)
                with self.assertRaises(JraPrestartCardError):
                    parse_prestart_card_candidate(
                        MOBILE_HTML, candidate, DAY, track, race)

        # A wrong-race URL must be rejected before even one public GET.
        opener = StubOpener(StubResponse(MOBILE_HTML))
        with self.assertRaises(JraPrestartCardError):
            probe_prestart_card(
                MOBILE, DAY, "京都", 2, now=date(2026, 11, 14),
                opener=opener)
        self.assertEqual(opener.calls, [])

    def test_one_exact_official_get_only_no_redirect_or_html_leak(self):
        response = StubResponse(MOBILE_HTML)
        opener = StubOpener(response)
        result = probe_prestart_card(
            MOBILE, DAY, "京都", 1, now=date(2026, 11, 14), opener=opener)
        self.assertEqual(opener.calls, [(MOBILE, 7)])
        self.assertEqual(response.read_sizes, [MAX_BYTES + 1])
        self.assertTrue(result["researchOnly"])
        for response in (
            StubResponse(MOBILE_HTML, url="https://other.test/JRADB/accessD.html"),
            StubResponse(MOBILE_HTML, content_type="application/json"),
            StubResponse("A" * (MAX_BYTES + 1)),
        ):
            with self.assertRaises(JraPrestartCardError):
                probe_prestart_card(MOBILE, DAY, "京都", 1,
                                    now=date(2026, 11, 14),
                                    opener=StubOpener(response))
        with self.assertRaises(JraPrestartCardError):
            probe_prestart_card(MOBILE, DAY, "京都", 1,
                                now=date(2026, 12, 1), opener=opener)
        self.assertEqual(len(opener.calls), 1)

    def test_access_refusal_stops_with_one_request_and_safe_diagnostic(self):
        from private_service import create_app
        from test_private_service import SETTINGS, call
        app = create_app(SETTINGS)
        query = urlencode({"date": DAY, "track": "京都", "race": "1", "url": MOBILE})
        for code in (403, 429):
            with self.subTest(code=code), patch("jra_prestart_card_candidate.build_opener") as build:
                client = build.return_value
                client.open.side_effect = HTTPError(MOBILE, code, "upstream_private_text", None, None)
                with self.assertRaises(JraSourceAccessDenied):
                    probe_prestart_card(MOBILE, DAY, "京都", 1, now=date(2026, 11, 14))
                client.open.assert_called_once()
            with patch("private_service.probe_prestart_card", side_effect=JraSourceAccessDenied):
                response = call(app, "/api/jra/prestart-card-candidate", QUERY_STRING=query)
                self.assertEqual(response["status"], "503 Service Unavailable")
                self.assertIn(b"official_source_access_denied", response["body"])
                self.assertNotIn(b"upstream_private_text", response["body"])

    def test_owner_route_is_read_only_single_official_page(self):
        from private_service import create_app
        from test_private_service import SETTINGS, call
        app = create_app(SETTINGS)
        query = urlencode({"date": DAY, "track": "京都", "race": "1",
                           "url": MOBILE})
        candidate = parse_prestart_card_candidate(
            MOBILE_HTML, MOBILE, DAY, "京都", 1)
        with patch("private_service.probe_prestart_card",
                   return_value=candidate) as probe, \
             patch("private_service.fetch_race_program") as jrdb:
            result = call(app, "/api/jra/prestart-card-candidate",
                          QUERY_STRING=query)
            self.assertEqual(result["status"], "200 OK")
            self.assertIn(b'"officialStartersVerified": false', result["body"])
            self.assertIn(b'"postTimeCandidate": "10:00"', result["body"])
            probe.assert_called_once_with(MOBILE, DAY, "京都", 1)
            jrdb.assert_not_called()
            unauth = call(app, "/api/jra/prestart-card-candidate",
                          QUERY_STRING=query, auth="")
            self.assertEqual(unauth["status"], "401 Unauthorized")
            blocked = call(app, "/api/jra/prestart-card-candidate",
                           QUERY_STRING=query, HTTP_X_KEIBA_REQUEST="")
            self.assertEqual(blocked["status"], "403 Forbidden")
            self.assertEqual(probe.call_count, 1)
            for malformed in (
                "", "date=" + DAY,
                query + "&race=2",
                query + "&token=unsafe",
                urlencode({"date": DAY, "track": "京都", "race": "1",
                           "url": MOBILE.replace("sp.jra.jp", "evil.test")}),
                urlencode({"date": DAY, "track": "京都", "race": "01",
                           "url": MOBILE}),
            ):
                with self.subTest(query=malformed):
                    response = call(app, "/api/jra/prestart-card-candidate",
                                    QUERY_STRING=malformed)
                    self.assertEqual(response["status"], "400 Bad Request")
            self.assertEqual(probe.call_count, 1)
            jrdb.assert_not_called()

    def test_display_only_odds_are_opt_in_and_scoped(self):
        import json
        from private_service import create_app
        from test_private_service import SETTINGS, call
        table = """<table><tr><th>枠</th><th>馬番</th>
        <th>馬名 / 単勝オッズ(人気)</th><th>前走</th></tr>
        <tr><td>1</td><td>1</td><td>合成馬A<span>12.3</span>(2番人気)</td><td>9.8(4番人気)</td></tr>
        <tr><td>2</td><td>2</td><td>合成馬B<span>4.5</span>（1番人気）</td><td>1.2(1番人気)</td></tr>
        </table>"""
        html = MOBILE_HTML.replace("</body>", table+"</body>")
        basic = parse_prestart_card_candidate(html,MOBILE,DAY,"京都",1)
        self.assertNotIn("winOddsCandidate",basic)
        odds = parse_prestart_card_candidate(html,MOBILE,DAY,"京都",1,include_win_odds=True)
        expected = [{"number":1,"odds":"12.3"},{"number":2,"odds":"4.5"}]
        self.assertEqual(odds["winOddsCandidate"],expected)
        self.assertNotIn("番人気",repr(odds))
        self.assertNotIn("合成馬",repr(odds))
        path = "/api/jra/selected-race-win-odds"
        query = urlencode({"date":DAY,"track":"京都","race":"1","url":MOBILE})
        app = create_app(dict(SETTINGS, KEIBA_RENDER_PRIVATE_ONLY="1",
                              KEIBA_RENDER_PREVIEW_ONLY="0",GITHUB_ACTIONS="false"))
        with patch("private_service._now_in_jst",return_value=DAY+"T09:30:00+09:00"), \
             patch("private_service.probe_prestart_card",return_value=odds) as probe:
            response = call(app,path,QUERY_STRING=query)
            self.assertEqual(response["status"],"200 OK")
            report=json.loads(response["body"])
            self.assertEqual(report["odds"],expected)
            self.assertEqual(report["readAt"],"09:30")
            self.assertTrue(report["displayOnly"])
            self.assertFalse(report["officialFreshnessVerified"])
            probe.assert_called_once_with(MOBILE,DAY,"京都",1,include_win_odds=True)
            self.assertEqual(call(app,path,QUERY_STRING=query,auth="")["status"],"401 Unauthorized")
            self.assertEqual(call(app,path,QUERY_STRING=query+"&race=2")["status"],"400 Bad Request")
            self.assertEqual(probe.call_count,1)
        with patch("private_service._now_in_jst",return_value="2026-11-15T09:30:00+09:00"), \
             patch("private_service.probe_prestart_card") as probe:
            self.assertEqual(call(app,path,QUERY_STRING=query)["status"],"400 Bad Request")
            probe.assert_not_called()

if __name__ == "__main__":
    unittest.main()
