"""Synthetic comparisons only; no real archives or credentials."""
from fractions import Fraction as F
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import owner_jrdb_bloodline_validation as blood
import owner_jrdb_draw_weight_validation as draw
import owner_jrdb_body_weight_validation as body
from owner_jrdb_integrated_validation import (
    METHODS, OPPONENT, _new, _record, _summary, report, local_report, markdown, AuditError,
)
from test_owner_jrdb_body_weight_validation import archive


class IntegratedTests(unittest.TestCase):
    def test_same_sample_and_partial_coverage(self):
        b=_new()
        rows=[]
        for i in range(1,5):
            base=F(5-i,4)
            scores={m:(base,base) for m in METHODS}
            rows.append((scores,i))
        _record(b,rows,4)
        rows[0][0]["body_weight"]=(F(1),None)
        _record(b,rows,4)
        r=_summary(b)
        self.assertEqual(r["available"][OPPONENT]["compared"],2)
        self.assertEqual(r["available"]["body_weight"]["compared"],1)
        self.assertTrue(all(m["compared"]==1 for m in r["common"].values()))

    def test_integrated_matches_individual_fixed_studies(self):
        r=report(archive)
        old_b=blood.report(archive)
        old_d=draw.report(archive)
        old_w=body.report(archive)
        for y in (2022,2023,2024):
            avail=r["annual"][y]["available"]
            for metric in ("compared","eligible","metrics"):
                self.assertEqual(avail["bloodline"][metric],old_b["annual"][y][metric])
                for method in draw.METHODS:
                    self.assertEqual(avail[method][metric],old_d["annual"][y]["comparisons"][method][metric])
                self.assertEqual(avail["body_weight"][metric],old_w["annual"][y][metric])
        self.assertGreater(r["pooled"]["common"][OPPONENT]["compared"],0)
        robustness=r["opponent_stability"]
        paired=r["pooled"]["available"][OPPONENT]
        self.assertEqual(robustness["compared_races"],paired["compared"])
        self.assertEqual(robustness["difference_pp"],paired["metrics"]["top3_recall"]["difference_pp"])
        for y in (2022,2023,2024):
            row=r["annual"][y]["available"][OPPONENT]
            self.assertEqual(robustness["annual"][y]["compared_races"],row["compared"])
            self.assertEqual(robustness["annual"][y]["difference_pp"],row["metrics"]["top3_recall"]["difference_pp"])
        self.assertFalse(robustness["future_holdout"])
        self.assertIn("相手補正・開催週単位の安定性",markdown(r))
        diagnostics = r["condition_diagnostics"]
        for items in diagnostics["dimensions"].values():
            self.assertEqual(sum(row["eligible"] for row in items), paired["eligible"])
            for m in METHODS[1:]:
                self.assertEqual(sum(row["methods"][m]["compared"] for row in items),
                                 r["pooled"]["available"][m]["compared"])
        self.assertFalse(diagnostics["formal_score_ready"])
        self.assertIn("未採用補正・条件別の追加効果",markdown(r))

        self.assertNotIn("synthetic-",str(r))
        self.assertFalse(r["future_holdout"])
        self.assertFalse(r["official_factor_weights_changed"])
        self.assertEqual(r["optional_archive_years_not_used"],[2025,2026])
        self.assertIn("全方式共通R",markdown(r))

    def test_optional_years_contiguous_and_earlier_unchanged(self):
        initial=report(archive)
        later=report(archive,range(2022,2027))
        self.assertEqual(later["reference_2022_2024"],initial["reference_2022_2024"])
        self.assertEqual(later["years"],list(range(2022,2027)))
        self.assertEqual(later["optional_archive_years_not_used"],[])
        with self.assertRaises(AuditError):
            report(archive,(2022,2023,2024,2026))

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"),"optional parquet reader")
    def test_local_omits_noncontiguous_optional_archive(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        with tempfile.TemporaryDirectory() as path:
            for y in (2021,2022,2023,2024,2026):
                for name,rows in archive(y).items():
                    pq.write_table(pa.Table.from_pylist(rows),Path(path)/f"{name}_{y}.parquet")
            self.assertEqual(local_report(path),report(archive))
            for name,rows in archive(2025).items():
                pq.write_table(pa.Table.from_pylist(rows),Path(path)/f"{name}_2025.parquet")
            self.assertEqual(local_report(path),report(archive,range(2022,2027)))


if __name__=="__main__":
    unittest.main()
