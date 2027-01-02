"""Signed research-band descriptive comparison on synthetic aggregate counts."""
from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which("node"), "Node is needed for band study")
class OwnerFactorBandTests(unittest.TestCase):
    def test_race_equal_groups_common_cohort_and_threshold(self):
        src=(Path(__file__).resolve().parents[1]/"scripts"/"owner_100yen_review_ui.py").read_text(encoding="utf8")
        logic=src[src.index("function factorBandCase("):src.index("function signedCalibrationStudy(")]
        js="""
const assert=require('node:assert/strict');
""" + logic + """
const a=[[1,1,1,1],[0,0,0,0],[5,0,1,2],[0,0,0,0],[0,0,0,0]];
const b=[[3,0,1,2],[0,0,0,0],[1,1,1,1],[0,0,0,0],[0,0,0,0]];
const build=(i,base)=>({snapshot:{date:'202612'+String(10+i%3),runnerCount:base.reduce((n,c)=>n+c[0],0),
 counts:Array.from({length:10},()=>base.map(c=>c.slice()))}});
const rows=Array.from({length:10},(_,i)=>build(i,i<5?a:b));
const ungraded=build(10,a);ungraded.snapshot.counts[4]=[[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0],[6,1,2,3]];
const single=build(11,b);single.snapshot.counts[2]=[[4,1,2,3],[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0]];
const all=[...rows,ungraded,single],before=JSON.stringify(all);
const study=signedFactorBandStudy(all);
assert.equal(study.total,12);
assert.equal(study.individual[0].races,12);
assert.equal(study.individual[4].holds.ungraded,1);
assert.equal(study.individual[2].holds.single,1);
assert.equal(study.common.races,10);
assert.equal(study.common.days,3);
assert.deepEqual(study.common.factors.map(f=>f.index),[0,2,3,4]);
for(const f of study.common.factors){
 const m=f.summary;
 assert.equal(m.show,true);assert.equal(m.races,10);assert.equal(m.metrics.win.high,0.5);
 assert.equal(m.metrics.win.low,0.5);
 assert.equal(m.hiHeads,20);assert.equal(m.loHeads,30);
 assert.equal(m.metrics.win.better,5);assert.equal(m.metrics.win.worse,5);
 assert.ok(Math.abs(m.metrics.top3.delta-(5*(1-0.4)+5*(2/3-1))/10)<1e-10);
}
assert.equal(JSON.stringify(all),before);
assert.equal(signedFactorBandStudy(rows.slice(0,9)).common.factors[0].summary.show,false);
const sameDay=rows.map(r=>({snapshot:{...r.snapshot,date:'20261210'}}));
assert.equal(signedFactorBandStudy(sameDay).common.factors[0].summary.show,false);
const empty=signedFactorBandStudy([]);assert.equal(empty.individual.length,10);assert.equal(empty.individual[0].metrics.win.high,null);
const invalid=build(0,a);invalid.snapshot.counts[3][0][3]=2;
assert.equal(factorBandCase(invalid,3).hold,'invalid');
"""
        subprocess.run(["node","-e",js],check=True,capture_output=True,text=True)

    def test_only_verified_pairs_and_unchanged_scope(self):
        src=(Path(__file__).resolve().parents[1]/"scripts"/"owner_100yen_review_ui.py").read_text(encoding="utf8")
        body=src[src.index("function signedCalibrationStudy("):src.index("function renderCommonFactorScope(")]
        self.assertIn("if(!v.pairVerified)continue",body)
        self.assertIn("rows.push(item.outcome)",body)
        self.assertIn("bandStudy:signedFactorBandStudy(rows)",body)
        self.assertIn("host.append(common,renderSignedFactorBandStudy(s.bandStudy))",src)


if __name__=="__main__":
    unittest.main()
