"""Forward-only grade research calibration on synthetic aggregate records."""
import shutil
import subprocess
import unittest
from owner_100yen_review_ui import HTML, JS


@unittest.skipUnless(shutil.which("node"), "Node needed for browser metric test")
class FactorCalibrationTests(unittest.TestCase):
    def test_forward_only_scoring_and_abstention(self):
        helper = JS[JS.index("function factorGradeAgreement("):JS.index("function renderFactorWeightStudy(")]
        script = r"""
const assert=require('node:assert/strict');
function factorIdentity(s){return s.date+'|'+s.track+'|'+s.race;}
""" + helper + r"""
const prestart=new Map(),rows=[];
const usual=[[2,1,2,2],[2,0,0,1],[2,0,0,0],[2,0,0,0],[0,0,0,0]];
function add(day,race,options={}){
 const date='209901'+String(day).padStart(2,'0'),iso='2099-01-'+String(day).padStart(2,'0');
 const track='東京',runnerCount=options.runnerCount||8,cells=options.cells||usual;
 const p={date,track,race,runnerCount,capturedAt:options.capturedAt||iso+'T10:00:00+09:00',
  scheduledOffAt:iso+'T12:00:00+09:00'};
 const o={date,track,race,runnerCount,observedAt:options.observedAt||iso+'T14:00:00+09:00',
  counts:Array.from({length:10},()=>cells.map(c=>[...c]))};
 prestart.set(factorIdentity(p),{snapshot:p});rows.push({snapshot:o});
}
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)add(d,r);
add(3,1);
let z=factorCalibrationStudy(prestart,rows,0);
assert.equal(z.complete,7);assert.equal(z.tested,1);assert.equal(z.days,1);
assert.equal(z.historyHold,3);assert.equal(z.supportHold,3);
assert.equal(z.baseline,0.234375);
const expected=[.6875,.4375,.1875,.1875];
const direct=usual.slice(0,4).reduce((n,c,i)=>n+c[3]*(1-expected[i])**2+(c[0]-c[3])*expected[i]**2,0)/8;
assert.equal(z.loss,direct);
const selection=new Set(['20990103|東京|1']);
const selected=factorCalibrationStudy(prestart,rows,0,selection);
assert.equal(selected.complete,1);assert.equal(selected.tested,1);assert.equal(selected.loss,direct);
assert.equal(factorCalibrationStudy(prestart,rows,0,new Set()).tested,0);
assert(z.loss<z.baseline);
assert.equal(z.show,false);assert.equal(z.enough,false);
// An earlier race in the same day is not learned from even when observed
// before another target's lock (a second-day fold must be date-isolated).
add(3,2,{capturedAt:'2099-01-03T15:00:00+09:00'});
// Restore a valid later scheduled start for that target.
const later=prestart.get('20990103|東京|2').snapshot;
later.scheduledOffAt='2099-01-03T16:00:00+09:00';
rows.at(-1).snapshot.observedAt='2099-01-03T17:00:00+09:00';
z=factorCalibrationStudy(prestart,rows,0);
assert.equal(z.tested,2);assert.equal(z.loss,direct);
// A held-out date with reversed outcomes is included, not cherry-picked.
const reversed=[[2,0,0,0],[2,0,0,0],[2,0,0,1],[2,1,2,2],[0,0,0,0]];
for(let d=4;d<=6;d++)for(let r=1;r<=4;r++)add(d,r,{cells:reversed});
z=factorCalibrationStudy(prestart,rows,0);
assert.equal(z.tested,14);assert.equal(z.days,4);assert.equal(z.show,true);assert.equal(z.enough,false);
const before=JSON.stringify(rows);
assert.deepEqual(factorCalibrationStudy(prestart,[...rows].reverse(),0),z);
assert.equal(JSON.stringify(rows),before);
// Late retrieval of historical results: equal to target capture is NOT available.
prestart.clear();rows.length=0;
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)add(d,r,{observedAt:'2099-01-03T10:00:00+09:00'});
add(3,1);
z=factorCalibrationStudy(prestart,rows,0);
assert.equal(z.tested,0);assert.equal(z.lateHold,4);assert.equal(z.loss,null);
// Missing grades, ambiguous timezone and different field size cannot train or
// evaluate the ordinary complete 8-runner race.
prestart.clear();rows.length=0;
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)add(d,r,{runnerCount:4,
 cells:[[1,1,1,1],[1,0,1,1],[1,0,0,1],[1,0,0,0],[0,0,0,0]]});
add(3,1);
add(3,2,{capturedAt:'2099-01-03T10:00:00'});
add(3,3,{cells:[[2,1,1,1],[2,0,1,1],[2,0,0,1],[0,0,0,0],[2,0,0,0]]});
z=factorCalibrationStudy(prestart,rows,0);
assert.equal(z.complete,8);assert.equal(z.tested,0);assert.equal(z.timeHold,1);
assert.equal(z.historyHold,4);
// A fully tied evaluation stays in the test if there is prior support.
prestart.clear();rows.length=0;
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)add(d,r,{cells:[[8,1,2,3],[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0]]});
add(3,1,{cells:[[8,1,2,3],[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0]]});
z=factorCalibrationStudy(prestart,rows,0);
assert.equal(z.tested,1);assert.equal(z.varied,0);assert.equal(z.loss,z.baseline);
"""
        run = subprocess.run(["node", "-e", script], text=True, capture_output=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn('id="factorCalibrationPanel"', HTML)
        added = JS[JS.index("const FACTOR_CALIBRATION_MIN="):JS.index("function renderFactorWeightStudy(")]
        self.assertNotIn("fetch(", added)
        self.assertNotIn("localStorage.setItem", added)
        self.assertNotIn("formalScoreReady=true", added)
