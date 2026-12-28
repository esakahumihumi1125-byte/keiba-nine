"""Synthetic tests for private prospective paddock-relative cohorts."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from test_owner_body_weight_study import example as body_example, rows, DAY, SECRET, BEFORE, AFTER
from owner_paddock_study import (issue_paddock_locks,verify_paddock_locks,
    issue_paddock_outcomes,verify_paddock_outcomes,FactorCaptureError)
from jrdb_prestart_body import audit_prestart_body


def example(day=DAY):
    p,e,b,d=body_example(day)
    for row,value in zip(b,("60.5",70,70.0,92)):
        row["paddock_index"]=value
    return p,e,b,d


class PaddockStudyTests(unittest.TestCase):
    def locks(self):
        return issue_paddock_locks(*example(),SECRET,BEFORE)

    def results(self):
        return issue_paddock_outcomes(self.locks(),rows(),SECRET,DAY,now=AFTER,source_read_count=1)

    def test_relative_ties_no_body_or_odds_dependency(self):
        data=example();p,e,b,d=data
        for row in b:
            row["horse_weight"]=None
            row["weight_cycling"]=None
        saved=deepcopy(data)
        locks=issue_paddock_locks(*data,SECRET,BEFORE)
        self.assertEqual(data,saved)
        s=verify_paddock_locks(locks,SECRET,DAY)[0]
        self.assertEqual(s["runners"],[[1,"lower"],[2,"middle"],[3,"middle"],[4,"upper"]])
        for flag in ("formalScoreReady","officialJraVerified","sourceTimestampVerified","actualPurchase"):
            self.assertFalse(s[flag])
        for raw in ("paddock_index","horse_weight","horse_id","NOT-RETAINED","odds"):
            self.assertNotIn(raw,json.dumps(locks))

    def test_hold_on_unknown_equal_late_or_conflicting_roster(self):
        for value in (None,"",0,"0","NaN","-1","A",True,"9999"):
            # Boolean can fail the conservative raw presence audit or the new parser,
            # but it must never become a research value.
            data=example();data[2][0]["paddock_index"]=value
            self.assertEqual(issue_paddock_locks(*data,SECRET,BEFORE),[])
        data=example()
        for row in data[2]:row["paddock_index"]=70
        self.assertEqual(issue_paddock_locks(*data,SECRET,BEFORE),[])
        for mutate in (lambda p,e,b,d:b.pop(),lambda p,e,b,d:b[0].update(horse_id="abc000000099"),
                       lambda p,e,b,d:e[0].update(withdrawn_flag="1")):
            data=example();mutate(*data)
            self.assertEqual(issue_paddock_locks(*data,SECRET,BEFORE),[])
        self.assertEqual(issue_paddock_locks(*example(),SECRET,AFTER),[])
        # All ties, including when the tied value crosses a nominal third,
        # remain in one interval, never force a tie-break by horse number.
        data=example()
        data[2][0]["paddock_index"]=70
        s=verify_paddock_locks(issue_paddock_locks(*data,SECRET,BEFORE),SECRET,DAY)[0]
        self.assertEqual(len({r[1] for r in s["runners"][:3]}),1)

    def test_shared_complete_outcome_and_tamper(self):
        locks=self.locks();result=self.results()
        self.assertEqual(result["additionalProviderReads"],0)
        s=verify_paddock_outcomes(result["receipts"],locks,SECRET,DAY)[0]
        self.assertEqual(s["counts"],[[1,0,1,1],[2,0,0,1],[1,1,1,1]])
        self.assertNotIn("runners",s)
        for bad in (rows()[:3],rows()+[rows()[0]],rows()[:3]+[{**rows()[3],"order_of_finish":"3"}]):
            self.assertEqual(issue_paddock_outcomes(locks,bad,SECRET,DAY,now=AFTER,source_read_count=1)["pendingRaceCount"],1)
        self.assertEqual(issue_paddock_outcomes(locks,[],SECRET,DAY,now=BEFORE,source_read_count=0)["pendingRaceCount"],1)
        wrong=deepcopy(locks);wrong[0]["snapshot"]["runners"][0][1]="upper"
        with self.assertRaises(FactorCaptureError):verify_paddock_locks(wrong,SECRET,DAY)
        wrong=deepcopy(result["receipts"]);wrong[0]["snapshot"]["observedAt"]="2099-01-01T14:00:00+09:00"
        with self.assertRaises(FactorCaptureError):verify_paddock_outcomes(wrong,locks,SECRET,DAY)

    @unittest.skipUnless(shutil.which("node"),"Node required for browser storage regression")
    def test_browser_first_write_preserves_other_keys(self):
        forecast=(ROOT/"scripts/owner_auto_forecast_ui.py").read_text()
        review=(ROOT/"scripts/owner_100yen_review_ui.py").read_text()
        capture=forecast[forecast.index("const PADDOCK_LOCK_KEY="):forecast.index("const BODY_LOCK_KEY=")]
        outcome=review[review.index("const PADDOCK_RESULT_KEY="):review.index("const BODY_LOCK_KEY=")]
        p,e,b,d=example();audit=audit_prestart_body(p,e,b,d);locks=self.locks()
        audit.update(paddockStudyReceipts=locks,paddockStudyReceiptCount=1)
        fixture=json.dumps({"audit":audit,"locks":locks,"result":self.results(),"day":DAY},ensure_ascii=False)
        script="""
const assert=require('node:assert/strict'), storage=new Map([['old-record','preserve']]), nodes=new Map();
const localStorage={getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)};
function el(){return {textContent:'',append(){},replaceChildren(){}}}
const $=k=>{if(!nodes.has(k))nodes.set(k,el());return nodes.get(k);};
""" + capture + outcome + "\nconst f="+fixture+";\n" + """
savePaddockLocks(f.audit,f.day);
assert.equal(paddockLockIndex().size,1);
const original=localStorage.getItem(PADDOCK_LOCK_KEY);
const changed=JSON.parse(JSON.stringify(f.audit));changed.paddockStudyReceipts[0].signature='a'.repeat(64);
savePaddockLocks(changed,f.day);assert.equal(localStorage.getItem(PADDOCK_LOCK_KEY),original);
savePaddockOutcomes(f.result,f.locks,f.day);
assert.equal(paddockOutcomeIndex(paddockLockIndex()).size,1);
assert.equal(paddockCohortGroups([...paddockOutcomeIndex(paddockLockIndex()).values()])[0].counts[2][1],1);
assert.match($('paddockStudyStatus').textContent,/照合 1R/);
const fixed=localStorage.getItem(PADDOCK_RESULT_KEY);
savePaddockOutcomes(f.result,f.locks,f.day);assert.equal(localStorage.getItem(PADDOCK_RESULT_KEY),fixed);
assert.equal(storage.get('old-record'),'preserve');assert.equal(storage.size,3);
"""
        run=subprocess.run(["node","-e",script],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr)


if __name__=="__main__":
    unittest.main()
