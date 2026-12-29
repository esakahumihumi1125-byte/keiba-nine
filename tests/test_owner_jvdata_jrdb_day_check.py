"""Synthetic offline whole-day JRA-VAN vs JRDB race-matching tests."""
import copy
import json
from datetime import datetime
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from jrdb_coverage import CoverageError
from jvdata_ra_se_candidate import compare_jvdata_candidate_to_jrdb
from owner_jvdata_jrdb_day_check import audit_day_candidate_matches
from test_jvdata_ra_se_candidate import DAY, jrdb
from test_windows_jvlink_weekly_read import FakeJv, weekly_records
from windows_jvlink_weekly_read import collect_weekly_candidate_records, JST


def data():
    week = collect_weekly_candidate_records(
        FakeJv(weekly_records()), DAY,
        captured_at=datetime(2026, 11, 20, 12, tzinfo=JST),
    )
    programme, entries = jrdb()
    return week, [programme], entries


class JvDayCrosscheckTests(unittest.TestCase):
    def test_one_actual_coordinate_candidate_not_promoted_to_official(self):
        inputs = data()
        original = copy.deepcopy(inputs)
        report = audit_day_candidate_matches(*inputs, DAY)
        self.assertEqual(inputs, original)
        self.assertEqual(report["jrdbRaceCount"], 1)
        self.assertEqual(report["jvdataRaceCount"], 1)
        self.assertEqual(report["candidateMatchedRaces"], 1)
        self.assertTrue(report["allCandidatesMatched"])
        self.assertEqual(report["missingJvdataRaces"], 0)
        self.assertEqual(report["heldMismatchRaces"], 0)
        self.assertEqual(report["races"][0]["status"], "candidate_matched_not_final")
        for field in ("finalJraStarterListVerified",
                      "officialScratchesVerified", "officialGoingVerified",
                      "officialFinalPostTimeVerified", "formalTenFactorReady",
                      "productionPredictionReady", "bettingReady",
                      "actualPurchase"):
            self.assertFalse(report[field])
        self.assertEqual(report["newJrdbPaidReads"], 0)
        self.assertFalse(report["newJraVanRead"])
        for private in ("horse_id", "racekey", "1000000001",
                        "byNumber", "jockey_index", "private_field"):
            self.assertNotIn(private, json.dumps(report))

    def test_daily_course_comparisons_have_explicit_held_denominator(self):
        week, programme, entries = data()
        week["races"][0].update(distanceMetersCandidate=1600, surfaceCandidate="芝")
        programme[0].update(distance_m=1600, surface="芝")
        seed = copy.deepcopy(week["races"][0])
        for n in (2, 3, 4):
            key = "0526550" + str(n)
            programme.append({**programme[0], "race": n, "racekey": key})
            entries.extend({**r, "racekey": key} for r in entries[:4])
        week["races"].extend((
            {**seed, "race": 2, "distanceMetersCandidate": 1800, "surfaceCandidate": None},
            {**seed, "race": 3, "distanceMetersCandidate": None},
        ))
        week["raceCount"] = 3 # Race 4 has no JV candidate.
        original = copy.deepcopy((week, programme, entries))
        out = audit_day_candidate_matches(week, programme, entries, DAY)
        self.assertEqual((week, programme, entries), original)
        self.assertEqual(out["candidateMatchedRaces"], 3) # legacy roster/time
        self.assertEqual(out["cardAndCourseCandidateMatchedRaces"], 1)
        self.assertFalse(out["allCardAndCourseCandidatesMatched"])
        self.assertEqual(out["courseCandidateComparisons"], {
            "distance": {"matched": 1, "different": 1, "held": 2},
            "surface": {"matched": 2, "different": 0, "held": 2},
            "course": {"matched": 1, "different": 1, "held": 2},
        })
        self.assertEqual([r["courseCandidateComparison"] for r in out["races"]],
                         ["matched", "different", "held", "held"])
        self.assertEqual([r["cardAndCourseCandidateMatched"] for r in out["races"]],
                         [True, False, False, False])
        self.assertFalse(out["formalTenFactorReady"])
        self.assertFalse(out["newJraVanRead"])
        self.assertEqual(out["newJrdbPaidReads"], 0)
        single = audit_day_candidate_matches(
            {**week, "races": week["races"][:1], "raceCount": 1},
            programme[:1], entries[:4], DAY)
        self.assertTrue(single["allCardAndCourseCandidatesMatched"])
        self.assertEqual(single["courseCandidateComparisons"]["course"]["matched"], 1)

    def test_missing_jra_candidate_preserves_race_and_holds_it_only(self):
        week, programme, entries = data()
        missing = {**programme[0], "track": "京都", "race": 2,
                   "racekey": "08265502", "post_time": "10:35"}
        programme.append(missing)
        entries.extend({**r, "racekey": missing["racekey"]} for r in entries[:4])
        report = audit_day_candidate_matches(week, programme, entries, DAY)
        self.assertEqual(report["jrdbRaceCount"], 2)
        self.assertEqual(report["candidateMatchedRaces"], 1)
        self.assertEqual(report["missingJvdataRaces"], 1)
        self.assertFalse(report["allCandidatesMatched"])
        statuses = {(r["track"], r["race"]): r["status"]
                    for r in report["races"]}
        self.assertEqual(statuses[("東京", 1)], "candidate_matched_not_final")
        self.assertEqual(statuses[("京都", 2)], "missing_jvdata_candidate")

    def test_partial_or_absent_jrdb_entries_hold_the_race_not_the_day(self):
        for received in (0, 1, 2, 3):
            week, programme, entries = data()
            second = {**programme[0], "race": 2, "racekey": "05265502"}
            programme.append(second)
            week["races"].append({**week["races"][0], "race": 2})
            week["raceCount"] = 2
            second_entries = [{**row, "racekey": second["racekey"]}
                              for row in entries]
            with self.subTest(received=received):
                report = audit_day_candidate_matches(
                    week, programme, entries[:received] + second_entries, DAY)
                self.assertEqual(report["candidateMatchedRaces"], 1)
                self.assertEqual(report["heldMismatchRaces"], 1)
                self.assertEqual(report["missingJrdbEntryRaces"], 1)
                self.assertFalse(report["allCandidatesMatched"])
                self.assertEqual(report["races"][0]["status"], "hold_source_mismatch")
                self.assertFalse(report["races"][0]["entryCountCandidateMatch"])
                self.assertEqual(report["races"][0]["jrdbEntryRowsMissingCandidate"], 4-received)
                self.assertTrue(report["races"][1]["candidateMatched"])
                self.assertFalse(report["productionPredictionReady"])

    def test_withdrawal_warning_is_preserved_in_day_report(self):
        week, programme, entries = data()
        entries[-1]["withdrawn_flag"] = "1"
        report = audit_day_candidate_matches(week, programme, entries, DAY)
        self.assertTrue(report["races"][0]["possibleWithdrawnInJrdb"])
        self.assertEqual(report["possibleJrdbWithdrawalRaces"], 1)
        self.assertFalse(report["officialScratchesVerified"])

    def test_wrong_post_and_horse_set_hold_without_raising_race_grade(self):
        for field in ("post_time", "horse_number", "headcount"):
            week, programme, entries = data()
            if field == "horse_number":
                entries[0]["horse_number"] = "09"
            else:
                programme[0][field] = "10:05" if field == "post_time" else 5
            with self.subTest(field=field):
                report = audit_day_candidate_matches(week, programme, entries, DAY)
                self.assertEqual(report["heldMismatchRaces"], 1)
                self.assertEqual(report["races"][0]["status"], "hold_source_mismatch")
                self.assertFalse(report["productionPredictionReady"])

    def test_foreign_source_and_promoted_flags_rejected(self):
        cases = (
            lambda w, p, e: w.update(officialGoingVerified=True),
            lambda w, p, e: w["races"][0].update(bettingReady=True),
            lambda w, p, e: w["races"].append(copy.deepcopy(w["races"][0])),
            lambda w, p, e: p.append(copy.deepcopy(p[0])),
            lambda w, p, e: w.update(date="20261122"),
            lambda w, p, e: p[0].update(racedate="20261122"),
            lambda w, p, e: e[0].update(racekey="08265501"),
            lambda w, p, e: e[0].update(racedate="20261122"),
            lambda w, p, e: w["races"][0].update(race=2),
        )
        for change in cases:
            week, programme, entries = data()
            change(week, programme, entries)
            with self.subTest(change=change), self.assertRaises(CoverageError):
                audit_day_candidate_matches(week, programme, entries, DAY)

    def test_post_off_local_capture_never_matches_even_with_same_runners(self):
        week, programme, entries = data()
        week = collect_weekly_candidate_records(
            FakeJv(weekly_records()), DAY,
            captured_at=datetime(2026, 11, 21, 10, 5, tzinfo=JST),
        )
        report = audit_day_candidate_matches(week, programme, entries, DAY)
        self.assertFalse(report["allCandidatesMatched"])
        self.assertEqual(report["postOffCandidateRaces"], 1)
        self.assertEqual(report["candidateMatchedRaces"], 0)
        self.assertEqual(report["races"][0]["status"], "post_off_local_capture")
        self.assertEqual(report["races"][0]["courseCandidateComparison"], "held")
        self.assertEqual(report["courseCandidateComparisons"]["course"]["held"], 1)
        self.assertEqual(report["cardAndCourseCandidateMatchedRaces"], 0)
        self.assertFalse(report["productionPredictionReady"])

    def test_tampered_local_prestart_flags_are_rejected(self):
        for tamper in (
            lambda w: w["races"][0].update(
                beforeScheduledOffAtLocalCapture=False),
            lambda w: w.update(allCandidatesBeforeScheduledOff=False),
            lambda w: w.update(capturedAtLocalJst="2026-11-21T11:00:00+09:00"),
            lambda w: w.update(capturedAtLocalJst="invalid"),
        ):
            week, programme, entries = data()
            tamper(week)
            with self.subTest(tamper=tamper), self.assertRaises(CoverageError):
                audit_day_candidate_matches(week, programme, entries, DAY)

    def test_empty_day_cannot_claim_complete(self):
        week, programme, entries = data()
        week["races"] = []
        week["raceCount"] = 0
        report = audit_day_candidate_matches(week, programme, entries, DAY)
        self.assertEqual(report["candidateMatchedRaces"], 0)
        self.assertFalse(report["allCandidatesMatched"])
        self.assertEqual(report["missingJvdataRaces"], 1)
        self.assertFalse(report["allCardAndCourseCandidatesMatched"])
        self.assertEqual(report["courseCandidateComparisons"]["course"]["held"], 1)


if __name__ == "__main__":
    unittest.main()
