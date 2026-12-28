"""Synthetic unit and browser contract tests for anonymous lineage counts."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import unittest
from test_owner_draw_weight_study import example as draw_example, rows, DAY, SECRET, BEFORE, AFTER
from owner_pedigree_capture import (
    issue_pedigree_locks, verify_pedigree_locks, issue_pedigree_outcomes,
    verify_pedigree_outcomes, FactorCaptureError,
)


def example(day=DAY):
    p, entries, report = draw_example(day)
    for i, entry in enumerate(entries, 1):
        entry.update(horse_id=f"abc{i:09d}", sire_name="Sire Alpha" if i<=2 else "Sire Beta",
                     mare_sire_name="Dam Alpha" if i%2 else "Dam Beta")
    report["raceContext"]={"version":"race-context-1","date":day,"conditionProviderFetchStatus":"received",
        "races":[{"track":"東京","race":1,"surface":"芝","conditionSnapshotPresent":True,
            "goingAvailable":True,"conditionUpdateRecorded":True,"conditionUpdateCutoffStatus":"before_or_at_cutoff",
            "going":"良"}]}
    return p,entries,report


class PedigreeCaptureTests(unittest.TestCase):
    def locks(self):
        return issue_pedigree_locks(*example(),SECRET,BEFORE)

    def outcomes(self,locks=None,results=None):
        return issue_pedigree_outcomes(locks or self.locks(),rows() if results is None else results,
                                       SECRET,DAY,now=AFTER,source_read_count=1)

    def test_anonymous_deterministic_and_key_separated(self):
        data=example();copy=deepcopy(data)
        locks=issue_pedigree_locks(*data,SECRET,BEFORE)
        self.assertEqual(data,copy)
        self.assertEqual(len(locks),1)
        self.assertEqual(locks,self.locks())
        s=verify_pedigree_locks(locks,SECRET,DAY)[0]
        self.assertEqual(s["going"],"良")
        self.assertEqual(s["runners"][0][2],s["runners"][1][2])
        self.assertNotEqual(s["runners"][0][2],s["runners"][1][3])
        other=issue_pedigree_locks(*data,SECRET+"different",BEFORE)[0]["snapshot"]
        self.assertNotEqual(s["keyTag"],other["keyTag"])
        self.assertNotEqual(s["runners"][0][1],other["runners"][0][1])
        serial=json.dumps(locks)
        for e in data[1]:
            for k in ("horse_id","sire_name","mare_sire_name"):
                self.assertNotIn(e[k],serial)
        self.assertFalse(s["lineageIdentityVerified"])
        self.assertFalse(s["formalScoreReady"])

    def test_incomplete_and_late_capture_rejected(self):
        data=example();data[1][0]["sire_name"]="不明"
        self.assertEqual(issue_pedigree_locks(*data,SECRET,BEFORE),[])
        self.assertEqual(issue_pedigree_locks(*example(),SECRET,AFTER),[])
        data=example();data[1][1]["horse_id"]=data[1][0]["horse_id"]
        self.assertEqual(issue_pedigree_locks(*data,SECRET,BEFORE),[])
        data=example();data[2].pop("raceContext")
        self.assertEqual(issue_pedigree_locks(*data,SECRET,BEFORE)[0]["snapshot"]["going"],"未確認")

    def test_aggregate_counts_and_rejected_tampering(self):
        locks=self.locks();p=locks[0]["snapshot"]
        report=self.outcomes(locks)
        self.assertEqual(report["observedRaceCount"],1)
        self.assertEqual(report["additionalProviderReads"],0)
        s=verify_pedigree_outcomes(report["receipts"],locks,SECRET,DAY)[0]
        self.assertEqual(dict((c[0],c[1:]) for c in s["sireCounts"])[p["runners"][0][2]],[2,0,1])
        self.assertEqual(dict((c[0],c[1:]) for c in s["sireCounts"])[p["runners"][2][2]],[2,1,2])
        self.assertNotIn("runners",s);self.assertNotIn("order_of_finish",json.dumps(s))
        self.assertEqual(self.outcomes(locks,rows()[:-1])["observedRaceCount"],0)
        bad=deepcopy(report["receipts"]);bad[0]["snapshot"]["sireCounts"][0][2]=2
        with self.assertRaises(FactorCaptureError):
            verify_pedigree_outcomes(bad,locks,SECRET,DAY)
        bad=deepcopy(locks);bad[0]["snapshot"]["runners"][0][1]="b"*32
        with self.assertRaises(FactorCaptureError):
            verify_pedigree_locks(bad,SECRET,DAY)

    def test_browser_contract(self):
        from owner_auto_forecast_ui import JS as forecast
        from owner_100yen_review_ui import JS as review
        f=forecast[forecast.index("const PEDIGREE_LOCK_KEY="):forecast.index("const PADDOCK_LOCK_KEY=")]
        r=review[review.index("const PEDIGREE_LOCK_KEY="):review.index("const PADDOCK_LOCK_KEY=")]
        self.assertEqual(f.split("function showPedigreeLocks")[0],r.split("function showPedigreeOutcomes")[0])
        locks=self.locks();report=self.outcomes(locks)
        payload=example()[2];payload.update(pedigreeStudyReceipts=locks,pedigreeStudyReceiptCount=1)
        harness='''const assert=require("node:assert/strict"),saved=new Map();
const localStorage={getItem:k=>saved.get(k)||null,setItem:(k,v)=>saved.set(k,v)};
const stub={textContent:"",append(){},replaceChildren(){}};
const $=()=>stub,document={createElement:()=>({...stub})},el=()=>({...stub});
'''
        script=harness+f+r[r.index("function showPedigreeOutcomes"):]+"\nconst payload="+json.dumps(payload,ensure_ascii=False)+";\nconst report="+json.dumps(report,ensure_ascii=False)+''';
savePedigreeLocks(payload,payload.date);
const first=saved.get(PEDIGREE_LOCK_KEY);
savePedigreeLocks(payload,payload.date);assert.equal(saved.get(PEDIGREE_LOCK_KEY),first);
savePedigreeOutcomes(report,payload.pedigreeStudyReceipts,payload.date);
const stored=pedigreeLockIndex(),past=pedigreePast(stored,pedigreeOutcomeIndex(stored));
assert.equal(past.length,1);assert.equal(pedigreeCoverage(past)[0].total,2);
const p=past[0].lock, target={...p,date:"20990102",capturedAt:"2099-01-02T09:00:00+09:00"};
const other=[1,"e".repeat(32),p.runners[0][2],p.runners[0][3]];
assert.equal(pedigreeEvidence(target,other,2,past).n,2);
assert.equal(pedigreeEvidence(target,p.runners[0],2,past).n,0);
assert.equal(pedigreeEvidence({...target,capturedAt:p.capturedAt},other,2,past).n,0);
assert.equal(pedigreeEvidence({...target,going:"未確認"},other,2,past).n,0);
assert.equal(pedigreeEvidence({...target,date:p.date},other,2,past).n,0);
assert.equal(pedigreeEvidence({...target,keyTag:"f".repeat(32)},other,2,past).n,0);
const bad=JSON.parse(JSON.stringify(report));bad.receipts[0].snapshot.sireCounts[0][1]++;
assert.throws(()=>savePedigreeOutcomes(bad,payload.pedigreeStudyReceipts,payload.date));
assert.equal(pedigreeOutcomeIndex(stored).size,1);
'''
        subprocess.run(["node","-"],input=script,text=True,check=True,capture_output=True)


if __name__=="__main__":
    unittest.main()
