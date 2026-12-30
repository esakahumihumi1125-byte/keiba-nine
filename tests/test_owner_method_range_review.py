"""Read-only multi-day result comparison; synthetic responses, no provider calls."""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_100yen_review_ui import HTML, JS


class MethodRangeReviewTests(unittest.TestCase):
    def run_node(self,harness):
        if not shutil.which("node"):
            self.skipTest("node unavailable")
        result=subprocess.run(["node","-e",harness],text=True,capture_output=True)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_range_controls_and_bounded_resume(self):
        self.assertIn('id="arcAnalysisExtend" hidden disabled',HTML)
        self.assertIn('id="arcAnalysisExtend28" hidden disabled',HTML)
        self.assertIn('<option value="365">365日間</option>',HTML)
        buttons=JS[JS.index("function setMailButtons("):JS.index("function referenceHitStat(")]
        render=JS[JS.index("function renderMethodAnalysis("):JS.index("function validateMailResultComparison(")]
        last="$('arcAnalysisExtend28').onclick=()=>loadMethodRange(true,28);"
        handlers=JS[JS.index("$('arcAnalysisCohort').onchange="):JS.index(last)+len(last)]
        harness=r"""
const assert=require('node:assert/strict');
const controls=new Map();
const $=id=>{if(!controls.has(id))controls.set(id,{disabled:false,
  hidden:false,value:'',textContent:'',replaceChildren(){},setAttribute(){}});return controls.get(id);};
const methodRangeTargets=[28,90,180,365];
let methodRequest=0,methodDay=null,methodWeek=null,methodScope='day',methodTarget=28;
const today='2026-12-31';
$('day').value='2026-12-27';
$('arcAnalysisTarget').value='28';
const validDay=v=>/^\d{4}-\d{2}-\d{2}$/.test(v);
const renderAllocationStudy=()=>{},renderMethodFailures=()=>{},renderMethodDiagnostics=()=>{},renderStageTransitions=()=>{};
const methodPairedRows=()=>({paired:[],rows:[]});
const calls=[];
let failDate=null,resolvePending=null,holdDate=null,active=0;
const fetch=async(url,opts)=>{
  assert.equal(++active,1);
  try{
   assert.equal(opts.credentials,'same-origin');assert.equal(opts.cache,'no-store');
   assert.equal(opts.headers['X-Keiba-Request'],'private');
   assert.equal(opts.method,undefined);
   assert.ok(url.startsWith('/api/owner-mail-result-comparison?date='));
   const date=url.split('=')[1];calls.push(date);
   if(date===holdDate)await new Promise(resolve=>{resolvePending=resolve;});
   if(date===failDate)return {ok:false};
   // An empty valid day is counted as fetched, never as a missed race.
   return {ok:true,json:async()=>({date,races:date.endsWith('24')?[]:[{track:'京都',race:1}]})};
  }finally{active--;}
};
const validateMailResultComparison=(b,d)=>{assert.equal(b.date,d);return b;};
"""+buttons+render+handlers+r"""
(async()=>{
  renderMethodAnalysis();
  assert.equal($('arcAnalysisExtend').hidden,true);
  methodDay={day:'2026-12-27',source:'jrdb_result_mail',rows:[{track:'京都',race:1}],requested:1,completed:1,withRecords:1,start:'2026-12-27'};
  await $('arcAnalysisWeek').onclick();
  assert.equal(methodWeek.completed,7);assert.equal(methodWeek.requested,7);
  assert.equal(calls.length,6);assert.equal(methodWeek.withRecords,6);
  assert.equal(methodWeek.rows.length,6);
  assert.equal($('arcAnalysisExtend').hidden,false);
  assert.equal($('arcAnalysisExtend').disabled,false);
  assert.equal($('arcAnalysisExtend28').hidden,false);
  const noRead=calls.length;
  $('arcAnalysisTarget').value='365';$('arcAnalysisTarget').onchange();
  assert.equal(calls.length,noRead);
  assert.match($('arcAnalysisRangeCoverage').textContent,/取得 7\/363日/);
  assert.match($('arcAnalysisRangeCoverage').textContent,/保存なし 1日/);
  failDate='2026-12-18';
  await $('arcAnalysisExtend28').onclick();
  assert.equal(methodWeek.requested,35);assert.equal(methodWeek.completed,9);
  assert.equal(methodWeek.stopped,true);
  assert.match($('arcAnalysisStatus').textContent,/未取得日は集計対象外/);
  assert.match($('arcAnalysisExtend').textContent,/未取得日を再開/);
  assert.equal($('arcAnalysisExtend28').hidden,true);
  assert.equal(calls.length,9);
  failDate=null;
  // Partial 28-day attempt resumes in <=7-day chunks, without rereading successes.
  while(methodWeek.completed<methodWeek.requested){
   const before=calls.length;
   await $('arcAnalysisExtend').onclick();
   assert.ok(calls.length-before<=7);
  }
  assert.equal(methodWeek.completed,35);
  assert.equal(methodWeek.stopped,false);
  // A smaller target cannot discard the live report or silently reset it.
  $('arcAnalysisTarget').value='28';$('arcAnalysisTarget').onchange();
  assert.equal(methodTarget,365);
  assert.equal($('arcAnalysisTarget').value,'365');
  const before=calls.length;
  await $('arcAnalysisExtend28').onclick();
  assert.equal(calls.length-before,28);assert.equal(methodWeek.completed,63);
  while(methodWeek.completed<363){
   const before=calls.length;
   await $('arcAnalysisExtend28').onclick();
   assert.ok(calls.length-before<=28);
  }
  assert.equal(methodWeek.completed,363);
  assert.equal(methodWeek.requested,363);
  const successful=methodWeek.rows.map(r=>r.reviewDay);
  assert.equal(new Set(successful).size,successful.length);
  assert.equal($('arcAnalysisExtend').hidden,true);
  assert.equal($('arcAnalysisExtend28').hidden,true);
  const finalCount=calls.length;
  await $('arcAnalysisExtend').onclick();assert.equal(calls.length,finalCount);
  $('arcAnalysisDay').onclick();
  assert.equal(methodScope,'day');assert.equal($('arcAnalysisExtend').hidden,true);
  $('arcAnalysisTarget').value='90';$('arcAnalysisTarget').onchange();
  assert.equal(methodTarget,90);
  // Cancelling discards late results and never launches a second request.
  holdDate='2026-12-26';
  const pending=$('arcAnalysisWeek').onclick();
  assert.equal($('arcAnalysisWeek').disabled,true);
  assert.equal($('arcAnalysisExtend').disabled,true);
  assert.equal($('arcAnalysisTarget').disabled,true);
  const cancelledCount=calls.length;
  $('arcAnalysisDay').onclick();resolvePending();await pending;
  assert.equal(methodScope,'day');
  assert.equal(calls.length,cancelledCount);
  assert.equal($('arcAnalysisWeek').disabled,false);
  // Date validity bound applies to every added date as well as the start.
  assert.equal(methodRangeDates('2026-01-02',365).length,4);
  assert.equal(methodRangeDates('2026-12-31',365).length,365);
  assert.deepEqual(methodRangeDates('2025-01-01',365),[]);
  // Progress never extends past the desired target or today.
  assert.equal(methodRangeDates('2026-12-31',366).length,365);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        self.run_node(harness)

    def test_months_only_include_observed_days_and_valid_same_budget_rows(self):
        validate=JS[JS.index("function validAllocationStudy("):JS.index("function checkedMailRow(")]
        metrics=JS[JS.index("function allocationStudyMetrics("):JS.index("function renderAllocationStudy(")]
        dates=JS[JS.index("function methodRangeDates("):JS.index("$('arcAnalysisTarget').onchange=")]
        harness=r"""
