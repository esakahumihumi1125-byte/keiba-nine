"""Synthetic same-race intersection tests, no network or real data."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_jrdb_joint_research import AuditError, joint_report, local_joint_report, PROJECT
from owner_jrdb_bulk_audit import FIELDS, PAYOUT, REFUND
from test_owner_jrdb_factor_coverage import fixture


def sample():
    data = fixture()
    data["dse"] = [
        dict({name: entry[name] for name in FIELDS["dse"][:4]},
             order_of_finish=i, trouble_classification="0")
        for i, entry in enumerate(data["dky"], 1)
    ]
    data["dhj"] = [
        dict({"racedate": "20250102", "racekey": "05250101"},
             **dict.fromkeys(PAYOUT + REFUND))
    ]
    data["dhj"][0].update(trifecta_number_1="010203", trifecta_payoff_1=12340)
    return data


class JointTests(unittest.TestCase):
    def test_exact_intersection_and_no_raw_values(self):
        result = joint_report(2025, sample())
        counts = result["annual"]
        self.assertEqual(counts["normal_result_and_all_ten_field_groups_races"], 1)
        self.assertEqual(counts["normal_result_and_paddock_fields_races"], 1)
        self.assertEqual(result["monthly"]["202501"], counts)
        self.assertFalse(result["prestart_snapshot_verified"])
        self.assertFalse(result["prediction_or_roi_calculated"])
        for token in ("05250101", "12340", "synthetic-", "010203", "unread"):
            self.assertNotIn(token, str(result))
        self.assertTrue(all("odds" not in col and "popularity" not in col
                            for columns in PROJECT.values() for col in columns))

    def test_independent_totals_do_not_imply_joint_coverage(self):
        a, b = sample(), sample()
        a["dhj"].clear()  # all ten fields but no result payout
        for rows in b.values():
            for row in rows:
                row.update(racedate="20250202", racekey="05251101")
        for row in b["dpd"]:
            row["horse_weight"] = None  # payout available but missing a factor
        data = {key: a[key] + b[key] for key in a}
        report = joint_report(2025, data)
        annual = report["annual"]
        self.assertEqual(annual["program_races"], 2)
        self.assertEqual(annual["normal_result_candidate_races"], 1)
        self.assertEqual(annual["normal_result_and_all_ten_field_groups_races"], 0)
        self.assertEqual(annual["normal_result_and_factor_fields_races"]["training"], 1)
        self.assertEqual(annual["normal_result_and_factor_fields_races"]["body_weight"], 0)
        self.assertEqual(report["monthly"]["202501"]["normal_result_and_complete_entry_races"], 0)
        self.assertEqual(report["monthly"]["202502"]["normal_result_and_complete_entry_races"], 1)

    def test_absent_late_or_conflict(self):
        data = sample()
        del data["dpd"]
        report = joint_report(2025, data)
        self.assertFalse(report["optional_late_file_present"])
        self.assertEqual(report["annual"]["normal_result_and_all_ten_field_groups_races"], 0)
        data["dse"][0]["racedate"] = "20250103"
        with self.assertRaises(AuditError):
            joint_report(2025, data)

    def test_cancelled_entry_cannot_count_as_complete(self):
        data = sample()
        data["dky"][0]["withdrawn_flag"] = "1"
        result = joint_report(2025, data)["annual"]
        self.assertEqual(result["normal_result_candidate_races"], 1)
        self.assertEqual(result["normal_result_and_complete_entry_races"], 0)

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "optional local parquet reader")
    def test_local_named_annual_files(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        with tempfile.TemporaryDirectory() as folder:
            for src, rows in sample().items():
                pq.write_table(pa.Table.from_pylist(rows), Path(folder) / f"{src}_2025.parquet")
            report = local_joint_report(2025, folder)
            self.assertEqual(report["annual"]["normal_result_and_all_ten_field_groups_races"], 1)
            (Path(folder) / "dhj_2025.parquet").unlink()
            with self.assertRaises(AuditError):
                local_joint_report(2025, folder)


if __name__ == "__main__":
    unittest.main()
