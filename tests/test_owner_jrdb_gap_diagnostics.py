"""Synthetic tests only; field diagnosis must agree with the existing cohort."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_jrdb_gap_diagnostics import local_diagnostics, markdown
from owner_jrdb_joint_research import AuditError, joint_report
from test_owner_jrdb_combination_coverage import join, moved
from test_owner_jrdb_joint_research import sample


def gap(data):
    report = joint_report(2025, data, field_gap_coverage=True, condition_coverage=True)
    counts = report["field_gap_coverage"]
    total = report["condition_coverage"]["annual"]["venue"]
    assert counts["eligible_races"] == sum(b["normal_complete_entry_races"] for b in total.values())
    assert counts["all_ten_common_races"] == sum(b["all_ten_common_cohort_races"] for b in total.values())
    for name, count in counts["factor_complete_races"].items():
        assert count == sum(b["available_races_by_model"]["single:" + name] for b in total.values())
    return counts


class GapTests(unittest.TestCase):
    def test_rule_rejections_and_overlapping_race_counts(self):
        data = sample()
        data["dky"][0]["distance_aptitude_cd1"] = "0"
        data["dky"][1]["distance_aptitude_cd1"] = None
        data["dky"][2]["distance_aptitude_cd1"] = 1
        data["dky"][0]["rotation"] = 0
        data["dky"][0]["lastrace_resultkey1"] = "1234567820250102"
        r = gap(data)
        f = r["fields"]["dky.distance_aptitude_cd1"]
        self.assertEqual(f["present_races"], 0)
        self.assertEqual(f["present_horses"], 0)
        for reason in ("zero_rejected", "null_or_blank", "rule_rejected"):
            self.assertEqual(f["reasons"][reason], {"races": 1, "horses": 1})
        self.assertEqual(r["fields"]["dky.rotation"]["reasons"]["zero_rejected"]["horses"], 1)
        self.assertEqual(r["fields"]["dky.lastrace_resultkey1"]["reasons"]["prior_date_not_before"]["horses"], 1)
        self.assertEqual(r["fields"]["dky.training_index"]["present_horses"], 3)
        self.assertNotIn("synthetic-", str(r))
        self.assertNotIn("1234567820250102", str(r))
        self.assertIn("真の欠損", markdown(r))

    def test_absent_column_vs_absent_file(self):
        data = sample()
        for row in data["dky"]:
            del row["rotation"]
        del data["dpd"]
        r = gap(data)
        self.assertEqual(r["fields"]["dky.rotation"]["reasons"]["column_absent"]["horses"], 3)
        self.assertEqual(r["fields"]["dpd.horse_weight"]["reasons"]["source_absent"]["horses"], 3)

    def test_late_missing_mismatch_and_withdrawn(self):
        data = sample()
        data["dpd"][0]["horse_id"] = "wrong"
        data["dpd"][1]["withdrawn_flag"] = "1"
        data["dpd"].pop(2)
        r = gap(data)
        for reason in ("late_horse_absent", "late_horse_mismatch", "late_withdrawn_or_unknown"):
            self.assertEqual(r["fields"]["dpd.horse_weight"]["reasons"][reason]["horses"], 1)
        data = sample()
        data["dpd"].append(dict(data["dpd"][0]))
        self.assertEqual(gap(data)["fields"]["dpd.horse_weight"]["reasons"]["late_race_identity_invalid"]["horses"], 3)
        a = sample()
        b = moved(sample(), "20250202", "05251101")
        b["dpd"].clear()
        self.assertEqual(gap(join(a,b))["fields"]["dpd.horse_weight"]["reasons"]["late_race_absent"]["horses"], 3)

    def test_excludes_ambiguous_abnormal_or_incomplete(self):
        a = sample()
        b = moved(sample(), "20250102", "05250201")
        c = moved(sample(), "20250102", "05250102")
        d = moved(sample(), "20250202", "05251101")
        d["dhj"].clear()
        r = gap(join(a,b,c,d))
        self.assertEqual(r["eligible_races"], 1)
        self.assertEqual(r["eligible_horses"], 3)
        self.assertEqual(r["all_ten_common_races"], 1)

    def test_option_default_and_bad_option(self):
        self.assertNotIn("field_gap_coverage", joint_report(2025, sample()))
        with self.assertRaises(AuditError):
            joint_report(2025, sample(), field_gap_coverage="yes")

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "optional local parquet reader")
    def test_local_diagnostic_matches_synthetic_cohort(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        data = sample()
        with tempfile.TemporaryDirectory() as folder:
            for source, rows in data.items():
                pq.write_table(pa.Table.from_pylist(rows), Path(folder) / f"{source}_2025.parquet")
            self.assertEqual(local_diagnostics(2025, folder), gap(data))


if __name__ == "__main__":
    unittest.main()
