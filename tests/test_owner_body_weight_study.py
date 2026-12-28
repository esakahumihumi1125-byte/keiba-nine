"""Synthetic prospective body-weight and delta studies."""
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from owner_body_weight_study import (issue_body_locks,verify_body_locks,issue_body_outcomes,
                                    verify_body_outcomes,FactorCaptureError)
from jrdb_prestart_body import audit_prestart_body

DAY="20990101"
KEY="0599ab01"
SECRET="synthetic-body-key-for-testing-only"
BEFORE=datetime.fromisoformat("2099-01-01T09:00:00+09:00")
AFTER=datetime.fromisoformat("2099-01-01T13:00:00+09:00")


def example(day=DAY):
    p=[{"racekey":KEY,"racedate":day,"track":"東京","race":1,"headcount":4,
        "surface":"芝","turn":"左","distance_m":1600,"post_time":"12:00"}]
    e=[{"racekey":KEY,"racedate":day,"horse_number":f"{n:02d}",
        "withdrawn_flag":"0","horse_id":f"abc{n:09d}"} for n in range(1,5)]
    b=[{**entry,"horse_weight":w,"weight_cycling":d,"paddock_index":"PRIVATE",
        "win_odds":"NOT-RETAINED"} for entry,(w,d) in zip(e,((390,-10),(448,0),(478,None),(502,10)))]
    return p,e,b,day


def rows(day=DAY):
    return [{"racekey":KEY,"racedate":day,"horse_number":f"{n:02d}",
             "order_of_finish":str(place)} for place,n in enumerate((4,1,3,2),1)]


class BodyStudyTests(unittest.TestCase):
    def locks(self):
        return issue_body_locks(*example(),SECRET,BEFORE)

    def results(self):
        return issue_body_outcomes(self.locks(),rows(),SECRET,DAY,now=AFTER,source_read_count=1)

    def test_neutral_bands_null_is_not_zero(self):
        data=example(); saved=deepcopy(data)
        records=issue_body_locks(*data,SECRET,BEFORE)
        self.assertEqual(data,saved)
        snap=verify_body_locks(records,SECRET,DAY)[0]
        self.assertEqual(snap["runners"],[[1,"under400","minus10plus"],[2,"400to449","near_zero"],
                          [3,"450to499","unknown"],[4,"500plus","plus10plus"]])
        for secret in ("horse_weight","weight_cycling","horse_id","abc000000001","PRIVATE","NOT-RETAINED"):
            self.assertNotIn(secret,json.dumps(records))
        for flag in ("formalScoreReady","officialJraVerified","sourceTimestampVerified","actualPurchase"):
            self.assertFalse(snap[flag])

    def test_missing_or_inconsistent_sources_and_late_hold(self):
        for mutate in (
            lambda p,e,b,d:b[0].update(horse_weight=0),
            lambda p,e,b,d:b[0].update(horse_id="abc000000099"),
            lambda p,e,b,d:e[0].update(withdrawn_flag="1"),
            lambda p,e,b,d:b.pop(),
            lambda p,e,b,d:[x.update(weight_cycling=None) for x in b],
            lambda p,e,b,d:p[0].update(post_time=""),
        ):
            data=example();mutate(*data)
            self.assertEqual(issue_body_locks(*data,SECRET,BEFORE),[])
        self.assertEqual(issue_body_locks(*example(),SECRET,AFTER),[])
        self.assertEqual(issue_body_locks(*example(),SECRET,datetime.fromisoformat("2098-12-31T09:00:00+09:00")),[])

    def test_counts_and_incomplete_result(self):
        locks=self.locks();result=self.results()
        self.assertEqual(result["additionalProviderReads"],0)
        snap=verify_body_outcomes(result["receipts"],locks,SECRET,DAY)[0]
        self.assertEqual(snap["bodyCounts"],[[1,0,1,1],[1,0,0,0],[1,0,0,1],[1,1,1,1]])
        self.assertEqual(snap["changeCounts"],[[1,0,1,1],[0,0,0,0],[1,0,0,0],[0,0,0,0],[1,1,1,1],[1,0,0,1]])
        self.assertNotIn("runners",snap)
        for bad in (rows()[:3],rows()+[rows()[0]],rows()[:3]+[{**rows()[3],"order_of_finish":"3"}]):
            self.assertEqual(issue_body_outcomes(locks,bad,SECRET,DAY,now=AFTER,source_read_count=1)["pendingRaceCount"],1)
        self.assertEqual(issue_body_outcomes(locks,[],SECRET,DAY,now=BEFORE,source_read_count=0)["pendingRaceCount"],1)
        bad=deepcopy(locks);bad[0]["snapshot"]["runners"][0][1]="500plus"
        with self.assertRaises(FactorCaptureError):
            verify_body_locks(bad,SECRET,DAY)
        bad=deepcopy(result["receipts"]);bad[0]["snapshot"]["observedAt"]="2099-01-01T14:00:00+09:00"
        with self.assertRaises(FactorCaptureError):
            verify_body_outcomes(bad,locks,SECRET,DAY)

    @unittest.skipUnless(shutil.which("node"),"Node required for browser storage regression")
    def test_browser_first_record_and_result_retained(self):
        forecast=(ROOT/"scripts/owner_auto_forecast_ui.py").read_text()
        review=(ROOT/"scripts/owner_100yen_review_ui.py").read_text()
        capture=forecast[forecast.index("const BODY_LOCK_KEY="):forecast.index("const DRAW_LOCK_KEY=")]
        outcome=review[review.index("const BODY_RESULT_KEY="):review.index("const DRAW_LOCK_KEY=")]
        p,e,b,d=example();audit=audit_prestart_body(p,e,b,d);locks=self.locks()
        audit.update(bodyStudyReceipts=locks,bodyStudyReceiptCount=1)
        fixture=json.dumps({"audit":audit,"locks":locks,"result":self.results(),"day":DAY},ensure_ascii=False)
        script="""
const assert=require('node:assert/strict'), storage=new Map(), nodes=new Map();
const localStorage={getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)};
function el(){return {textContent:'',append(){},replaceChildren(){}}}
const $=k=>{if(!nodes.has(k))nodes.set(k,el());return nodes.get(k);};
""" + capture + outcome + "\nconst f="+fixture+";\n" + """
saveBodyLocks(f.audit,f.day);
assert.equal(bodyLockIndex().size,1);
const original=localStorage.getItem(BODY_LOCK_KEY);
const changed=JSON.parse(JSON.stringify(f.audit));changed.bodyStudyReceipts[0].signature='a'.repeat(64);
saveBodyLocks(changed,f.day);assert.equal(localStorage.getItem(BODY_LOCK_KEY),original);
saveBodyOutcomes(f.result,f.locks,f.day);
assert.equal(bodyOutcomeIndex(bodyLockIndex()).size,1);
assert.equal(bodyCohortGroups([...bodyOutcomeIndex(bodyLockIndex()).values()])[0].changeCounts[5][0],1);
assert.match($('bodyStudyStatus').textContent,/照合 1R/);
const fixed=localStorage.getItem(BODY_RESULT_KEY);
saveBodyOutcomes(f.result,f.locks,f.day);assert.equal(localStorage.getItem(BODY_RESULT_KEY),fixed);
assert.equal(storage.size,2);
"""
        run=subprocess.run(["node","-e",script],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr)


if __name__=="__main__":
    unittest.main()
