"""Conservative joint outcome bounds based only on stored two-factor margins."""
from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which("node"), "Node needed for joint study")
class OwnerFactorJointTests(unittest.TestCase):
    def test_bounds_exhaustive_small_fields_and_equal_weight(self):
        src=(Path(__file__).resolve().parents[1]/"scripts"/"owner_100yen_review_ui.py").read_text(encoding="utf8")
        logic=src[src.index("function factorBandCase("):src.index("function signedCalibrationStudy(")]
        js="""
const assert=require('node:assert/strict');
const factorIdentity=s=>s.date+'|'+s.track+'|'+s.race;
""" + logic + """
// Enumerate anonymous capacity counts, not any actual finishing horse IDs.
// Each feasible marginal pair must agree with the closed-form bounds.
for(let h=0;h<=3;h++)for(let l=0;l<=3;l++)for(let r=0;r<=3;r++)for(let n=0;n<=3;n++){
 const c={both:h,left:l,right:r,neither:n};
 for(const k of [1,3]){
  const groups=new Map();
  for(let x=0;x<=h;x++)for(let y=0;y<=l;y++)for(let z=0;z<=r;z++)for(let w=0;w<=n;w++){
   if(x+y+z+w!==k)continue;
   const key=(x+y)+'|'+(x+z);
   if(!groups.has(key))groups.set(key,[]);
   groups.get(key).push([x,y+z,w]);
  }
  for(const [key,possible] of groups){
   const [a,b]=key.split('|').map(Number),bounds=factorJointBounds(c,a,b,k);
   ['both','one','neither'].forEach((g,i)=>{
    const values=possible.map(p=>p[i]);
    assert.deepEqual(bounds[g],[Math.min(...values),Math.max(...values)]);
   });
  }
 }
}
const c={both:2,left:2,right:2,neither:2};
assert.deepEqual(factorJointBounds(c,2,2,3),{both:[1,2],one:[0,2],neither:[0,1]});
assert.equal(factorJointBounds({both:0,left:1,right:1,neither:2},1,1,1),null);
const events={win:factorJointBounds(c,1,0,1),top3:factorJointBounds(c,2,2,3)};
const sample=Array.from({length:10},(_,i)=>({hold:null,date:'202612'+(10+i%3),counts:c,events}));
const summary=factorJointSummary(sample);
assert.equal(summary.show,true);assert.equal(summary.compared,10);assert.equal(summary.days,3);
assert.deepEqual(summary.heads,{both:20,left:20,right:20,neither:20});
assert.equal(summary.overlap,1/3);assert.deepEqual(summary.rates.top3.ranges.both,[0.5,1]);
assert.deepEqual(summary.rates.top3.ranges.one,[0,0.5]);assert.equal(summary.rates.top3.exact,0);
assert.equal(summary.rates.win.exact,10);
assert.equal(factorJointSummary(sample.slice(0,9)).show,false);
const held=factorJointSummary([...sample,{hold:'ungraded'},{hold:'invalid'},
 {hold:null,date:'20261213',counts:{both:2,left:0,right:0,neither:2},events}]);
assert.equal(held.valid,11);assert.equal(held.compared,10);assert.equal(held.holds.ungraded,1);assert.equal(held.holds.invalid,1);
assert.equal(factorJointSummary([]).rates.win.ranges.both,null);
const s={date:'20261210',track:'阪神',race:1,runnerCount:8};
const highA=[[4,1,2,2],[0,0,0,0],[4,0,0,1],[0,0,0,0],[0,0,0,0]];
const highB=[[4,0,1,2],[0,0,0,0],[4,1,1,1],[0,0,0,0],[0,0,0,0]];
const out={snapshot:{...s,counts:Array.from({length:10},(_,i)=>i===3?highB:highA)}};
const horses=Array.from({length:8},(_,i)=>({slots:Array.from({length:10},(_,j)=>[j===3?(i<2||i>=4&&i<6?'S':'B'):(i<4?'S':'B'),0])}));
const pre=new Map([[factorIdentity(s),{snapshot:{...s,horses}}]]);
assert.deepEqual(factorJointCase(pre,out,[2,3]),{hold:null,date:s.date,counts:c,events});
const before=JSON.stringify([out,Array.from(pre)]);
assert.equal(signedFactorJointStudy(pre,[out]).length,3);
assert.equal(JSON.stringify([out,Array.from(pre)]),before);
assert.equal(factorJointCase(new Map(),out,[2,3]).hold,'invalid');
"""
        subprocess.run(["node","-e",js],check=True,text=True,capture_output=True)

    def test_signature_verified_source_and_read_only_display(self):
        src=(Path(__file__).resolve().parents[1]/"scripts"/"owner_100yen_review_ui.py").read_text(encoding="utf8")
        signed=src[src.index("function signedCalibrationStudy("):src.index("function renderCommonFactorScope(")]
        self.assertIn("if(!v.pairVerified)continue",signed)
        self.assertIn("jointStudy:signedFactorJointStudy(pre,rows)",signed)
        self.assertIn("host.append(renderSignedFactorJointStudy(s.jointStudy))",src)


if __name__=="__main__":
    unittest.main()
