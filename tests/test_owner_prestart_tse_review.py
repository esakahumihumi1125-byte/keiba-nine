"""Synthetic JRDB/TSE reference-only inspection of sealed trifecta tickets."""
import copy
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from owner_prestart_receipt import issue_preview_receipts, verify_preview_receipts
from owner_prestart_tse_review import (
    compare_prestart_tickets, ProvisionalResultError
)
from test_owner_prestart_receipt import forecast, sample_race, DAY
from test_private_service import call, SETTINGS
from private_service import create_app

SECRET = SETTINGS["KEIBA_OWNER_PASSWORD"]
EARLY = datetime(2099, 4, 12, 0, 0, tzinfo=timezone.utc)
AFTER = datetime(2099, 4, 12, 3, 0, tzinfo=timezone.utc)


def receipts():
    signed = issue_preview_receipts(
        forecast(sample_race(), sample_race("京都", 2, time="14:00")),
        SECRET, DAY, now=EARLY)["receipts"]
    return signed, verify_preview_receipts(signed, SECRET, DAY)


def result(track="05", race="01", horse="01", finish="1", **extra):
    return {
        "racekey": track + "99ab" + race,
        "racedate": DAY.replace("-", ""),
        "horse_number": horse, "order_of_finish": finish, **extra,
    }


def podium(winner="01", second="02", third="03"):
    return [
        result(horse=winner, finish="01"),
        result(horse=second, finish="02"),
        result(horse=third, finish="03"),
    ]


