"""Synthetic count and chronology checks, never actual provider data."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_jrdb_joint_research import AuditError, joint_report
from owner_jrdb_research_readiness import local_readiness, readiness_plan
from test_owner_jrdb_combination_coverage import join, moved
from test_owner_jrdb_joint_research import sample


def scale(counts, multiplier):
    for key, value in counts.items():
        if isinstance(value, dict):
            scale(value, multiplier)
        else:
            counts[key] *= multiplier


def annual(year=2025, months=range(1, 13), multiplier=50, late_only=False, unknown=False):
    datasets = []
    for month in months:
        data = moved(sample(), f"{year}{month:02}02", f"05{year % 100:02}{month:02}01")
        if late_only and month not in (1, 7, 10):
            data["dpd"][0]["horse_weight"] = None
        if unknown:
            data["dra"][0]["distance"] = 750
        datasets.append(data)
    report = joint_report(year, join(*datasets), condition_coverage=True)
    for section in (report, report["condition_coverage"]):
        scale(section["annual"], multiplier)
        scale(section["monthly"], multiplier)
    return report


def overall(window):
    return window["coverage"]["overall"]["all"]


class ReadinessTests(unittest.TestCase):
    def test_common_cohort_and_fixed_windows(self):
        report = readiness_plan(2025, 2025, {2025: annual()})
        fold = report["folds"][0]
        self.assertEqual(overall(fold["training"])["common_races"], 300)
        self.assertEqual(overall(fold["validation"])["common_races"], 150)
        self.assertEqual(overall(fold["training"])["status"], "coverage_candidate")
        self.assertEqual(fold["validation"]["coverage"]["combined"]["東京/芝/1401-1800"]["status"],
                         "coverage_candidate")
        self.assertEqual(fold["validation"]["coverage"]["venue"]["阪神"]["status"], "hold")
        self.assertEqual(report["final_training"]["end_month"], "202509")
        self.assertEqual(report["reserved_final_holdout_coverage"]["start_month"], "202510")
        self.assertFalse(report["model_selected"])
        self.assertFalse(report["holdout_performance_measured"])

    def test_large_but_month_concentrated_or_missing_records_hold(self):
        result = readiness_plan(2025, 2025, {2025: annual(multiplier=500, late_only=True)})
        training = overall(result["folds"][0]["training"])
        self.assertEqual(training["common_races"], 500)
        self.assertIn("insufficient_common_months", training["reasons"])
        result = readiness_plan(2025, 2025, {2025: annual(months=(1, 2, 3, 7, 8, 10, 11), multiplier=500)})
        training = overall(result["folds"][0]["training"])
        self.assertEqual(training["reasons"], ["calendar_months_without_program_records"])

    def test_unknown_condition_is_not_candidate(self):
        result = readiness_plan(2025, 2025, {2025: annual(unknown=True)})
        training = result["folds"][0]["training"]["coverage"]
        self.assertEqual(training["overall"]["all"]["status"], "coverage_candidate")
        self.assertEqual(training["distance_band"]["unknown"]["reasons"], ["unknown_condition"])
        self.assertEqual(training["combined"]["unknown"]["status"], "hold")

    def test_inconsistent_reports_rejected(self):
        edits = (
            lambda r: r["condition_coverage"].update(availability_only=False),
            lambda r: r["condition_coverage"]["monthly"].pop("202501"),
            lambda r: r["condition_coverage"]["monthly"]["202501"]["venue"].update(bad={}),
            lambda r: r["condition_coverage"]["monthly"]["202501"]["venue"]["東京"].update(program_races=True),
            lambda r: r["condition_coverage"]["monthly"]["202501"]["venue"]["東京"].update(ambiguous_program_slot_races=50),
            lambda r: r["condition_coverage"]["annual"]["venue"]["東京"].update(program_races=6000),
            lambda r: r["condition_coverage"]["annual"]["venue"]["東京"]["available_races_by_model"].update(all_ten=0),
        )
        for edit in edits:
            report = annual()
            edit(report)
            with self.assertRaises(AuditError):
                readiness_plan(2025, 2025, {2025: report})

    def test_local_load_once_per_year_and_no_holdout_in_folds(self):
        with patch("owner_jrdb_research_readiness.local_joint_report",
                   side_effect=lambda year, folder, **kwargs: annual(year)) as local:
            result = local_readiness(2024, 2025, "synthetic")
            self.assertEqual([call.args[0] for call in local.call_args_list], [2024, 2025])
            self.assertTrue(all(call.kwargs == {"condition_coverage": True} for call in local.call_args_list))
            holdout = result["reserved_final_holdout_coverage"]["start_month"]
            self.assertTrue(all(fold["validation"]["end_month"] < holdout for fold in result["folds"]))


if __name__ == "__main__":
    unittest.main()
