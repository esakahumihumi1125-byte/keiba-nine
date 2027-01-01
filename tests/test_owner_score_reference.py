"""Synthetic fixture tests for the read-only normalized score projection."""
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_score_reference import build_score_snapshot, ScoreReferenceCache, seal_score_memo
from test_owner_seven_factor_coverage import example

DAY = "2099-01-01"
PREDAY = datetime.fromisoformat("2098-12-31T16:00:00+09:00")
NOW = datetime.fromisoformat("2099-01-01T09:30:00+09:00")
AFTER = datetime.fromisoformat("2099-01-01T12:00:00+09:00")


def fixture(captured=PREDAY):
    data = example()
    data["automaticFactorScores"]["capturedAt"] = captured.isoformat()
    return data


def add_ground(data, numbers=(1, 2, 3, 4)):
    for horse in data["automaticFactorScores"]["races"][0]["horses"]:
        if horse["number"] in numbers:
            horse["factors"]["ground"] = {
                "score": 80, "points": 9.6, "weight": 12, "grade": "A"}


def memo_only(report):
    result = deepcopy(report)
    for stage in ("preday", "daytime"):
        if result[stage]:
            for race in result[stage]["races"]:
                race.pop("factorPoints", None)
    return result


class OwnerScoreReferenceTests(unittest.TestCase):
    def test_approved_normalization_no_missing_fill_or_source_mutation(self):
        src = fixture()
        old = deepcopy(src)
        snapshot = build_score_snapshot(src, now=PREDAY)
        self.assertEqual(src, old)
        self.assertEqual(snapshot["kind"], "preday")
        self.assertEqual(len(snapshot["races"]), 1)
        row = snapshot["races"][0]
        self.assertEqual(row["field"], 4)
        self.assertEqual(row["maximum"], 74.29)
        self.assertEqual(row["horses"][0], {"number": 1, "points": 61.9})
        self.assertNotIn("ground", row["factors"])
        self.assertNotIn("pedigree", row["factors"])
        # Actual available ground is reweighted from legacy 12 to approved 15.
        add_ground(src)
        row = build_score_snapshot(src, now=PREDAY)["races"][0]
        self.assertEqual(row["maximum"], 88.57)
        self.assertEqual(row["horses"][0]["points"], 73.33)
        self.assertIn("ground", row["factors"])

    def test_factor_points_match_existing_subtotal_no_missing_fill(self):
        src = fixture()
        row = build_score_snapshot(src, now=PREDAY)["races"][0]
        self.assertEqual(row["factors"], ["training", "recent",
                         "course_distance", "pace", "jockey_stable", "rotation"])
        self.assertEqual(row["factorPoints"][0], [2857, 190, 1376, 1214, 476, 76])
        self.assertEqual(row["factorPoints"][3][0], 0)
        for horse, points in zip(row["horses"], row["factorPoints"]):
            self.assertLessEqual(abs(sum(points)-round(horse["points"]*100)), 4)
        add_ground(src)
        row = build_score_snapshot(src, now=PREDAY)["races"][0]
        self.assertEqual(row["factorPoints"][0][row["factors"].index("ground")], 1143)
        self.assertEqual(row["horses"][0]["points"], 73.33)

    def test_breakdown_is_transient_and_original_memo_unchanged(self):
        key = b'z' * 32
        cache = ScoreReferenceCache()
        cache.capture(fixture(), now=PREDAY)
        cache.capture(fixture(captured=NOW), now=NOW)
        report = cache.read(DAY, now=NOW)
        original = deepcopy(report)
        memo = seal_score_memo(report, key)
        self.assertEqual(report, original)
        self.assertNotIn("factorPoints", memo["payload"])
        self.assertEqual(json.loads(memo["payload"]), memo_only(report))
        self.assertEqual(memo, seal_score_memo(memo_only(report), key))
        # Restore a saved receipt in the same process: live data is retained.
        self.assertEqual(cache.restore(memo, key, DAY, now=NOW), report)
        fresh = ScoreReferenceCache()
        self.assertEqual(fresh.restore(memo, key, DAY, now=NOW), memo_only(report))
        self.assertFalse(fresh.read(DAY, now=AFTER)["available"])

    def test_material_coverage_aggregates_without_changing_scores(self):
        src = fixture()
        original = build_score_snapshot(src, now=PREDAY)["races"][0]
        self.assertNotIn("materialCoverage", original)
        keys = ["pedigree", "draw_weight", "jockey_stable", "rotation", "past_corner"]
        evidence = {
            "version": "owner-runner-source-hints-1",
            "researchOnly": True, "privateOwnerOnly": True,
            "officialJraVerified": False, "overallPredictionReady": False,
            "bettingReady": False, "verifiedNewFactorCount": 0,
            "newProviderRequests": 0, "rawSourceRowsIncluded": False,
            "factorFields": keys, "raceCount": 2,
            "races": [
                {"track": "東京", "race": 1, "status": "observed", "runners": [
                    {"number": n, "verifiedFactorCount": 0, "observed": {
                        "pedigree": n % 2 == 1, "draw_weight": n != 1,
                        "jockey_stable": True, "rotation": True, "past_corner": False}}
                    for n in (4, 2, 1, 3)]},
                {"track": "京都", "race": 2, "status": "held", "runners": []},
            ]}
        src["runnerSourceEvidence"] = evidence
        copy = deepcopy(src)
        row = build_score_snapshot(src, now=PREDAY)["races"][0]
        self.assertEqual(src, copy)
        self.assertEqual(row.pop("materialCoverage"), {"pedigree": 2, "draw_weight": 3})
        self.assertEqual(row, original)
        cache = ScoreReferenceCache()
        cache.capture(src, now=PREDAY)
        report = cache.read(DAY, now=NOW)
        secret = b"m" * 32
        self.assertEqual(ScoreReferenceCache().restore(
            seal_score_memo(report, secret), secret, DAY, now=NOW), memo_only(report))
        for invalid in (None, {"pedigree": True, "draw_weight": 3},
                        {"pedigree": 5, "draw_weight": 3},
                        {"pedigree": 2, "draw_weight": 3, "body_condition": 4}):
            altered = deepcopy(report)
            altered["preday"]["races"][0]["materialCoverage"] = invalid
            with self.assertRaises(ValueError):
                ScoreReferenceCache().restore(seal_score_memo(altered, secret),
                                              secret, DAY, now=NOW)
        # An unchecked roster is not a zero-count roster.
        evidence["races"][0]["runners"][0]["number"] = 8
        self.assertNotIn("materialCoverage", build_score_snapshot(src, now=PREDAY)["races"][0])
        evidence["races"][0]["runners"][0]["number"] = 4
        for h in evidence["races"][0]["runners"]:
            h["observed"]["pedigree"] = False
        self.assertEqual(build_score_snapshot(src, now=PREDAY)["races"][0]["materialCoverage"]["pedigree"], 0)

    def test_only_common_factors_same_numbered_roster(self):
        src = fixture()
        add_ground(src, numbers=(1, 2, 3))
        row = build_score_snapshot(src, now=PREDAY)["races"][0]
        self.assertNotIn("ground", row["factors"])
        self.assertEqual(row["horses"][0]["points"], 61.9)
        for horses in (src["races"][0]["runners"],
                       src["tenFactorPreview"]["races"][0]["horses"],
                       src["automaticFactorScores"]["races"][0]["horses"]):
            horses[3]["number"] = 5
        self.assertEqual(build_score_snapshot(src, now=PREDAY)["races"], [])

    def test_invalid_source_or_after_off_never_reconstructs_score(self):
        src = fixture()
        src["automaticFactorScores"]["races"][0]["horses"][0]["factors"]["pace"]["points"] = 99
        self.assertEqual(build_score_snapshot(src, now=PREDAY)["races"], [])
        self.assertEqual(build_score_snapshot(fixture(), now=AFTER)["races"], [])
        with self.assertRaises(ValueError):
            build_score_snapshot(fixture(captured=NOW), now=PREDAY)

    def test_separate_prestart_snapshots_no_postoff_scores(self):
        cache = ScoreReferenceCache()
        self.assertFalse(cache.read(DAY, now=PREDAY)["available"])
        self.assertFalse(cache.has_snapshot())
        cache.capture(fixture(), now=PREDAY)
        self.assertTrue(cache.has_snapshot())
        today = fixture(captured=NOW)
        add_ground(today)
        cache.capture(today, now=NOW)
        received = cache.read(DAY, now=NOW)
        self.assertTrue(received["available"])
        self.assertEqual(received["preday"]["races"][0]["maximum"], 74.29)
        self.assertEqual(received["daytime"]["races"][0]["maximum"], 88.57)
        self.assertTrue(received["researchOnly"])
        self.assertFalse(received["formalScoreReady"])
        self.assertEqual(received["newProviderRequests"], 0)
        self.assertFalse(cache.read(DAY, now=AFTER)["available"])
        with self.assertRaises(ValueError):
            cache.read("2098-12-31", now=NOW)

    def test_signed_memo_restores_after_restart_and_rejects_changes(self):
        key = b'k' * 32
        old = ScoreReferenceCache()
        old.capture(fixture(), now=PREDAY)
        report = old.read(DAY, now=NOW)
        memo = seal_score_memo(report, key)
        fresh = ScoreReferenceCache()
        self.assertEqual(fresh.restore(memo, key, DAY, now=NOW), memo_only(report))
        modified = dict(memo, payload=memo["payload"].replace("61.9", "99.9"))
        with self.assertRaises(ValueError):
            fresh.restore(modified, key, DAY, now=NOW)
        with self.assertRaises(ValueError):
            fresh.restore(memo, b'x' * 32, DAY, now=NOW)
        with self.assertRaises(ValueError):
            fresh.restore(memo, key, "2099-01-02", now=NOW)
        self.assertFalse(ScoreReferenceCache().restore(memo, key, DAY, now=AFTER)["available"])
        newer = fixture(captured=PREDAY.replace(hour=17))
        add_ground(newer)
        fresh.capture(newer, now=NOW)
        self.assertEqual(fresh.restore(memo, key, DAY, now=NOW)["preday"]["races"][0]["maximum"], 88.57)

    def test_memo_route_requires_independent_key_and_authenticated_restore(self):
        from test_private_service import call, SETTINGS
        from private_service import create_app
        settings = {**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                    "JRDB_PRIVATE_ENABLED": "1",
                    "KEIBA_OWNER_RECEIPT_ARCHIVE_ENABLED": "1",
                    "KEIBA_OWNER_RECEIPT_SIGNING_SECRET":
                        "synthetic-only-0123456789-ABCDEFGHIJKLMNOPQRSTUVWXYZ-abcdefgh"}
        cache = ScoreReferenceCache()
        cache.capture(fixture(), now=PREDAY)
        with (patch("private_service.ScoreReferenceCache", side_effect=[cache, ScoreReferenceCache()]),
              patch("private_service._now_in_jst", return_value=NOW.isoformat()),
              patch("private_service.fetch_race_program") as provider):
            original = create_app(settings)
            fresh = create_app(settings)
            good = call(original, "/api/owner-score-reference", QUERY_STRING="date=" + DAY)
            body = json.loads(good["body"])
            args = {"date": DAY, "memo": body.pop("memo")}
            path = "/api/owner-score-reference-restore"
            self.assertEqual(call(fresh, path, method="POST", data=args, auth="")["status"], "401 Unauthorized")
            self.assertEqual(call(fresh, path, method="POST", data=args, HTTP_SEC_FETCH_SITE="cross-site")["status"], "403 Forbidden")
            good = call(fresh, path, method="POST", data=args)
            self.assertEqual(good["status"], "200 OK")
            recovered = json.loads(good["body"])
            recovered.pop("memo")
            self.assertEqual(recovered, memo_only(body))
            args["memo"]["signature"] = "0" * 64
            self.assertEqual(call(fresh, path, method="POST", data=args)["status"], "400 Bad Request")
            provider.assert_not_called()
        self.assertEqual(call(create_app(SETTINGS), path, method="POST", data=args)["status"], "404 Not Found")

    def test_authenticated_route_reads_existing_cache_without_provider(self):
        from test_private_service import call, SETTINGS
        from private_service import create_app
        cache = ScoreReferenceCache()
        cache.capture(fixture(), now=PREDAY)
        with (patch("private_service.ScoreReferenceCache", return_value=cache),
              patch("private_service._now_in_jst", return_value=NOW.isoformat()),
              patch("private_service.fetch_race_program") as provider):
            app = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                              "JRDB_PRIVATE_ENABLED": "1"})
            params = {"QUERY_STRING": "date=" + DAY}
            denied = call(app, "/api/owner-score-reference", auth="", **params)
            self.assertEqual(denied["status"], "401 Unauthorized")
            good = call(app, "/api/owner-score-reference", **params)
            self.assertEqual(good["status"], "200 OK")
            self.assertEqual(json.loads(good["body"])["preday"]["races"][0]["maximum"], 74.29)
            self.assertIn("no-store", good["headers"]["Cache-Control"])
            provider.assert_not_called()
            disabled = create_app(SETTINGS)
            self.assertEqual(call(disabled, "/api/owner-score-reference", **params)["status"], "404 Not Found")


if __name__ == "__main__":
    unittest.main()
