"""Calendar split and fail-closed coverage tests; no data, predictions or network."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_jrdb_joint_research import _counter
from owner_jrdb_walkforward import AuditError, _add_counts, local_plan, walkforward_plan


def annual(year, sparse=False):
    monthly = {}
    for month in ((1, 7, 10) if sparse else range(1, 13)):
        c = _counter()
        c["program_races"] = 2
        c["normal_result_candidate_races"] = 1
        c["result_status"]["matched_normal_candidate"] = 1
        c["result_status"]["missing"] = 1
        c["complete_entry_races"] = 1
        c["normal_result_and_complete_entry_races"] = 1
        c["normal_result_and_factor_fields_races"]["training"] = 1
        monthly[f"{year}{month:02}"] = c
    total = _counter()
    for counts in monthly.values():
        _add_counts(total, counts)
    return {
        "schema": "arc-jrdb-joint-research-coverage-v1", "year": year,
        "annual": total, "monthly": monthly,
        "prestart_snapshot_verified": False, "jra_official_verified": False,
        "factor_values_calibrated": False, "prediction_or_roi_calculated": False,
    }


class WalkforwardTests(unittest.TestCase):
    def test_single_year_fixed_split_and_coverage(self):
        r = walkforward_plan(2025, 2025, {2025: annual(2025)})
        self.assertEqual(len(r["folds"]), 1)
        fold = r["folds"][0]
        self.assertEqual((fold["training"]["start_month"], fold["training"]["end_month"]),
                         ("202501", "202506"))
        self.assertEqual((fold["validation"]["start_month"], fold["validation"]["end_month"]),
                         ("202507", "202509"))
        self.assertEqual(r["final_holdout"]["start_month"], "202510")
        self.assertEqual(r["final_training"]["end_month"], "202509")
        self.assertEqual(r["final_holdout"]["observed_coverage"]["program_races"], 6)
        self.assertFalse(r["model_trained"])
        self.assertFalse(r["holdout_performance_measured"])

    def test_multiple_year_windows_do_not_use_holdout(self):
        r = walkforward_plan(2023, 2025, {year: annual(year) for year in range(2023, 2026)})
        self.assertEqual(len(r["folds"]), 9)
        last = None
        for fold in r["folds"]:
            self.assertLess(fold["training"]["end_month"], fold["validation"]["start_month"])
            self.assertLess(fold["validation"]["end_month"], r["final_holdout"]["start_month"])
            if last:
                self.assertLess(last, fold["validation"]["start_month"])
            last = fold["validation"]["end_month"]
        self.assertEqual(last, "202509")

    def test_missing_observation_does_not_shift_calendar(self):
        full = walkforward_plan(2025, 2025, {2025: annual(2025)})
        sparse = walkforward_plan(2025, 2025, {2025: annual(2025, sparse=True)})
        self.assertEqual(sparse["final_holdout"]["start_month"], full["final_holdout"]["start_month"])
        self.assertEqual(sparse["final_holdout"]["months_without_program_records"], ["202511", "202512"])
        self.assertFalse(sparse["final_holdout"]["coverage_complete_calendar"])

    def test_inconsistent_counts_or_unsupported_schema_rejected(self):
        for edit in [
            lambda r: r["annual"].update(program_races=999),
            lambda r: r["monthly"]["202501"].update(normal_result_and_complete_entry_races=2),
            lambda r: r["monthly"].update({"202513": deepcopy(r["monthly"]["202501"])}),
            lambda r: r.update(prestart_snapshot_verified=True),
            lambda r: r["monthly"]["202501"].update(raw="unexpected"),
        ]:
            report = annual(2025)
            edit(report)
            with self.assertRaises(AuditError):
                walkforward_plan(2025, 2025, {2025: report})

    def test_year_limit_and_no_missing_year(self):
        with patch("owner_jrdb_walkforward.local_joint_report") as local:
            for first, last in ((2020, 2025), (2025, 2024), (2025, 9999)):
                with self.assertRaises(AuditError):
                    local_plan(first, last, "unused")
            local.assert_not_called()
        with self.assertRaises(AuditError):
            walkforward_plan(2024, 2025, {2025: annual(2025)})

    def test_local_runs_once_per_year(self):
        with patch("owner_jrdb_walkforward.local_joint_report", side_effect=lambda year, _: annual(year)) as load:
            result = local_plan(2024, 2025, "synthetic")
        self.assertEqual([call.args[0] for call in load.call_args_list], [2024, 2025])
        self.assertEqual(result["from_year"], 2024)


if __name__ == "__main__":
    unittest.main()
