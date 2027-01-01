"""Pure synthetic checks; no provider records."""
from copy import deepcopy
from datetime import date, timedelta
from fractions import Fraction as F
from pathlib import Path
import importlib.util
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_jrdb_bloodline_validation import (
    Cohort, _keys, _pair, _baseline, _new, _record, _summary,
    _assemble, report, local_report, markdown, AuditError,
)
from owner_jrdb_coverage_validation import _score_builder, HYBRID
from test_owner_jrdb_history_candidates import race
from test_owner_jrdb_combination_coverage import join


def four(year, day, index, horses):
    r=race(f"{year}{day}",f"05{year%100:02}01{index:02}")
    r["dra"][0]["headcount"]=4
    for source in ("dky","dse","dpd"):
        r[source].append({**r[source][-1],"horse_number":4})
        for n,row in enumerate(r[source]):
            row["horse_id"]=horses[n]
            row["horse_number"]=n+1
            if source=="dse":
                row["order_of_finish"]=n+1
            if source=="dky":
                row["sireline_cd"]="01"
                row["mare_sireline_cd"]="02"
    return r


def factory(year):
    # Ten separate historical races, over 30 starts and over 20 unique
    # horses; four named subjects have two starts of their own.
    if year==2021:
        rows=[]
        for i in range(1,11):
            horses=[f"test-only-{j}" for j in range(4)] if i<=2 else [f"test-only-{i}-{j}" for j in range(4)]
            rows.append(four(year,f"12{i:02}",i,horses))
        return join(*reversed(rows))
    return four(year,"0101",1,[f"test-only-{j}" for j in range(4)])


class BloodlineTests(unittest.TestCase):
    def test_cohort_strict_cutoff_excludes_subject_and_expires(self):
        a=Cohort(); today=date(2024,1,1)
        for n in range(30):
            a.append(today-timedelta(days=20),("race",n//3),str(n),F(1,3))
        # 30 starts, 10 R and 30 horses qualify, but leaving out one
        # subject's start drops below the fixed minimum.
        self.assertEqual(a.mean(today,"absent"),F(1,3))
        self.assertIsNone(a.mean(today,"0"))
        a.append(today-timedelta(days=1),("extra",1),"extra",F(1))
        self.assertEqual(a.mean(today,"0"),F(16,45))
        a.append(today,("today",1),"future",F(1))
        with self.assertRaises(AuditError):
            a.mean(today,"absent")
        self.assertIsNone(a.mean(today+timedelta(days=366),"absent"))

    def test_race_count_after_excluding_subject(self):
        a=Cohort(); today=date(2024,1,1)
        for i in range(30):
            a.append(today-timedelta(days=2),("r",i//4),str(i),F(1,2))
        a.append(today-timedelta(days=1),("r",8),"subject",F(1))
        a.append(today-timedelta(days=1),("r",9),"other",F(0))
        self.assertIsNotNone(a.mean(today,"absent"))
        self.assertIsNone(a.mean(today,"subject"))

    def test_fixed_baseline_and_no_imputation(self):
        t=date(2024,1,2)
        h=[(t-timedelta(days=i),None,F(1,2),F(3,4),None) for i in (1,2)]
        self.assertEqual(_baseline(h,t),_score_builder(h,t,None,None)[HYBRID][1])
        self.assertEqual(_pair(F(3,4),[F(1),F(0)]),(F(3,4),F(3,4)))
        self.assertEqual(_pair(F(3,4),[F(1),F(1)]),(F(3,4),F(4,5)))
        self.assertEqual(_pair(F(3,4),[F(1),None]),(F(3,4),None))
        self.assertEqual(_pair(None,[F(1),F(1)]),(None,None))

    def test_lineage_role_and_condition_separation(self):
        e={"sireline_cd":"01","mare_sireline_cd":"1"}
        a,b=_keys("20240101",("05","1",1400),e)
        self.assertNotEqual(a,b)
        self.assertNotEqual(a,_keys("20240101",("05","2",1400),e)[0])
        self.assertNotEqual(a,_keys("20240101",("05","1",1600),e)[0])
        self.assertEqual(a,_keys("20240101",("06","1",1200),e)[0])
        self.assertEqual(_keys("20240101",None,e),(None,None))
        self.assertIsNone(_keys("20240101",("05","1",1400),{"sireline_cd":"0"})[0])

    def test_full_field_only_and_tied_scores(self):
        b=_new()
        rows=[((F(1,2),F(1,2)),n,True) for n in range(1,5)]
        _record(b,rows,4)
        _record(b,rows[:3],4)
        _record(b,[((F(1,2),None),n,False) for n in range(1,5)],4)
        s=_summary(b)
        self.assertEqual(s["compared"],1)
        self.assertEqual(s["missing"],2)
        self.assertEqual(s["baseline_ready_races"],2)
        self.assertEqual(s["metrics"]["top3_recall"]["difference_pp"],0)
        self.assertEqual(s["metrics"]["winner_top1"]["baseline_percent"],25)

    def test_year_replay_and_no_raw_data_output(self):
        used=[]
        def load(y):
            used.append(y);return factory(y)
        r=report(load)
        self.assertEqual(used,[2021,2022,2023,2024])
        self.assertEqual(r["annual"][2022]["compared"],1)
        self.assertEqual(r["annual"][2023]["compared"],0)
        self.assertEqual(r["screen"],"資料量保留")
        self.assertNotIn("test-only-",str(r))
        self.assertFalse(r["official_factor_weights_changed"])
        self.assertIn("発走前取得時刻",markdown(r))

    def test_stability_screen_does_not_promote_small_n(self):
        b=_new()
        _record(b,[((F(i),F(5-i)),i,True) for i in range(1,5)],4)
        self.assertEqual(_assemble({2022:{1:b}})["screen"],"資料量保留")

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"),"optional parquet reader")
    def test_local_reader_equals_in_memory(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        with tempfile.TemporaryDirectory() as folder:
            for y in (2021,2022,2023,2024):
                for name,rows in factory(y).items():
                    pq.write_table(pa.Table.from_pylist(rows),Path(folder)/f"{name}_{y}.parquet")
            self.assertEqual(local_report(folder),report(factory))


if __name__=="__main__":
    unittest.main()
