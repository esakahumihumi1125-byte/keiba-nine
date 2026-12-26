"""Synthetic private Gmail relay contract; no real mailbox or paid content."""
import copy
import json
import sys
import unittest
from pathlib import Path
from datetime import datetime
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_mail_bridge import (
    BRIDGE_SCHEMA, BRIDGE_URL, BRIDGE_TOKEN, BridgeUnavailable,
    bridge_enabled, fetch_mail_brief, validate_bridge_feed, load_owner_live_notes,
    PREDAY_CALENDAR_SCHEMA, validate_preday_mail_calendar, fetch_preday_mail_calendar,
    PREDAY_REFERENCE_SCHEMA, validate_preday_mark_reference, fetch_preday_mark_reference,
    PREDAY_STORED_REFERENCE_PREFIX, stored_preday_reference_configured,
    SOKAKU_CALENDAR_SCHEMA, SOKAKU_STORED_PREFIX, validate_sokaku_calendar,
    fetch_sokaku_calendar, sokaku_calendar_configured, WAKUSOKU_SCHEMA, WAKUSOKU_PREFIX,
    WAKUSOKU_BRIDGE_FLAG, validate_wakusoku_reference)
from private_service import create_app
from test_private_service import call, SETTINGS

URL = "https://script.google.com/macros/s/" + "AKfycABCDEFGHIJKLMNOPQRSTUVWXYabcdefghijklmno" + "/exec"
TOKEN = "private-synthetic-only-0123456789_ABCDEFGH"
DATE = "2026-11-08"
TIMES = {("福島", 1): "09:45", ("東京", 1): "09:55"}


def feed():
    return {"schema": BRIDGE_SCHEMA, "date": DATE, "races": [
        {"track": "福島", "race": 1, "time": "09:45",
         "observedAt": "09:27", "ground": "稍重", "paddock": [3, 4, 5],
         "licensedRaw": "NEVER_IN_BROWSER", "forecastOverride": [6, 7, 8]}]}


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()
    def __enter__(self):
        return self
    def __exit__(self, *_):
        return False
    def read(self, _):
        return self.payload



class PredayCalendarTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.fromisoformat("2026-11-07T17:00:00+09:00")
        self.day = "2026-11-08"
        self.settings = {**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                         BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN}
        self.feed = {"ok": True, "schema": PREDAY_CALENDAR_SCHEMA, "date": self.day,
                     "races": [{"track": "京都", "race": 1, "time": "09:40", "field": 12,
                                "receivedAt": "2026-11-07T06:30:00.000Z"}]}

    def test_calendar_only_projection_and_no_raw_source(self):
        report = validate_preday_mail_calendar(self.feed, self.day, now=self.now)
        self.assertEqual(report["raceCount"], 1)
        self.assertEqual(report["venueCount"], 1)
        self.assertTrue(report["available"])
        self.assertFalse(report["predictionReady"])
        self.assertFalse(report["officialJraVerified"])
        self.assertEqual(report["newJrdbApiRequests"], 0)
        empty = validate_preday_mail_calendar({**self.feed, "races": []},
                                              self.day, now=self.now)
        self.assertEqual(empty["raceCount"], 0)
        self.assertFalse(empty["available"])
        for fields in ({"race": 13}, {"field": 19}, {"time": "25:00"},
                       {"odds": 1.5}, {"rank": [1, 2]}, {"receivedAt": "2026-11-08T01:00:00.000Z"}):
            with self.subTest(fields=fields), self.assertRaises(BridgeUnavailable):
                validate_preday_mail_calendar({**self.feed, "races": [
                    {**self.feed["races"][0], **fields}]}, self.day, now=self.now)
        for rows in ([self.feed["races"][0]] * 2,
                     [self.feed["races"][0], {**self.feed["races"][0], "race": 2,
                       "time": "09:30"}]):
            with self.assertRaises(BridgeUnavailable):
                validate_preday_mail_calendar({**self.feed, "races": rows}, self.day, now=self.now)

    def test_single_authenticated_bridge_read_and_old_bridge_rejection(self):
        calls = []
        def opener(request, timeout):
            calls.append(request)
            self.assertEqual(timeout, 5)
            self.assertEqual(json.loads(request.data), {
                "action": "preday_calendar", "token": TOKEN, "date": self.day})
            self.assertNotIn(TOKEN, request.full_url)
            return FakeResponse(self.feed)
        report = fetch_preday_mail_calendar(self.settings, self.day, now=self.now, opener=opener)
        self.assertEqual(len(calls), 1)
        self.assertNotIn(TOKEN, str(report))
        with self.assertRaises(BridgeUnavailable):
            fetch_preday_mail_calendar(self.settings, "2026-11-20", now=self.now, opener=opener)
        self.assertEqual(len(calls), 1)
        with self.assertRaises(BridgeUnavailable):
            fetch_preday_mail_calendar(self.settings, self.day, now=self.now,
                                        opener=lambda *a, **k: FakeResponse({"ok": False}))

    def test_owner_route_never_reads_jrdb_or_guesses_empty_mail(self):
        path = "/api/owner-preday-mail-calendar"
        report = validate_preday_mail_calendar(self.feed, self.day, now=self.now)
        app = create_app(self.settings)
        with (patch("private_service._now_in_jst", return_value=self.now.isoformat()),
              patch("private_service.fetch_preday_mail_calendar", return_value=report) as bridge,
              patch("private_service.fetch_race_program") as jrdb):
            self.assertEqual(call(app, path, auth="", QUERY_STRING="date="+self.day)["status"],
                             "401 Unauthorized")
            self.assertEqual(call(app, path, QUERY_STRING="date=2026-12-01")["status"],
                             "400 Bad Request")
            self.assertEqual(call(create_app(SETTINGS), path, QUERY_STRING="date="+self.day)["status"],
                             "404 Not Found")
            self.assertEqual(bridge.call_count, 0)
            good = call(app, path, QUERY_STRING="date="+self.day)
            self.assertEqual(good["status"], "200 OK")
            self.assertEqual(json.loads(good["body"])["calendar"], report)
            bridge.assert_called_once()
            jrdb.assert_not_called()
            bridge.side_effect = BridgeUnavailable("private old bridge")
            bad = call(app, path, QUERY_STRING="date="+self.day)
            self.assertEqual(bad["status"], "503 Service Unavailable")
            self.assertNotIn(b"private old bridge", bad["body"])

