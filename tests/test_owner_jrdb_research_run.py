"""Local-only one-pass orchestration tests; generated fixtures, no real data."""
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_jrdb_bulk_audit import AuditError
from owner_jrdb_research_run import main, markdown, run
from test_owner_jrdb_joint_research import sample
from test_owner_jrdb_research_readiness import annual

HAS_ARROW = importlib.util.find_spec("pyarrow") is not None


@unittest.skipUnless(HAS_ARROW, "optional local parquet reader")
class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def write_year(self, year, dpd=True):
        import pyarrow as pa
        import pyarrow.parquet as pq
        data = sample()
        if not dpd:
            del data["dpd"]
        for source, rows in data.items():
            for row in rows:
                row.update(racedate=f"{year}0102", racekey=f"05{year % 100:02}0101")
            pq.write_table(pa.Table.from_pylist(rows), self.root / f"{source}_{year}.parquet")

    def test_missing_required_year_blocks_all_data_reads(self):
        self.write_year(2025)
        with patch("owner_jrdb_research_run.local_joint_report") as load:
            result = run(2024, 2025, str(self.root))
        load.assert_not_called()
        self.assertEqual(result["status"], "held_preflight")
        self.assertIsNone(result["coverage_summary"])
        self.assertEqual(result["archive_read_attempted_years"], [])
        self.assertIn("dra_2024.parquet", markdown(result))

    def test_actual_synthetic_files_once_and_missing_optional_dpd(self):
        from owner_jrdb_joint_research import local_joint_report
        self.write_year(2025, dpd=False)
        with patch("owner_jrdb_research_run.local_joint_report", wraps=local_joint_report) as load:
            r = run(2025, 2025, str(self.root))
        load.assert_called_once_with(2025, str(self.root), condition_coverage=True)
        self.assertEqual(r["status"], "coverage_report_created")
        self.assertEqual(r["archive_read_completed_years"], [2025])
        self.assertEqual(r["coverage_summary"]["overall"]["all_ten"]["available_races"], 0)
        self.assertEqual(r["chronological_readiness"]["final_training"]["coverage"]["overall"]["all"]["status"], "hold")
        self.assertFalse(r["prediction_or_roi_calculated"])
        self.assertIn("dpd_2025.parquet（任意・直前資料）: 未取得", markdown(r))
        self.assertNotIn(str(self.root), str(r))

    def test_read_error_never_emits_partial_summary(self):
        self.write_year(2024)
        self.write_year(2025)
        with patch("owner_jrdb_research_run.local_joint_report",
                   side_effect=[annual(2024), AuditError("private path or value")]):
            r = run(2024, 2025, str(self.root))
        self.assertEqual(r["status"], "held_archive_read")
        self.assertEqual(r["failed_year"], 2025)
        self.assertEqual(r["archive_read_completed_years"], [2024])
        self.assertIsNone(r["coverage_summary"])
        self.assertIsNone(r["chronological_readiness"])
        self.assertNotIn("private path", str(r))

    def test_aggregate_error_never_emits_partial_output(self):
        self.write_year(2025)
        with patch("owner_jrdb_research_run.readiness_plan", side_effect=AuditError("bad")):
            r = run(2025, 2025, str(self.root))
        self.assertEqual(r["status"], "held_aggregate_validation")
        self.assertIsNone(r["coverage_summary"])
        self.assertIsNone(r["chronological_readiness"])

    def test_cli_json_and_interactive(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["--folder", str(self.root), "--from-year", "2025",
                         "--to-year", "2025", "--format", "json"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(buf.getvalue())["status"], "held_preflight")
        self.write_year(2025)
        with patch("builtins.input", side_effect=[f'"{self.root}"', "2025", "2025"]), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main([]), 0)
            self.assertIn("時系列の検証準備", out.getvalue())
            self.assertIn("統計的な精度保証ではありません", out.getvalue())


if __name__ == "__main__":
    unittest.main()
