"""Synthetic coverage-only comparisons. No provider data or predictions."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_jrdb_joint_research import AuditError, COMBINATIONS, joint_report, local_joint_report
from test_owner_jrdb_joint_research import sample


def moved(data, date, key):
    for rows in data.values():
        for row in rows:
            row.update(racedate=date, racekey=key)
    return data


def join(*datasets):
    return {key: [row for data in datasets for row in data[key]] for key in datasets[0]}


class CombinationCoverageTests(unittest.TestCase):
    def test_fixed_model_definitions_and_opt_in(self):
        self.assertEqual(len(COMBINATIONS), 66)
        self.assertEqual(sum(k.startswith("pair:") for k in COMBINATIONS), 45)
        self.assertEqual(sum(k.startswith("without:") for k in COMBINATIONS), 10)
        self.assertNotIn("combination_coverage", joint_report(2025, sample()))
        report = joint_report(2025, sample(), combination_coverage=True)["combination_coverage"]
        self.assertEqual(report["annual"]["all_ten_common_cohort_races"], 1)
        self.assertTrue(all(x == 1 for x in report["annual"]["available_races_by_model"].values()))
        self.assertEqual(report["annual"], report["monthly"]["202501"])
        self.assertFalse(report["model_performance_measured"])

    def test_marginal_fields_do_not_establish_pair_intersection(self):
        a, b = sample(), moved(sample(), "20250202", "05251101")
        a["dky"][0]["foottype_cd"] = None
        b["dky"][0]["training_index"] = None
        report = joint_report(2025, join(a, b), combination_coverage=True)
        c = report["combination_coverage"]["annual"]
        avail = c["available_races_by_model"]
        self.assertEqual(c["normal_complete_entry_races"], 2)
        self.assertEqual(avail["single:training"], 1)
        self.assertEqual(avail["single:pace_style"], 1)
        self.assertEqual(avail["pair:training+pace_style"], 0)
        self.assertEqual(avail["without:training"], 1)
        self.assertEqual(avail["without:pace_style"], 1)
        self.assertEqual(c["all_ten_common_cohort_races"], 0)
        self.assertTrue(report["combination_coverage"]["available_cohorts_may_differ"])

    def test_held_results_and_entries_not_counted(self):
        a, b, c = sample(), moved(sample(), "20250202", "05251101"), moved(sample(), "20250302", "05252101")
        a["dhj"].clear()
        b["dky"][0]["withdrawn_flag"] = "1"
        report = joint_report(2025, join(a, b, c), combination_coverage=True)
        combo = report["combination_coverage"]
        self.assertEqual(combo["annual"]["normal_complete_entry_races"], 1)
        for month in ("202501", "202502"):
            self.assertEqual(combo["monthly"][month]["normal_complete_entry_races"], 0)
            self.assertTrue(all(x == 0 for x in combo["monthly"][month]["available_races_by_model"].values()))
        self.assertEqual(combo["monthly"]["202503"], combo["annual"])
        for token in ("05250101", "12340", "synthetic-", "010203"):
            self.assertNotIn(token, str(combo))

    def test_no_late_file_holds_only_dependent_groups(self):
        data = sample()
        del data["dpd"]
        c = joint_report(2025, data, combination_coverage=True)["combination_coverage"]["annual"]
        m = c["available_races_by_model"]
        self.assertEqual(c["all_ten_common_cohort_races"], 0)
        self.assertEqual(m["pair:training+pace_style"], 1)
        self.assertEqual(m["pair:training+body_weight"], 0)
        self.assertEqual(m["without:body_weight"], 0)  # going also needs late file
        with self.assertRaises(AuditError):
            joint_report(2025, data, combination_coverage="yes")

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "optional local parquet reader")
    def test_local_opt_in_matches_in_memory(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        data = sample()
        with tempfile.TemporaryDirectory() as folder:
            for src, rows in data.items():
                pq.write_table(pa.Table.from_pylist(rows), Path(folder) / f"{src}_2025.parquet")
            r = local_joint_report(2025, folder, combination_coverage=True)
            self.assertEqual(r["combination_coverage"], joint_report(2025, data, combination_coverage=True)["combination_coverage"])


if __name__ == "__main__":
    unittest.main()