class PredayMarkReferenceTests(unittest.TestCase):
    def setUp(self):
        self.day = "2026-11-08"
        self.now = datetime.fromisoformat("2026-11-07T17:00:00+09:00")
        self.settings = {**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                         BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN}
        self.reference = {"sourceKind": "jrdb-preday-mark-derived-candidates",
                          "lead": 2, "next": 4, "third": 5, "support": [1, 3, 6]}
        rows = [{"track": track, "race": race, "time": f"{9 + (race-1)//2:02}:{(race-1)%2*30:02}",
                 "field": 12, "receivedAt": "2026-11-07T06:30:00.000Z",
                 "reference": copy.deepcopy(self.reference)}
                for track in ("東京", "京都") for race in range(1, 13)]
        self.feed = {"ok": True, "schema": PREDAY_REFERENCE_SCHEMA, "date": self.day,
                     "referenceCount": 24, "races": rows}

    def test_automatic_preday_index_is_optional_validated_and_prestart_only(self):
        src = copy.deepcopy(self.feed)
        row = src["races"][0]
        idx = {"method": "preday-rating-midrank-percentile-v1",
               "horses": [{"number": n, "index": v} for n, v in
                          [(1, 0), (2, 100), (3, 20), (4, 70), (5, 70), (6, 40)]]}
        row["predayIndex"] = idx

        def read(payload=src, settings=self.settings, now=self.now):
            return fetch_preday_mark_reference(settings, self.day, now=now,
                                               opener=lambda *a, **k: FakeResponse(payload))

        def matched(report):
            return next(r for r in report["races"]
                        if r["track"] == row["track"] and r["race"] == row["race"])

        self.assertEqual(matched(read())["predayIndex"], idx)
        self.assertFalse(read()["formalScoreReady"])
        fallback = {"schema": "arc-owner-preday-percentile-index-v1",
                    "method": idx["method"], "date": self.day,
                    "races": [{**{k: row[k] for k in ("track", "race", "time", "field", "receivedAt")},
                               "indices": [{"number": n, "index": 0} for n in range(1, 7)]}]}
        self.assertEqual(matched(read(settings={**self.settings,
            "KEIBA_OWNER_PREDAY_INDEX_20261108": json.dumps(fallback)}))["predayIndex"], idx)
        for bad in (None, {**idx, "raw": 50}, {**idx, "method": "unknown"},
                    {**idx, "horses": idx["horses"][:-1]},
                    {**idx, "horses": [{**idx["horses"][0], "index": 101}] + idx["horses"][1:]},
                    {**idx, "horses": [{**idx["horses"][0], "raw": 50}] + idx["horses"][1:]},
                    {**idx, "horses": idx["horses"][:-1] + [{"number": 7, "index": 40}]}):
            malformed = copy.deepcopy(src)
            malformed["races"][0]["predayIndex"] = bad
            checked = read(malformed)
            self.assertEqual(checked["previewCount"], 24)
            self.assertNotIn("predayIndex", matched(checked))
        self.assertNotIn("predayIndex", matched(read(
            now=datetime.fromisoformat("2026-11-08T09:00:00+09:00"))))
        waku = copy.deepcopy(src)
        waku["schema"] = WAKUSOKU_SCHEMA
        for r in waku["races"]:
            r["reference"]["sourceKind"] = "jrdb-wakusoku-mark-derived-candidates"
        with self.assertRaises(BridgeUnavailable):
            validate_wakusoku_reference(waku, self.day, now=self.now)

    def test_preday_index_requires_exact_private_source_and_valid_candidates(self):
        key = "KEIBA_OWNER_PREDAY_INDEX_20261108"
        row = self.feed["races"][0]
        entry = {k: row[k] for k in ("track", "race", "time", "field", "receivedAt")}
        indices = [{"number": n, "index": v} for n, v in
                   [(1, 33), (2, 100), (3, 50), (4, 91), (5, 91), (6, 0)]]
        entry["indices"] = indices
        doc = {"schema": "arc-owner-preday-percentile-index-v1",
               "method": "preday-rating-midrank-percentile-v1",
               "date": self.day, "races": [entry]}

        def read(payload, source=None, settings=None, now=None):
            return fetch_preday_mark_reference(
                {**(settings or self.settings), key: json.dumps(payload)}, self.day,
                now=now or self.now,
                opener=lambda *a, **k: FakeResponse(source or self.feed))

        report = read(doc)
        matched = next(r for r in report["races"]
                       if r["track"] == row["track"] and r["race"] == row["race"])
        self.assertEqual(matched["predayIndex"], {"method": doc["method"], "horses": indices})
        self.assertEqual(sum("predayIndex" in r for r in report["races"]), 1)
        self.assertFalse(report["formalScoreReady"])
        for fields in ({"time": "09:01"}, {"field": 13},
                       {"receivedAt": "2026-11-07T06:31:00.000Z"},
                       {"indices": indices[:-1]},
                       {"indices": [{**indices[0], "index": 101}] + indices[1:]},
                       {"indices": [{**indices[0], "raw": 77}] + indices[1:]},
                       {"indices": indices[:-1] + [{"number": 7, "index": 25}]}):
            with self.subTest(fields=fields):
                invalid = {**doc, "races": [{**entry, **fields}]}
                checked = read(invalid)
                self.assertEqual(checked["previewCount"], 24)
                self.assertFalse(any("predayIndex" in r for r in checked["races"]))
        self.assertFalse(any("predayIndex" in r for r in read(
            {**doc, "races": [entry, entry]})["races"]))
        self.assertFalse(any("predayIndex" in r for r in read(
            doc, now=datetime.fromisoformat("2026-11-08T09:00:00+09:00"))["races"]))
        # The same numbering from an earlier source is not a matching edition.
        waku = copy.deepcopy(self.feed)
        waku["schema"] = WAKUSOKU_SCHEMA
        for r in waku["races"]:
            r["reference"]["sourceKind"] = "jrdb-wakusoku-mark-derived-candidates"
        empty = {"ok": True, "schema": PREDAY_REFERENCE_SCHEMA,
                 "date": self.day, "races": [], "referenceCount": 0}
        checked = read(doc, source=empty, settings={**self.settings,
                       WAKUSOKU_PREFIX + "20261108": json.dumps(waku)})
        self.assertEqual(checked["previewCount"], 24)
        self.assertFalse(any("predayIndex" in r for r in checked["races"]))

    def test_wakusoku_keeps_source_distinct_and_preday_takes_priority(self):
        waku = copy.deepcopy(self.feed)
        waku["schema"] = WAKUSOKU_SCHEMA
        for row in waku["races"]:
            row["reference"]["sourceKind"] = "jrdb-wakusoku-mark-derived-candidates"
        settings = {**self.settings, WAKUSOKU_PREFIX + "20261108": json.dumps(waku)}
        empty = {"ok": True, "schema": PREDAY_REFERENCE_SCHEMA, "date": self.day,
                 "referenceCount": 0, "races": []}
        def read(doc):
            return fetch_preday_mark_reference(settings, self.day, now=self.now,
                                               opener=lambda *a, **k: FakeResponse(doc))
        report = read(empty)
        self.assertEqual(report["previewCount"], 24)
        self.assertTrue(all(r["sourceStage"] == "wakusoku" for r in report["races"]))
        self.assertFalse(report["officialJraVerified"])
        self.assertEqual(read({"ok": False})["previewCount"], 24)
        actual = {**self.feed, "referenceCount": 1,
                  "races": [copy.deepcopy(self.feed["races"][0])]}
        actual["races"][0]["reference"]["lead"] = 7
        mixed = read(actual)
        self.assertEqual(mixed["previewCount"], 24)
        row = next(r for r in mixed["races"] if r["track"] == "東京" and r["race"] == 1)
        self.assertNotIn("sourceStage", row)
        self.assertEqual(row["preview"]["first"][0], 7)
        # A separate calendar must not claim the frame bulletin as 前情.
        empty_calendar = {**empty, "schema": PREDAY_CALENDAR_SCHEMA}
        empty_calendar.pop("referenceCount")
        calendar = fetch_preday_mail_calendar(settings, self.day, now=self.now,
                                             opener=lambda *a, **k: FakeResponse(empty_calendar))
        self.assertEqual(calendar["raceCount"], 0)
        rejected = copy.deepcopy(waku)
        rejected["races"][0]["reference"]["lead"] = 99
        with self.assertRaises(BridgeUnavailable):
            validate_wakusoku_reference(rejected, self.day, now=self.now)
        single = {**waku, "referenceCount": 1, "races": [waku["races"][10]]}
        self.assertEqual(validate_wakusoku_reference(single, self.day, now=self.now)["raceCount"], 1)
        calls = []
        def opener(request, timeout):
            action = json.loads(request.data)["action"]
            calls.append(action)
            return FakeResponse(waku if action == "wakusoku_reference" else empty)
        self.assertEqual(fetch_preday_mark_reference(
            {**self.settings, WAKUSOKU_BRIDGE_FLAG: "1"}, self.day,
            now=self.now, opener=opener)["previewCount"], 24)
        self.assertEqual(calls, ["preday_mark_reference", "wakusoku_reference"])
        off = validate_wakusoku_reference(waku, self.day,
              now=datetime.fromisoformat("2026-11-08T09:00:00+09:00"))
        self.assertEqual(off["previewCount"], 22)

    def test_private_stored_reference_works_without_gas_or_new_provider_reads(self):
        key = PREDAY_STORED_REFERENCE_PREFIX + "20261108"
        settings = {**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                    key: json.dumps(self.feed, ensure_ascii=False)}
        def fail(*args, **kwargs):
            raise AssertionError("No remote request when bridge is absent")
        self.assertTrue(stored_preday_reference_configured(settings))
        r = fetch_preday_mark_reference(settings, self.day, now=self.now, opener=fail)
        c = fetch_preday_mail_calendar(settings, self.day, now=self.now, opener=fail)
        self.assertEqual(r["deliveryMode"], "private_mail_supplement")
        self.assertEqual(r["previewCount"], 24)
        self.assertEqual(c["raceCount"], 24)
        self.assertNotIn("preview", repr(c))
        self.assertFalse(r["officialJraVerified"])
        self.assertFalse(r["predictionReady"])
        self.assertNotIn(key, repr(r))
        self.assertIsNone(fetch_preday_mark_reference(
            settings, "2026-11-09", now=self.now, opener=fail))
        self.assertIsNone(fetch_preday_mark_reference(
            {**settings, "KEIBA_RENDER_PRIVATE_ONLY": "0"},
            self.day, now=self.now, opener=fail))
        off = fetch_preday_mark_reference(settings, self.day,
            now=datetime.fromisoformat("2026-11-08T09:00:00+09:00"), opener=fail)
        self.assertEqual(off["previewCount"], 22)

    def test_old_or_partial_gas_uses_only_nonconflicting_stored_reference(self):
        settings = {**self.settings, PREDAY_STORED_REFERENCE_PREFIX + "20261108":
                    json.dumps(self.feed, ensure_ascii=False)}
        def read(payload):
            return fetch_preday_mark_reference(settings, self.day, now=self.now,
                                              opener=lambda *a, **k: FakeResponse(payload))
        self.assertEqual(read({"ok": False})["previewCount"], 24)
        partial = {**self.feed, "referenceCount": 12, "races": self.feed["races"][:12]}
        self.assertEqual(read(partial)["previewCount"], 24)
        self.assertNotIn("deliveryMode", read(self.feed))
        conflict = copy.deepcopy(partial)
        conflict["races"][0]["reference"]["lead"] = 7
        self.assertEqual(read(conflict)["previewCount"], 12)
        self.assertNotIn("deliveryMode", read(conflict))

    def test_disjoint_complete_venue_supplements_gas_without_replacing_it(self):
        remote = {**self.feed, "referenceCount": 12, "races": self.feed["races"][:12]}
        stored = {**self.feed, "referenceCount": 12, "races": self.feed["races"][12:]}
        settings = {**self.settings, PREDAY_STORED_REFERENCE_PREFIX + "20261108":
                    json.dumps(stored, ensure_ascii=False)}
        report = fetch_preday_mark_reference(settings, self.day, now=self.now,
                            opener=lambda *a, **k: FakeResponse(remote))
        self.assertEqual((report["raceCount"], report["venueCount"],
                          report["referenceCount"], report["previewCount"]), (24, 2, 24, 24))
        self.assertEqual(report["deliveryMode"], "private_mail_combined_venues")
        self.assertFalse(report["predictionReady"])
        self.assertFalse(report["formalScoreReady"])
        self.assertFalse(report["actualPurchase"])
        self.assertFalse(report["officialJraVerified"])
        calendar = {"ok": True, "schema": PREDAY_CALENDAR_SCHEMA, "date": self.day,
                    "races": [{k: v for k, v in row.items() if k != "reference"}
                              for row in remote["races"]]}
        result = fetch_preday_mail_calendar(settings, self.day, now=self.now,
                            opener=lambda *a, **k: FakeResponse(calendar))
        self.assertEqual((result["raceCount"], result["venueCount"]), (24, 2))
        self.assertNotIn("preview", repr(result))
        # Re-evaluate the cutoff on the race day regardless of delivery mode.
        off = fetch_preday_mark_reference(settings, self.day,
                            now=datetime.fromisoformat("2026-11-08T09:00:00+09:00"),
                            opener=lambda *a, **k: FakeResponse(remote))
        self.assertEqual(off["previewCount"], 22)

    def test_disjoint_incomplete_or_too_many_venues_preserves_gas(self):
        remote = {**self.feed, "referenceCount": 12, "races": self.feed["races"][:12]}
        missing = {**self.feed, "referenceCount": 11, "races": self.feed["races"][13:]}
        base = self.feed["races"][12:]
        many = {**self.feed, "referenceCount": 36, "races": [
            {**row, "track": track} for track in ("京都", "阪神", "中山") for row in base]}
        for stored in (missing, many):
            with self.subTest(count=stored["referenceCount"]):
                settings = {**self.settings, PREDAY_STORED_REFERENCE_PREFIX + "20261108":
                            json.dumps(stored, ensure_ascii=False)}
                report = fetch_preday_mark_reference(settings, self.day, now=self.now,
                                    opener=lambda *a, **k: FakeResponse(remote))
                self.assertEqual(report["raceCount"], 12)
                self.assertNotIn("deliveryMode", report)

    def test_invalid_stored_reference_never_emits_raw_paid_fields(self):
        bad = copy.deepcopy(self.feed)
        bad["races"][0]["reference"]["raw"] = "NEVER"
        settings = {**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                    PREDAY_STORED_REFERENCE_PREFIX + "20261108": json.dumps(bad)}
        with self.assertRaises(BridgeUnavailable):
            fetch_preday_mark_reference(settings, self.day, now=self.now)
        with self.assertRaises(BridgeUnavailable):
            fetch_preday_mail_calendar(settings, self.day, now=self.now)

    def test_authenticated_route_can_report_stored_reference_without_bridge(self):
        key = PREDAY_STORED_REFERENCE_PREFIX + "20261108"
        settings = {**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                    key: json.dumps(self.feed, ensure_ascii=False)}
        app = create_app(settings)
        with patch("private_service._now_in_jst", return_value=self.now.isoformat()):
            path = "/api/owner-preday-mark-reference"
            self.assertEqual(call(app, path, auth="", QUERY_STRING="date="+self.day)["status"],
                             "401 Unauthorized")
            good = call(app, path, QUERY_STRING="date="+self.day)
            self.assertEqual(good["status"], "200 OK")
            self.assertEqual(json.loads(good["body"])["reference"]["previewCount"], 24)
            self.assertNotIn(key.encode(), good["body"])
            forecast = call(app, "/api/owner-preday-forecast")
            self.assertTrue(json.loads(forecast["body"])["predayMarkReferenceEnabled"])

    def test_full_two_venue_reference_no_points_inferred(self):
        report = validate_preday_mark_reference(self.feed, self.day, now=self.now)
        self.assertEqual((report["raceCount"], report["referenceCount"], report["previewCount"]),
                         (24, 24, 24))
        self.assertTrue(report["referenceOnly"])
        self.assertFalse(report["formalScoreReady"])
        self.assertFalse(report["predictionReady"])
        self.assertFalse(report["actualPurchase"])
        self.assertEqual(report["newJrdbApiRequests"], 0)
        p = report["races"][0]["preview"]
        self.assertEqual(p["first"], [2, 4])
        self.assertEqual(p["second"], [2, 4, 5, 1, 3, 6])
        self.assertEqual(p["third"], p["second"])
        self.assertEqual(p["points"], 40)
        self.assertNotIn("sourceKind", p)
        self.assertEqual(self.feed["races"][0]["reference"], self.reference)

    def test_bad_references_refused_and_missing_stays_missing(self):
        for bad in (
            {"lead": 4}, {"lead": True}, {"support": [1, 1]}, {"support": [3, 1]},
            {"support": [13]}, {"odds": 3.1}, {"score": 100}):
            feed = copy.deepcopy(self.feed)
            feed["races"][0]["reference"].update(bad)
            with self.subTest(bad=bad), self.assertRaises(BridgeUnavailable):
                validate_preday_mark_reference(feed, self.day, now=self.now)
        feed = copy.deepcopy(self.feed)
        feed["races"][0]["reference"] = None
        feed["referenceCount"] = 23
        report = validate_preday_mark_reference(feed, self.day, now=self.now)
        self.assertEqual(report["previewCount"], 23)
        self.assertIsNone(report["races"][0]["preview"])
        self.assertEqual(report["races"][0]["status"], "mark_reference_unavailable")
        feed["referenceCount"] = 24
        with self.assertRaises(BridgeUnavailable):
            validate_preday_mark_reference(feed, self.day, now=self.now)

    def test_cutoff_and_max_points(self):
        feed = copy.deepcopy(self.feed)
        feed["races"][0]["field"] = 18
        feed["races"][0]["reference"]["support"] = [
            n for n in range(1, 19) if n not in (2, 4, 5)]
        report = validate_preday_mark_reference(feed, self.day, now=self.now)
        p = report["races"][0]["preview"]
        self.assertEqual(len(p["third"]), 18)
        self.assertLessEqual(p["points"], 48)
        off = validate_preday_mark_reference(feed, self.day,
                now=datetime.fromisoformat("2026-11-08T09:00:00+09:00"))
        self.assertIsNone(off["races"][0]["preview"])
        self.assertEqual(off["races"][0]["status"], "scheduled_off_passed")
        self.assertEqual(off["previewCount"], 22)

    def test_private_transport_and_route(self):
        def opener(request, timeout):
            self.assertEqual(timeout, 5)
            self.assertEqual(json.loads(request.data), {
                "action": "preday_mark_reference", "token": TOKEN, "date": self.day})
            return FakeResponse(self.feed)
        report = fetch_preday_mark_reference(self.settings, self.day, now=self.now, opener=opener)
        self.assertNotIn(TOKEN, str(report))
        path = "/api/owner-preday-mark-reference"
        app = create_app(self.settings)
        with (patch("private_service._now_in_jst", return_value=self.now.isoformat()),
              patch("private_service.fetch_preday_mark_reference", return_value=report) as bridge,
              patch("private_service.fetch_race_program") as jrdb):
            self.assertEqual(call(app, path, auth="", QUERY_STRING="date="+self.day)["status"],
                             "401 Unauthorized")
            self.assertEqual(call(app, path, QUERY_STRING="date=2026-12-01")["status"],
                             "400 Bad Request")
            self.assertEqual(call(create_app(SETTINGS), path, QUERY_STRING="date="+self.day)["status"],
                             "404 Not Found")
            bridge.assert_not_called()
            good = call(app, path, QUERY_STRING="date="+self.day)
            self.assertEqual(good["status"], "200 OK")
            self.assertEqual(json.loads(good["body"])["reference"], report)
            bridge.assert_called_once()
            jrdb.assert_not_called()
            bridge.side_effect = BridgeUnavailable("old bridge")
            bad = call(app, path, QUERY_STRING="date="+self.day)
            self.assertEqual(bad["status"], "503 Service Unavailable")
            self.assertNotIn(b"old bridge", bad["body"])


