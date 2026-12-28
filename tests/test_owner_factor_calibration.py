"""Forward-only grade research calibration on synthetic aggregate records."""
import shutil
import subprocess
import unittest
from owner_100yen_review_ui import HTML, JS


@unittest.skipUnless(shutil.which("node"), "Node needed for browser metric test")
class FactorCalibrationTests(unittest.TestCase):
    def test_common_factor_comparison_uses_identical_history_and_targets(self):
        helper=JS[JS.index("function factorGradeAgreement("):JS.index("function renderFactorWeightStudy(")]
        script=r"""
const assert=require('node:assert/strict');
function factorIdentity(s){return s.date+'|'+s.track+'|'+s.race;}
""" + helper + r"""
const close=(a,b)=>assert(Math.abs(a-b)<1e-12,a+' != '+b);
const prestart=new Map(),rows=[];
const normal=[[2,1,2,2],[2,0,0,1],[2,0,0,0],[2,0,0,0],[0,0,0,0]];
const reverse=[[2,0,0,0],[2,0,0,0],[2,0,0,1],[2,1,2,2],[0,0,0,0]];
const tie=[[8,1,2,3],[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0]];
const partial=[[6,1,2,3],[0,0,0,0],[0,0,0,0],[0,0,0,0],[2,0,0,0]];
const absent=[[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0],[8,1,2,3]];
const core=[0,1],major=[0,1,2,3,4],seven=[0,1,2,3,4,7,8];
const choices=[normal,reverse,tie,normal,tie,absent,absent,reverse,tie,absent];
function add(d,r,opts={}){
 const date='209901'+String(d).padStart(2,'0'),iso='2099-01-'+String(d).padStart(2,'0');
 const p={date,track:opts.track||'東京',race:r,runnerCount:opts.n||8,
  capturedAt:opts.captured||iso+'T10:00:00+09:00',scheduledOffAt:iso+'T12:00:00+09:00'};
 const o={date,track:p.track,race:r,runnerCount:p.runnerCount,observedAt:opts.observed||iso+'T14:00:00+09:00',
  counts:choices.map((c,i)=>(opts.cells?.[i]||c).map(v=>[...v]))};
 const id=factorIdentity(p);prestart.set(id,{snapshot:p});rows.push({snapshot:o});return id;
}
for(let d=1;d<=5;d++)for(let r=1;r<=(d<=2?3:5);r++)add(d,r);
const base=commonFactorComparison(prestart,rows,seven);
assert.equal(base.total,21);assert.equal(base.complete,21);assert.equal(base.tested,15);
assert.equal(base.days,3);assert.equal(base.historyHold,3);assert.equal(base.supportHold,3);
assert.equal(base.gradeHold,0);assert.equal(base.sampleTargetMet,false);
assert.deepEqual(base.factors.map(f=>f.index),seven);
close(base.baseline.win,.109375);close(base.baseline.top3,.234375);
for(const [event,col,k] of [['win',1,1],['top3',3,3]]){
 const expected=[6,11,16].reduce((a,n)=>a+normal.slice(0,4).reduce((s,c)=>{
  const p=(n*c[col]+12*k/8)/(n*c[0]+12);
  return s+c[col]*(1-p)**2+(c[0]-c[col])*p*p;
 },0)/8,0)/3;
 const a=base.factors[0].metrics[event],b=base.factors[1].metrics[event],c=base.factors[2].metrics[event];
 close(a.loss,expected);close(b.loss,a.loss);close(c.loss,base.baseline[event]);
 assert(a.improvement>0);close(b.vsTraining,0);assert(c.vsTraining<0);
 assert.deepEqual(a.daysVsBase,{better:3,tied:0,worse:0});
 assert.deepEqual(b.daysVsTraining,{better:0,tied:3,worse:0});
 assert.deepEqual(c.daysVsTraining,{better:0,tied:0,worse:3});
}
assert(base.factors[0].metrics.win.order>.5);
assert(base.factors[1].metrics.win.order<.5);
close(base.factors[2].metrics.win.order,.5);
assert.equal(base.factors[2].varied,0);
const orig=JSON.stringify(rows);
assert.deepEqual(commonFactorComparison(prestart,[...rows].reverse(),seven),base);
assert.equal(JSON.stringify(rows),orig);
// Retrospective target selection never filters the prior history.
const selected=new Set(rows.filter(r=>r.snapshot.date>='20990103').map(r=>factorIdentity(r.snapshot)));
const restricted=commonFactorComparison(prestart,rows,seven,selected);
assert.equal(restricted.total,15);assert.equal(restricted.complete,15);assert.equal(restricted.tested,15);
assert.deepEqual(restricted.factors,base.factors.map(f=>({...f,supportHold:0})));
assert.deepEqual(commonFactorComparison(prestart,rows,major,selected).factors,restricted.factors.slice(0,5));
// Extra records with incomplete rider coverage can enter major/core but
// NOT train the seven-factor models or affect their earlier test metrics.
add(1,8,{cells:{0:reverse,7:partial}});add(2,8,{cells:{0:reverse,7:partial}});
assert.deepEqual(commonFactorComparison(prestart,rows,seven,selected),restricted);
assert.notDeepEqual(commonFactorComparison(prestart,rows,major,selected).factors[0].metrics,restricted.factors[0].metrics);
const priorMajor=commonFactorComparison(prestart,rows,major,selected);
add(1,9,{cells:{0:reverse,4:partial}});add(2,9,{cells:{0:reverse,4:partial}});
assert.deepEqual(commonFactorComparison(prestart,rows,major,selected),priorMajor);
assert.notDeepEqual(commonFactorComparison(prestart,rows,core,selected).factors[0].metrics,priorMajor.factors[0].metrics);
assert.equal(commonFactorComparison(prestart,rows,seven).gradeHold,4);
assert.equal(commonFactorComparison(prestart,rows,major).gradeHold,2);
assert.throws(()=>commonFactorComparison(prestart,rows,[0,5]));
// One unsupported factor blocks BOTH competitors for that target, and its
// hold is reported separately without double-counting the race.
prestart.clear();rows.length=0;
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)add(d,r,{cells:{1:tie,2:tie}});
const id=add(3,1,{cells:{1:normal,2:normal}});
let z=commonFactorComparison(prestart,rows,major,new Set([id]));
assert.equal(z.complete,1);assert.equal(z.tested,0);assert.equal(z.supportHold,1);
assert.deepEqual(z.factors.map(f=>f.supportHold),[0,1,1,0,0]);
assert.equal(z.baseline.win,null);assert(z.factors.every(f=>f.metrics.win===null));
// Past-date records that are not yet observed at capture cannot train.
// Same-day data cannot fill the gap, and a different runner count cannot.
prestart.clear();rows.length=0;
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)add(d,r,{observed:'2099-01-03T10:00:00+09:00'});
const late=add(3,1);
z=commonFactorComparison(prestart,rows,core,new Set([late]));
assert.equal(z.tested,0);assert.equal(z.historyHold,1);assert.equal(z.lateHold,1);
prestart.clear();rows.length=0;
const four=[[1,1,1,1],[1,0,1,1],[1,0,0,1],[1,0,0,0],[0,0,0,0]];
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)add(d,r,{n:4,cells:{0:four,1:four}});
const different=add(3,1);
z=commonFactorComparison(prestart,rows,core,new Set([different]));
assert.equal(z.tested,0);assert.equal(z.historyHold,1);
"""
        run=subprocess.run(["node","-e",script],text=True,capture_output=True)
        self.assertEqual(run.returncode,0,run.stderr)

    def test_pairwise_day_sensitivity_is_descriptive_and_gated(self):
        helper=JS[JS.index("function factorGradeAgreement("):JS.index("function renderFactorWeightStudy(")]
        script=r"""
const assert=require('node:assert/strict');
function factorIdentity(s){return s.date+'|'+s.track+'|'+s.race;}
""" + helper + r"""
const close=(a,b)=>assert(Math.abs(a-b)<1e-12,a+' != '+b);
const day=(races,diff)=>({races,byFactor:[{win:0,top3:0},{win:diff,top3:-diff}]});
const days=new Map([['20270103',day(10,1)],['20270101',day(2,-.4)],['20270102',day(3,-.3)]]);
const x=commonPairStability(days,0,1,'win');
close(x.raceMean,.3/15);close(x.dayMean,(.1-.2-.1)/3);
close(x.omittedMin,-.7/5);close(x.omittedMax,.7/13);
assert.deepEqual(x.days,{left:1,tied:0,right:2});assert.equal(x.stability,'mixed');
assert.deepEqual(commonPairStability(new Map([...days].reverse()),0,1,'win'),x);
const y=commonPairStability(days,1,0,'win');
close(y.raceMean,-x.raceMean);close(y.omittedMin,-x.omittedMax);
assert.equal(commonPairStability(new Map([['20270103',day(10,1)]]),0,1,'win'),null);
const stable=new Map([['20270101',day(2,.2)],['20270102',day(3,.3)],['20270103',day(4,.4)]]);
assert.equal(commonPairStability(stable,0,1,'win').stability,'left');
assert.equal(commonPairStability(stable,0,1,'top3').stability,'right');
const tie=new Map([['20270101',day(2,0)],['20270102',day(3,0)]]);
assert.equal(commonPairStability(tie,0,1,'win').stability,'mixed');
const pre=new Map(),rows=[];
const normal=[[2,1,2,2],[2,0,0,1],[2,0,0,0],[2,0,0,0],[0,0,0,0]];
const reverse=[[2,0,0,0],[2,0,0,0],[2,0,0,1],[2,1,2,2],[0,0,0,0]];
const flat=[[8,1,2,3],[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0]];
for(let d=1;d<=8;d++)for(let race=1;race<=6;race++){
 const date='2099010'+d,iso='2099-01-0'+d;
 const p={date,track:'東京',race,runnerCount:8,capturedAt:iso+'T10:00:00+09:00',scheduledOffAt:iso+'T12:00:00+09:00'};
 const o={date,track:p.track,race,runnerCount:8,observedAt:iso+'T14:00:00+09:00',counts:[normal,reverse,flat,normal,normal,flat,flat,normal,normal,flat]};
 pre.set(factorIdentity(p),{snapshot:p});rows.push({snapshot:o});
}
const short=commonFactorComparison(pre,rows.slice(0,24),[0,1]);
assert.equal(short.pairReady,false);assert.equal(short.pairs[0].ready,false);
assert.equal(short.pairs[0].metrics.win,null);
const long=commonFactorComparison(pre,rows,[0,1,2,3,4,7,8]);
assert.equal(long.tested,36);assert.equal(long.days,6);assert.equal(long.pairReady,true);
assert.equal(long.pairs.length,21);
assert.equal(long.pairs.filter(p=>p.ready).length,15);
assert(long.pairs.filter(p=>p.left===2||p.right===2).every(p=>!p.ready&&p.metrics.win===null));
const first=long.pairs.find(p=>p.left===0&&p.right===1);
close(first.metrics.win.raceMean,long.factors[1].metrics.win.loss-long.factors[0].metrics.win.loss);
const equal=long.pairs.find(p=>p.left===0&&p.right===3);
close(equal.metrics.win.raceMean,0);assert.equal(equal.metrics.win.stability,'mixed');
const restricted=commonFactorComparison(pre,rows,[0,1],new Set(rows.slice(-6).map(r=>factorIdentity(r.snapshot))));
assert.equal(restricted.tested,6);assert(!restricted.pairReady);
"""
        run=subprocess.run(["node","-e",script],text=True,capture_output=True)
        self.assertEqual(run.returncode,0,run.stderr)

    def test_recent_grade_order_fit_and_forward_only_discrimination(self):
        helper=JS[JS.index("function factorGradeAgreement("):JS.index("function renderFactorWeightStudy(")]
        script=r"""
const assert=require('node:assert/strict');
function factorIdentity(s){return s.date+'|'+s.track+'|'+s.race;}
""" + helper + r"""
const close=(a,b)=>assert(Math.abs(a-b)<1e-12,a+' != '+b);
const fit=recentOrderedRates([.2,.6,.4,.1],[10,30,20,10]);
close(fit[0],.5);close(fit[1],.5);close(fit[2],.4);close(fit[3],.1);
const gap=recentOrderedRates([.1,null,.7,.9],[1,0,1,2]);
for(const i of [0,2,3])close(gap[i],.65);
assert.equal(gap[1],null);
assert.throws(()=>recentOrderedRates([.1,.5,.7,.9],[1,0,1,2]));
assert.throws(()=>recentOrderedRates([.1,.5,.7,.9],[1,-2,1,2]));
const prestart=new Map(),rows=[];
const normal=[[2,1,2,2],[2,0,0,1],[2,0,0,0],[2,0,0,0],[0,0,0,0]];
const reverse=[[2,0,0,0],[2,0,0,0],[2,0,0,1],[2,1,2,2],[0,0,0,0]];
const tie=[[8,1,2,3],[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0]];
assert.deepEqual(recentGradeConcordance(normal,1),{rate:1,pairs:6});
assert.deepEqual(recentGradeConcordance(reverse,1),{rate:0,pairs:6});
assert.deepEqual(recentGradeConcordance(normal,3),{rate:1,pairs:14});
assert.deepEqual(recentGradeConcordance(reverse,3),{rate:0,pairs:14});
assert.equal(recentGradeConcordance(tie,1),null);
function add(d,r,cells=normal,opts={}){
 const date='209901'+String(d).padStart(2,'0'),iso='2099-01-'+String(d).padStart(2,'0');
 const p={date,track:'東京',race:r,runnerCount:opts.n||8,
  capturedAt:opts.captured||iso+'T10:00:00+09:00',scheduledOffAt:iso+'T12:00:00+09:00'};
 const o={date,track:p.track,race:r,runnerCount:p.runnerCount,observedAt:opts.observed||iso+'T14:00:00+09:00',
  counts:Array.from({length:10},(_,i)=>(i===1?cells:normal).map(c=>[...c]))};
 prestart.set(factorIdentity(p),{snapshot:p});rows.push({snapshot:o});
}
function populate(c){for(let d=1;d<=5;d++)for(let r=1;r<=(d<=2?3:5);r++)add(d,r,c);}
populate(normal);
let z=recentGradeStudy(prestart,rows);
assert.equal(z.complete,21);assert.equal(z.tested,15);assert.equal(z.days,3);
assert.equal(z.historyHold,3);assert.equal(z.supportHold,3);assert.equal(z.varied,15);
assert.equal(z.inversions.win,0);assert.equal(z.inversions.top3,0);
assert.equal(z.concordance.win.rate,1);assert.equal(z.concordance.top3.rate,1);
assert.equal(z.concordance.win.pairs,90);assert.equal(z.concordance.top3.pairs,210);
assert.deepEqual(z.bands[0].rates,[.5,1]);
assert(z.metrics.win[1]<z.metrics.win[0]);close(z.metrics.win[1],z.metrics.win[2]);
close(z.metrics.top3[1],z.metrics.top3[2]);
const original=JSON.stringify(rows);
assert.deepEqual(recentGradeStudy(prestart,[...rows].reverse()),z);
assert.equal(JSON.stringify(rows),original);
const select=recentGradeStudy(prestart,rows,new Set(['20990105|東京|1']));
assert.equal(select.tested,1);assert.equal(select.complete,1);
assert.equal(select.metrics.win,null);assert.equal(select.concordance.win.rate,null);
// Reversed order is genuine counterevidence: no automatically better
// performance claimed from forcing grades to be monotone.
prestart.clear();rows.length=0;populate(reverse);
z=recentGradeStudy(prestart,rows);
assert.equal(z.inversions.win,15);assert.equal(z.inversions.top3,15);
assert.equal(z.concordance.win.rate,0);assert.equal(z.concordance.top3.rate,0);
close(z.metrics.win[2],z.metrics.win[0]);close(z.metrics.top3[2],z.metrics.top3[0]);
assert(z.metrics.win[1]<z.metrics.win[2]);assert(z.metrics.top3[1]<z.metrics.top3[2]);
// Independently calculate error from earlier observations only.
for(const [event,col,k] of [['win',1,1],['top3',3,3]]){
 const expected=[6,11,16].reduce((a,n)=>a+reverse.slice(0,4).reduce((sum,c)=>{
  const p=(n*c[col]+12*k/8)/(n*c[0]+12);
  return sum+c[col]*(1-p)**2+(c[0]-c[col])*p*p;
 },0)/8,0)/3;
 close(z.metrics[event][1],expected);
}
// A target on a later date reversed from prior data is still scored. Extra
// future dates cannot change the metrics of the earlier selected test set.
const selectedIds=new Set(rows.map(r=>factorIdentity(r.snapshot)));
const before=recentGradeStudy(prestart,rows,selectedIds);
for(let r=1;r<=5;r++)add(6,r,normal);
assert.deepEqual(recentGradeStudy(prestart,rows,selectedIds),before);
// Late results (including equality), a different field size, and unknown
// grades cannot train a target. Same-day results also cannot train.
prestart.clear();rows.length=0;
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)add(d,r,normal,{observed:'2099-01-03T10:00:00+09:00'});
add(3,1);
z=recentGradeStudy(prestart,rows,new Set(['20990103|東京|1']));
assert.equal(z.tested,0);assert.equal(z.lateHold,1);assert.equal(z.metrics.win,null);
prestart.clear();rows.length=0;
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)add(d,r,[[1,1,1,1],[1,0,1,1],[1,0,0,1],[1,0,0,0],[0,0,0,0]],{n:4});
add(3,1);
add(3,2,[[7,1,2,3],[0,0,0,0],[0,0,0,0],[0,0,0,0],[1,0,0,0]]);
z=recentGradeStudy(prestart,rows,new Set(['20990103|東京|1','20990103|東京|2']));
assert.equal(z.complete,1);assert.equal(z.tested,0);assert.equal(z.historyHold,1);
// Four-way ties are not evidence of useful ranking; loss equals baseline.
prestart.clear();rows.length=0;populate(tie);
z=recentGradeStudy(prestart,rows);
assert.equal(z.tested,15);assert.equal(z.varied,0);
assert.equal(z.concordance.win.races,0);assert.equal(z.concordance.win.rate,null);
close(z.metrics.win[0],z.metrics.win[1]);close(z.metrics.win[1],z.metrics.win[2]);
"""
        run=subprocess.run(["node","-e",script],text=True,capture_output=True)
        self.assertEqual(run.returncode,0,run.stderr)

    def test_course_context_conditions_have_paired_forward_only_targets(self):
        helper=JS[JS.index("function factorGradeAgreement("):JS.index("function renderFactorWeightStudy(")]
        script=r"""
const assert=require('node:assert/strict');
function factorIdentity(s){return s.date+'|'+s.track+'|'+s.race;}
""" + helper + r"""
const prestart=new Map(),rows=[],contexts=new Map();
const west=[[2,1,2,2],[2,0,0,1],[2,0,0,0],[2,0,0,0],[0,0,0,0]];
const east=[[2,0,0,0],[2,0,0,0],[2,0,0,1],[2,1,2,2],[0,0,0,0]];
const close=(a,b)=>assert(Math.abs(a-b)<1e-12,a+' != '+b);
function add(d,r,track,cells,opts={}){
 const date='209901'+String(d).padStart(2,'0'),iso='2099-01-'+String(d).padStart(2,'0');
 const p={date,track,race:r,runnerCount:opts.n||8,
  capturedAt:iso+'T10:00:00+09:00',scheduledOffAt:iso+'T12:00:00+09:00'};
 const o={date,track,race:r,runnerCount:p.runnerCount,observedAt:opts.observed||iso+'T14:00:00+09:00',
  counts:Array.from({length:10},()=>cells.map(c=>[...c]))};
 const id=factorIdentity(p);prestart.set(id,{snapshot:p});rows.push({snapshot:o});
 if(!opts.noContext)contexts.set(id,{surface:opts.surface||'芝',distanceM:opts.distance||1600,
  turn:track==='京都'?'右':'左'});
}
// Two equally sized synthetic contexts, opposite grade outcomes. Zone
// pools them; exact-course model sees only earlier rows in its own context.
for(let d=1;d<=5;d++)for(let r=1;r<=(d<=2?3:4);r++){
 add(d,r,'京都',west);add(d,r,'東京',east);
}
let z=courseDistanceGradeStudy(prestart,rows,contexts,'zone');
let e=courseDistanceGradeStudy(prestart,rows,contexts,'exact');
assert.equal(z.complete,36);assert.equal(z.eligible,36);assert.equal(z.tested,24);
assert.equal(e.tested,24);assert.equal(e.days,3);assert.equal(e.groups.length,2);
assert.equal(e.historyHold,6);assert.equal(e.supportHold,6);
assert.equal(e.groups[0].tested,12);assert.equal(e.groups[1].tested,12);
assert(e.groups.every(g=>g.show));
close(z.metrics.win[1],z.metrics.win[2]);close(z.metrics.top3[1],z.metrics.top3[2]);
assert(e.metrics.win[2]<e.metrics.win[1]);assert(e.metrics.top3[2]<e.metrics.top3[1]);
close(e.metrics.win[0],.109375);close(e.metrics.top3[0],.234375);
close(e.metrics.win[1],z.metrics.win[1]);close(e.metrics.top3[1],z.metrics.top3[1]);
const before=JSON.stringify(rows);
assert.deepEqual(courseDistanceGradeStudy(prestart,[...rows].reverse(),contexts,'exact'),e);
assert.equal(JSON.stringify(rows),before);
const selected=courseDistanceGradeStudy(prestart,rows,contexts,'exact',new Set(['20990105|京都|1']));
assert.equal(selected.eligible,1);assert.equal(selected.tested,1);assert.equal(selected.metrics.win,null);
// Exact context mismatch must not contaminate the exact cohort; broader
// predefined zone may reuse 1600m evidence for an 1800m grade.
add(6,1,'京都',west,{distance:1800});
add(6,2,'京都',west,{distance:1801});
add(6,3,'京都',west,{surface:'ダート'});
add(6,4,'京都',west,{noContext:true});
z=courseDistanceGradeStudy(prestart,rows,contexts,'zone');
e=courseDistanceGradeStudy(prestart,rows,contexts,'exact');
assert.equal(z.contextHold,1);assert.equal(e.contextHold,1);
assert.equal(z.tested,25);assert.equal(e.tested,24);
assert.equal(e.groups.find(g=>g.label.includes('1800m')).tested,0);
assert.equal(e.groups.find(g=>g.label.includes('1801m')).metrics.win,null);
assert.equal(z.groups.find(g=>g.label.includes('1801〜2400m')).tested,0);
// Date without timely observation is unavailable even if course matches.
prestart.clear();rows.length=0;contexts.clear();
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)
 add(d,r,'京都',west,{observed:'2099-01-03T10:00:00+09:00'});
add(3,1,'京都',west);
e=courseDistanceGradeStudy(prestart,rows,contexts,'exact');
assert.equal(e.tested,0);assert.equal(e.lateHold,4);assert.equal(e.metrics.top3,null);
// Head count and partial grades are independent validity gates.
prestart.clear();rows.length=0;contexts.clear();
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)
 add(d,r,'京都',[[1,1,1,1],[1,0,1,1],[1,0,0,1],[1,0,0,0],[0,0,0,0]],{n:4});
add(3,1,'京都',west);
add(3,2,'京都',[[7,1,2,3],[0,0,0,0],[0,0,0,0],[0,0,0,0],[1,0,0,0]]);
e=courseDistanceGradeStudy(prestart,rows,contexts,'exact');
assert.equal(e.complete,7);assert.equal(e.tested,0);assert.equal(e.historyHold,4);
"""
        run=subprocess.run(["node","-e",script],text=True,capture_output=True)
        self.assertEqual(run.returncode,0,run.stderr)

    def test_ground_context_compares_only_known_going_in_same_stratum(self):
        helper=JS[JS.index("function factorGradeAgreement("):JS.index("function renderFactorWeightStudy(")]
        script=r"""
const assert=require('node:assert/strict');
function factorIdentity(s){return s.date+'|'+s.track+'|'+s.race;}
""" + helper + r"""
const prestart=new Map(),rows=[],contexts=new Map();
const normal=[[2,1,2,2],[2,0,0,1],[2,0,0,0],[2,0,0,0],[0,0,0,0]];
const reverse=[[2,0,0,0],[2,0,0,0],[2,0,0,1],[2,1,2,2],[0,0,0,0]];
function add(d,r,going,cells=normal,opts={}){
 const date='209901'+String(d).padStart(2,'0'),iso='2099-01-'+String(d).padStart(2,'0');
 const p={date,track:opts.track||'東京',race:r,runnerCount:8,
  capturedAt:iso+'T10:00:00+09:00',scheduledOffAt:iso+'T12:00:00+09:00'};
 const o={date,track:p.track,race:r,runnerCount:8,observedAt:opts.observed||iso+'T14:00:00+09:00',
  counts:Array.from({length:10},(_,i)=> (i===4?cells:normal).map(c=>[...c]))};
 const id=factorIdentity(p);prestart.set(id,{snapshot:p});rows.push({snapshot:o});
 if(!opts.noContext)contexts.set(id,{surface:opts.surface||'芝',distanceM:opts.distance||1600,turn:'左',going});
}
// Earlier dates with distinct patterns under good and heavy conditions.
for(let d=1;d<=5;d++)for(let r=1;r<=(d<=2?3:4);r++){
 add(d,r,'良',normal);add(d,r+6,'重',reverse);
}
let z=groundGradeStudy(prestart,rows,contexts);
assert.equal(z.complete,36);assert.equal(z.eligible,36);assert.equal(z.tested,24);
assert.equal(z.days,3);assert.equal(z.groups.length,2);assert(z.groups.every(g=>g.show));
assert(z.metrics.win[2]<z.metrics.win[1]);assert(z.metrics.top3[2]<z.metrics.top3[1]);
const close=(a,b)=>assert(Math.abs(a-b)<1e-12);
close(z.metrics.win[0],.109375);close(z.metrics.top3[0],.234375);
// Direct held-out loss: both goings contribute equally to the shared pool,
// 6, 10, 14 prior races per going on held-out days 3, 4, 5.
for(const [event,col,k] of [['win',1,1],['top3',3,3]])for(let model=1;model<=2;model++){
 const expected=[6,10,14].reduce((acc,n)=>acc+[normal,reverse].reduce((total,cells)=>{
  return total+cells.slice(0,4).reduce((s,c,g)=>{
   const base=k/8, priorHeads=(model===1?4:2)*n;
   const successes=model===1?(normal[g][col]+reverse[g][col])*n:cells[g][col]*n;
   const p=(successes+12*base)/(priorHeads+12);
   return s+c[col]*(1-p)**2+(c[0]-c[col])*p*p;
  },0)/8;
 },0)/2,0)/3;
 close(z.metrics[event][model],expected);
}
const original=JSON.stringify(rows);
assert.deepEqual(groundGradeStudy(prestart,[...rows].reverse(),contexts),z);
assert.equal(JSON.stringify(rows),original);
const selected=groundGradeStudy(prestart,rows,contexts,new Set(['20990105|東京|1']));
assert.equal(selected.tested,1);assert.equal(selected.metrics.win,null);
// Unknown going, missing context, other surface/zone, and a new going
// cannot borrow the known heavy/good cohort.
add(6,1,'未確認');add(6,2,undefined);add(6,3,'良',normal,{noContext:true});
add(6,4,'良',normal,{surface:'ダート'});add(6,5,'重',reverse,{distance:1801});
add(6,6,'稍重');add(6,7,'不良');
z=groundGradeStudy(prestart,rows,contexts);
assert.equal(z.contextHold,3);assert.equal(z.tested,24);
assert.equal(z.groups.find(g=>g.label.startsWith('ダート')).tested,0);
// Same-going support alone cannot establish an informative paired contrast.
// Other-surface and distance-zone evidence must not enter that comparison.
prestart.clear();rows.length=0;contexts.clear();
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++){
 add(d,r,'良');add(d,r+3,'重',reverse,{surface:'ダート'});
 add(d,r+6,'重',reverse,{distance:1801});
}
add(3,1,'良');
z=groundGradeStudy(prestart,rows,contexts,new Set(['20990103|東京|1']));
assert.equal(z.eligible,1);assert.equal(z.tested,0);assert.equal(z.contrastHold,1);
assert.equal(z.metrics.win,null);
// Alternative going results observed at the test capture do not count.
prestart.clear();rows.length=0;contexts.clear();
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++){
 add(d,r,'良');add(d,r+6,'重',reverse,{observed:'2099-01-03T10:00:00+09:00'});
}
add(3,1,'良');
z=groundGradeStudy(prestart,rows,contexts,new Set(['20990103|東京|1']));
assert.equal(z.tested,0);assert.equal(z.contrastHold,1);assert.equal(z.lateHold,1);
// Current-date same-stratum observations are not training samples.
"""
        run=subprocess.run(["node","-e",script],text=True,capture_output=True)
        self.assertEqual(run.returncode,0,run.stderr)

    def test_pace_race_consistency_and_highest_band_holdout(self):
        helper = JS[JS.index("function factorGradeAgreement("):JS.index("function renderFactorWeightStudy(")]
        script = r"""
const assert=require('node:assert/strict');
function factorIdentity(s){return s.date+'|'+s.track+'|'+s.race;}
""" + helper + r"""
const close=(a,b)=>assert(Math.abs(a-b)<1e-10, a+' != '+b);
const rawWin=[.32,.17,.04,.01],rawTop=[.8,.45,.24,.2],weights=[4,1,2,1];
const cells=weights.map(n=>[n,0,0,0]),original=JSON.stringify([cells,rawWin,rawTop]);
const normalized=paceRaceMarginals(cells,rawWin,rawTop);
close(normalized.win.reduce((s,p,g)=>s+p*weights[g],0),1);
close(normalized.top3.reduce((s,p,g)=>s+p*weights[g],0),3);
assert(normalized.win.every((p,g)=>p>0&&p<=normalized.top3[g]&&normalized.top3[g]<1));
assert.equal(JSON.stringify([cells,rawWin,rawTop]),original);
assert.throws(()=>paceShiftMarginals([0,.1,.2,.3],weights,1));
assert.throws(()=>paceShiftMarginals(rawWin,weights,8));
// A tied field is equal-probability regardless of prior rates.
const tied=paceRaceMarginals([[8,1,2,3],[0,0,0,0],[0,0,0,0],[0,0,0,0]],rawWin,rawTop);
close(tied.win[0],1/8);close(tied.top3[0],3/8);
const prestart=new Map(),rows=[];
const normal=[[2,1,2,2],[2,0,0,1],[2,0,0,0],[2,0,0,0],[0,0,0,0]];
const broad=[[4,1,2,2],[1,0,0,1],[2,0,0,0],[1,0,0,0],[0,0,0,0]];
const narrow=[[1,1,1,1],[3,0,1,2],[2,0,0,0],[2,0,0,0],[0,0,0,0]];
const reversed=[[2,0,0,0],[2,0,0,0],[2,0,0,1],[2,1,2,2],[0,0,0,0]];
function add(d,r,cells=normal,opts={}){
 const date='209901'+String(d).padStart(2,'0'),iso='2099-01-'+String(d).padStart(2,'0');
 const p={date,track:'東京',race:r,runnerCount:opts.n||8,
  capturedAt:iso+'T10:00:00+09:00',scheduledOffAt:iso+'T12:00:00+09:00'};
 const o={date,track:p.track,race:r,runnerCount:p.runnerCount,observedAt:opts.observed||iso+'T14:00:00+09:00',
  counts:Array.from({length:10},()=>cells.map(c=>[...c]))};
 prestart.set(factorIdentity(p),{snapshot:p});rows.push({snapshot:o});
}
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)add(d,r);
add(3,1);
let z=paceGradeStudy(prestart,rows);
assert.equal(z.tested,1);assert.equal(z.metrics.win,null);assert.equal(z.highestBand,null);
for(let r=2;r<=5;r++)add(3,r);
for(let r=1;r<=5;r++){add(4,r,broad);add(5,r,narrow);}
z=paceGradeStudy(prestart,rows);
assert.equal(z.complete,21);assert.equal(z.tested,15);assert.equal(z.days,3);
assert.equal(z.varied,15);assert.equal(z.historyHold,3);assert.equal(z.supportHold,3);
assert.equal(z.show,true);assert.equal(z.sampleTargetMet,false);
close(z.metrics.win[0],.109375);close(z.metrics.top3[0],.234375);
const old=factorCalibrationStudy(prestart,rows,3);
close(z.metrics.top3[1],old.loss); // exactly the same race sample & unadjusted model
assert(z.metrics.win.every(Number.isFinite)&&z.metrics.top3.every(Number.isFinite));
close(z.highestBand.meanHeads,7/3);close(z.highestBand.baseline,7/24);
close(z.highestBand.win,1);close(z.highestBand.top3Share,5/9);
assert.deepEqual(paceGradeStudy(prestart,[...rows].reverse()),z);
const subset=paceGradeStudy(prestart,rows,new Set(['20990105|東京|1']));
assert.equal(subset.complete,1);assert.equal(subset.tested,1); // prior nonselected R still train
assert.equal(subset.metrics.win,null);
for(let r=1;r<=5;r++)add(6,r,reversed);
const later=paceGradeStudy(prestart,rows);
assert.equal(later.tested,20);
close(later.highestBand.win,.75); // no cherry-picking weak outcomes
// Late historical results at exactly capture time cannot train.
prestart.clear();rows.length=0;
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)add(d,r,normal,{observed:'2099-01-03T10:00:00+09:00'});
add(3,1);
z=paceGradeStudy(prestart,rows);
assert.equal(z.tested,0);assert.equal(z.lateHold,4);assert.equal(z.metrics.win,null);
// Absent grade and all-tied cohorts cannot inflate highest-band coverage.
prestart.clear();rows.length=0;
const tie=[[8,1,2,3],[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0]];
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)add(d,r,tie);
for(let d=3;d<=5;d++)for(let r=1;r<=4;r++)add(d,r,tie);
add(6,1,[[7,1,2,3],[0,0,0,0],[0,0,0,0],[0,0,0,0],[1,0,0,0]]);
z=paceGradeStudy(prestart,rows);
assert.equal(z.complete,18);assert.equal(z.tested,12);assert.equal(z.varied,0);
assert.equal(z.highestBand,null);close(z.metrics.win[0],z.metrics.win[2]);
close(z.metrics.top3[0],z.metrics.top3[2]);
"""
        run=subprocess.run(["node","-e",script],text=True,capture_output=True)
        self.assertEqual(run.returncode,0,run.stderr)

    def test_training_granularity_is_paired_and_forward_only(self):
        helper = JS[JS.index("function factorGradeAgreement("):JS.index("function renderFactorWeightStudy(")]
        script = r"""
const assert=require('node:assert/strict');
function factorIdentity(s){return s.date+'|'+s.track+'|'+s.race;}
""" + helper + r"""
const prestart=new Map(),rows=[];
const normal=[[2,1,2,2],[2,0,0,1],[2,0,0,0],[2,0,0,0],[0,0,0,0]];
const reverse=[[2,0,0,0],[2,0,0,0],[2,0,0,1],[2,1,2,2],[0,0,0,0]];
function add(d,r,cells=normal,opts={}){
 const date='209901'+String(d).padStart(2,'0'),iso='2099-01-'+String(d).padStart(2,'0');
 const p={date,track:'東京',race:r,runnerCount:opts.n||8,
  capturedAt:iso+'T10:00:00+09:00',scheduledOffAt:iso+'T12:00:00+09:00'};
 const o={date,track:p.track,race:r,runnerCount:p.runnerCount,observedAt:opts.observed||iso+'T14:00:00+09:00',
  counts:Array.from({length:10},()=>cells.map(c=>[...c]))};
 prestart.set(factorIdentity(p),{snapshot:p});rows.push({snapshot:o});
}
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)add(d,r);
add(3,1);
let study=trainingGradeStudy(prestart,rows);
assert.equal(study.tested,1);assert.equal(study.days,1);
assert.equal(study.metrics.win,null); // suppression applies to both models
assert.equal(study.bands[0].rates,null);
for(let r=2;r<=5;r++)add(3,r);
for(let d=4;d<=5;d++)for(let r=1;r<=5;r++)add(d,r);
study=trainingGradeStudy(prestart,rows);
assert.equal(study.complete,21);assert.equal(study.tested,15);assert.equal(study.days,3);
assert.equal(study.split,15);assert.equal(study.supportHold,3);assert.equal(study.historyHold,3);
assert.equal(study.show,true);assert.equal(study.sampleTargetMet,false);
// Independent direct loss. Each target date uses only 6, 11, 16 prior R.
function direct(col,limit,nPrior,model){
 const base=limit/8;
 return normal.slice(0,4).reduce((sum,c,g)=>{
  const priorHeads=model===1?4*nPrior:2*nPrior;
  const priorSuccess=model===1?(normal[g-g%2][col]+normal[g-g%2+1][col])*nPrior:normal[g][col]*nPrior;
  const p=model===0?base:(priorSuccess+12*base)/(priorHeads+12);
  return sum+c[col]*(1-p)**2+(c[0]-c[col])*p*p;
 },0)/8;
}
for(const [event,col,limit] of [['win',1,1],['top3',3,3]])for(let k=0;k<3;k++){
 const expected=[6,11,16].reduce((s,n)=>s+direct(col,limit,n,k),0)/3;
 assert(Math.abs(study.metrics[event][k]-expected)<1e-12);
}
assert(study.metrics.win[2]<study.metrics.win[1]);
assert.equal(study.bands[0].heads,30);assert.equal(study.bands[0].races,15);
assert.equal(study.bands[0].rates[1],.5);
assert.equal(study.bands[0].rates[3],1);
assert(study.bands[0].rates[0]<.5); // not fitted on the held-out outcomes
assert.deepEqual(trainingGradeStudy(prestart,[...rows].reverse()),study);
const targetIds=new Set(['20990105|東京|1']);
const subset=trainingGradeStudy(prestart,rows,targetIds);
assert.equal(subset.complete,1);assert.equal(subset.tested,1); // earlier nonselected records still train
assert.equal(subset.metrics.top3,null);
const frozen=JSON.stringify(rows);
for(let r=1;r<=5;r++)add(6,r,reverse);
const later=trainingGradeStudy(prestart,rows);
assert.equal(later.tested,20); // reversal included, not selected by result
assert(later.metrics.win[2]>study.metrics.win[2]);
assert.equal(JSON.stringify(rows.slice(0,21)),frozen);
// Past-date data obtained at exactly the next capture time cannot train.
prestart.clear();rows.length=0;
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)add(d,r,normal,{observed:'2099-01-03T10:00:00+09:00'});
add(3,1);
study=trainingGradeStudy(prestart,rows);
assert.equal(study.tested,0);assert.equal(study.lateHold,4);
assert.equal(study.metrics.win,null);
// Fully tied grade stays eligible; pooled/full heads match exactly.
prestart.clear();rows.length=0;
const tie=[[8,1,2,3],[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0]];
for(let d=1;d<=2;d++)for(let r=1;r<=3;r++)add(d,r,tie);
for(let d=3;d<=5;d++)for(let r=1;r<=4;r++)add(d,r,tie);
study=trainingGradeStudy(prestart,rows);
assert.equal(study.tested,12);assert.equal(study.split,0);
assert.equal(study.metrics.win[0],study.metrics.win[1]);
assert.equal(study.metrics.win[1],study.metrics.win[2]);
"""
        run=subprocess.run(["node","-e",script],text=True,capture_output=True)
        self.assertEqual(run.returncode,0,run.stderr)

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