const assert=require('node:assert/strict');
const today='2026-12-31';
const validDay=v=>/^\d{4}-\d{2}-\d{2}$/.test(v);
"""+validate+metrics+dates+r"""
const plan={points:4,status:'candidate_compared',candidateHit:true,candidateReturnedYen:1000,
 allocationStudy:{version:'arc-same-budget-allocation-1',status:'compared',
 cap200:{points:2,candidateHit:true,candidateReturnedYen:2000},
 cap300:{points:2,candidateHit:true,candidateReturnedYen:3000}}};
assert.equal(validAllocationStudy(plan),true);
const pending={points:4,status:'result_pending',candidateHit:null,candidateReturnedYen:null};
const report={day:'2026-12-02',completed:34,requested:50,rows:[
 {reviewDay:'2026-12-01',final:plan},{reviewDay:'2026-11-15',final:pending}
]};
const m=allocationStudyMonths(report,'final');
assert.deepEqual(m.map(x=>x.month),['2026-12','2026-11','2026-10']);
assert.deepEqual(m.map(x=>x.fetched),[2,30,2]);
assert.deepEqual(m.map(x=>x.n),[1,0,0]);
assert.deepEqual(m.map(x=>x.saved),[1,1,0]);
assert.deepEqual(m[0].stats.map(x=>x.stake),[400,400,400]);
assert.deepEqual(m[0].stats.map(x=>x.returned),[1000,2000,3000]);
assert.deepEqual(m[1].stats.map(x=>x.stake),[0,0,0]);
assert.equal(m[1].count.pending,1);
"""
        self.run_node(harness)


if __name__=="__main__":
    unittest.main()
