"""Synthetic tests only, no provider data."""
from datetime import date
from fractions import Fraction as F
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_jrdb_draw_weight_validation import (
    METHODS, PRIMARY, _keys, _positive, _pairs, _new, _record, _summary,
    _assemble, report, local_report, markdown, AuditError,
)
from test_owner_jrdb_bloodline_validation import four
from test_owner_jrdb_combination_coverage import join


def field(weights=(54,55,55,56)):
    return {n: {"bracket_number": str(n), "weight_to_carry": w}
            for n,w in enumerate(weights,1)}


def make(year, day, index, group):
    r=four(year,day,index,[f"synthetic-draw-{group}-{n}" for n in range(4)])
    key=f"05{year%100:02}{date(year,int(day[:2]),int(day[2:])).timetuple().tm_yday%256:02x}{index:02}"
    for rows in r.values():
        for row in rows:
            row["racekey"]=key
    for n,row in enumerate(r["dky"],1):
        row["bracket_number"]=str(n)
        row["weight_to_carry"]=float((54,55,55,56)[n-1])
    return r


def archive(year):
    if year == 2021:
        races = []
        # 40 distinct fields, two earlier starts and a third usable residual.
        # Reverse file order to verify chronological replay.
        for month in (10,11,12):
            for g in range(40):
                races.append(make(year, f"{month:02}{g//2+1:02}", g%2+1, g))
        return join(*reversed(races))
    return make(year,"0101",1,0)


class DrawWeightTests(unittest.TestCase):
    def test_numeric_and_median_categories(self):
        for invalid in (None,True,0,-1,"NaN","Infinity","",[], "55e0"):
            self.assertIsNone(_positive(invalid))
        self.assertEqual(_positive("55.5"),F(111,2))
        keys = _keys(("05","1",1400),field())
        self.assertEqual([keys[i][0][-1] for i in range(1,5)],[0,0,1,2])
        self.assertEqual([keys[i][1][-1] for i in range(1,5)],[-1,0,0,1])
        self.assertEqual(keys,_keys(("05","1",1400),field((540,550,550,560))))
        self.assertEqual([v[1][-1] for v in _keys(("05","1",1400),field((55,55,55,55))).values()],[0]*4)
        self.assertNotEqual(keys[1][0],_keys(("06","1",1400),field())[1][0])
        self.assertEqual(keys[1][1],_keys(("06","1",1400),field())[1][1])
        self.assertNotEqual(keys[1][1],_keys(("05","2",1400),field())[1][1])
        self.assertNotEqual(keys[1][0],_keys(("05","1",1600),field())[1][0])

    def test_missing_or_bad_brackets_never_use_partial_field(self):
        rows=field()
        rows[1]["bracket_number"]="2"
        keys=_keys(("05","1",1400),rows)
        self.assertTrue(all(v[0] is None and v[1] is not None for v in keys.values()))
        rows=field()
        rows[3]["weight_to_carry"]=None
        self.assertTrue(all(v[0] is not None and v[1] is None for v in _keys(("05","1",1400),rows).values()))
        self.assertTrue(all(v==(None,None) for v in _keys(None,field()).values()))

    def test_fixed_residuals_and_all_methods_same_field(self):
        p=_pairs(F(1,2),(F(1,4),-F(1,5)))
        self.assertEqual(p["draw"],(F(1,2),F(21,40)))
        self.assertEqual(p["weight"],(F(1,2),F(12,25)))
        self.assertEqual(p["joint"],(F(1,2),F(101,200)))
        self.assertTrue(all(v[1] is None for v in _pairs(F(1,2),(F(1,4),None)).values()))
        b=_new()
        rows=[(_pairs(F(1,2),(F(n,10),F(0))),n,(True,True)) for n in range(1,5)]
        _record(b,rows,4)
        _record(b,rows[:3],4)
        incomplete=rows[:3]+[(_pairs(F(1,2),(None,F(0))),4,(False,True))]
        _record(b,incomplete,4)
        s=_summary(b)
        for m in METHODS:
            self.assertEqual(s["comparisons"][m]["compared"],1)
            self.assertEqual(s["comparisons"][m]["missing"],2)
        self.assertEqual(s["baseline_ready"],2)
        self.assertEqual(s["draw_ready"],1)
        self.assertEqual(s["weight_ready"],2)
        self.assertEqual(_assemble({2022:{1:b}})["screen"],"資料量保留")

    def test_cohort_guard_detects_divergent_sample(self):
        b=_new()
        b["comparisons"]["draw"]["eligible"]=1
        b["comparisons"]["draw"]["missing"]=1
        with self.assertRaises(AuditError):
            _summary(b)

    def test_replay_residuals_are_prior_only_and_aggregate(self):
        seen=[]
        def load(year):
            seen.append(year)
            return archive(year)
        r=report(load)
        self.assertEqual(seen,[2021,2022,2023,2024])
        self.assertEqual(r["annual"][2022]["comparisons"][PRIMARY]["compared"],1)
        self.assertEqual(r["annual"][2023]["comparisons"][PRIMARY]["compared"],0)
        self.assertEqual(r["screen"],"資料量保留")
        self.assertNotIn("synthetic-draw",str(r))
        self.assertFalse(r["official_factor_weights_changed"])
        self.assertFalse(r["future_holdout"])
        self.assertIn("血統補正なし",markdown(r))

    def test_no_historical_weight_inputs_no_joint_results(self):
        def load(year):
            r=archive(year)
            if year==2021:
                for row in r["dky"]:
                    row["weight_to_carry"]=None
            return r
        r=report(load)
        self.assertEqual(r["annual"][2022]["draw_ready"],1)
        self.assertEqual(r["annual"][2022]["weight_ready"],0)
        self.assertEqual(r["pooled"]["comparisons"][PRIMARY]["compared"],0)

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"),"optional parquet reader")
    def test_local_parquet_matches_in_memory(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        with tempfile.TemporaryDirectory() as path:
            for y in (2021,2022,2023,2024):
                for name,rows in archive(y).items():
                    pq.write_table(pa.Table.from_pylist(rows),Path(path)/f"{name}_{y}.parquet")
            self.assertEqual(local_report(path),report(archive))


if __name__=="__main__":
    unittest.main()
