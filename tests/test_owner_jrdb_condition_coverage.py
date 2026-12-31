"""Synthetic local condition coverage checks; no official or provider data."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_jrdb_joint_research import AuditError, DIMENSIONS, joint_report, local_joint_report
from test_owner_jrdb_combination_coverage import join, moved
from test_owner_jrdb_joint_research import sample


class ConditionCoverageTests(unittest.TestCase):
    def test_month_year_and_dimension_partitions(self):
        a = sample()
        b = moved(sample(), "20250202", "09251101")
        b["dra"][0].update(track_type="2", distance=1400)
        c = moved(sample(), "20250203", "09251102")
        c["dra"][0].update(track_type="1", distance="1800")
        c["dpd"][0]["horse_weight"] = None
        r = joint_report(2025, join(a, b, c), condition_coverage=True, combination_coverage=True)
        groups = r["condition_coverage"]
        annual = groups["annual"]
        total = r["combination_coverage"]["annual"]
        self.assertEqual(annual["venue"]["阪神"]["program_races"], 2)
        self.assertEqual(annual["surface"]["芝"]["all_ten_common_cohort_races"], 1)
        self.assertEqual(annual["distance_band"]["800-1400"]["program_races"], 1)
        self.assertEqual(annual["distance_band"]["1401-1800"]["program_races"], 2)
        self.assertEqual(annual["combined"]["阪神/芝/1401-1800"]["all_ten_common_cohort_races"], 0)
        self.assertEqual(annual["combined"]["阪神/ダート/800-1400"]["all_ten_common_cohort_races"], 1)
        self.assertEqual(groups["monthly"]["202502"]["venue"]["阪神"]["program_races"], 2)
        for dimension in DIMENSIONS:
            buckets = annual[dimension].values()
            self.assertEqual(sum(b["program_races"] for b in buckets), 3)
            self.assertEqual(sum(b["all_ten_common_cohort_races"] for b in buckets),
                             total["all_ten_common_cohort_races"])
            for model, count in total["available_races_by_model"].items():
                self.assertEqual(sum(b["available_races_by_model"][model] for b in buckets), count)
        self.assertTrue(groups["dimensions_overlap_do_not_sum"])
        self.assertFalse(groups["model_performance_measured"])
        self.assertFalse(groups["archive_conditions_officially_verified"])

    def test_unknown_conditions_not_inferred(self):
        a = sample()
        a["dra"][0].update(track_type="invalid", distance="1600")
        b = moved(sample(), "20250202", "05251101")
        b["dra"][0].update(track_type="3", distance="4250")
        c = moved(sample(), "20250302", "05252101")
        c["dra"][0].update(track_type="2", distance=True)
        r = joint_report(2025, join(a, b, c), condition_coverage=True)["condition_coverage"]["annual"]
        self.assertEqual(r["surface"]["unknown"]["program_races"], 1)
        self.assertEqual(r["surface"]["障害"]["program_races"], 1)
        self.assertEqual(r["distance_band"]["3601-5000"]["program_races"], 1)
        self.assertEqual(r["distance_band"]["unknown"]["program_races"], 1)
        self.assertEqual(r["combined"]["unknown"]["program_races"], 2)
        self.assertEqual(r["combined"]["東京/障害/3601-5000"]["program_races"], 1)
        self.assertNotIn("invalid", str(r))

    def test_ambiguous_same_visible_slot_excluded(self):
        a = sample()
        b = moved(sample(), "20250102", "05250201")
        c = moved(sample(), "20250102", "05250102")
        r = joint_report(2025, join(a, b, c), condition_coverage=True)["condition_coverage"]["annual"]["venue"]["東京"]
        self.assertEqual(r["program_races"], 3)
        self.assertEqual(r["ambiguous_program_slot_races"], 2)
        self.assertEqual(r["normal_complete_entry_races"], 1)
        self.assertTrue(all(n == 1 for n in r["available_races_by_model"].values()))

    def test_duplicate_program_unknown_and_held_result(self):
        a = sample()
        a["dra"].append(dict(a["dra"][0], track_type="2", distance="1200"))
        b = moved(sample(), "20250202", "05251101")
        b["dhj"].clear()
        r = joint_report(2025, join(a, b), condition_coverage=True)["condition_coverage"]["annual"]
        self.assertEqual(r["combined"]["unknown"]["ambiguous_program_slot_races"], 1)
        self.assertEqual(r["combined"]["東京/芝/1401-1800"]["normal_complete_entry_races"], 0)
        self.assertEqual(r["venue"]["東京"]["program_races"], 2)
        self.assertTrue(all(n == 0 for n in r["venue"]["東京"]["available_races_by_model"].values()))
        self.assertNotIn("05250101", str(r))
        self.assertNotIn("synthetic-", str(r))

    def test_option_preserves_default(self):
        self.assertNotIn("condition_coverage", joint_report(2025, sample()))
        self.assertNotIn("combination_coverage", joint_report(2025, sample(), condition_coverage=True))
        with self.assertRaises(AuditError):
            joint_report(2025, sample(), condition_coverage="yes")

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "optional local parquet reader")
    def test_local_reader(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        data = sample()
        with tempfile.TemporaryDirectory() as folder:
            for src, rows in data.items():
                pq.write_table(pa.Table.from_pylist(rows), Path(folder) / f"{src}_2025.parquet")
            r = local_joint_report(2025, folder, condition_coverage=True)
            self.assertEqual(r["condition_coverage"], joint_report(2025, data, condition_coverage=True)["condition_coverage"])


if __name__ == "__main__":
    unittest.main()
