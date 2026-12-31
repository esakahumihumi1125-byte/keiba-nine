"""Synthetic aggregate summary; no real archive, score, or prediction."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_jrdb_joint_research import AuditError, joint_report
from owner_jrdb_research_summary import local_summary, markdown, summary
from test_owner_jrdb_combination_coverage import join, moved
from test_owner_jrdb_joint_research import sample
from test_owner_jrdb_research_readiness import annual


class SummaryTests(unittest.TestCase):
    def test_weighted_counts_not_average_of_month_percentages(self):
        r = summary(2024, 2025, {
            2024: annual(2024, multiplier=100),
            2025: annual(2025, multiplier=50, late_only=True),
        })
        self.assertEqual(r["overall"]["eligible_races"], 1800)
        self.assertEqual(r["overall"]["factors"]["body_weight"], {
            "available_races": 1350, "missing_from_eligible_races": 450, "coverage_percent": 75.0,
        })
        # The synthetic previous-run reference is later than the 2024 races.
        # Body-weight coverage cannot establish a common ten-factor cohort.
        self.assertEqual(r["overall"]["all_ten"]["available_races"], 150)
        self.assertEqual(r["annual"]["2024"]["factors"]["recent"]["available_races"], 0)
        self.assertEqual(r["annual"]["2025"]["all_ten"]["coverage_percent"], 25.0)
        self.assertTrue(r["coverage_percent_is_not_accuracy"])
        self.assertFalse(r["model_performance_measured"])

    def test_months_without_records_and_zero_eligible(self):
        good = sample()
        bad = moved(sample(), "20250202", "05251101")
        bad["dhj"].clear()
        result = summary(2025, 2025, {2025: joint_report(
            2025, join(good, bad), condition_coverage=True)})
        self.assertIsNone(result["monthly"]["202502"]["factors"]["training"]["coverage_percent"])
        self.assertEqual(result["monthly"]["202502"]["status"], "no_eligible_races")
        self.assertEqual(result["monthly"]["202503"]["status"], "no_program_records")
        self.assertEqual(result["annual"]["2025"]["months_with_program_records"], 2)
        self.assertEqual(result["final_holdout_months"], ["202510", "202511", "202512"])
        prose = markdown(result)
        self.assertIn("| 2025/02 | 1 | 0 | 0 | 対象Rなし |", prose)
        self.assertIn("| 2025/03 | 未確認 | 未確認 | 未確認 | 番組記録なし |", prose)
        self.assertIn("2025/10（最終枠）", prose)
        self.assertNotIn("05250101", prose)
        self.assertNotIn("synthetic-", str(result))

    def test_ambiguous_slots_not_eligible(self):
        a = sample()
        b = moved(sample(), "20250102", "05250201")
        c = moved(sample(), "20250102", "05250102")
        r = summary(2025, 2025, {2025: joint_report(2025, join(a, b, c), condition_coverage=True)})
        self.assertEqual(r["overall"]["program_races"], 3)
        self.assertEqual(r["overall"]["ambiguous_program_slot_races"], 2)
        self.assertEqual(r["overall"]["eligible_races"], 1)
        self.assertEqual(r["overall"]["all_ten"]["available_races"], 1)

    def test_separate_available_counts_dont_infer_common_intersection(self):
        a, b = sample(), moved(sample(), "20250202", "05251101")
        a["dky"][0]["training_index"] = None
        b["dpd"][0]["horse_weight"] = None
        r = summary(2025, 2025, {2025: joint_report(2025, join(a, b), condition_coverage=True)})
        self.assertEqual(r["overall"]["factors"]["training"]["available_races"], 1)
        self.assertEqual(r["overall"]["factors"]["body_weight"]["available_races"], 1)
        self.assertEqual(r["overall"]["all_ten"]["available_races"], 0)
        self.assertIn("調教: 1R", markdown(r))
        self.assertIn("馬体重: 1R", markdown(r))

    def test_impossible_subset_counts_rejected(self):
        r = annual(2025, multiplier=1, late_only=True)
        section = r["condition_coverage"]
        # All dimensions and annual/monthly totals still agree, but a
        # pair requires a field absent in one of those months.
        key = "pair:training+body_weight"
        for dim in section["annual"]:
            for bucket in section["monthly"]["202502"][dim].values():
                bucket["available_races_by_model"][key] = 1
            for bucket in section["annual"][dim].values():
                bucket["available_races_by_model"][key] += 1
        with self.assertRaises(AuditError):
            summary(2025, 2025, {2025: r})

    def test_load_each_year_once(self):
        with patch("owner_jrdb_research_summary.local_joint_report",
                   side_effect=lambda year, folder, **kwargs: annual(year)) as local:
            result = local_summary(2024, 2025, "synthetic")
        self.assertEqual([call.args[0] for call in local.call_args_list], [2024, 2025])
        self.assertTrue(all(call.kwargs == {"condition_coverage": True} for call in local.call_args_list))
        self.assertEqual(len(result["monthly"]), 24)


if __name__ == "__main__":
    unittest.main()
