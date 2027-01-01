"""Synthetic, read-only 85-point provider outcome review tests (no paid data)."""
import copy
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from owner_five_core_provider_results import compare_five_core_provider_results
from owner_five_core_receipts import (
    issue_five_core_receipts, verify_five_core_receipts, FiveCoreReceiptError
)
from test_owner_five_core_receipts import sample
from test_owner_three_core_provider_results import row, complete
from test_owner_three_core_receipts import DAY
from test_private_service import call, SETTINGS
from private_service import create_app

SECRET = SETTINGS["KEIBA_OWNER_PASSWORD"]
AFTER = datetime(2099, 4, 12, 14, 0, tzinfo=timezone.utc)


def signed():
    history, programme, before = sample()
    issued = issue_five_core_receipts(history, programme, SECRET, DAY, before)
    return verify_five_core_receipts(issued["receipts"], SECRET, DAY), issued["receipts"]


class FiveCoreProviderReviewTests(unittest.TestCase):
    def test_frozen_85_winner_observation_is_not_an_accuracy_claim(self):
        originals, _ = signed()
        saved = copy.deepcopy(originals)
        result = compare_five_core_provider_results(
            originals, complete(), DAY, now=AFTER)
        self.assertEqual(originals, saved)
        self.assertEqual(result["raceCount"], 2)
        self.assertEqual(result["observedRaceCount"], 1)
        self.assertEqual(result["observedStudiedWinnerCount"], 1)
        self.assertEqual(result["observedStudiedRunnerCount"], 2)
        self.assertEqual(result["observedResearchBandExposureCounts"]["training"],
                         {"S": 1, "A": 0, "B": 0, "C": 1})
        self.assertEqual(result["winnerBandCounts"]["training"],
                         {"S": 1, "A": 0, "B": 0, "C": 0})
        self.assertEqual(result["observedResearchBandExposureCounts"]["ground"]["A"],2)
        self.assertEqual(result["winnerBandCounts"]["ground"]["A"],1)
        for factor, exposures in result["observedResearchBandExposureCounts"].items():
            self.assertEqual(sum(exposures.values()), 2, factor)
            for band, count in exposures.items():
                self.assertLessEqual(result["winnerBandCounts"][factor][band], count)
        first = result["races"][0]
        self.assertEqual(first["observedPodiumNumbers"], [1, 2, 3])
        self.assertEqual(first["winnerStudyScore85"], 58.0)
        self.assertEqual(first["winnerStudyBands"]["recent"], "C")
        self.assertTrue(first["studiedWinnerObserved"])
        self.assertEqual(result["races"][1]["providerStatus"], "pending")
        self.assertFalse(result["officialJraVerified"])
        self.assertFalse(result["outcomeCalibrationReady"])
        self.assertIsNone(result["modelAccuracyPercent"])
        self.assertIsNone(result["roiPercent"])
        self.assertFalse(result["actualPurchase"])
        self.assertNotIn("racekey", repr(result))
        self.assertNotIn("horse_id", repr(result))

    def test_same_full_field_paired_factor_comparison_is_tie_aware(self):
        originals, _ = signed()
        snap = copy.deepcopy(originals[0])
        snap["raceRunnerCount"] = 4
        snap["observedRunnerCount"] = 4
        from owner_five_core_receipts import WEIGHTS, POINTS
        keys = tuple(WEIGHTS)
        bands = [
            dict.fromkeys(keys, "S"),
            {**dict.fromkeys(keys, "S"), "training": "A"},
            {**dict.fromkeys(keys, "S"), "training": "A", "pace": "C"},
            dict.fromkeys(keys, "C"),
        ]
        snap["horses"] = [
            {"number": i+1, "bands": b,
             "rawThirdPoints": sum(WEIGHTS[k]*POINTS[b[k]] for k in keys)}
            for i, b in enumerate(bands)
        ]
        rows = [row(horse=f"{n:02d}", finish=f"{n:02d}") for n in range(1,5)]
        before = copy.deepcopy(snap)
        result = compare_five_core_provider_results([snap], rows, DAY, now=AFTER)
        paired = result["pairedFactorResearch"]
        self.assertEqual(snap, before)
        self.assertEqual(paired["raceCount"], 1)
        self.assertEqual(paired["runnerCount"], 4)
        self.assertEqual(paired["pairCount"], 6)
        self.assertEqual(sum(paired["weights"].values()), 79)
        self.assertEqual(paired["models"]["current_five"],
                         {"concordant": 6, "discordant": 0, "tied": 0})
        self.assertEqual(paired["models"]["training_only"],
                         {"concordant": 5, "discordant": 0, "tied": 1})
        self.assertEqual(paired["models"]["without_pace"],
                         {"concordant": 5, "discordant": 0, "tied": 1})
        self.assertFalse(paired["modelCalibrated"])
        self.assertFalse(paired["officialJraVerified"])
        self.assertTrue(all(sum(c.values()) == 6 for c in paired["models"].values()))
        for bad in (rows[:3],
                    rows[:3] + [row(horse="04", finish="03")],
                    rows[:3] + [row(horse="05", finish="04")]):
            check = compare_five_core_provider_results([snap], bad, DAY, now=AFTER)
            self.assertEqual(check["pairedFactorResearch"]["pairCount"], 0)
            self.assertEqual(check["pairedFactorResearch"]["raceCount"], 0)
        partial = copy.deepcopy(snap)
        partial["horses"].pop()
        partial["observedRunnerCount"] = 3
        check = compare_five_core_provider_results([partial], rows, DAY, now=AFTER)
        self.assertEqual(check["pairedFactorResearch"]["pairCount"], 0)

    def test_unstudied_winner_is_unknown_not_a_loss_or_zero(self):
        originals, _ = signed()
        observed = [row(horse="03", finish="01"),
                    row(horse="02", finish="02"),
                    row(horse="01", finish="03")]
        result = compare_five_core_provider_results(
            originals, observed, DAY, now=AFTER)
        first = result["races"][0]
        self.assertEqual(first["providerStatus"], "podium_observed")
        self.assertIs(first["studiedWinnerObserved"], False)
        self.assertIsNone(first["winnerStudyScore85"])
        self.assertIsNone(first["winnerStudyBands"])
        self.assertEqual(result["observedStudiedWinnerCount"], 0)
        # A winner without five bands does NOT make the signed runners vanish.
        self.assertEqual(result["observedStudiedRunnerCount"], 2)
        self.assertEqual(result["observedResearchBandExposureCounts"]["recent"]["C"], 2)
        self.assertEqual(result["winnerBandCounts"]["recent"]["C"], 0)

    def test_course_distance_top3_ablation_uses_only_identical_full_fields(self):
        originals, _ = signed()
        from owner_five_core_receipts import WEIGHTS, POINTS
        snap = copy.deepcopy(originals[0])
        snap["raceRunnerCount"] = snap["observedRunnerCount"] = 4
        rows = [row(horse=f"{n:02d}", finish=f"{n:02d}") for n in range(1, 5)]
        for grades, expected_with, delta, counts in (
            (("S", "S", "S", "C"), 100.0, 25.0, (1, 0, 0)),
            (("C", "S", "S", "S"), 66.67, -8.33, (0, 0, 1)),
            (("A", "A", "A", "A"), 75.0, 0.0, (0, 1, 0)),
        ):
            with self.subTest(grades=grades):
                snap["horses"] = []
                for n, grade in enumerate(grades, 1):
                    bands = {**dict.fromkeys(WEIGHTS, "B"), "course_distance": grade}
                    snap["horses"].append({
                        "number": n, "bands": bands,
                        "rawThirdPoints": sum(WEIGHTS[k] * POINTS[bands[k]] for k in WEIGHTS),
                    })
                before = copy.deepcopy(snap)
                result = compare_five_core_provider_results(
                    [snap], list(reversed(rows)), DAY, now=AFTER)
                self.assertEqual(snap, before)
                study = result["courseDistanceTop3Research"]
                self.assertEqual(study["comparedRaceCount"], 1)
                self.assertEqual(study["courseWeight"], 17)
                self.assertEqual(study["withoutCourseCapturePercent"], 75.0)
                self.assertEqual(study["withCourseCapturePercent"], expected_with)
                self.assertEqual(study["differencePercentagePoints"], delta)
                self.assertEqual(tuple(study[k] for k in (
                    "improvedRaceCount", "unchangedRaceCount", "worsenedRaceCount")), counts)
                self.assertTrue(study["tiesUniform"])
                self.assertFalse(study["officialJraVerified"])
                self.assertFalse(study["changesExistingReceipts"])
                self.assertEqual(study["newProviderRequests"], 0)
        partial = copy.deepcopy(snap)
        partial["horses"].pop()
        partial["observedRunnerCount"] = 3
        three = copy.deepcopy(partial)
        three["raceRunnerCount"] = 3
        for snapshot, outcomes in (
            (snap, rows[:3]), (partial, rows), (three, rows[:3]),
            (snap, rows[:3] + [row(horse="04", finish="03")]),
        ):
            study = compare_five_core_provider_results(
                [snapshot], outcomes, DAY, now=AFTER)["courseDistanceTop3Research"]
            self.assertEqual(study["comparedRaceCount"], 0)
            self.assertIsNone(study["withoutCourseCapturePercent"])
            self.assertIsNone(study["withCourseCapturePercent"])
            self.assertIsNone(study["differencePercentagePoints"])

    def test_before_off_or_ambiguous_provider_rows_stay_pending(self):
        originals, _ = signed()
        before = datetime(2099, 4, 12, 0, 0, tzinfo=timezone.utc)
        result = compare_five_core_provider_results(
            originals, [], DAY, now=before, source_read_count=0)
        self.assertEqual(result["observedRaceCount"], 0)
        self.assertTrue(all(r["providerStatus"] == "pending"
                            for r in result["races"]))
        self.assertEqual(result["observedStudiedRunnerCount"], 0)
        self.assertTrue(all(not any(counts.values())
                            for counts in result["observedResearchBandExposureCounts"].values()))
        for broken in (
            complete()[:2],
            [row(horse="01", finish="withdrawn")],
            complete() + [row(horse="01", finish="04")],
            [row(horse="01", finish="01"),
             row(horse="02", finish="01"),
             row(horse="03", finish="03")],
            [row(horse="01", finish="01", trouble_classification="1"),
             *complete()[1:]],
        ):
            result = compare_five_core_provider_results(
                originals, broken, DAY, now=AFTER)
            self.assertEqual(result["races"][0]["providerStatus"], "pending")
            self.assertIsNone(result["races"][0]["winnerStudyScore85"])
            self.assertEqual(result["observedStudiedRunnerCount"], 0)
            self.assertTrue(all(not any(counts.values())
                                for counts in result["observedResearchBandExposureCounts"].values()))

    def test_pace_ablation_compares_podium_and_winner_on_same_full_fields(self):
        originals, _ = signed()
        from owner_five_core_receipts import WEIGHTS, POINTS

        def snapshot(grades, race=1):
            snap = copy.deepcopy(originals[0])
            snap["race"] = race
            snap["raceRunnerCount"] = snap["observedRunnerCount"] = len(grades)
            snap["horses"] = []
            for n, grade in enumerate(grades, 1):
                bands = {**dict.fromkeys(WEIGHTS, "B"), "pace": grade}
                snap["horses"].append({
                    "number": n, "bands": bands,
                    "rawThirdPoints": sum(WEIGHTS[k] * POINTS[bands[k]] for k in WEIGHTS),
                })
            return snap

        def outcomes(n, race=1):
            return [row(race=f"{race:02d}", horse=f"{i:02d}", finish=f"{i:02d}")
                    for i in range(1, n + 1)]

        for grades, expected_podium, expected_winner, pc, wc in (
            (("S", "S", "S", "C"), 100.0, 100.0, (1, 0, 0), (1, 0, 0)),
            (("C", "S", "S", "S"), 66.67, 0.0, (0, 0, 1), (0, 0, 1)),
            (("S", "S", "C", "S"), 66.67, 100.0, (0, 0, 1), (1, 0, 0)),
            (("A", "A", "A", "A"), 75.0, 75.0, (0, 1, 0), (0, 1, 0)),
        ):
            with self.subTest(grades=grades):
                snap = snapshot(grades)
                before = copy.deepcopy(snap)
                result = compare_five_core_provider_results(
                    [snap], outcomes(4)[::-1], DAY, now=AFTER)
                self.assertEqual(snap, before)
                study = result["paceTop3Research"]
                self.assertEqual(study["comparedRaceCount"], 1)
                self.assertEqual(study["paceWeight"], 17)
                self.assertEqual(study["comparedRaceCount"],
                                 result["courseDistanceTop3Research"]["comparedRaceCount"])
                for key, expected, counts in (("podiumCapture", expected_podium, pc),
                                               ("winnerInTop3", expected_winner, wc)):
                    metric = study[key]
                    self.assertEqual(metric["withoutPacePercent"], 75.0)
                    self.assertEqual(metric["withPacePercent"], expected)
                    self.assertAlmostEqual(metric["differencePercentagePoints"],
                                           expected - 75.0, places=2)
                    self.assertEqual(tuple(metric[k] for k in (
                        "improvedRaceCount", "unchangedRaceCount", "worsenedRaceCount")), counts)
                self.assertTrue(study["tiesUniform"])
                self.assertFalse(study["officialJraVerified"])
                self.assertFalse(study["changesExistingReceipts"])
                self.assertEqual(study["newProviderRequests"], 0)

        # Two races, including an exact tie at the selection boundary.
        first = snapshot(("S", "S", "S", "C"))
        second = snapshot(("S", "B", "B", "B", "B"), race=2)
        result = compare_five_core_provider_results(
            [first, second], outcomes(4) + outcomes(5, race=2),
            DAY, now=AFTER)["paceTop3Research"]
        self.assertEqual(result["comparedRaceCount"], 2)
        self.assertEqual(result["podiumCapture"]["withoutPacePercent"], 67.5)
        self.assertEqual(result["podiumCapture"]["withPacePercent"], 83.33)
        self.assertEqual(result["winnerInTop3"]["withPacePercent"], 100.0)

        partial = copy.deepcopy(first)
        partial["horses"].pop()
        partial["observedRunnerCount"] = 3
        for snap, rows in ((first, outcomes(3)), (partial, outcomes(4)),
                           (snapshot(("S", "S", "S")), outcomes(3)),
                           (first, outcomes(3) + [row(horse="04", finish="03")])):
            study = compare_five_core_provider_results(
                [snap], rows, DAY, now=AFTER)["paceTop3Research"]
            self.assertEqual(study["comparedRaceCount"], 0)
            for metric in (study["podiumCapture"], study["winnerInTop3"]):
                self.assertIsNone(metric["withoutPacePercent"])
                self.assertIsNone(metric["withPacePercent"])
                self.assertIsNone(metric["differencePercentagePoints"])

    def test_ground_fixed_zero_twelve_fifteen_sensitivity(self):
        originals, _ = signed()
        from owner_five_core_receipts import WEIGHTS, POINTS
        snap = copy.deepcopy(originals[0])
        snap["raceRunnerCount"] = snap["observedRunnerCount"] = 4
        rows = [row(horse=f"{n:02d}", finish=f"{n:02d}") for n in range(1, 5)]
        # Ground A vs B, other four favor horse 4 by exactly 14 points
        # in third-point units: 17 pace minus 3 recent. 12 does not
        # reverse the ordering; 15 does. No learned or postrace weights.
        b = dict.fromkeys(WEIGHTS, "B")
        low = {**b, "recent": "A", "ground": "A"}
        high = {**b, "pace": "A"}
        top = dict.fromkeys(WEIGHTS, "S")
        cases = (
            ([low, top, top, high], (66.67, 66.67, 100.0), (0.0, 0.0, 100.0),
             (0, 1, 0), (1, 0, 0)),
            ([high, top, top, low], (100.0, 100.0, 66.67), (100.0, 100.0, 0.0),
             (0, 1, 0), (0, 0, 1)),
            ([{**b, "ground": "S"}] * 3 + [{**b, "ground": "C"}],
             (75.0, 100.0, 100.0), (75.0, 100.0, 100.0), (1, 0, 0), (0, 1, 0)),
            ([b] * 4, (75.0, 75.0, 75.0), (75.0, 75.0, 75.0), (0, 1, 0), (0, 1, 0)),
        )
        for bands, podium_rates, winner_rates, reference_counts, approved_counts in cases:
            with self.subTest(podium_rates=podium_rates):
                snap["horses"] = [
                    {"number": n, "bands": dict(grades),
                     "rawThirdPoints": sum(WEIGHTS[k] * POINTS[grades[k]] for k in WEIGHTS)}
                    for n, grades in enumerate(bands, 1)
                ]
                before = copy.deepcopy(snap)
                result = compare_five_core_provider_results([snap], rows[::-1], DAY, now=AFTER)
                study = result["groundTop3Research"]
                self.assertEqual(snap, before)
                self.assertEqual(study["comparedRaceCount"], 1)
                self.assertEqual(study["referenceGroundWeight"], 12)
                self.assertEqual(study["approvedRawGroundWeight"], 15)
                self.assertFalse(study["actualGoingVerified"])
                self.assertFalse(study["changesExistingReceipts"])
                self.assertEqual(study["newProviderRequests"], 0)
                for metric, rates in (("podiumCapture", podium_rates),
                                      ("winnerInTop3", winner_rates)):
                    report = study[metric]
                    self.assertEqual(tuple(report[k] for k in (
                        "withoutGroundPercent", "reference12Percent", "approvedRaw15Percent")), rates)
                    self.assertEqual(report["reference12Percent"],
                                     result["paceTop3Research"][metric]["withPacePercent"])
                    for key, counts in (("referenceVsWithout", reference_counts),
                                        ("approvedVsReference", approved_counts)):
                        self.assertEqual(tuple(report[key][k] for k in (
                            "improvedRaceCount", "unchangedRaceCount", "worsenedRaceCount")), counts)
                    self.assertAlmostEqual(report["approvedVsReference"]["differencePercentagePoints"],
                                           rates[2] - rates[1], places=2)
        partial = copy.deepcopy(snap)
        partial["horses"].pop()
        partial["observedRunnerCount"] = 3
        three = copy.deepcopy(partial)
        three["raceRunnerCount"] = 3
        for snapshot, outcomes in ((snap, rows[:3]), (partial, rows), (three, rows[:3])):
            study = compare_five_core_provider_results(
                [snapshot], outcomes, DAY, now=AFTER)["groundTop3Research"]
            self.assertEqual(study["comparedRaceCount"], 0)
            for metric in ("podiumCapture", "winnerInTop3"):
                for key in ("withoutGroundPercent", "reference12Percent", "approvedRaw15Percent"):
                    self.assertIsNone(study[metric][key])
                for key in ("referenceVsWithout", "approvedVsReference"):
                    self.assertIsNone(study[metric][key]["differencePercentagePoints"])

    def test_invalid_identity_and_unsigned_schema_are_rejected(self):
        originals, _ = signed()
        for bad in (
            [row(track="ZZ")],
            [row(horse="19")],
            [row(race="13")],
            [row(racedate="20990413")],
        ):
            with self.subTest(bad=bad), self.assertRaises(FiveCoreReceiptError):
                compare_five_core_provider_results(
                    originals, bad, DAY, now=AFTER)
        with self.assertRaises(FiveCoreReceiptError):
            compare_five_core_provider_results(
                originals + originals[:1], complete(), DAY, now=AFTER)
        with self.assertRaises(FiveCoreReceiptError):
            compare_five_core_provider_results(
                originals, complete(), DAY, now=AFTER, source_read_count=0)
        changed = copy.deepcopy(originals)
        changed[0]["horses"][0]["rawThirdPoints"] = 255
        with self.assertRaises(FiveCoreReceiptError):
            compare_five_core_provider_results(
                changed, complete(), DAY, now=AFTER)

    def test_private_route_one_result_request_only_and_no_user_supplied_results(self):
        originals, receipts = signed()
        app = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                          "KEIBA_RENDER_PREVIEW_ONLY": "0",
                          "JRDB_PRIVATE_ENABLED": "1",
                          "JRDB_API_KEY": "synthetic",
                          "JRDB_AUTH_KEY": "synthetic"})
        with patch("private_service._now_in_jst",
                   return_value="2099-04-12T23:00:00+09:00"), patch(
                    "private_service.fetch_finished_race_results",
                    return_value=complete()) as fetched:
            resp = call(app, "/api/owner-five-core-provider-check", method="POST",
                        data={"date": DAY, "receipts": receipts})
            fetched.assert_called_once_with(DAY)
        self.assertEqual(resp["status"], "200 OK")
        body=json.loads(resp["body"])
        self.assertEqual(body["observedRaceCount"], 1)
        self.assertEqual(body["observedStudiedRunnerCount"], 2)
        self.assertFalse(body["outcomeCalibrationReady"])
        self.assertNotIn("horse_number", repr(body))
        with patch("private_service.fetch_finished_race_results") as fetched:
            early = call(app, "/api/owner-five-core-provider-check", method="POST",
                         data={"date": DAY, "receipts": receipts})
            fetched.assert_not_called()
        self.assertEqual(early["status"], "200 OK")
        self.assertEqual(json.loads(early["body"])["observedRaceCount"], 0)
        for payload in (
            {"date": DAY, "receipts": receipts, "result": [1, 2, 3]},
            {"date": DAY, "receipts": receipts, "payout": 200000},
            {"date": DAY, "receipts": [{**receipts[0], "signature": "f"*64}]},
        ):
            resp = call(app, "/api/owner-five-core-provider-check",
                        method="POST", data=payload)
            self.assertEqual(resp["status"], "400 Bad Request")
        self.assertEqual(call(app, "/api/owner-five-core-provider-check",
                              method="POST", auth="",
                              data={"date": DAY, "receipts": receipts})["status"],
                         "401 Unauthorized")
        self.assertEqual(call(create_app(SETTINGS),
                              "/api/owner-five-core-provider-check",
                              method="POST",
                              data={"date": DAY, "receipts": receipts})["status"],
                         "404 Not Found")


if __name__ == "__main__":
    unittest.main()



