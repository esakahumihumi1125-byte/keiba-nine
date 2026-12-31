"""Synthetic footer-only inventory checks; no real archive data."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_jrdb_archive_preflight import AuditError, local_preflight
from owner_jrdb_joint_research import SOURCES
from test_owner_jrdb_joint_research import sample

HAS_ARROW = importlib.util.find_spec("pyarrow") is not None


@unittest.skipUnless(HAS_ARROW, "optional local parquet reader")
class PreflightTests(unittest.TestCase):
    def setUp(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        self.pa, self.pq = pa, pq
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def write(self, year, source, rows):
        self.pq.write_table(self.pa.Table.from_pylist(rows), self.root / f"{source}_{year}.parquet")

    def write_year(self, year, data=None):
        for source, rows in (sample() if data is None else data).items():
            self.write(year, source, rows)

    def report(self, first=2025, last=2025):
        return local_preflight(first, last, str(self.root))

    def test_complete_metadata_without_row_access(self):
        self.write_year(2025)
        with patch.object(self.pq.ParquetFile, "read", side_effect=AssertionError("row read")), \
             patch.object(self.pq.ParquetFile, "iter_batches", side_effect=AssertionError("row read")), \
             patch.object(self.pq.ParquetFile, "read_row_group", side_effect=AssertionError("row read")):
            report = self.report()
            self.assertTrue(report["all_requested_years_all_ten_column_metadata_candidate"])
            self.assertTrue(report["all_requested_years_joint_audit_metadata_candidate"])
        self.assertEqual(report["missing_file_count"], 0)
        self.assertFalse(report["data_rows_read"])
        self.assertFalse(report["race_level_completeness_verified"])
        self.assertFalse(report["prestart_snapshot_verified"])
        self.assertNotIn(str(self.root), str(report))
        self.assertNotIn("synthetic-", str(report))

    def test_missing_year_and_late_file_are_distinct(self):
        d = sample()
        del d["dpd"]
        self.write_year(2025, d)
        report = self.report(2024, 2025)
        self.assertEqual(report["missing_file_count"], 6)
        self.assertEqual(report["years_with_joint_audit_metadata_candidate"], ["2025"])
        self.assertEqual(report["years_with_all_ten_column_metadata_candidate"], [])
        self.assertFalse(report["all_requested_years_joint_audit_metadata_candidate"])
        self.assertEqual(report["years"]["2025"]["missing_files"], ["dpd_2025.parquet"])
        self.assertEqual(report["years"]["2025"]["groups_not_established_by_metadata"], ["going", "body_weight"])

    def test_corrupt_empty_and_missing_columns_do_not_hide_other_files(self):
        self.write_year(2025)
        (self.root / "dra_2025.parquet").write_bytes(b"unreadable private content")
        d = sample()
        table = self.pa.Table.from_pylist(d["dse"]).slice(0, 0)
        self.pq.write_table(table, self.root / "dse_2025.parquet")
        for row in d["dky"]:
            del row["horse_id"]
        self.write(2025, "dky", d["dky"])
        r = self.report()
        files = r["years"]["2025"]["files"]
        self.assertEqual(files["dra"]["status"], "unreadable_or_invalid_parquet")
        self.assertEqual(files["dky"]["status"], "missing_required_columns")
        self.assertEqual(files["dse"]["status"], "empty")
        self.assertEqual(files["dhj"]["status"], "metadata_ok")
        self.assertEqual(r["files_to_check_count"], 3)
        self.assertNotIn("unreadable private content", str(r))

    def test_optional_columns_missing_not_fake_full_availability(self):
        d = sample()
        for row in d["dpd"]:
            del row["horse_weight"]
        self.write_year(2025, d)
        r = self.report()["years"]["2025"]
        self.assertTrue(r["joint_audit_metadata_candidate"])
        self.assertFalse(r["all_ten_expected_columns_candidate"])
        self.assertEqual(r["files"]["dpd"]["missing_research_columns"], ["horse_weight"])
        self.assertEqual(r["groups_not_established_by_metadata"], ["body_weight"])

    def test_existing_invalid_late_file_blocks_metadata_candidate(self):
        self.write_year(2025)
        (self.root / "dpd_2025.parquet").unlink()
        (self.root / "dpd_2025.parquet").mkdir()
        r = self.report()["years"]["2025"]
        self.assertEqual(r["files"]["dpd"]["status"], "not_regular_file")
        self.assertTrue(r["required_files_metadata_ok"])
        self.assertFalse(r["joint_audit_metadata_candidate"])

    def test_symlink_rejected_without_following(self):
        self.write_year(2025)
        path = self.root / "dra_2025.parquet"
        path.rename(self.root / "other.parquet")
        try:
            path.symlink_to(self.root / "other.parquet")
        except (OSError, NotImplementedError):
            self.skipTest("symlink unsupported")
        self.assertEqual(self.report()["years"]["2025"]["files"]["dra"]["status"], "not_regular_file")

    def test_bad_year_and_folder(self):
        for first, last in [(2020, 2025), (2025, 2024), (2025, 9999)]:
            with self.assertRaises(AuditError):
                self.report(first, last)
        for folder in ["https://example.invalid", "//remote/share", str(self.root / "absent")]:
            with self.assertRaises(AuditError):
                local_preflight(2025, 2025, folder)


if __name__ == "__main__":
    unittest.main()
