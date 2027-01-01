from datetime import date,datetime
from fractions import Fraction as F
from pathlib import Path
import copy
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import owner_jrdb_opponent_auto as a
from owner_jrdb_prospective import Study,metrics,rank_values,JST
from owner_jrdb_bulk_audit import PAYOUT,REFUND

DAY=date(2027,1,5)
NOW=datetime(2027,1,5,8,tzinfo=JST)
AFTER=datetime(2027,1,5,15,tzinfo=JST)
KEY="05270101"
def fixture(day=DAY):
    identity={"racedate":day.strftime("%Y%m%d"),"racekey":f"05{day.year%100:02d}0101"}
    program=[{**identity,"headcount":4,"post_time":"1000"}]
    entries=[{**identity,"horse_number":n,"horse_id":f"sensitive-test-horse-{n}","withdrawn_flag":"0"} for n in range(1,5)]
    races=[{"race_key":identity["racekey"],"declared_horses":4,"evaluated_horses":4,
            "full_field":True,"status":"research_full_field",
            "runners":[{"horse_number":n,"baseline_rank_range":[n,n],
                        "candidate_rank_range":[5-n,5-n]} for n in range(1,5)]}]
    report={"schema":"arc-owner-opponent-shadow-v1","target_date":str(day),"coefficient":0.5,
            "lookback_days":365,"minimum_history":2,"minimum_corrected_history":2,
            "prior_only":True,"research_only":True,"automatic_local_reference":True,
            "history_through":str(day.replace(day=day.day-1)),"orphan_entry_races":0,
            "full_field_races":1,"races":races}
    payout={**identity,**dict.fromkeys(PAYOUT+REFUND),"trifecta_number_1":"040302","trifecta_payoff_1":100}
    sources={"dra":program,"dky":entries,"dse":[{**e,"order_of_finish":5-e["horse_number"],"trouble_classification":"0"} for e in entries],"dhj":[payout]}
    return program,entries,report,sources

class ProspectiveTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.study=Study(self.root,b"k"*32,a.atomic_write)
    def capture(self):
        p,e,r,s=fixture()
        result=self.study.capture(DAY,p,e,a.json_bytes(r),NOW)
        self.assertEqual(result,1)
        return p,e,r,s
    def test_capture_compare_first_write_and_aggregate(self):
        p,e,r,s=self.capture()
        lock=self.root/"locks"/"2027-01-05.json"
        before=lock.read_bytes()
        self.assertNotIn(b"sensitive-test-horse",before)
        self.assertEqual(self.study.capture(DAY,p,e,a.json_bytes(r),NOW),0)
        self.assertEqual(lock.read_bytes(),before)
        self.assertEqual(self.study.compare(2027,s,NOW),0)
        self.assertEqual(self.study.summary()["pending"],1)
        self.assertEqual(self.study.compare(2027,s,AFTER),1)
        self.assertEqual(self.study.compare(2027,s,AFTER),0)
        result=self.study.summary()
        self.assertEqual((result["locked"],result["compared"],result["pending"]),(1,1,0))
        self.assertEqual(result["metrics"],[[0,0,200/3,0],[100,100,100,100]])
        self.assertNotIn("sensitive-test",str(result))
    def test_reject_poststart_and_pre2027(self):
        p,e,r,s=fixture()
        with self.assertRaises(ValueError):
            self.study.capture(DAY,p,e,a.json_bytes(r),AFTER)
        old=date(2026,1,5)
        p,e,r,s=fixture(old)
        self.assertEqual(self.study.capture(old,p,e,a.json_bytes(r),NOW.replace(year=2026)),0)
        self.assertEqual(self.study.summary()["locked"],0)
    def test_missing_refund_roster_replacement_stays_pending(self):
        _,_,_,s=self.capture()
        for mod in ("dse","dhj","roster"):
            changed=copy.deepcopy(s)
            if mod=="roster":
                changed["dky"][0]["horse_id"]="replacement"
                changed["dse"][0]["horse_id"]="replacement"
            else:
                changed[mod].pop()
            self.assertEqual(self.study.compare(2027,changed,AFTER),0)
        self.assertEqual(self.study.summary()["pending"],1)
    def test_invalid_ties_and_hmac(self):
        p,e,r,s=fixture()
        r["races"][0]["runners"][0]["baseline_rank_range"]=[1,2]
        with self.assertRaises(ValueError):
            self.study.capture(DAY,p,e,a.json_bytes(r),NOW)
        self.capture()
        path=self.root/"locks"/"2027-01-05.json"
        raw=json.loads(path.read_text())
        raw["payload"]["programme_races"]=100
        path.write_text(json.dumps(raw))
        with self.assertRaises(ValueError):self.study.summary()
    def test_tie_expectation(self):
        self.assertEqual(metrics({i:-1 for i in range(1,5)},{i:i for i in range(1,5)}),(F(1,4),F(3,4),F(3,4),F(1,4)))
    def test_existing_json_never_backfilled(self):
        p,e,r,s=fixture()
        dest=a.output_path(self.root,DAY)
        dest.write_text("original")
        class NoCall:
            def fetch(self,*args):raise AssertionError("unexpected API")
        a.process(NoCall(),self.root,self.root,self.root/"cache",NOW,clock=lambda:NOW,study=self.study)
        self.assertEqual(dest.read_text(),"original")
        self.assertEqual(self.study.summary()["locked"],0)
    def test_existing_api_pass_reuses_history(self):
        p,e,r,s=fixture()
        for source in a.REQUIRED_LOCAL:(self.root/f"{source}_2026.parquet").touch()
        api_calls=[]
        class API:
            def fetch(self,ep,start,end=None):
                api_calls.append(ep)
                return p if ep=="tra" else e if ep=="tky" else []
        with patch.object(a,"archive_sources",return_value={}),patch.object(a,"build_report",return_value=a.json_bytes(r)),patch.object(a,"current_history",return_value={k:[] for k in a.REQUIRED_LOCAL}):
            a.process(API(),self.root,self.root,self.root/"cache",NOW,clock=lambda:NOW,study=self.study)
        self.assertEqual(api_calls,["tra","tky"])
        self.assertEqual(self.study.summary()["locked"],1)
if __name__=="__main__":unittest.main()
