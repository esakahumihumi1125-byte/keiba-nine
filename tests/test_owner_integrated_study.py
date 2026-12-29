"""Read-only research coordination: synthetic records, no live data or network."""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
import unittest
from owner_100yen_review_ui import JS, HTML
from test_owner_factor_outcomes import originals, results, AFTER, DAY, SECRET
from owner_factor_outcome_review import issue_factor_outcomes
from test_owner_rotation_study import RotationCaptureTests


@unittest.skipUnless(shutil.which("node"), "Node needed for browser research tests")
class IntegratedStudyTests(unittest.TestCase):
    def test_local_sources_and_no_promotion(self):
        grade = originals()
        outcome = issue_factor_outcomes(grade, results(), SECRET, DAY, now=AFTER, source_read_count=1)["receipts"]
        rotation = RotationCaptureTests()
        locks = rotation.locks()
        compared = rotation.outcomes(locks)["receipts"]
        source = JS[JS.index("const ROTATION_LOCK_KEY="):JS.index("let preliminaryRequest=0;")]
        payload = json.dumps(dict(grade=grade, outcome=outcome, locks=locks, compared=compared), ensure_ascii=False)
        harness = r"""
const assert=require('node:assert/strict'),data=JSON.parse(require('fs').readFileSync(0,'utf8'));
const storage=new Map();
const localStorage={getItem:k=>storage.get(k)||null,setItem:()=>{throw Error('write forbidden')}};
const fetch=()=>{throw Error('network forbidden')};
""" + source + r"""
storage.set(FACTOR_PRESTART_KEY,JSON.stringify(data.grade));
storage.set(FACTOR_OUTCOME_KEY,JSON.stringify(data.outcome));
storage.set(ROTATION_LOCK_KEY,JSON.stringify(data.locks));
storage.set(ROTATION_RESULT_KEY,JSON.stringify(data.compared));
const before=JSON.stringify([...storage]);
const sources=integratedSources(), summary=integratedStudySummary(sources,'20990101');
assert.equal(summary.races.length,1,'same R across stores counted once');
assert.deepEqual(summary.factors[0],{saved:1,full:1,compared:1});
assert.deepEqual(summary.factors[4],{saved:0,full:0,compared:0});
assert.deepEqual(summary.factors[8],{saved:1,full:0,compared:0},'unknown interval not complete');
assert.equal(summary.fullR,0);assert.equal(summary.comparedR,0);
assert.equal(integratedStudySummary(sources,'20990102').races.length,0);
assert.equal(JSON.stringify([...storage]),before);
storage.set(ROTATION_RESULT_KEY,'invalid JSON');
const held=integratedStudySummary(integratedSources(),'');
assert.deepEqual(held.factors[8],{saved:1,full:0,compared:null});
assert.deepEqual(held.factors[0],summary.factors[0]);
assert(held.hold.includes('rotation'));
storage.set(ROTATION_LOCK_KEY,'invalid JSON');
const heldLock=integratedStudySummary(integratedSources(),'');
assert.deepEqual(heldLock.factors[8],{saved:null,full:null,compared:null});
assert.equal(heldLock.races.length,1);
// Test the coordination logic with abstract maps; these are never persisted.
const id='20990101|東京|1',nums=[1,2,3,4];
const src=(p,o)=>({locks:new Map([[id,{snapshot:p}]]),outcomes:new Map([[id,{snapshot:o} ]])});
const gradeSrc=src({runnerCount:4,horses:nums.map(number=>({number,slots:Array.from({length:10},()=>['A','research'])}))},
 {counts:Array.from({length:10},()=>[[4,1,2,3],[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0]])});
const cohort=()=>src({going:'良',runners:nums.map(n=>[n,'known','known'])},{assignmentStatus:'provider_fields_match'});
const all={grade:gradeSrc,pedigree:cohort(),draw:cohort(),staff:cohort(),rotation:cohort(),body:cohort(),paddock:cohort()};
let both=integratedStudySummary(all,'');
assert.equal(both.fullR,1);assert.equal(both.comparedR,1);
all.staff.outcomes.get(id).snapshot.assignmentStatus='entry_only';
both=integratedStudySummary(all,'');assert.equal(both.fullR,1);assert.equal(both.comparedR,0);
assert.equal(both.factors[7].compared,0);
all.pedigree.locks.get(id).snapshot.going='未確認';
assert.equal(integratedStudySummary(all,'').factors[5].compared,0);
all.body.locks.get(id).snapshot.runners[3][0]=5;
both=integratedStudySummary(all,'');assert.equal(both.mismatch,1);assert.equal(both.fullR,0);
assert.equal(both.comparedR,0);
"""
        # Run the unchanged assertions from a file; Linux limits a single argv entry.
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "integrated-study.cjs"
            script.write_text(harness, encoding="utf-8")
            run = subprocess.run(["node", str(script)], input=payload, text=True, capture_output=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn('id="integratedStudyPanel"', HTML)
        self.assertIn("正式100点：未評価", JS)
        self.assertNotIn("localStorage.setItem", JS[JS.index("function integratedReadSource("):JS.index("let preliminaryRequest=0;")])
        self.assertNotIn("fetch(", JS[JS.index("function integratedReadSource("):JS.index("let preliminaryRequest=0;")])
