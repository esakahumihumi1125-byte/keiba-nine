"""Synthetic prior-date buckets, aggregate finish counts and browser retention."""
from copy import deepcopy
from datetime import datetime, timedelta
import json
import subprocess
import unittest
from test_owner_draw_weight_study import example as draw_example, rows, DAY, SECRET, BEFORE, AFTER
from owner_rotation_study import (
    issue_rotation_locks, verify_rotation_locks, issue_rotation_outcomes,
    verify_rotation_outcomes, FactorCaptureError, _bucket,
)
from jrdb_coverage import CoverageError


def example(day=DAY):
    p, entries, report=draw_example(day)
    target=datetime.strptime(day,"%Y%m%d").date()
    previous=[]
    for i,e in enumerate(entries,1):
        e["horse_id"]=f"abc{i:09d}"
        row={k:e[k] for k in ("racekey","racedate","horse_number","horse_id")}
        row["race_back_1_racedate"]=(target-timedelta(days=(13,14,56)[i-1])).strftime("%Y%m%d") if i<4 else "00000000"
        previous.append(row)
    report["raceContext"]={"version":"race-context-1","date":day,"conditionProviderFetchStatus":"received",
        "races":[{"track":"東京","race":1,"surface":"芝","conditionSnapshotPresent":True,
                  "goingAvailable":True,"conditionUpdateRecorded":True,"conditionUpdateCutoffStatus":"before_or_at_cutoff","going":"良"}]}
    return p,entries,previous,report


