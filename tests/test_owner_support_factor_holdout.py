"""Synthetic offline holdout regressions. No private data or network."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_support_factor_holdout import evaluate_support_holdout
from owner_support_six_cohort_study import TARGET_HORSE, SupportCohortError
from test_owner_support_six_cohort_study import past


def capture(row):
    return {
        **{k: v for k, v in row.items() if k not in ("resultAvailableAt", "runners")},
        "capturedAt": row["raceDate"] + "T09:00:00+09:00",
        "runners": [{k: h[k] for k in TARGET_HORSE} for h in row["runners"]],
    }


class SupportFactorHoldoutTests(unittest.TestCase):
    def test_rolling_holdout_compares_equal_scope_and_keeps_data_unchanged(self):
        training = [past(n) for n in range(1, 13)]
        later = [past(n + 12, day=f"2026-11-{n:02d}") for n in range(1, 21)]
        history = training + later
        captures = [capture(r) for r in later]
        before = copy.deepcopy((history, captures))
        report = evaluate_support_holdout(history, captures, split_day="2026-11-01")
        self.assertEqual((history, captures), before)
        self.assertEqual(report["matchedCaptures"], 20)
        group = report["byGroup"]["jockeyTrainerPair"]
        self.assertEqual(group["comparedRaces"], 20)
        self.assertEqual(group["comparedRunners"], 120)
        self.assertTrue(group["minimumHoldoutCoverageMet"])
        self.assertEqual(group["cohortTopThreeBrier"], 0)
        self.assertEqual(group["baselineTopThreeBrier"], 0.25)
        self.assertFalse(group["independentlyValidated"])
        self.assertFalse(report["formalScoreReady"])
        self.assertFalse(report["modelCalibrated"])
        self.assertEqual(report["newProviderRequests"], 0)
        for private in ("JOCKEY001", "STABLE001", "HORSE"):
            self.assertNotIn(private, repr(report))

    def test_unpublished_future_and_target_outcomes_cannot_supply_cohort(self):
        target = past(15, day="2026-11-01")
        prior = [past(n, availability="2026-11-02T12:00:00+09:00")
                 for n in range(1, 13)]
        future = past(16, day="2026-11-02")
        report = evaluate_support_holdout(prior + [target, future],
                                          [capture(target)], split_day="2026-11-01")
        self.assertEqual(report["matchedCaptures"], 1)
        for group in report["byGroup"].values():
            self.assertEqual(group["comparedRunners"], 0)
            self.assertIsNone(group["cohortTopThreeBrier"])

    def test_changed_roster_or_missing_outcome_is_not_a_loss(self):
        target = past(15, day="2026-11-01")
        snapshot = capture(target)
        snapshot["runners"][0]["carriedKg"] = 56
        missing = capture(past(16, day="2026-11-02"))
        report = evaluate_support_holdout([target], [snapshot, missing],
                                          split_day="2026-11-01")
        self.assertEqual(report["matchedCaptures"], 0)
        self.assertEqual(report["unmatchedCaptures"], 2)

    def test_duplicate_or_poststart_capture_is_rejected(self):
        target = past(15, day="2026-11-01")
        snapshot = capture(target)
        for history, captures in (([target, target], [snapshot]),
                                  ([target], [snapshot, snapshot]),
                                  ([target], [dict(snapshot, capturedAt=target["scheduledOffAt"])])):
            with self.assertRaises(SupportCohortError):
                evaluate_support_holdout(history, captures, split_day="2026-11-01")


if __name__ == "__main__":
    unittest.main()
