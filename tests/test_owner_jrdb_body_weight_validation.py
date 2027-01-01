"""Synthetic-only coverage, chronology, and archive reader tests."""
from datetime import date,timedelta
from fractions import Fraction as F
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_jrdb_body_weight_validation import (
    _weight,_key,_pair,_new,_record,_summary,_assemble,report,local_report,markdown,
)
from test_owner_jrdb_draw_weight_validation import archive as draw_archive


def archive(y):
    rows=draw_archive(y)
    for entry in rows["dky"]:
        entry["lastrace_resultkey1"]=None
    for late in rows["dpd"]:
        late["horse_weight"]=480
    return rows


class BodyWeightTests(unittest.TestCase):
    def test_weight_sanity_and_no_imputation(self):
        for x in (None,True,0,199,801,"NaN","missing"):
            self.assertIsNone(_weight({"horse_weight":x}))
        self.assertEqual(_weight({"horse_weight":"480"}),480)
        self.assertIsNone(_weight({}))

    def test_change_threshold_rest_and_reference(self):
        today=date(2024,2,1)
        course=("05","1",1400)
        previous=(today-timedelta(days=30),course,F(1,2),None,None,F(500))
        for w,category in ((490,-1),(491,0),(500,0),(509,0),(510,1)):
            k,state=_key("20240201",today,course,{},F(w),[previous])
            self.assertEqual(k,("1",1,category))
            self.assertEqual(state,"absent")
        ref={"lastrace_resultkey1":"1234567820240102"}
        self.assertEqual(_key("20240201",today,course,ref,F(500),[previous])[1],"agrees")
        ref["lastrace_resultkey1"]="1234567820240103"
        self.assertEqual(_key("20240201",today,course,ref,F(500),[previous]),(None,"reference_conflict"))
        for days,rest_band in ((28,0),(29,1),(90,1),(91,2),(365,2)):
            p=(today-timedelta(days=days),*previous[1:])
            self.assertEqual(_key("20240201",today,course,{},F(500),[p])[0][1],rest_band)
        for days in (0,366,-1):
            p=(today-timedelta(days=days),*previous[1:])
            self.assertEqual(_key("20240201",today,course,{},F(500),[p]),(None,"missing"))
        older=(today-timedelta(days=60),*previous[1:])
        latest_missing=(*previous[:5],None)
        self.assertEqual(_key("20240201",today,course,{},F(500),[older,latest_missing]),(None,"missing"))

    def test_fixed_coefficient_and_full_field_gate(self):
        self.assertEqual(_pair(F(1,2),F(1,4)),(F(1,2),F(21,40)))
        self.assertEqual(_pair(F(1,2),None),(F(1,2),None))
        self.assertEqual(_pair(None,F(1,4)),(None,None))
        b=_new()
        rows=[(_pair(F(1,2),F(n,10)),n,"agrees",True) for n in range(1,5)]
        _record(b,rows,4)
        _record(b,rows[:3],4)
        _record(b,rows[:3]+[(_pair(F(1,2),None),4,"reference_conflict",False)],4)
        r=_summary(b)
        self.assertEqual(r["compared"],1)
        self.assertEqual(r["baseline_ready"],2)
        self.assertEqual(r["weight_pair_ready"],1)
        self.assertEqual(r["reference_conflict_horses"],1)
        self.assertEqual(_assemble({2022:{1:b}})["screen"],"資料量保留")

    def test_replay_and_actual_previous_not_claimed(self):
        r=report(archive)
        self.assertEqual(r["annual"][2022]["compared"],1)
        self.assertEqual(r["annual"][2023]["compared"],0)
        self.assertEqual(r["annual"][2022]["reference_absent_horses"],4)
        self.assertNotIn("synthetic-draw",str(r))
        self.assertFalse(r["actual_previous_race_verified"])
        self.assertFalse(r["official_factor_weights_changed"])
        self.assertIn("正式1点",markdown(r))

    def test_missing_and_mismatched_late_records_hold(self):
        def load(y):
            r=archive(y)
            if y==2022:
                r["dpd"][0]["horse_id"]="wrong-synthetic-horse"
            return r
        r=report(load)
        self.assertEqual(r["annual"][2022]["compared"],0)
        self.assertEqual(r["annual"][2022]["weight_pair_ready"],0)
        def no_late(y):
            r=archive(y)
            del r["dpd"]
            return r
        self.assertEqual(report(no_late)["pooled"]["compared"],0)

    def test_later_year_cannot_change_earlier_comparison(self):
        first=report(archive)["annual"][2022]
        def changed(y):
            r=archive(y)
            if y>2022:
                for row in r["dpd"]:
                    row["horse_weight"]=640
            return r
        self.assertEqual(report(changed)["annual"][2022],first)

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
