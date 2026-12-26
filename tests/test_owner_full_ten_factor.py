"""Pure, synthetic 10-factor gate regression tests. No provider or bet calls."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from evaluation_policy import (OWNER_FORMAL_FACTORS as FACTORS,
    OWNER_APPROVED_POLICY_VERSION, OWNER_CURRENT_FORMAL_POLICY_VERSION, approved_formal_policy)
from jrdb_coverage import CoverageError
from owner_full_ten_factor import full_ten_factor_preview

AS_OF = "2099-01-01T09:00:00+09:00"
NOW = "2099-01-01T09:15:00+09:00"
OFF = "2099-01-01T10:00:00+09:00"
OFFICIAL = {
    "jra_starters_verified": True,
    "jra_scratches_verified": True,
    "jra_going_verified": True,
    "jra_posttime_verified": True,
}
CHANGES = ({}, {"recent": "A"}, {"pedigree": "A"},
           {"ground": "A"}, {"course_distance": "A"},
           {"training": "A"}, {"training": "A", "ground": "A"},
           {"training": "A", "course_distance": "A"})


def horse(number, changes=None):
    grades = {key: "S" for key in FACTORS}
    grades.update(changes or {})
    return {
        "number": number,
        "assessments": {
            key: {
                "grade": grade, "reason": "Prestart independent evidence",
                "evidence": [{
                    "sourceId": "test-original", "reference": "fixture",
                    "availableAt": AS_OF,
                }],
            }
            for key, grade in grades.items()
        },
    }


def fixture():
    return {
        "mode": "owner_verified_prestart_v1",
        "asOf": AS_OF, "offAt": OFF,
        "independentJra": {**OFFICIAL, "confirmedStarterNumbers": list(range(1, 9))},
        "assessmentValidated": True, "predictionValidated": True,
        "horses": [horse(i + 1, change) for i, change in enumerate(CHANGES)],
    }


class OwnerApprovedPolicyTests(unittest.TestCase):
    def test_approved_raw_weights_are_exact_and_total_is_100(self):
        policy = approved_formal_policy()
        self.assertEqual(policy["rawWeights"], {
            "training": 30, "recent": 3, "course_distance": 17,
            "pace": 17, "ground": 15, "pedigree": 6, "draw_weight": 5,
            "jockey_stable": 10, "rotation": 1, "body_condition": 1,
        })
        self.assertEqual(policy["rawWeightTotal"], 105)
        self.assertEqual(policy["totalWeight"], 100)
        self.assertEqual(policy["policyVersion"], OWNER_CURRENT_FORMAL_POLICY_VERSION)
        self.assertEqual(policy["gradeThresholds"], {"S":90,"A":80,"B":70,"C":60,"D":50,"E":0})
        snapshot = fixture()
        before = copy.deepcopy(snapshot)
        legacy = full_ten_factor_preview(snapshot, now=NOW)
        result = full_ten_factor_preview(snapshot, now=NOW,
                                         policy_version=OWNER_APPROVED_POLICY_VERSION)
        self.assertEqual(before, snapshot)
        self.assertEqual(legacy["policyVersion"], "research-6")
        self.assertEqual(result["policyVersion"], OWNER_APPROVED_POLICY_VERSION)
        self.assertEqual(result["rawWeightTotal"], 105)
        self.assertEqual(result["ranking"][0]["weightedPoints"], 315)
        self.assertEqual(result["ranking"][0]["score100"], 100)
        self.assertEqual(result["ranking"][0]["overallGrade"], "S")
        self.assertEqual(result["ranking"][0]["factorContributions"]["ground"]["weight"], 15)
        self.assertEqual(result["ranking"][0]["factorContributions"]["draw_weight"]["weight"], 5)
        self.assertEqual(result["trifecta"]["points"], 40)
        self.assertFalse(result["autoPurchase"])

    def test_normalized_scores_grade_cutoffs_and_missing_are_exact(self):
        snapshot = fixture()
        snapshot["horses"][0]["assessments"]["ground"]["grade"] = "C"
        snapshot["horses"][0]["assessments"]["draw_weight"]["grade"] = "C"
        out = full_ten_factor_preview(snapshot, now=NOW, policy_version=OWNER_APPROVED_POLICY_VERSION)
        first = next(h for h in out["ranking"] if h["number"] == 1)
        self.assertEqual(first["weightedPoints"], 255)
        self.assertEqual(first["score100"], 80.95)
        self.assertEqual(first["overallGrade"], "A")
        # Raw third-points 268/315 is >=85, while 267/315 is below.
        from owner_full_ten_factor import _grade
        self.assertEqual(_grade(268, 105), "S")
        self.assertEqual(_grade(267, 105), "A")
        del snapshot["horses"][0]["assessments"]["ground"]
        missing = full_ten_factor_preview(snapshot, now=NOW, policy_version=OWNER_APPROVED_POLICY_VERSION)
        self.assertFalse(missing["overallReady"])
        self.assertEqual(missing["ranking"], [])
        self.assertEqual(missing["trifecta"]["points"], 0)
        self.assertEqual(missing["factorReadinessByNumber"][1]["traceableRawWeight"], 90)
        self.assertEqual(missing["factorReadinessByNumber"][1]["unassessedWeight"], 14.285714)
        late = full_ten_factor_preview(snapshot, now=OFF, policy_version=OWNER_APPROVED_POLICY_VERSION)
        self.assertEqual(late["status"], "outside_prestart_window")
        self.assertEqual(late["ranking"], [])

    def test_new_six_grade_bands_exact_boundaries_without_regrading_legacy(self):
        from owner_full_ten_factor import _grade
        from math import ceil
        bands = [(0,'E'), (50,'D'), (60,'C'), (70,'B'), (80,'A'), (90,'S')]
        for i, (minimum, grade) in enumerate(bands):
            first = ceil(315 * minimum / 100)
            last = ceil(315 * bands[i+1][0] / 100)-1 if i+1 < len(bands) else 315
            for raw in range(first, last+1):
                self.assertEqual(_grade(raw, 105, policy_version=OWNER_CURRENT_FORMAL_POLICY_VERSION), grade)
        # Legacy thresholds remain unchanged, in particular 85–89 was S.
        self.assertEqual(_grade(276, 105, policy_version=OWNER_APPROVED_POLICY_VERSION), 'S')
        self.assertEqual(_grade(276, 105, policy_version=OWNER_CURRENT_FORMAL_POLICY_VERSION), 'A')
        snapshot = fixture()
        snapshot["horses"][0]["assessments"]["ground"]["grade"] = "A"
        snapshot["horses"][0]["assessments"]["training"]["grade"] = "A"
        before = copy.deepcopy(snapshot)
        old = full_ten_factor_preview(snapshot, now=NOW, policy_version=OWNER_APPROVED_POLICY_VERSION)
        new = full_ten_factor_preview(snapshot, now=NOW, policy_version=OWNER_CURRENT_FORMAL_POLICY_VERSION)
        old_h = next(h for h in old["ranking"] if h["number"] == 1)
        new_h = next(h for h in new["ranking"] if h["number"] == 1)
        self.assertEqual(old_h["score100"], new_h["score100"])
        self.assertEqual(old_h["overallGrade"], "S")
        self.assertEqual(new_h["overallGrade"], "A")
        self.assertEqual(old["trifecta"], new["trifecta"])
        self.assertEqual(snapshot, before)
        del snapshot["horses"][0]["assessments"]["ground"]
        missing = full_ten_factor_preview(snapshot, now=NOW, policy_version=OWNER_CURRENT_FORMAL_POLICY_VERSION)
        self.assertFalse(missing["overallReady"])
        self.assertEqual(missing["ranking"], [])

    def test_unknown_version_never_defaults_to_legacy(self):
        with self.assertRaises(ValueError):
            full_ten_factor_preview(fixture(), now=NOW, policy_version="unknown")


class FullTenFactorGateTests(unittest.TestCase):
    def test_full_evidenced_eight_horse_preview_40_unique_tickets(self):
        source = fixture()
        untouched = copy.deepcopy(source)
        result = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(source, untouched)
        self.assertEqual(result["status"], "review_only")
        self.assertTrue(result["overallReady"])
        self.assertFalse(result["bettingReady"])
        self.assertFalse(result["publishable"])
        self.assertEqual([r["number"] for r in result["ranking"]], list(range(1, 9)))
        self.assertEqual(result["ranking"][0]["score100"], 100)
        self.assertEqual(result["ranking"][0]["overallGrade"], "S")
        self.assertEqual(result["trifecta"]["points"], 40)
        self.assertEqual(result["trifecta"]["totalStakeYen"], 4000)
        self.assertEqual(len(set(map(tuple, result["trifecta"]["tickets"]))), 40)
        self.assertTrue(all(len(set(t)) == 3 for t in result["trifecta"]["tickets"]))

    def test_exact_all_ten_factor_contributions_sum_to_100(self):
        """Every displayed item is evidence-backed; round only for display."""
        source = fixture()
        source["horses"][0]["assessments"]["recent"]["grade"] = "C"
        source["horses"][0]["assessments"]["training"]["grade"] = "A"
        untouched = copy.deepcopy(source)
        output = full_ten_factor_preview(source, now=NOW)
        first = next(r for r in output["ranking"] if r["number"] == 1)
        self.assertEqual(source, untouched)
        rows = first["factorContributions"]
        self.assertEqual(set(rows), set(FACTORS))
        self.assertEqual({k: v["weight"] for k, v in rows.items()}, FACTORS)
        self.assertEqual(rows["training"], {
            "grade": "A", "weight": 30, "earned100": 20.0, "rawThirdPoints": 60
        })
        self.assertEqual(rows["recent"], {
            "grade": "C", "weight": 3, "earned100": 0.0, "rawThirdPoints": 0
        })
        self.assertEqual(rows["course_distance"]["earned100"], 17.0)
        self.assertEqual(rows["pace"]["earned100"], 17.0)
        self.assertEqual(rows["ground"]["earned100"], 12.0)
        self.assertEqual(rows["pedigree"]["earned100"], 6.0)
        self.assertEqual(rows["draw_weight"]["earned100"], 3.0)
        self.assertEqual(rows["jockey_stable"]["earned100"], 10.0)
        self.assertEqual(rows["rotation"]["earned100"], 1.0)
        self.assertEqual(rows["body_condition"]["earned100"], 1.0)
        self.assertEqual(first["weightedPoints"], sum(
            row["rawThirdPoints"] for row in rows.values()
        ))
        self.assertEqual(first["score100"], 87.0)
        self.assertEqual(first["overallGrade"], "S")
        self.assertNotIn("sourceId", repr(first))
        self.assertNotIn("reference", repr(first))

    def test_low_recent_results_have_only_three_point_maximum_impact(self):
        baseline = fixture()
        worse = fixture()
        worse["horses"][0]["assessments"]["recent"]["grade"] = "C"
        a = full_ten_factor_preview(baseline, now=NOW)
        b = full_ten_factor_preview(worse, now=NOW)
        total = lambda result: next(
            h["score100"] for h in result["ranking"] if h["number"] == 1
        )
        self.assertEqual(total(a) - total(b), 3.0)
        self.assertEqual(total(b), 97.0)
        self.assertEqual(next(
            h["overallGrade"] for h in b["ranking"] if h["number"] == 1
        ), "S")

    def test_s_grade_uses_exact_integer_boundary_not_rounded_display(self):
        # 30+12+3 S->A loses 45 raw third-points: 85.00 / 100.
        at = fixture()
        for factor in ("training", "ground", "draw_weight"):
            at["horses"][0]["assessments"][factor]["grade"] = "A"
        at_result = full_ten_factor_preview(at, now=NOW)
        at_first = next(h for h in at_result["ranking"] if h["number"] == 1)
        self.assertEqual(at_first["weightedPoints"], 255)
        self.assertEqual(at_first["score100"], 85.0)
        self.assertEqual(at_first["overallGrade"], "S")
        # The additional 1-point rotation reduction makes 84.67, an A.
        below = copy.deepcopy(at)
        below["horses"][0]["assessments"]["rotation"]["grade"] = "A"
        below_result = full_ten_factor_preview(below, now=NOW)
        below_first = next(h for h in below_result["ranking"]
                           if h["number"] == 1)
        self.assertEqual(below_first["weightedPoints"], 254)
        self.assertEqual(below_first["score100"], 84.67)
        self.assertEqual(below_first["overallGrade"], "A")
        self.assertEqual(below_first["factorContributions"]["rotation"]["earned100"], 0.67)

    def test_coverage_diagnostic_counts_known_c_but_not_missing_or_late(self):
        source = fixture()
        # C is a real, supported zero-point grade, never a missing factor.
        source["horses"][0]["assessments"]["training"]["grade"] = "C"
        del source["horses"][1]["assessments"]["recent"]
        source["horses"][2]["assessments"]["pedigree"]["evidence"][0]["availableAt"] = (
            "2099-01-01T09:01:00+09:00"
        )
        previous = copy.deepcopy(source)
        report = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(source, previous)
        self.assertEqual(report["status"], "missing_evidence")
        self.assertEqual(report["ranking"], [])
        self.assertEqual(report["trifecta"]["points"], 0)
        self.assertEqual(report["missingByNumber"], {
            2: ["recent"], 3: ["pedigree"]
        })
        readiness = report["factorReadinessByNumber"]
        self.assertEqual(set(readiness), set(range(1, 9)))
        expected = {1: (10, 100), 2: (9, 97), 3: (9, 94)}
        for n, (count, weight) in expected.items():
            item = readiness[n]
            self.assertEqual(item["traceableFactorCount"], count)
            self.assertEqual(item["traceableWeight"], weight)
            self.assertEqual(item["unassessedFactorCount"], 10 - count)
            self.assertEqual(item["unassessedWeight"], 100 - weight)
            self.assertEqual(item["allTenEvidenceTraceable"], count == 10)
            self.assertTrue(item["coverageIsNotAbilityScore"])
        self.assertNotIn("factorContributions", repr(report))
        self.assertNotIn("sourceId", repr(report))

    def test_full_traceable_coverage_never_unlocks_unverified_jra(self):
        source = fixture()
        source["independentJra"]["jra_scratches_verified"] = False
        source["independentJra"].pop("confirmedStarterNumbers")
        report = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(report["status"], "unverified_starter_roster")
        self.assertEqual(report["trifecta"]["points"], 0)
        self.assertTrue(all(item["traceableWeight"] == 100
                            and item["coverageIsNotAbilityScore"]
                            for item in report["factorReadinessByNumber"].values()))

    def test_no_partial_score_ledger_when_evidence_is_missing(self):
        source = fixture()
        del source["horses"][0]["assessments"]["body_condition"]
        report = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(report["status"], "missing_evidence")
        self.assertEqual(report["ranking"], [])
        self.assertEqual(report["trifecta"]["points"], 0)
        self.assertEqual(report["missingByNumber"], {1: ["body_condition"]})
        self.assertNotIn("factorContributions", repr(report))

    def test_missing_eighth_factor_never_normalizes_partial_grade(self):
        source = fixture()
        del source["horses"][0]["assessments"]["ground"]
        result = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(result["status"], "missing_evidence")
        self.assertFalse(result["overallReady"])
        self.assertEqual(result["ranking"], [])
        self.assertEqual(result["missingByNumber"], {1: ["ground"]})
        self.assertEqual(result["trifecta"]["points"], 0)

    def test_bad_evidence_timestamps_hold_only_the_unassessed_factor(self):
        # Never promote malformed/JRDB-unavailable date metadata to a
        # prestart score. Other runners retain no retrospective ranking
        # when even one source factor is missing.
        for wrong in (None, "not-a-date", "2099-01-01T08:00:00",
                      [], "2099-99-99T09:00:00+09:00"):
            with self.subTest(timestamp=repr(wrong)):
                source = fixture()
                item = source["horses"][2]["assessments"]["course_distance"]
                item["evidence"][0]["availableAt"] = wrong
                item["evidence"][0]["sourceId"] = "PRIVATE-BAD-ORIGIN"
                original = copy.deepcopy(source)
                result = full_ten_factor_preview(source, now=NOW)
                self.assertEqual(source, original)
                self.assertEqual(result["status"], "missing_evidence")
                self.assertEqual(result["missingByNumber"], {
                    3: ["course_distance"]
                })
                self.assertEqual(result["missingReasonCodesByNumber"], {
                    3: {"course_distance": "evidence_timestamp_invalid"}
                })
                self.assertEqual(result["ranking"], [])
                self.assertEqual(result["trifecta"]["points"], 0)
                self.assertEqual(result["trifecta"]["tickets"], [])
                self.assertNotIn("PRIVATE-BAD-ORIGIN", repr(result))

    def test_missing_metadata_and_late_source_remain_distinct_and_ungraded(self):
        source = fixture()
        source["horses"][0]["assessments"]["pedigree"]["reason"] = "  "
        source["horses"][1]["assessments"]["pace"]["evidence"][0]["availableAt"] = (
            "2099-01-01T09:01:00+09:00"
        )
        source["horses"][2]["assessments"]["rotation"]["grade"] = "未評価"
        result = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(result["missingReasonCodesByNumber"], {
            1: {"pedigree": "evidence_unverified"},
            2: {"pace": "evidence_after_prediction_cutoff"},
            3: {"rotation": "factor_unassessed"},
        })
        self.assertEqual(result["ranking"], [])
        self.assertFalse(result["overallReady"])
        self.assertEqual(result["trifecta"]["points"], 0)

    def test_complete_ten_factor_evidence_has_no_missing_diagnostics(self):
        result = full_ten_factor_preview(fixture(), now=NOW)
        self.assertEqual(result["missingReasonCodesByNumber"], {})
        self.assertEqual(result["trifecta"]["points"], 40)

    def test_source_available_after_prediction_cutoff_is_unassessed(self):
        source = fixture()
        source["horses"][1]["assessments"]["pace"]["evidence"][0]["availableAt"] = (
            "2099-01-01T09:10:00+09:00")
        result = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(result["status"], "missing_evidence")
        self.assertEqual(result["missingByNumber"], {2: ["pace"]})

    def test_no_caller_supplied_approval_means_no_trifecta(self):
        for absent in ("predictionValidated", "assessmentValidated"):
            source = fixture()
            source[absent] = False
            result = full_ten_factor_preview(source, now=NOW)
            self.assertEqual(result["status"], "research_only")
            self.assertTrue(result["overallReady"])
            self.assertEqual(result["trifecta"]["points"], 0)
            self.assertEqual(result["trifecta"]["status"], "not_ready")
        source = fixture()
        source["independentJra"]["jra_scratches_verified"] = False
        result = full_ten_factor_preview(source, now=NOW)
        self.assertIn("jra_scratches_verified", result["trifecta"]["blockingEvidence"])
        self.assertEqual(result["trifecta"]["points"], 0)

    def test_official_starter_roster_must_match_all_ten_graded_horses(self):
        """Flags alone, even four True, cannot validate a wrong runner list."""
        for roster in (None, [], [1, 2, 3, 4, 5, 6, 7],
                       [1, 2, 3, 4, 5, 6, 7, 9],
                       [1, 2, 3, 4, 5, 6, 7, 7],
                       ["1", 2, 3, 4, 5, 6, 7, 8],
                       [True, 2, 3, 4, 5, 6, 7, 8],
                       "not-an-independent-roster", {"1": 1}):
            with self.subTest(roster=repr(roster)):
                source = fixture()
                if roster is None:
                    del source["independentJra"]["confirmedStarterNumbers"]
                else:
                    source["independentJra"]["confirmedStarterNumbers"] = roster
                report = full_ten_factor_preview(source, now=NOW)
                self.assertEqual(report["status"], "unverified_starter_roster")
                self.assertFalse(report["overallReady"])
                self.assertEqual(report["ranking"], [])
                self.assertEqual(report["trifecta"]["points"], 0)
                self.assertEqual(report["winnerRecheck"]["lowerRankCandidates"], [])
                self.assertFalse(report["bettingReady"])
                self.assertFalse(report["publishable"])

        source = fixture()
        source["independentJra"]["confirmedStarterNumbers"].reverse()
        result = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(result["status"], "review_only")
        self.assertEqual(result["trifecta"]["points"], 40)

    def test_cutoff_ties_never_split_using_horse_number(self):
        source = fixture()
        source["horses"] = [horse(i) for i in range(1, 9)]
        result = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(result["status"], "ambiguous_score_cutoff")
        self.assertEqual(result["trifecta"]["points"], 0)
        self.assertEqual([h["rank"] for h in result["ranking"]], [1] * 8)

    def test_stale_or_poststart_snapshot_cannot_recalculate(self):
        for clock in (OFF, "2099-01-01T11:00:00+09:00",
                      "2099-01-01T08:59:00+09:00"):
            result = full_ten_factor_preview(fixture(), now=clock)
            self.assertEqual(result["status"], "outside_prestart_window")
            self.assertEqual(result["ranking"], [])
            self.assertEqual(result["trifecta"]["points"], 0)

    def test_rebound_horse_is_not_penalized_by_finishing_position(self):
        source = fixture()
        source["horses"][0]["assessments"]["recent"]["grade"] = "C"
        result = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(result["ranking"][0]["number"], 2)
        self.assertEqual(result["ranking"][1]["number"], 3)
        self.assertEqual(result["ranking"][2]["number"], 1)
        self.assertEqual(result["ranking"][2]["score100"], 97)
        self.assertEqual(result["ranking"][2]["overallGrade"], "S")

    def test_rank_four_to_six_win_recheck_never_auto_adds_tickets(self):
        source = fixture()
        horse4 = source["horses"][3]
        for factor, origin in (("training", "independent-workout"),
                               ("course_distance", "independent-course")):
            item = horse4["assessments"][factor]
            item["winSupport"] = True
            item["evidence"][0]["sourceId"] = origin
            item["evidence"][0]["sourceFamily"] = (
                "independent_training" if factor == "training" else "independent_" + factor
            )
        before = copy.deepcopy(source)
        result = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(source, before)
        recheck = result["winnerRecheck"]
        self.assertEqual(recheck["version"], "owner-full-ten-winner-recheck-1")
        self.assertEqual(recheck["lowerRankCandidates"], [{
            "number": 4, "rank": 4,
            "supportFactors": ["training", "course_distance"],
            "overallGrade": "S", "decision": "manual_recheck_only",
        }])
        self.assertEqual(recheck["recentLossCandidates"], [])
        self.assertFalse(recheck["changesTrifecta"])
        self.assertFalse(recheck["addsFirstPlaceAutomatically"])
        self.assertEqual(result["trifecta"]["first"], [1, 2])
        self.assertEqual(result["trifecta"]["points"], 40)
        self.assertFalse(result["bettingReady"])

    def test_recent_loss_rebound_review_and_independence_gate(self):
        source = fixture()
        horse = source["horses"][3]
        horse["assessments"]["recent"]["grade"] = "C"
        for factor, origin in (("training", "workout-source"),
                               ("pace", "pace-source")):
            item = horse["assessments"][factor]
            item["winSupport"] = True
            item["evidence"][0]["sourceId"] = origin
            item["evidence"][0]["sourceFamily"] = (
                "independent_training" if factor == "training" else "independent_" + factor
            )
        result = full_ten_factor_preview(source, now=NOW)
        r = result["winnerRecheck"]
        self.assertEqual([h["number"] for h in r["recentLossCandidates"]], [4])
        self.assertEqual([h["number"] for h in r["lowerRankCandidates"]], [4])
        # Merely repeating the same upstream observation as two factors
        # does not meet the independent-source review threshold.
        source["horses"][3]["assessments"]["pace"]["evidence"][0]["sourceId"] = (
            "workout-source")
        result = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(result["winnerRecheck"]["recentLossCandidates"], [])
        self.assertEqual(result["winnerRecheck"]["lowerRankCandidates"], [])

    def test_distinct_source_ids_from_same_family_never_count_twice(self):
        """Separate JRDB rows do not make two independent win arguments."""
        source = fixture()
        runner = source["horses"][3]
        for factor, source_id in (
            ("training", "jrdb-workout-row"),
            ("pace", "jrdb-pace-row"),
        ):
            item = runner["assessments"][factor]
            item["winSupport"] = True
            item["evidence"][0]["sourceId"] = source_id
            item["evidence"][0]["sourceFamily"] = " JRDB "
        result = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(result["winnerRecheck"]["lowerRankCandidates"], [])
        self.assertEqual(result["winnerRecheck"]["recentLossCandidates"], [])
        self.assertNotIn("jrdb-workout-row", repr(result))
        self.assertNotIn("jrdb-pace-row", repr(result))

        # Two *different verified* provider families enable manual review,
        # but never modify or add a primary 3連単 ticket automatically.
        runner["assessments"]["pace"]["evidence"][0]["sourceFamily"] = "independent_pace"
        result = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(
            [item["number"] for item in result["winnerRecheck"]["lowerRankCandidates"]],
            [4],
        )
        self.assertEqual(result["trifecta"]["points"], 40)
        self.assertFalse(result["winnerRecheck"]["changesTrifecta"])

        # Unknown provenance cannot pass merely because sourceId differs.
        del runner["assessments"]["pace"]["evidence"][0]["sourceFamily"]
        result = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(result["winnerRecheck"]["lowerRankCandidates"], [])

    def test_no_unverified_or_blocked_winner_review(self):
        source = fixture()
        horse = source["horses"][3]
        for factor, origin in (("training", "workout-4"),
                               ("pace", "pace-4")):
            horse["assessments"][factor]["winSupport"] = True
            horse["assessments"][factor]["evidence"][0]["sourceId"] = origin
            horse["assessments"][factor]["evidence"][0]["sourceFamily"] = (
                "independent_training" if factor == "training" else "independent_" + factor
            )
        source["assessmentValidated"] = False
        report = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(report["winnerRecheck"]["lowerRankCandidates"], [])
        self.assertEqual(report["trifecta"]["points"], 0)
        source["assessmentValidated"] = True
        source["horses"][3]["blockingConcerns"] = [
            {"reason": "Official starter status uncertain"}]
        report = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(report["winnerRecheck"]["lowerRankCandidates"], [])
        source["horses"][3]["blockingConcerns"] = "unverified"
        with self.assertRaises(CoverageError):
            full_ten_factor_preview(source, now=NOW)

    def test_unresolved_entry_blocks_even_full_100_point_scores(self):
        """An unverified scratched runner is not a ticket despite 10 grades."""
        for n in (1, 4, 8):
            with self.subTest(horse=n):
                source = fixture()
                source["horses"][n - 1]["blockingConcerns"] = [{
                    "reason": "Starter confirmation not checked"
                }]
                before = copy.deepcopy(source)
                result = full_ten_factor_preview(source, now=NOW)
                self.assertEqual(source, before)
                self.assertTrue(result["overallReady"])
                self.assertEqual(result["status"], "unresolved_runner_blocker")
                self.assertEqual(result["blockedRunnerCount"], 1)
                self.assertFalse(result["bettingReady"])
                self.assertFalse(result["publishable"])
                self.assertEqual(len(result["ranking"]), 8)
                self.assertEqual(result["trifecta"]["points"], 0)
                self.assertEqual(result["trifecta"]["tickets"], [])
                self.assertFalse(result["winnerRecheck"]["changesTrifecta"])
                self.assertFalse(result["upsetAlternative"]["autoPurchase"])

    def test_prestart_official_flags_cannot_replace_independent_grades(self):
        # Even all four official checks do not justify turning missing
        # horse-by-horse evidence into S/A/B/C or a 3連単.
        source = fixture()
        for h in source["horses"]:
            del h["assessments"]["pedigree"]
        response = full_ten_factor_preview(source, now=NOW)
        self.assertEqual(response["status"], "missing_evidence")
        self.assertEqual(response["ranking"], [])
        self.assertEqual(response["trifecta"]["points"], 0)
        self.assertEqual(len(response["missingByNumber"]), 8)

    def test_does_not_reconstruct_winner_review_after_start(self):
        source = fixture()
        source["horses"][3]["assessments"]["training"]["winSupport"] = True
        result = full_ten_factor_preview(source, now=OFF)
        self.assertEqual(result["winnerRecheck"]["recentLossCandidates"], [])
        self.assertEqual(result["winnerRecheck"]["lowerRankCandidates"], [])
        self.assertEqual(result["trifecta"]["points"], 0)

    def test_duplicate_numbers_and_unrecognized_factors_are_rejected(self):
        source = fixture()
        source["horses"][1]["number"] = 1
        with self.assertRaises(CoverageError):
            full_ten_factor_preview(source, now=NOW)
        source = fixture()
        source["horses"][0]["assessments"]["odds"] = {
            "grade": "S", "reason": "invalid"}
        with self.assertRaises(CoverageError):
            full_ten_factor_preview(source, now=NOW)


if __name__ == "__main__":
    unittest.main()