class LivePredayCalendarSupplementTests(unittest.TestCase):
    def test_prestart_mini_mail_can_match_without_authored_or_fixed_forecast(self):
        settings = {**SETTINGS, BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN}
        now = datetime.fromisoformat("2026-11-08T09:30:00+09:00")
        calendar = {"ok": True, "schema": PREDAY_CALENDAR_SCHEMA, "date": DATE,
                    "races": [{"track": "福島", "race": 1, "time": "09:45",
                               "field": 12, "receivedAt": "2026-11-07T06:30:00.000Z"},
                              {"track": "東京", "race": 1, "time": "09:55",
                               "field": 6, "receivedAt": "2026-11-07T06:30:00.000Z"}]}
        message = feed()
        # Bad number relative to the mail-only field must not suppress a good R.
        message["races"].append(dict(message["races"][0], track="東京", time="09:55",
                                     paddock=[7]))
        calls = []
        def opener(request, timeout):
            action = json.loads(request.data)["action"]
            calls.append(action)
            return FakeResponse(calendar if action == "preday_calendar" else message)
        with (patch("owner_mail_bridge._archived_race_times", return_value={}),
              patch("owner_mail_bridge._research79_race_times", return_value={})):
            notes, sync = load_owner_live_notes(settings, today=DATE, now=now, opener=opener)
        self.assertEqual(calls, ["preday_calendar", "read"])
        self.assertEqual(sync["calendarRaceCount"], 2)
        self.assertEqual(sync["predayMailCalendarSupplementCount"], 2)
        self.assertEqual(sync["matchedMailRaceCount"], 1)
        self.assertEqual(notes["races"][0]["paddock"], [3, 4, 5])
        self.assertFalse(notes["officialJraVerified"])
        self.assertFalse(sync["autoChangesToPicks"])

    def test_wakusoku_calendar_supplements_only_missing_live_races(self):
        now = datetime.fromisoformat("2026-11-08T09:30:00+09:00")
        received = "2026-11-07T06:30:00.000Z"
        ref = {"sourceKind": "jrdb-wakusoku-mark-derived-candidates",
               "lead": 2, "next": 4, "third": 5, "support": [1, 3, 6]}
        waku = {"ok": True, "schema": WAKUSOKU_SCHEMA, "date": DATE,
                "referenceCount": 4, "races": [
                    {"track": track, "race": race, "time": time, "field": field,
                     "receivedAt": received, "reference": ref}
                    for track, race, time, field in [
                         ("福島", 1, "09:45", 9), ("福島", 2, "10:15", 6),
                         ("福島", 3, "10:45", 9), ("東京", 1, "10:05", 9)]]}
        preday = {"ok": True, "schema": PREDAY_CALENDAR_SCHEMA, "date": DATE,
                  "races": [{"track": "東京", "race": 1, "time": "09:55",
                             "field": 9, "receivedAt": received}]}
        settings = {**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                    BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN,
                    WAKUSOKU_PREFIX + DATE.replace("-", ""): json.dumps(waku)}
        message = feed()
        base = message["races"][0]
        message["races"].extend([
            dict(base, race=2, time="10:15", paddock=[7]),
            dict(base, race=3, time="10:50"),
            dict(base, track="東京", time="09:55")])
        calls = []
        def opener(request, timeout):
            action = json.loads(request.data)["action"]
            calls.append(action)
            return FakeResponse(preday if action == "preday_calendar" else message)
        with (patch("owner_mail_bridge._archived_race_times", return_value={}),
              patch("owner_mail_bridge._research79_race_times", return_value={})):
            notes, sync = load_owner_live_notes(settings, today=DATE, now=now, opener=opener)
        self.assertEqual(calls, ["preday_calendar", "read"])
        self.assertEqual(sync["calendarRaceCount"], 4)
        self.assertEqual(sync["predayMailCalendarSupplementCount"], 1)
        self.assertEqual(sync["wakusokuCalendarSupplementCount"], 3)
        self.assertEqual(sync["matchedMailRaceCount"], 2)
        self.assertEqual({(r["track"], r["race"], r["time"]) for r in notes["races"]},
                         {("福島", 1, "09:45"), ("東京", 1, "09:55")})
        self.assertFalse(sync["autoChangesToPicks"])
        self.assertFalse(notes["officialJraVerified"])
        calls.clear()
        def old_opener(request, timeout):
            action = json.loads(request.data)["action"]
            calls.append(action)
            return FakeResponse({"ok": False} if action == "preday_calendar" else feed())
        with (patch("owner_mail_bridge._archived_race_times", return_value={}),
              patch("owner_mail_bridge._research79_race_times", return_value={})):
            notes, sync = load_owner_live_notes(settings, today=DATE, now=now, opener=old_opener)
        self.assertEqual(calls, ["preday_calendar", "read"])
        self.assertEqual(sync["wakusokuCalendarSupplementCount"], 4)
        self.assertEqual(sync["matchedMailRaceCount"], 1)
        self.assertEqual(notes["races"][0]["paddock"], [3, 4, 5])

    def test_unupdated_gas_does_not_block_existing_verified_calendar(self):
        now = datetime.fromisoformat("2026-11-08T09:30:00+09:00")
        settings = {**SETTINGS, BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN}
        calls = []
        def opener(request, timeout):
            action = json.loads(request.data)["action"]
            calls.append(action)
            return FakeResponse({"ok": False} if action == "preday_calendar" else feed())
        with (patch("owner_mail_bridge._archived_race_times", return_value=TIMES),
              patch("owner_mail_bridge._research79_race_times", return_value={})):
            notes, sync = load_owner_live_notes(settings, today=DATE, now=now, opener=opener)
        self.assertEqual(calls, ["preday_calendar", "read"])
        self.assertEqual(sync["predayMailCalendarSupplementCount"], 0)
        self.assertEqual(sync["matchedMailRaceCount"], 1)
        self.assertEqual(notes["races"][0]["paddock"], [3, 4, 5])


