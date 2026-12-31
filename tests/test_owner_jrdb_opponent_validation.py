"""Synthetic checks for frozen earlier-year replication, no live data."""
from datetime import date
from fractions import Fraction as F
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_jrdb_opponent_validation import (
    _stats, _decision, _year, report, local_report, markdown, PRIMARY, YEARS,
)
from owner_jrdb_opponent_signal import _bucket, report as prior_report
from test_owner_jrdb_history_candidates import race
from test_owner_jrdb_combination_coverage import join


def day(n,b,a):
    out=_bucket()
    out["methods"][PRIMARY].update(races=n,baseline_macro_sum=F(b),agreement_macro_sum=F(a))
    return out


def archive(y):
    races=[race(f"{y}12{n:02}",f"05{y%100:02}110{i+1}") for i,n in enumerate((1,8,15,22))]
    for r in races:
        r["dra"][0]["condition_cd"]="05"
    return join(*races)


class ValidationTests(unittest.TestCase):
    def test_race_weight_exact_sign_and_omit_month(self):
        daily={date(2022,1,1):day(1,0,1),
               date(2022,1,2):day(3,2,1),
               date(2022,2,1):day(4,2,3)}
        s=_stats(daily,PRIMARY)
        self.assertEqual(s["races"],8)
        self.assertEqual(s["difference_pp"],12.5)
        self.assertEqual(s["day_signs"],{"positive":2,"zero":0,"negative":1})
        self.assertEqual(s["month_signs"],{"positive":1,"zero":1,"negative":0})
        self.assertEqual((s["omit_one_month_min_pp"],s["omit_one_month_max_pp"]),(0,25))
        self.assertFalse(s["all_omissions_positive"])

    def test_zero_single_month_no_stability_claim(self):
        self.assertIsNone(_stats({},PRIMARY)["difference_pp"])
        s=_stats({date(2022,1,1):day(2,1,2)},PRIMARY)
        self.assertIsNone(s["omit_one_month_min_pp"])
        self.assertFalse(s["all_omissions_positive"])

    def test_gates_are_fixed_and_conservative(self):
        p={"races":600,"months":12,"positive":True,"all_omissions_positive":True}
        annual={y:{PRIMARY:dict(p)} for y in YEARS}
        self.assertEqual(_decision(annual,{PRIMARY:p}),"次段階の研究候補")
        annual[2022][PRIMARY]["months"]=9
        self.assertEqual(_decision(annual,{PRIMARY:p}),"資料量保留")
        annual[2022][PRIMARY]["months"]=10
        self.assertEqual(_decision(annual,{PRIMARY:{**p,"all_omissions_positive":False}}),"安定性保留")
        annual[2023][PRIMARY]["positive"]=False
        self.assertEqual(_decision(annual,{PRIMARY:p}),"安定性保留")

    def test_only_frozen_years_and_existing_annual_exact(self):
        requests=[]
        def load(y):
            requests.append(y)
            return archive(y)
        r=report(load)
        self.assertEqual(requests,[2021,2022,2022,2023])
        for y in YEARS:
            annual,daily,stats=_year(y,archive(y-1),archive(y))
            self.assertEqual(annual,prior_report(y,{y-1:archive(y-1),y:archive(y)})["annual"])
            self.assertEqual(stats,r["annual"][y])
        self.assertEqual(r["pooled"][PRIMARY]["races"],sum(r["annual"][y][PRIMARY]["races"] for y in YEARS))
        self.assertEqual(r["primary_screen"],"資料量保留")
        self.assertFalse(r["official_factor_weights_changed"])
        self.assertFalse(r["statistical_significance_test"])
        self.assertNotIn("synthetic-",str(r))
        self.assertIn("的中率ではありません",markdown(r))

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "optional parquet reader")
    def test_local_archives(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        with tempfile.TemporaryDirectory() as folder:
            for y in (2021,2022,2023):
                for name,rows in archive(y).items():
                    pq.write_table(pa.Table.from_pylist(rows),Path(folder)/f"{name}_{y}.parquet")
            self.assertEqual(local_report(folder),report(archive))


if __name__=="__main__":
    unittest.main()
