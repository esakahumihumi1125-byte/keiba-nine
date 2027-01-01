from datetime import date
from fractions import Fraction as F
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_jrdb_coverage_validation import _score_builder,_new,_measure,_combine,_summary,report,HYBRID,PRIMARY,markdown
from test_owner_jrdb_opponent_validation import archive

class CoverageTests(unittest.TestCase):
    def test_real_history_fallback_and_dates(self):
        today=date(2023,1,1)
        def row(day,raw,corrected):
            return (date(2022,12,day),None,F(raw),None if corrected is None else F(corrected),None)
        history=[row(1,0,None),row(8,1,None),row(15,1,F(3,4)),row(22,0,F(1,4)),
                 (today,None,F(1),F(1),None)]
        self.assertEqual(_score_builder(history,today,None,None)[HYBRID],(F(1,2),F(1,2)))
        history[3]=row(22,0,F(1,2))
        self.assertEqual(_score_builder(history,today,None,None)[HYBRID],(F(1,2),F(9,16)))
        self.assertEqual(_score_builder(history[:3],today,None,None)[HYBRID],(F(2,3),F(2,3)))
        self.assertEqual(_score_builder(history[:1],today,None,None)[HYBRID],(None,None))

    def test_coverage_partition(self):
        def rows(strict=True,expanded=True):
            return [({PRIMARY:(F(5-r),F(r)) if strict else (None,None),
                      HYBRID:(F(5-r),F(r)) if expanded else (None,None)},r) for r in range(1,5)]
        b=_new()
        _measure(b,rows(),4)
        _measure(b,rows(False),4)
        _measure(b,rows(False,False),4)
        s=_summary(_combine([b,b]))
        self.assertEqual(s["strict"]["compared"],2)
        self.assertEqual(s["expanded"]["compared"],4)
        self.assertEqual(s["additional"]["compared"],2)
        self.assertEqual(s["changed_score_races"],4)
        self.assertEqual(s["expanded"]["metrics"]["all_top3"]["difference_pp"],-100)

    def test_unchanged_included_and_unknown_excluded(self):
        rows=[({PRIMARY:(None,None),HYBRID:(F(r),F(r))},r) for r in range(1,5)]
        b=_new();_measure(b,rows,4);_measure(b,rows[:3],4)
        s=_summary(_combine([b]))
        self.assertEqual(s["expanded"]["compared"],1)
        self.assertEqual(s["expanded"]["missing"],1)
        self.assertEqual(s["changed_score_races"],0)
        self.assertEqual(s["expanded"]["metrics"]["top3_recall"]["difference_pp"],0)

    def test_year_report_and_no_fake_values(self):
        r=report(archive)
        self.assertEqual(r["pooled"]["expanded"]["eligible"],8)
        self.assertEqual(r["pooled"]["expanded"]["compared"],0)
        self.assertFalse(r["unavailable_history_filled"])
        self.assertIn("履歴不足は補完しない",markdown(r))

if __name__=="__main__":unittest.main()