class BridgeTests(unittest.TestCase):
    def test_reject_invalid_destination_and_token(self):
        self.assertFalse(bridge_enabled(SETTINGS))
        self.assertFalse(bridge_enabled({BRIDGE_URL: "https://example.com/evil", BRIDGE_TOKEN: TOKEN}))
        self.assertFalse(bridge_enabled({BRIDGE_URL: URL, BRIDGE_TOKEN: "short"}))
        self.assertTrue(bridge_enabled({BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN}))

    def test_mail_digest_has_only_sanitized_brief(self):
        received = validate_bridge_feed(feed(), DATE, TIMES)
        self.assertEqual(received["races"][0]["paddock"], [3, 4, 5])
        self.assertFalse(received["predictionReady"])
        self.assertFalse(received["officialJraVerified"])
        self.assertNotIn("NEVER_IN_BROWSER", str(received))
        self.assertNotIn("forecastOverride", str(received))
        self.assertIn("予想・馬券は変更しません", received["races"][0]["note"])
        settings = {BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN}
        called = []
        def opener(request, timeout):
            called.append((request, timeout))
            return FakeResponse(feed())
        result = fetch_mail_brief(settings, DATE, TIMES, opener=opener)
        self.assertEqual(result["races"][0]["track"], "福島")
        self.assertEqual(called[0][1], 5)
        self.assertEqual(called[0][0].get_method(), "POST")
        self.assertNotIn(TOKEN, called[0][0].full_url)

    def test_all_jra_venues_require_an_existing_private_race_calendar(self):
        venues = ("札幌", "函館", "福島", "新潟", "東京",
                  "中山", "中京", "京都", "阪神", "小倉")
        times = {(track, i): "14:30"
                 for i, track in enumerate(venues, 1)}
        rows = [
            {"track": track, "race": i, "time": "14:30",
             "observedAt": "14:20", "ground": "未確認",
             "paddock": [3, 4, 5]}
            for i, track in enumerate(venues, 1)
        ]
        message = {"schema": BRIDGE_SCHEMA, "date": DATE, "races": rows}
        parsed = validate_bridge_feed(message, DATE, times)
        self.assertEqual({r["track"] for r in parsed["races"]}, set(venues))
        self.assertFalse(parsed["predictionReady"])
        self.assertFalse(parsed["officialJraVerified"])
        with self.assertRaisesRegex(BridgeUnavailable, "Wrong start"):
            validate_bridge_feed(message, DATE, {("福島", 3): "14:30"})
        bad = copy.deepcopy(message)
        bad["races"][0]["track"] = "海外"
        with self.assertRaisesRegex(BridgeUnavailable, "Invalid race reference"):
            validate_bridge_feed(bad, DATE, times)

    def test_partial_calendar_only_displays_known_prestart_races(self):
        message = feed()
        unknown = dict(message["races"][0], track="東京", time="09:55",
                       observedAt="09:40", paddock=[8, 9])
        message["races"].insert(0, unknown)
        times = {("福島", 1): "09:45"}
        with self.assertRaisesRegex(BridgeUnavailable, "Wrong start"):
            validate_bridge_feed(message, DATE, times)
        notes = validate_bridge_feed(message, DATE, times, partial_calendar=True)
        self.assertEqual([r["track"] for r in notes["races"]], ["福島"])
        self.assertEqual(notes["races"][0]["paddock"], [3, 4, 5])
        self.assertIsNone(validate_bridge_feed(
            {**message, "races": [unknown]}, DATE, times, partial_calendar=True))
        invalid = copy.deepcopy(message)
        invalid["races"][1]["time"] = "09:50"
        with self.assertRaisesRegex(BridgeUnavailable, "Wrong start"):
            validate_bridge_feed(invalid, DATE, times, partial_calendar=True)
        invalid = copy.deepcopy(message)
        invalid["races"][1]["observedAt"] = "09:44"
        with self.assertRaisesRegex(BridgeUnavailable, "Wrong start"):
            validate_bridge_feed(invalid, DATE, times, partial_calendar=True)

    def test_archived_calendar_combines_both_sources_and_omits_conflicts(self):
        settings = {**SETTINGS, BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN}
        message = feed()
        message["races"].extend([
            dict(message["races"][0], track="東京", time="09:55",
                 observedAt="09:40", paddock=[8, 9]),
            dict(message["races"][0], track="京都", time="10:00",
                 observedAt="09:40", paddock=[7]),
            dict(message["races"][0], track="阪神", time="10:10",
                 observedAt="09:40", paddock=[6])])
        basic = {("福島", 1): "09:45", ("京都", 1): "10:00"}
        research = {("東京", 1): "09:55", ("京都", 1): "10:05"}
        calls = []
        def opener(*_args, **_kw):
            calls.append(1)
            return FakeResponse(message)
        with patch("owner_mail_bridge._archived_race_times", return_value=basic),              patch("owner_mail_bridge._research79_race_times", return_value=research):
            notes, sync = load_owner_live_notes(settings, today=DATE, opener=opener)
        self.assertEqual(sync["status"], "接続済み")
        self.assertFalse(sync["autoChangesToPicks"])
        self.assertEqual(len(calls), 1)
        self.assertEqual(sync["calendarRaceCount"], 2)
        self.assertEqual(sync["matchedMailRaceCount"], 2)
        self.assertEqual({r["track"] for r in notes["races"]}, {"福島", "東京"})

    def test_partial_authored_forecast_merges_signed_archives_and_ignores_unmatched(self):
        settings = {**SETTINGS, BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN,
                    "KEIBA_OWNER_FORECAST_JSON": "synthetic"}
        message = feed()
        message["races"].extend([
            dict(message["races"][0], track="東京", time="09:55",
                 observedAt="09:40", paddock=[8, 9]),
            dict(message["races"][0], track="京都", time="10:00",
                 observedAt="09:40", paddock=[7]),
            dict(message["races"][0], track="阪神", time="10:10",
                 observedAt="09:40", paddock=[6])])
        authored = {"date": DATE, "races": [
            {"track": "福島", "race": 1, "time": "09:45"},
            {"track": "京都", "race": 1, "time": "10:00"}]}
        basic = {("京都", 1): "10:05"}
        research = {("東京", 1): "09:55", ("京都", 1): "10:00"}
        calls = []
        def opener(*_args, **_kw):
            calls.append(1)
            return FakeResponse(message)
        with (patch("owner_forecast_delivery.decode_plain_owner_snapshot", return_value=authored),
              patch("owner_mail_bridge._archived_race_times", return_value=basic),
              patch("owner_mail_bridge._research79_race_times", return_value=research)):
            notes, sync = load_owner_live_notes(settings, today=DATE, opener=opener)
            self.assertEqual(sync["status"], "接続済み")
            self.assertEqual(sync["calendarRaceCount"], 2)
            self.assertEqual(sync["matchedMailRaceCount"], 2)
            self.assertEqual({r["track"] for r in notes["races"]}, {"福島", "東京"})
            self.assertEqual(len(calls), 1)
            self.assertFalse(sync["autoChangesToPicks"])
            self.assertFalse(notes["predictionReady"])
            # An incorrect time for a known race still fails closed.
            message["races"][0]["time"] = "09:50"
            notes, sync = load_owner_live_notes(settings, today=DATE, opener=opener)
            self.assertIsNone(notes)
            self.assertEqual(sync["issue"], "format")

    def test_full_authored_calendar_does_not_read_archives(self):
        settings = {**SETTINGS, BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN,
                    "KEIBA_OWNER_FORECAST_JSON": "synthetic"}
        authored = {"date": DATE, "races": [
            {"track": t, "race": r, "time": "09:45"}
            for t in ("福島", "東京", "京都") for r in range(1, 13)]}
        with (patch("owner_forecast_delivery.decode_plain_owner_snapshot", return_value=authored),
              patch("owner_mail_bridge._archived_race_times") as basic,
              patch("owner_mail_bridge._research79_race_times") as research):
            notes, sync = load_owner_live_notes(settings, today=DATE,
                                                opener=lambda *_a, **_k: FakeResponse(feed()))
        self.assertEqual(sync["calendarRaceCount"], 36)
        self.assertEqual(sync["matchedMailRaceCount"], 1)
        self.assertEqual(notes["races"][0]["track"], "福島")
        basic.assert_not_called()
        research.assert_not_called()

    def test_rejected_mail_bridge_response_is_distinguishable(self):
        settings = {BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN}
        with self.assertRaisesRegex(BridgeUnavailable, "Remote rejected request"):
            fetch_mail_brief(settings, DATE, TIMES,
                             opener=lambda *_args, **_kw: FakeResponse({"ok": False}))

    def test_http_errors_report_only_safe_status_categories(self):
        from urllib.error import HTTPError
        settings = {BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN}
        for code, category in ((401, "Remote HTTP 401"), (403, "Remote HTTP 403"),
                               (404, "Remote HTTP 404"), (503, "Remote HTTP 503"),
                               (418, "Remote HTTP failure")):
            def fail(_request, timeout):
                raise HTTPError(URL, code, "secret response must not leak", None, None)
            with self.subTest(code=code):
                with self.assertRaisesRegex(BridgeUnavailable, category) as caught:
                    fetch_mail_brief(settings, DATE, TIMES, opener=fail)
                self.assertNotIn(TOKEN, str(caught.exception))
                self.assertNotIn("secret response", str(caught.exception))

    def test_missing_owner_calendar_shows_safe_issue_code(self):
        settings = {**SETTINGS, BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN}
        _notes, sync = load_owner_live_notes(settings, today=DATE)
        self.assertEqual(sync["status"], "要確認")
        self.assertEqual(sync["issue"], "calendar")
        self.assertEqual(sync["calendarRaceCount"], 0)
        self.assertIsNone(sync["matchedMailRaceCount"])
        self.assertNotIn(TOKEN, str(sync))

    def test_same_day_signed_archive_supplies_missing_calendar(self):
        from owner_receipt_archive import FLAG, SIGNING_KEY
        from owner_prestart_receipt import _sign
        secret = "synthetic-independent-signing-secret-0123456789-ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        settings = {**SETTINGS, BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN,
                    FLAG: "1", SIGNING_KEY: secret,
                    "KEIBA_RENDER_PRIVATE_ONLY": "1",
                    "KEIBA_RENDER_PREVIEW_ONLY": "0", "GITHUB_ACTIONS": "false"}
        snapshot = {"date": DATE, "track": "福島", "race": 1,
                    "sourceKind": "prestart-locked", "actualPurchase": False,
                    "lockedAt": DATE + "T08:00:00+09:00",
                    "scheduledOffAt": DATE + "T00:45:00+00:00",
                    "trifectaTickets": [[1, 2, 3]], "trioTickets": [],
                    "scheduleVerified": False, "predictionVerified": False}
        receipt = {"snapshot": snapshot, "signature": _sign(snapshot, secret)}
        with patch("owner_receipt_archive.read_day", return_value=[receipt]) as read:
            notes, sync = load_owner_live_notes(
                settings, today=DATE, opener=lambda *_a, **_k: FakeResponse(feed()))
            read.assert_called_once_with(settings, secret, DATE)
            self.assertEqual(sync["status"], "接続済み")
            self.assertFalse(sync["autoChangesToPicks"])
            self.assertEqual(notes["races"][0]["paddock"], [3, 4, 5])
        invalid = copy.deepcopy(receipt)
        invalid["snapshot"]["scheduledOffAt"] = DATE + "T00:50:00+00:00"
        with patch("owner_receipt_archive.read_day", return_value=[invalid]):
            notes, sync = load_owner_live_notes(settings, today=DATE)
            self.assertIsNone(notes)
            self.assertEqual(sync["issue"], "calendar")
        for flag in ("KEIBA_RENDER_PREVIEW_ONLY", "GITHUB_ACTIONS"):
            value = "1" if flag == "KEIBA_RENDER_PREVIEW_ONLY" else "true"
            with patch("owner_receipt_archive.read_day") as read:
                notes, sync = load_owner_live_notes(
                    {**settings, flag: value}, today=DATE)
                read.assert_not_called()
                self.assertIsNone(notes)
                self.assertEqual(sync["issue"], "calendar")

    def test_same_day_research79_archive_supplies_missing_calendar(self):
        from owner_receipt_archive import FLAG, SIGNING_KEY
        from owner_research79_archive import FLAG as RESEARCH_FLAG
        from owner_research6_draft_receipts import _sign
        secret = "synthetic-independent-signing-secret-0123456789-ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        settings = {**SETTINGS, BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN,
                    FLAG: "1", RESEARCH_FLAG: "1", SIGNING_KEY: secret,
                    "KEIBA_RENDER_PRIVATE_ONLY": "1",
                    "KEIBA_RENDER_PREVIEW_ONLY": "0", "GITHUB_ACTIONS": "false"}
        first, second, third = [1, 2], [1, 2, 3], [1, 2, 3, 4]
        tickets = [[a, b, c] for a in first for b in second for c in third
                   if len({a, b, c}) == 3]
        snapshot = {"version": "owner-research6-draft-receipt-1",
                    "date": DATE.replace("-", ""), "track": "福島", "race": 1,
                    "sourceKind": "prestart-unverified-research6-79-draft",
                    "capturedAt": DATE + "T08:00:00+09:00",
                    "scheduledOffAt": DATE + "T00:45:00+00:00",
                    "policyVersion": "research-6", "researchWeight": 79,
                    "remainingUnassessedWeight": 21, "runnerCount": 4,
                    "first": first, "second": second, "third": third,
                    "tickets": tickets, "points": len(tickets),
                    "amountYen": len(tickets) * 100, "researchOnly": True,
                    "officialJraVerified": False, "predictionReady": False,
                    "actualPurchase": False}
        receipt = {"snapshot": snapshot, "signature": _sign(snapshot, secret)}
        with patch("owner_receipt_archive.read_day", return_value=[]), \
             patch("owner_research79_archive.read_research79_day",
                   return_value=[receipt]) as read:
            notes, sync = load_owner_live_notes(
                settings, today=DATE, opener=lambda *_a, **_k: FakeResponse(feed()))
            read.assert_called_once_with(settings, DATE.replace("-", ""))
            self.assertEqual(sync["status"], "接続済み")
            self.assertFalse(sync["autoChangesToPicks"])
            self.assertEqual(notes["races"][0]["paddock"], [3, 4, 5])
        invalid = copy.deepcopy(receipt)
        invalid["snapshot"]["scheduledOffAt"] = DATE + "T00:50:00+00:00"
        with patch("owner_receipt_archive.read_day", return_value=[]), \
             patch("owner_research79_archive.read_research79_day", return_value=[invalid]):
            notes, sync = load_owner_live_notes(settings, today=DATE)
            self.assertIsNone(notes)
            self.assertEqual(sync["issue"], "calendar")
        for flag, value in (("KEIBA_RENDER_PREVIEW_ONLY", "1"), ("GITHUB_ACTIONS", "true")):
            with patch("owner_research79_archive.read_research79_day") as read:
                notes, sync = load_owner_live_notes({**settings, flag: value}, today=DATE)
                read.assert_not_called()
                self.assertIsNone(notes)
                self.assertEqual(sync["issue"], "calendar")

    def test_stale_late_wrong_calendar_rejected(self):
        changes = [
            lambda d: d.update(date="2026-11-07"),
            lambda d: d["races"][0].update(observedAt="09:44"),
            lambda d: d["races"][0].update(time="09:50"),
            lambda d: d["races"][0].update(track="阪神"),
            lambda d: d["races"][0].update(paddock=[3, 3]),
            lambda d: d["races"].append(copy.deepcopy(d["races"][0])),
        ]
        for mutate in changes:
            with self.subTest(change=str(mutate)):
                d = copy.deepcopy(feed())
                mutate(d)
                with self.assertRaises(BridgeUnavailable):
                    validate_bridge_feed(d, DATE, TIMES)

    def test_unconfigured_keeps_existing_manual_notes_and_no_network(self):
        store = {"KEIBA_OWNER_LIVE_NOTES_JSON": json.dumps({
            "schema": "keiba-nine-owner-live-notes-v1", "date": "2026-11-07",
            "races": [{"track": "京都", "race": 1, "time": "10:05",
                       "observedAt": "09:47", "ground": "良",
                       "paddock": [2], "note": "架空の前日メモ"}]})}
        def fail(*_):
            raise AssertionError("No remote request expected")
        result, sync = load_owner_live_notes(store, today=DATE, opener=fail)
        self.assertEqual(result["date"], "2026-11-07")
        self.assertFalse(sync["configured"])
        self.assertFalse(sync["autoChangesToPicks"])

    def test_private_endpoint_requires_login_and_preserves_forecasts(self):
        # Intercept the expensive part with an explicit validated digest.
        with patch("private_service.load_owner_live_notes",
                   return_value=(validate_bridge_feed(feed(), DATE, TIMES),
                                 {"configured": True, "status": "接続済み",
                                  "autoChangesToPicks": False})):
            app = create_app({**SETTINGS, BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN})
            self.assertEqual(call(app, "/api/owner-live-notes", auth="")["status"],
                             "401 Unauthorized")
            self.assertEqual(call(app, "/api/owner-live-notes",
                                  HTTP_X_KEIBA_REQUEST="")["status"],
                             "403 Forbidden")
            self.assertEqual(call(app, "/api/owner-live-notes",
                                  method="POST")["status"], "404 Not Found")
            response = call(app, "/api/owner-live-notes")
            self.assertEqual(response["status"], "200 OK")
            decoded = json.loads(response["body"])
            self.assertEqual(decoded["sync"]["status"], "接続済み")
            self.assertEqual(decoded["notes"]["races"][0]["paddock"], [3, 4, 5])
            self.assertNotIn(TOKEN, response["body"].decode())

    def test_remote_errors_degrade_to_manual_without_guessing(self):
        def opener(_request, _timeout):
            raise TimeoutError("Synthetic network outage")
        from unittest.mock import patch as _patch
        with _patch("owner_mail_bridge.decode_plain_owner_snapshot", create=True):
            pass
        settings = {**SETTINGS, BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN}
        notes, sync = load_owner_live_notes(settings, today=DATE, opener=opener)
        self.assertIsNone(notes)
        self.assertEqual(sync["status"], "要確認")



