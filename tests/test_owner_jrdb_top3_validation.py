from fractions import Fraction as F
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_jrdb_top3_validation import _metrics,_counts,_observe,_finish,report,markdown
from test_owner_jrdb_opponent_validation import archive
from owner_jrdb_opponent_signal import METHODS

class TopThreeTests(unittest.TestCase):
    def test_perfect_and_reverse(self):
        perfect=_metrics([(F(5-r),r) for r in range(1,6)])
        self.assertTrue(all(v==1 for v in perfect.values()))
        reverse=_metrics([(F(r),r) for r in range(1,6)])
        self.assertEqual(reverse,dict(winner_top1=0,winner_top3=0,top3_recall=F(1,3),all_top3=0))
    def test_ties_exact(self):
        out=_metrics([(F(1),r) for r in range(1,6)])
        self.assertEqual(out,dict(winner_top1=F(1,5),winner_top3=F(3,5),top3_recall=F(3,5),all_top3=F(1,10)))
        self.assertEqual(_metrics([(F(2),1),(F(1),2),(F(1),3),(F(1),4)])["all_top3"],F(1,3))
    def test_missing_and_three_and_full(self):
        b=_counts()
        def rows(n):
            return [({m:(F(5-r),F(r)) for m in METHODS},r) for r in range(1,n+1)]
        _observe(b,rows(3),3)
        _observe(b,rows(3),4)
        _observe(b,rows(4),4)
        out=_finish(b)
        self.assertEqual((out["eligible"],out["three_horse"],out["missing"],out["compared"]),(3,1,1,1))
        self.assertEqual(out["metrics"]["all_top3"]["difference_pp"],-100)
    def test_report_year_reuse_and_small_field(self):
        r=report(archive)
        self.assertEqual(r["pooled"]["eligible"],8)
        self.assertEqual(r["pooled"]["three_horse"],8)
        self.assertIsNone(r["pooled"]["metrics"]["top3_recall"]["difference_pp"])
        self.assertIn("正式採点",markdown(r))
        self.assertFalse(r["official_factor_weights_changed"])

if __name__=="__main__": unittest.main()
