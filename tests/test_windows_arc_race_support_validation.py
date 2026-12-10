"""Local adapter tests use only synthetic records and temporary files."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from windows_arc_race_support_validation import (
    FILENAME, optional_support_validation, support_summary_lines,
)
from test_owner_support_factor_holdout import capture
from test_owner_support_six_cohort_study import past


class LocalSupportValidationTests(unittest.TestCase):
    def test_missing_dataset_is_explicit(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = optional_support_validation(Path(tmp), as_of_day="20261201")
        self.assertEqual(out, {"status": "capture_dataset_unavailable", "report": None})

    def test_local_capture_is_compared_without_mutating_file(self):
        target = past(15, day="2026-11-01")
        dataset = {"version": "owner-support-capture-dataset-1",
                   "splitDay": "2026-11-01",
                   "history": [past(n) for n in range(1, 13)] + [target],
                   "captures": [capture(target)]}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            file = folder / FILENAME
            raw = json.dumps(dataset).encode("utf-8")
            file.write_bytes(raw)
            out = optional_support_validation(folder, as_of_day="20261201")
            self.assertEqual(file.read_bytes(), raw)
        self.assertEqual(out["status"], "descriptive_only")
        self.assertEqual(out["report"]["matchedCaptures"], 1)
        self.assertFalse(out["report"]["formalScoreReady"])
        lines = list(support_summary_lines(out))
        self.assertIn("SUPPORT_CAPTURE_MATCHED=1/1", lines)
        self.assertIn("SUPPORT_FORMAL_SCORE_READY=NO", lines)
        self.assertNotIn("JOCKEY001", repr(lines))
        self.assertNotIn("STABLE001", repr(lines))

    def test_later_publication_and_duplicate_json_key_rejected(self):
        target = past(15, day="2026-11-01",
                      availability="2026-12-02T12:00:00+09:00")
        dataset = {"version": "owner-support-capture-dataset-1",
                   "splitDay": "2026-11-01",
                   "history": [target], "captures": [capture(target)]}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            file = folder / FILENAME
            for raw in (json.dumps(dataset),
                        '{"version":"owner-support-capture-dataset-1","version":"duplicate"}'):
                file.write_text(raw, encoding="utf-8")
                with self.assertRaises(ValueError):
                    optional_support_validation(folder, as_of_day="20261201")


if __name__ == "__main__":
    unittest.main()