class SokakuCalendarTests(unittest.TestCase):
    def setUp(self):
        self.day = "2026-11-08"
        self.now = datetime.fromisoformat("2026-11-06T21:00:00+09:00")
        self.feed = {"ok": True, "schema": SOKAKU_CALENDAR_SCHEMA, "date": self.day,
                     "races": [{"track": track, "race": i + 1,
                                "time": f"{9 + (i * 30 + 30) // 60:02d}:{(i * 30 + 30) % 60:02d}",
                                "field": 12, "surface": "障害" if i == 4 else "芝",
                                "distance": 2970 if i == 4 else 1600,
                                "receivedAt": "2026-11-05T12:00:00.000Z"}
                               for track in ("京都", "東京") for i in range(12)]}
        self.settings = {**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                         BRIDGE_URL: URL, BRIDGE_TOKEN: TOKEN}

    def test_only_complete_preparation_details_and_three_day_lead(self):
        report = validate_sokaku_calendar(self.feed, self.day, now=self.now)
        self.assertEqual(report["raceCount"], 24)
        self.assertEqual(report["venueCount"], 2)
        self.assertTrue(report["preparationOnly"])
        self.assertFalse(report["predictionReady"])
        self.assertFalse(report["officialJraVerified"])
        self.assertEqual(report["newJrdbApiRequests"], 0)
        for broken in (self.feed["races"][:-1],
                       [{**self.feed["races"][0], "rank": [1, 2]}] + self.feed["races"][1:],
                       [{**self.feed["races"][0], "surface": "不明"}] + self.feed["races"][1:]):
            with self.assertRaises(BridgeUnavailable):
                validate_sokaku_calendar({**self.feed, "races": broken}, self.day, now=self.now)
        # The ordinary preday parser must still reject three-day-old editions.
        with self.assertRaises(BridgeUnavailable):
            validate_preday_mail_calendar({"ok": True, "schema": PREDAY_CALENDAR_SCHEMA,
                "date": self.day, "races": [{k: v for k, v in row.items() if k not in ("surface", "distance")}
                                           for row in self.feed["races"]]}, self.day, now=self.now)

    def test_remote_action_and_private_fallback(self):
        requests = []
        def remote(req, timeout):
            requests.append(json.loads(req.data))
            return FakeResponse(self.feed)
        report = fetch_sokaku_calendar(self.settings, self.day, now=self.now, opener=remote)
        self.assertEqual(requests, [{"action": "sokaku_calendar", "date": self.day, "token": TOKEN}])
        self.assertEqual(report["raceCount"], 24)
        stored = {**self.settings, SOKAKU_STORED_PREFIX + "20261108": json.dumps(self.feed)}
        self.assertTrue(sokaku_calendar_configured(stored))
        report = fetch_sokaku_calendar(stored, self.day, now=self.now,
                                       opener=lambda *_args, **_kwargs: FakeResponse({"ok": False}))
        self.assertEqual(report["deliveryMode"], "private_mail_supplement")
        self.assertEqual(report["raceCount"], 24)
        self.assertIsNone(fetch_sokaku_calendar({**stored, "KEIBA_RENDER_PRIVATE_ONLY": "0"},
                                               self.day, now=self.now, opener=remote))
        self.assertNotIn("rank", repr(report))

    def test_authenticated_route_read_only(self):
        app = create_app(self.settings)
        report = validate_sokaku_calendar(self.feed, self.day, now=self.now)
        with (patch("private_service._now_in_jst", return_value=self.now.isoformat()),
              patch("private_service.fetch_sokaku_calendar", return_value=report) as load):
            path = "/api/owner-sokaku-calendar"
            self.assertEqual(call(app, path, auth="", QUERY_STRING="date="+self.day)["status"], "401 Unauthorized")
            self.assertEqual(call(app, path, HTTP_X_KEIBA_REQUEST="", QUERY_STRING="date="+self.day)["status"], "403 Forbidden")
            self.assertEqual(call(app, path, method="POST", QUERY_STRING="date="+self.day)["status"], "404 Not Found")
            out = call(app, path, QUERY_STRING="date="+self.day)
            self.assertEqual(out["status"], "200 OK")
            self.assertEqual(json.loads(out["body"])["calendar"]["raceCount"], 24)
            load.assert_called_once()
            self.assertTrue(json.loads(call(app, "/api/owner-preday-forecast")["body"])["sokakuCalendarEnabled"])


if __name__ == "__main__":
    unittest.main()