class ProvisionalTicketTests(unittest.TestCase):
    def test_frozen_trifecta_observation_no_roi_or_official_hit(self):
        signed, frozen = receipts()
        before = copy.deepcopy(frozen)
        view = compare_prestart_tickets(frozen, podium(), DAY, now=AFTER)
        self.assertEqual(frozen, before)
        self.assertEqual(view["raceCount"], 2)
        self.assertEqual(view["observedRaceCount"], 1)
        self.assertEqual(view["pendingRaceCount"], 1)
        self.assertEqual(view["provisionalExactCombinationCount"], 1)
        self.assertEqual(view["provisionalFirstCandidateCount"], 1)
        self.assertEqual(view["provisionalSecondCandidateCount"], 1)
        self.assertEqual(view["provisionalThirdCandidateCount"], 1)
        self.assertEqual(view["provisionalAllThreeSlotsCount"], 1)
        self.assertEqual(view["provisionalCombinationGapCount"], 0)
        first, second = view["races"]
        self.assertEqual(first["providerStatus"], "provider_podium_observed")
        self.assertTrue(first["exactCombinationObserved"])
        self.assertTrue(first["firstCandidateObserved"])
        self.assertTrue(first["secondCandidateObserved"])
        self.assertTrue(first["thirdCandidateObserved"])
        self.assertEqual(first["firstMissType"], "first_candidate")
        self.assertEqual(second["providerStatus"], "pending")
        self.assertIsNone(second["exactCombinationObserved"])
        for k in ("officialJraVerified", "independentJraVerified",
                  "payoutVerified", "realPredictionReady", "actualPurchase",
                  "bettingReady", "changesExistingReceipts"):
            self.assertFalse(view[k])
        self.assertIsNone(view["officialHitCount"])
        self.assertIsNone(view["roiPercent"])
        for raw_key in ("racekey", "horse_number", "order_of_finish",
                        "trifectaTickets", "scheduledOffAt", "JRDB_API_KEY"):
            self.assertNotIn(raw_key, repr(view))
        self.assertEqual(view["providerReadCount"], 1)
        self.assertFalse(any("Yen" in key for key in view))

    def test_winner_wrong_slot_versus_not_selected(self):
        frozen = receipts()[1]
        wrong = compare_prestart_tickets(
            frozen, podium("03", "01", "02"), DAY, now=AFTER)
        self.assertEqual(wrong["races"][0]["firstMissType"], "wrong_slot")
        self.assertFalse(wrong["races"][0]["firstCandidateObserved"])
        self.assertFalse(wrong["races"][0]["exactCombinationObserved"])
        absent = compare_prestart_tickets(
            frozen, podium("05", "02", "03"), DAY, now=AFTER)
        self.assertEqual(absent["races"][0]["firstMissType"], "not_selected")
        self.assertEqual(absent["provisionalFirstCandidateCount"], 0)
        self.assertEqual(absent["provisionalExactCombinationCount"], 0)

    def test_slot_coverage_separates_first_second_third_and_combo_gaps(self):
        # The pure comparer is passed verified snapshots by the caller.
        # Synthetic snapshots here prove that covering each finishing slot
        # does not imply that the exact ordered 3連単 was selected.
        originals = receipts()[1]
        frozen = copy.deepcopy(originals)
        frozen[0]["trifectaTickets"] = [[1, 2, 3], [2, 3, 4]]
        mismatch = compare_prestart_tickets(
            frozen, podium("01", "03", "04"), DAY, now=AFTER)
        self.assertEqual(mismatch["observedRaceCount"], 1)
        self.assertEqual(mismatch["provisionalFirstCandidateCount"], 1)
        self.assertEqual(mismatch["provisionalSecondCandidateCount"], 1)
        self.assertEqual(mismatch["provisionalThirdCandidateCount"], 1)
        self.assertEqual(mismatch["provisionalAllThreeSlotsCount"], 1)
        self.assertEqual(mismatch["provisionalExactCombinationCount"], 0)
        self.assertEqual(mismatch["provisionalCombinationGapCount"], 1)
        self.assertFalse(mismatch["races"][0]["exactCombinationObserved"])
        self.assertFalse(mismatch["officialJraVerified"])
        self.assertIsNone(mismatch["roiPercent"])
        second_miss = compare_prestart_tickets(
            originals, podium("01", "05", "03"), DAY, now=AFTER)
        self.assertEqual(second_miss["provisionalFirstCandidateCount"], 1)
        self.assertEqual(second_miss["provisionalSecondCandidateCount"], 0)
        self.assertEqual(second_miss["provisionalThirdCandidateCount"], 1)
        self.assertEqual(second_miss["provisionalAllThreeSlotsCount"], 0)
        self.assertEqual(second_miss["provisionalCombinationGapCount"], 0)
        no_results = compare_prestart_tickets(originals, [], DAY, now=AFTER)
        for name in ("provisionalFirstCandidateCount",
                     "provisionalSecondCandidateCount",
                     "provisionalThirdCandidateCount",
                     "provisionalAllThreeSlotsCount",
                     "provisionalCombinationGapCount"):
            self.assertEqual(no_results[name], 0)
        self.assertEqual(no_results["pendingRaceCount"], 2)
        self.assertFalse(no_results["officialJraVerified"])
        self.assertEqual(originals, receipts()[1],
                         "new metrics must not edit HMAC-verified snapshots")

    def test_partial_ambiguous_and_preoff_are_pending(self):
        frozen = receipts()[1]
        first_off = datetime(2099, 4, 12, 0, 30, tzinfo=timezone.utc)
        view = compare_prestart_tickets(
            frozen, podium(), DAY, now=first_off)
        self.assertEqual(view["observedRaceCount"], 0)
        self.assertEqual(view["pendingRaceCount"], 2)
        self.assertEqual(
            compare_prestart_tickets(frozen, [], DAY,
                                     now=first_off, source_read_count=0)["providerReadCount"],
            0)
        for rows in (
            [], podium()[:2],
            podium() + [result(horse="04", finish="1")],
            podium() + [result(horse="01", finish="04")],
            podium() + [result(horse="04", finish="4", racekey="0599cc01")],
            [*podium()[:2], result(horse="03", finish="withdrawn")],
            [*podium()[:2], result(horse="03", finish="03",
                                    trouble_classification="1")],
        ):
            with self.subTest(rows=rows):
                report = compare_prestart_tickets(frozen, rows, DAY, now=AFTER)
                self.assertEqual(report["observedRaceCount"], 0)
                self.assertIsNone(report["races"][0]["firstMissType"])
        with self.assertRaises(ProvisionalResultError):
            compare_prestart_tickets(frozen, podium(), DAY,
                                     now=AFTER, source_read_count=0)
        with self.assertRaises(ProvisionalResultError):
            compare_prestart_tickets(frozen, [], DAY,
                                     now=datetime(2099, 4, 12, 3, 0))

    def test_bad_provider_rows_fail_closed(self):
        frozen = receipts()[1]
        for bad in (
            {**result(), "racedate": "20990413"},
            {**result(), "horse_number": "1"},
            {**result(), "horse_number": "19"},
            {**result(), "order_of_finish": 1},
            {**result(), "racekey": "0599ab13"},
            {**result(), "racekey": "NOTREAL"},
        ):
            with self.subTest(bad=bad), self.assertRaises(ProvisionalResultError):
                compare_prestart_tickets(frozen, [bad], DAY, now=AFTER)

    def test_authenticated_endpoint_one_call_and_no_injected_results(self):
        signed, frozen = receipts()
        opts = {**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                "KEIBA_RENDER_PREVIEW_ONLY": "0", "JRDB_PRIVATE_ENABLED": "1",
                "JRDB_API_KEY": "synthetic", "JRDB_AUTH_KEY": "synthetic"}
        app = create_app(opts)
        with (patch("private_service.fetch_finished_race_results",
                    return_value=podium()) as fetched,
              patch("private_service._now_in_jst",
                    return_value="2099-04-12T12:00:00+09:00")):
            response = call(app, "/api/owner-prestart-tse-review",
                            method="POST", data={"date": DAY, "receipts": signed})
            fetched.assert_called_once_with(DAY.replace("-", ""))
        self.assertEqual(response["status"], "200 OK")
        payload = json.loads(response["body"])
        self.assertEqual(payload["observedRaceCount"], 1)
        self.assertFalse(payload["officialJraVerified"])
        self.assertIsNone(payload["roiPercent"])
        self.assertNotIn("racekey", response["body"].decode())
        self.assertNotIn("trifectaTickets", response["body"].decode())
        with patch("private_service.fetch_finished_race_results") as fetched:
            for injection in (
                {"date": DAY, "receipts": signed, "finish": [1, 2, 3]},
                {"date": DAY, "receipts": signed, "payout": 250000},
                {"date": DAY, "receipts": []},
                {"date": DAY, "receipts": [
                    {**signed[0], "signature": "f" * 64}]},
            ):
                self.assertEqual(
                    call(app, "/api/owner-prestart-tse-review",
                         method="POST", data=injection)["status"],
                    "400 Bad Request")
            fetched.assert_not_called()
        self.assertEqual(
            call(app, "/api/owner-prestart-tse-review", method="POST",
                 auth="", data={"date": DAY, "receipts": signed})["status"],
            "401 Unauthorized")
        self.assertEqual(
            call(create_app(SETTINGS), "/api/owner-prestart-tse-review",
                 method="POST", data={"date": DAY, "receipts": signed})["status"],
            "404 Not Found")

    def test_shared_result_read_includes_optional_factor_outcomes(self):
        from test_owner_seven_factor_coverage import example
        from owner_factor_observation_receipts import issue_factor_captures
        from owner_factor_outcome_review import verify_factor_outcomes
        signed, _ = receipts()
        factor_report = example()
        compact = DAY.replace("-", "")
        factor_report["date"] = compact
        factor_report["automaticFactorScores"]["date"] = compact
        factor_report["raceCount"] = len(factor_report["races"])
        factors = issue_factor_captures(factor_report, SECRET, EARLY)
        self.assertEqual(len(factors), 1)
        opts = {**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                "KEIBA_RENDER_PREVIEW_ONLY": "0", "JRDB_PRIVATE_ENABLED": "1",
                "JRDB_API_KEY": "synthetic", "JRDB_AUTH_KEY": "synthetic"}
        app = create_app(opts)
        rows = podium()+[result(horse="04",finish="04")]
        data = {"date":DAY,"receipts":signed,"factorReceipts":factors}
        with (patch("private_service.fetch_finished_race_results",return_value=rows) as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T12:30:00+09:00")):
            reply = call(app,"/api/owner-prestart-tse-review",method="POST",data=data)
            fetched.assert_called_once_with(compact)
        self.assertEqual(reply["status"],"200 OK")
        report = json.loads(reply["body"])
        self.assertEqual(report["providerReadCount"],1)
        self.assertEqual(report["observedRaceCount"],1)
        study = report["factorOutcomeReview"]
        self.assertEqual(study["observedRaceCount"],1)
        self.assertEqual(study["additionalProviderReads"],0)
        self.assertEqual(len(verify_factor_outcomes(study["receipts"],factors,SECRET,compact)),1)
        self.assertFalse(study["officialJraVerified"])
        # Bad optional records cannot alter the old signed-ticket review.
        bad = copy.deepcopy(data)
        bad["factorReceipts"][0]["signature"] = "0"*64
        with (patch("private_service.fetch_finished_race_results",return_value=rows) as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T12:30:00+09:00")):
            reply = call(app,"/api/owner-prestart-tse-review",method="POST",data=bad)
            fetched.assert_called_once_with(compact)
        report = json.loads(reply["body"])
        self.assertEqual(report["observedRaceCount"],1)
        self.assertEqual(report["factorOutcomeReview"]["status"],"unavailable")
        # Same no-read gate, even when factor observations are provided.
        with (patch("private_service.fetch_finished_race_results") as fetch,
              patch("private_service._now_in_jst",return_value="2099-04-12T09:00:00+09:00")):
            reply = call(app,"/api/owner-prestart-tse-review",method="POST",data=data)
            fetch.assert_not_called()
        self.assertEqual(reply["status"],"200 OK")
        report = json.loads(reply["body"])
        self.assertEqual(report["factorOutcomeReview"]["observedRaceCount"],0)
        self.assertEqual(report["factorOutcomeReview"]["sourceReadCount"],0)

    def test_shared_draw_weight_result_read(self):
        from test_owner_draw_weight_study import example, rows
        from owner_draw_weight_study import issue_draw_locks, verify_draw_outcomes
        signed, _ = receipts()
        compact = DAY.replace("-", "")
        locks = issue_draw_locks(*example(compact), SECRET, EARLY)
        self.assertEqual(len(locks), 1)
        app = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY":"1",
                          "KEIBA_RENDER_PREVIEW_ONLY":"0","JRDB_PRIVATE_ENABLED":"1",
                          "JRDB_API_KEY":"synthetic","JRDB_AUTH_KEY":"synthetic"})
        data={"date":DAY,"receipts":signed,"drawReceipts":locks}
        with (patch("private_service.fetch_finished_race_results",return_value=rows(compact)) as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T12:30:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=data)
            fetched.assert_called_once_with(compact)
        self.assertEqual(reply["status"],"200 OK")
        report=json.loads(reply["body"])
        self.assertEqual(report["providerReadCount"],1)
        study=report["drawWeightReview"]
        self.assertEqual(study["observedRaceCount"],1)
        self.assertEqual(study["additionalProviderReads"],0)
        self.assertEqual(len(verify_draw_outcomes(study["receipts"],locks,SECRET,compact)),1)
        bad=copy.deepcopy(data)
        bad["drawReceipts"][0]["signature"]="0"*64
        with (patch("private_service.fetch_finished_race_results",return_value=rows(compact)) as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T12:30:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=bad)
            fetched.assert_called_once_with(compact)
        self.assertEqual(json.loads(reply["body"])["drawWeightReview"]["status"],"unavailable")
        with (patch("private_service.fetch_finished_race_results") as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T09:00:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=data)
            fetched.assert_not_called()
        self.assertEqual(json.loads(reply["body"])["drawWeightReview"]["sourceReadCount"],0)

    def test_shared_body_weight_result_read(self):
        from test_owner_body_weight_study import example, rows
        from owner_body_weight_study import issue_body_locks, verify_body_outcomes
        signed, _ = receipts()
        compact = DAY.replace("-", "")
        locks = issue_body_locks(*example(compact), SECRET, EARLY)
        self.assertEqual(len(locks), 1)
        app = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY":"1",
                          "KEIBA_RENDER_PREVIEW_ONLY":"0","JRDB_PRIVATE_ENABLED":"1",
                          "JRDB_API_KEY":"synthetic","JRDB_AUTH_KEY":"synthetic"})
        data={"date":DAY,"receipts":signed,"bodyReceipts":locks}
        with (patch("private_service.fetch_finished_race_results",return_value=rows(compact)) as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T12:30:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=data)
            fetched.assert_called_once_with(compact)
        self.assertEqual(reply["status"],"200 OK")
        report=json.loads(reply["body"])
        self.assertEqual(report["providerReadCount"],1)
        study=report["bodyStudyReview"]
        self.assertEqual(study["observedRaceCount"],1)
        self.assertEqual(study["additionalProviderReads"],0)
        self.assertEqual(len(verify_body_outcomes(study["receipts"],locks,SECRET,compact)),1)
        bad=copy.deepcopy(data)
        bad["bodyReceipts"][0]["signature"]="0"*64
        with (patch("private_service.fetch_finished_race_results",return_value=rows(compact)) as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T12:30:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=bad)
            fetched.assert_called_once_with(compact)
        self.assertEqual(json.loads(reply["body"])["bodyStudyReview"]["status"],"unavailable")
        with (patch("private_service.fetch_finished_race_results") as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T09:00:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=data)
            fetched.assert_not_called()
        self.assertEqual(json.loads(reply["body"])["bodyStudyReview"]["sourceReadCount"],0)

    def test_shared_paddock_result_read(self):
        from test_owner_paddock_study import example, rows
        from owner_paddock_study import issue_paddock_locks, verify_paddock_outcomes
        signed, _ = receipts()
        compact = DAY.replace("-", "")
        locks = issue_paddock_locks(*example(compact), SECRET, EARLY)
        self.assertEqual(len(locks), 1)
        app = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY":"1",
                          "KEIBA_RENDER_PREVIEW_ONLY":"0","JRDB_PRIVATE_ENABLED":"1",
                          "JRDB_API_KEY":"synthetic","JRDB_AUTH_KEY":"synthetic"})
        data={"date":DAY,"receipts":signed,"paddockReceipts":locks}
        with (patch("private_service.fetch_finished_race_results",return_value=rows(compact)) as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T12:30:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=data)
            fetched.assert_called_once_with(compact)
        self.assertEqual(reply["status"],"200 OK")
        report=json.loads(reply["body"])
        self.assertEqual(report["providerReadCount"],1)
        study=report["paddockStudyReview"]
        self.assertEqual(study["observedRaceCount"],1)
        self.assertEqual(study["additionalProviderReads"],0)
        self.assertEqual(len(verify_paddock_outcomes(study["receipts"],locks,SECRET,compact)),1)
        bad=copy.deepcopy(data)
        bad["paddockReceipts"][0]["signature"]="0"*64
        with (patch("private_service.fetch_finished_race_results",return_value=rows(compact)) as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T12:30:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=bad)
            fetched.assert_called_once_with(compact)
        self.assertEqual(json.loads(reply["body"])["paddockStudyReview"]["status"],"unavailable")
        with (patch("private_service.fetch_finished_race_results") as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T09:00:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=data)
            fetched.assert_not_called()
        self.assertEqual(json.loads(reply["body"])["paddockStudyReview"]["sourceReadCount"],0)

    def test_shared_pedigree_result_read(self):
        from test_owner_pedigree_capture import example, rows
        from owner_pedigree_capture import issue_pedigree_locks, verify_pedigree_outcomes
        signed, _ = receipts()
        compact = DAY.replace("-", "")
        locks = issue_pedigree_locks(*example(compact), SECRET, EARLY)
        self.assertEqual(len(locks), 1)
        app = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY":"1",
                          "KEIBA_RENDER_PREVIEW_ONLY":"0","JRDB_PRIVATE_ENABLED":"1",
                          "JRDB_API_KEY":"synthetic","JRDB_AUTH_KEY":"synthetic"})
        data={"date":DAY,"receipts":signed,"pedigreeReceipts":locks}
        with (patch("private_service.fetch_finished_race_results",return_value=rows(compact)) as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T12:30:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=data)
            fetched.assert_called_once_with(compact)
        self.assertEqual(reply["status"],"200 OK")
        report=json.loads(reply["body"])
        self.assertEqual(report["providerReadCount"],1)
        study=report["pedigreeStudyReview"]
        self.assertEqual(study["observedRaceCount"],1)
        self.assertEqual(study["additionalProviderReads"],0)
        self.assertEqual(len(verify_pedigree_outcomes(study["receipts"],locks,SECRET,compact)),1)
        bad=copy.deepcopy(data)
        bad["pedigreeReceipts"][0]["signature"]="0"*64
        with (patch("private_service.fetch_finished_race_results",return_value=rows(compact)) as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T12:30:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=bad)
            fetched.assert_called_once_with(compact)
        self.assertEqual(json.loads(reply["body"])["pedigreeStudyReview"]["status"],"unavailable")
        with (patch("private_service.fetch_finished_race_results") as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T09:00:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=data)
            fetched.assert_not_called()
        self.assertEqual(json.loads(reply["body"])["pedigreeStudyReview"]["sourceReadCount"],0)

    def test_shared_staff_result_read(self):
        from test_owner_staff_capture import example, rows
        from owner_staff_capture import issue_staff_locks, verify_staff_outcomes
        signed, _ = receipts()
        compact = DAY.replace("-", "")
        locks = issue_staff_locks(*example(compact), SECRET, EARLY)
        self.assertEqual(len(locks), 1)
        app = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY":"1",
                          "KEIBA_RENDER_PREVIEW_ONLY":"0","JRDB_PRIVATE_ENABLED":"1",
                          "JRDB_API_KEY":"synthetic","JRDB_AUTH_KEY":"synthetic"})
        data={"date":DAY,"receipts":signed,"staffReceipts":locks}
        with (patch("private_service.fetch_finished_race_results",return_value=rows(compact)) as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T12:30:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=data)
            fetched.assert_called_once_with(compact)
        self.assertEqual(reply["status"],"200 OK")
        report=json.loads(reply["body"])
        self.assertEqual(report["providerReadCount"],1)
        study=report["staffStudyReview"]
        self.assertEqual(study["observedRaceCount"],1)
        self.assertEqual(study["receipts"][0]["snapshot"]["assignmentStatus"],"provider_fields_match")
        self.assertEqual(study["additionalProviderReads"],0)
        self.assertEqual(len(verify_staff_outcomes(study["receipts"],locks,SECRET,compact)),1)
        bad=copy.deepcopy(data)
        bad["staffReceipts"][0]["signature"]="0"*64
        with (patch("private_service.fetch_finished_race_results",return_value=rows(compact)) as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T12:30:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=bad)
            fetched.assert_called_once_with(compact)
        self.assertEqual(json.loads(reply["body"])["staffStudyReview"]["status"],"unavailable")
        with (patch("private_service.fetch_finished_race_results") as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T09:00:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=data)
            fetched.assert_not_called()
        self.assertEqual(json.loads(reply["body"])["staffStudyReview"]["sourceReadCount"],0)

    def test_shared_rotation_result_read(self):
        from test_owner_rotation_study import example, rows
        from owner_rotation_study import issue_rotation_locks, verify_rotation_outcomes
        signed, _ = receipts()
        compact = DAY.replace("-", "")
        locks = issue_rotation_locks(*example(compact), SECRET, EARLY)
        self.assertEqual(len(locks), 1)
        app = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY":"1",
                          "KEIBA_RENDER_PREVIEW_ONLY":"0","JRDB_PRIVATE_ENABLED":"1",
                          "JRDB_API_KEY":"synthetic","JRDB_AUTH_KEY":"synthetic"})
        data={"date":DAY,"receipts":signed,"rotationReceipts":locks}
        with (patch("private_service.fetch_finished_race_results",return_value=rows(compact)) as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T12:30:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=data)
            fetched.assert_called_once_with(compact)
        self.assertEqual(reply["status"],"200 OK")
        report=json.loads(reply["body"])
        self.assertEqual(report["providerReadCount"],1)
        study=report["rotationStudyReview"]
        self.assertEqual(study["observedRaceCount"],1)
        self.assertEqual(study["additionalProviderReads"],0)
        self.assertEqual(len(verify_rotation_outcomes(study["receipts"],locks,SECRET,compact)),1)
        bad=copy.deepcopy(data)
        bad["rotationReceipts"][0]["signature"]="0"*64
        with (patch("private_service.fetch_finished_race_results",return_value=rows(compact)) as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T12:30:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=bad)
            fetched.assert_called_once_with(compact)
        self.assertEqual(json.loads(reply["body"])["rotationStudyReview"]["status"],"unavailable")
        with (patch("private_service.fetch_finished_race_results") as fetched,
              patch("private_service._now_in_jst",return_value="2099-04-12T09:00:00+09:00")):
            reply=call(app,"/api/owner-prestart-tse-review",method="POST",data=data)
            fetched.assert_not_called()
        self.assertEqual(json.loads(reply["body"])["rotationStudyReview"]["sourceReadCount"],0)

    def test_no_provider_read_before_off_and_no_paid_settings(self):
        signed, _ = receipts()
        app = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                          "KEIBA_RENDER_PREVIEW_ONLY": "0",
                          "JRDB_PRIVATE_ENABLED": "1", "JRDB_API_KEY": "synthetic",
                          "JRDB_AUTH_KEY": "synthetic"})
        with (patch("private_service.fetch_finished_race_results") as fetched,
              patch("private_service._now_in_jst",
                    return_value="2099-04-12T09:00:00+09:00")):
            reply = call(app, "/api/owner-prestart-tse-review",
                         method="POST", data={"date": DAY, "receipts": signed})
            fetched.assert_not_called()
        self.assertEqual(reply["status"], "200 OK")
        self.assertEqual(json.loads(reply["body"])["providerReadCount"], 0)
        no_access = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                                "KEIBA_RENDER_PREVIEW_ONLY": "0",
                                "JRDB_PRIVATE_ENABLED": "0"})
        self.assertEqual(
            call(no_access, "/api/owner-prestart-tse-review",
                 method="POST", data={"date": DAY, "receipts": signed})["status"],
            "503 Service Unavailable")


if __name__ == "__main__":
    unittest.main()