class RotationCaptureTests(unittest.TestCase):
    def locks(self):
        return issue_rotation_locks(*example(),SECRET,BEFORE)

    def outcomes(self,locks=None,results=None):
        return issue_rotation_outcomes(locks or self.locks(),rows() if results is None else results,
                                       SECRET,DAY,now=AFTER,source_read_count=1)

    def test_boundary_and_unknown(self):
        target=datetime.strptime(DAY,"%Y%m%d").date()
        for days,bucket in [(1,"under14Days"),(13,"under14Days"),(14,"days14to55"),(55,"days14to55"),(56,"days56plus"),(100,"days56plus")]:
            self.assertEqual(_bucket({"race_back_1_racedate":(target-timedelta(days=days)).strftime("%Y%m%d")},DAY),bucket)
        for first in ("",None,"00000000","  "):
            self.assertEqual(_bucket({"race_back_1_racedate":first,"race_back_2_racedate":"20981201"},DAY),"unknown")
        self.assertEqual(_bucket(None,DAY),"unknown")

    def test_capture_no_id_or_raw_date_and_strict_roster(self):
        data=example();original=deepcopy(data)
        locks=issue_rotation_locks(*data,SECRET,BEFORE)
        self.assertEqual(data,original);self.assertEqual(len(locks),1)
        s=verify_rotation_locks(locks,SECRET,DAY)[0]
        self.assertEqual(s["runners"],[[1,"under14Days"],[2,"days14to55"],[3,"days56plus"],[4,"unknown"]])
        self.assertFalse(s["formalScoreReady"]);self.assertEqual(s["going"],"良")
        raw=json.dumps(locks)
        for e in data[2][:3]:
            self.assertNotIn(e["race_back_1_racedate"],raw)
            self.assertNotIn(e["horse_id"],raw)
        self.assertEqual(issue_rotation_locks(*example(),SECRET,AFTER),[])
        data=example();data[2][0]["horse_id"]=data[1][1]["horse_id"]
        with self.assertRaises(CoverageError):issue_rotation_locks(*data,SECRET,BEFORE)
        data=example();data[2][0]["race_back_2_racedate"]="20981230"
        self.assertEqual(issue_rotation_locks(*data,SECRET,BEFORE),[])
        data=example();data[2][0]["race_back_1_racedate"]="20990102"
        with self.assertRaises(CoverageError):issue_rotation_locks(*data,SECRET,BEFORE)

    def test_outcome_aggregate_missing_and_signature(self):
        locks=self.locks();report=self.outcomes(locks)
        self.assertEqual(report["observedRaceCount"],1)
        self.assertEqual(report["additionalProviderReads"],0)
        s=verify_rotation_outcomes(report["receipts"],locks,SECRET,DAY)[0]
        self.assertEqual(s["counts"],[[1,0,1,1],[1,0,0,0],[1,0,0,1],[1,1,1,1]])
        self.assertNotIn("runners",s);self.assertNotIn("order_of_finish",json.dumps(s))
        self.assertEqual(self.outcomes(locks,rows()[:-1])["observedRaceCount"],0)
        bad=deepcopy(report["receipts"]);bad[0]["snapshot"]["counts"][0][1]=1
        with self.assertRaises(FactorCaptureError):verify_rotation_outcomes(bad,locks,SECRET,DAY)
        bad=deepcopy(locks);bad[0]["snapshot"]["runners"][0][1]="days56plus"
        with self.assertRaises(FactorCaptureError):verify_rotation_locks(bad,SECRET,DAY)

    def test_browser_contract(self):
        from owner_auto_forecast_ui import JS as forecast
        from owner_100yen_review_ui import JS as review
        f=forecast[forecast.index("const ROTATION_LOCK_KEY="):forecast.index("const STAFF_COHORT_LOCK_KEY=")]
        r=review[review.index("const ROTATION_LOCK_KEY="):review.index("const STAFF_COHORT_LOCK_KEY=")]
        self.assertEqual(f.split("function showRotationCohortLocks")[0],r.split("function showRotationCohortOutcomes")[0])
        locks=self.locks();report=self.outcomes(locks)
        payload=example()[3];payload.update(rotationStudyReceipts=locks,rotationStudyReceiptCount=1)
        harness='''const assert=require("node:assert/strict"),saved=new Map();
const localStorage={getItem:k=>saved.get(k)||null,setItem:(k,v)=>saved.set(k,v)};
const stub={textContent:"",append(){},replaceChildren(){}};
const $=()=>stub,document={createElement:()=>({...stub})},el=()=>({...stub});
'''
        script=harness+f+r[r.index("function showRotationCohortOutcomes"):]+"\nconst payload="+json.dumps(payload,ensure_ascii=False)+";\nconst report="+json.dumps(report,ensure_ascii=False)+''';
saveRotationCohortLocks(payload,payload.date);
const first=saved.get(ROTATION_LOCK_KEY);
saveRotationCohortLocks(payload,payload.date);assert.equal(saved.get(ROTATION_LOCK_KEY),first);
saveRotationCohortOutcomes(report,payload.rotationStudyReceipts,payload.date);
const stored=rotationCohortLockIndex(),past=rotationCohortPast(stored,rotationCohortOutcomeIndex(stored));
assert.equal(past.length,1);
const p=past[0].lock,target={...p,date:"20990102",capturedAt:"2099-01-02T09:00:00+09:00"};
assert.equal(rotationCohortPrior(target,past).length,1);
assert.equal(rotationCohortPrior({...target,capturedAt:p.capturedAt},past).length,0);
assert.equal(rotationCohortPrior({...target,date:p.date},past).length,0);
assert.equal(rotationCohortPrior({...target,going:"未確認"},past).length,0);
assert.equal(rotationCohortPrior({...target,turn:"右"},past).length,0);
const stats=rotationCohortStats(past);assert.equal(stats[0].expectedTop3,0.75);
assert.equal(stats[0].q,1);assert.equal(stats[3].w,1);
assert(!rotationCohortText(0,stats[0],true).includes("%"));
assert(!rotationCohortText(3,{n:100,races:50,w:50,p:50,q:50,expectedTop3:90},true).includes("%"));
const rich={races:10,n:30,w:3,p:6,q:9,expectedTop3:7.5};
assert(rotationCohortText(0,rich,true).includes("25.0%"));
const bad=JSON.parse(JSON.stringify(report));bad.receipts[0].snapshot.counts[0][0]++;
assert.throws(()=>saveRotationCohortOutcomes(bad,payload.rotationStudyReceipts,payload.date));
assert.equal(rotationCohortOutcomeIndex(stored).size,1);
'''
        subprocess.run(["node","-"],input=script,text=True,check=True,capture_output=True)


if __name__=="__main__":
    unittest.main()
