"""Synthetic prospective staff-code capture and result provenance checks."""
from copy import deepcopy
import json
import subprocess
import unittest
from test_owner_pedigree_capture import example as pedigree_example
from test_owner_draw_weight_study import rows as draw_rows, DAY, SECRET, BEFORE, AFTER
from owner_staff_capture import (
    issue_staff_locks, verify_staff_locks, issue_staff_outcomes,
    verify_staff_outcomes, FactorCaptureError,
)


def example(day=DAY):
    p, entries, report = pedigree_example(day)
    for i,e in enumerate(entries,1):
        e.update(jockey_cd=f"{61000+i:05d}",trainer_cd="62001" if i<=2 else "62002",
                 jockey_name="Private synthetic jockey",trainer_name="Private synthetic trainer")
    return p,entries,report


def rows(day=DAY):
    _,entries,_=example(day)
    result=draw_rows(day)
    by={e["horse_number"]:e for e in entries}
    for r in result:
        r.update({k:by[r["horse_number"]][k] for k in ("horse_id","jockey_cd","trainer_cd")})
    return result


class StaffCaptureTests(unittest.TestCase):
    def locks(self):
        return issue_staff_locks(*example(),SECRET,BEFORE)

    def outcomes(self,locks=None,results=None):
        return issue_staff_outcomes(locks or self.locks(),rows() if results is None else results,
                                    SECRET,DAY,now=AFTER,source_read_count=1)

    def test_anonymous_key_separation_and_no_raw_fields(self):
        data=example();original=deepcopy(data)
        locks=issue_staff_locks(*data,SECRET,BEFORE)
        self.assertEqual(data,original)
        self.assertEqual(len(locks),1)
        self.assertEqual(locks,self.locks())
        s=verify_staff_locks(locks,SECRET,DAY)[0]
        self.assertEqual(len({r[2] for r in s["runners"]}),4)
        self.assertEqual(s["runners"][0][3],s["runners"][1][3])
        self.assertFalse(s["staffIdentityOfficiallyVerified"])
        self.assertFalse(s["formalScoreReady"])
        other=issue_staff_locks(*data,SECRET+"other",BEFORE)[0]["snapshot"]
        self.assertNotEqual(s["keyTag"],other["keyTag"])
        self.assertNotEqual(s["runners"][0][1],other["runners"][0][1])
        # Cross-purpose domain separation from bloodline receipts.
        from owner_pedigree_capture import issue_pedigree_locks
        ped=issue_pedigree_locks(*data,SECRET,BEFORE)[0]["snapshot"]
        self.assertNotEqual(ped["runners"][0][1],s["runners"][0][1])
        serial=json.dumps(locks)
        for e in data[1]:
            for k in ("horse_id","jockey_name","trainer_name"):
                self.assertNotIn(e[k],serial)
        # Codes are not fields/values in serialized JSON (a short digit
        # sequence can occur incidentally inside an unrelated HMAC).
        self.assertNotIn("jockey_cd",serial);self.assertNotIn("trainer_cd",serial)

    def test_missing_duplicate_and_late_locks(self):
        for field,bad in (("jockey_cd",""),("trainer_cd","00000"),("jockey_cd","9999"),
                          ("horse_id",None),("jockey_cd","61002")):
            data=example();data[1][0][field]=bad
            self.assertEqual(issue_staff_locks(*data,SECRET,BEFORE),[])
        self.assertEqual(issue_staff_locks(*example(),SECRET,AFTER),[])

    def test_results_match_missing_and_mismatch_separate(self):
        locks=self.locks();p=locks[0]["snapshot"]
        report=self.outcomes(locks)
        self.assertEqual(report["observedRaceCount"],1)
        self.assertEqual(report["additionalProviderReads"],0)
        s=verify_staff_outcomes(report["receipts"],locks,SECRET,DAY)[0]
        self.assertEqual(s["assignmentStatus"],"provider_fields_match")
        self.assertEqual(dict((c[0],c[1:]) for c in s["trainerCounts"])[p["runners"][0][3]],[2,0,1])
        self.assertNotIn("order_of_finish",json.dumps(s))
        self.assertNotIn("runners",s)
        ref=self.outcomes(locks,draw_rows())["receipts"][0]["snapshot"]
        self.assertEqual(ref["assignmentStatus"],"entry_only")
        partial=rows();partial[0].pop("jockey_cd")
        self.assertEqual(self.outcomes(locks,partial)["receipts"][0]["snapshot"]["assignmentStatus"],"entry_only")
        for field,bad in (("jockey_cd","99999"),("trainer_cd","99999"),("horse_id","abc999999999"),("trainer_cd","00000")):
            mismatch=rows();mismatch[0][field]=bad
            self.assertEqual(self.outcomes(locks,mismatch)["observedRaceCount"],0)
        self.assertEqual(self.outcomes(locks,rows()[:-1])["observedRaceCount"],0)
        tampered=deepcopy(report["receipts"]);tampered[0]["snapshot"]["assignmentStatus"]="entry_only"
        with self.assertRaises(FactorCaptureError):
            verify_staff_outcomes(tampered,locks,SECRET,DAY)
        tampered=deepcopy(locks);tampered[0]["snapshot"]["runners"][0][1]="b"*32
        with self.assertRaises(FactorCaptureError):
            verify_staff_locks(tampered,SECRET,DAY)

    def test_browser_contract(self):
        from owner_auto_forecast_ui import JS as forecast
        from owner_100yen_review_ui import JS as review
        f=forecast[forecast.index("const STAFF_COHORT_LOCK_KEY="):forecast.index("const PEDIGREE_LOCK_KEY=")]
        r=review[review.index("const STAFF_COHORT_LOCK_KEY="):review.index("const PEDIGREE_LOCK_KEY=")]
        self.assertEqual(f.split("function showStaffCohortLocks")[0],r.split("function showStaffCohortOutcomes")[0])
        locks=self.locks();report=self.outcomes(locks)
        payload=example()[2];payload.update(staffStudyReceipts=locks,staffStudyReceiptCount=1)
        harness='''const assert=require("node:assert/strict"),saved=new Map();
const localStorage={getItem:k=>saved.get(k)||null,setItem:(k,v)=>saved.set(k,v)};
const stub={textContent:"",append(){},replaceChildren(){}};
const $=()=>stub,document={createElement:()=>({...stub})},el=()=>({...stub});
'''
        script=harness+f+r[r.index("function showStaffCohortOutcomes"):]+"\nconst payload="+json.dumps(payload,ensure_ascii=False)+";\nconst report="+json.dumps(report,ensure_ascii=False)+''';
saveStaffCohortLocks(payload,payload.date);
const first=saved.get(STAFF_COHORT_LOCK_KEY);
saveStaffCohortLocks(payload,payload.date);assert.equal(saved.get(STAFF_COHORT_LOCK_KEY),first);
saveStaffCohortOutcomes(report,payload.staffStudyReceipts,payload.date);
const stored=staffCohortLockIndex(),past=staffCohortPast(stored,staffCohortOutcomeIndex(stored));
assert.equal(past.length,1);assert.equal(staffCohortCoverage(past)[0].total,4);
const p=past[0].lock,target={...p,date:"20990102",capturedAt:"2099-01-02T09:00:00+09:00"};
const other=[1,"e".repeat(32),p.runners[0][2],p.runners[0][3]];
assert.equal(staffCohortEvidence(target,other,2,past).n,1);
assert.equal(staffCohortEvidence(target,p.runners[0],2,past).n,0);
assert.equal(staffCohortEvidence({...target,capturedAt:p.capturedAt},other,2,past).n,0);
assert.equal(staffCohortEvidence({...target,date:p.date},other,2,past).n,0);
const uncertain=[{lock:p,outcome:{...past[0].outcome,assignmentStatus:"entry_only"}}];
assert.equal(staffCohortEvidence(target,other,2,uncertain).n,0);
assert.equal(staffCohortEvidence(target,other,2,uncertain).entryOnly,1);
assert.equal(staffCohortCoverage(uncertain)[0].total,0);
const bad=JSON.parse(JSON.stringify(report));bad.receipts[0].snapshot.jockeyCounts[0][1]++;
assert.throws(()=>saveStaffCohortOutcomes(bad,payload.staffStudyReceipts,payload.date));
assert.equal(staffCohortOutcomeIndex(stored).size,1);
'''
        subprocess.run(["node","-"],input=script,text=True,check=True,capture_output=True)


if __name__=="__main__":
    unittest.main()
