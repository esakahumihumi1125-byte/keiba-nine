"""Read-only multi-day result comparison; synthetic responses, no provider calls."""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_100yen_review_ui import HTML, JS


class MethodRangeReviewTests(unittest.TestCase):
    def test_range_controls_and_bounded_resume(self):
        self.assertIn('id="arcAnalysisExtend" hidden disabled',HTML)
        self.assertIn('さらに7日（最大28日）',HTML)
        if not shutil.which("node"):
            self.skipTest("node unavailable")
        buttons=JS[JS.index("function setMailButtons("):JS.index("function referenceHitStat(")]
        render=JS[JS.index("function renderMethodAnalysis("):JS.index("function validateMailResultComparison(")]
        handlers=JS[JS.index("$('arcAnalysisCohort').onchange="):JS.index("$('arcAnalysisExtend').onclick=()=>loadMethodRange(true);")+len("$('arcAnalysisExtend').onclick=()=>loadMethodRange(true);")]
        harness=r"""
const assert=require('node:assert/strict');
const controls=new Map();
const $=id=>{if(!controls.has(id))controls.set(id,{disabled:false,
  hidden:false,value:'',textContent:'',replaceChildren(){},setAttribute(){}});return controls.get(id);};
let methodRequest=0,methodDay=null,methodWeek=null,methodScope='day';
const today='2026-12-31';
$('day').value='2026-12-27';
const validDay=v=>/^\d{4}-\d{2}-\d{2}$/.test(v);
const renderAllocationStudy=()=>{},renderMethodFailures=()=>{},renderMethodDiagnostics=()=>{},renderStageTransitions=()=>{};
const methodPairedRows=()=>({paired:[],rows:[]});
const calls=[];
let failDate=null,resolvePending=null,holdDate=null;
const fetch=async(url,opts)=>{
  assert.equal(opts.credentials,'same-origin');assert.equal(opts.cache,'no-store');
  assert.equal(opts.headers['X-Keiba-Request'],'private');
  assert.equal(opts.method,undefined);
  assert.ok(url.startsWith('/api/owner-mail-result-comparison?date='));
  const date=url.split('=')[1];calls.push(date);
  if(date===holdDate)await new Promise(resolve=>{resolvePending=resolve;});
  if(date===failDate)return {ok:false};
  // An empty valid day is counted as fetched, never as a missed race.
  return {ok:true,json:async()=>({date,races:date.endsWith('24')?[]:[{track:'京都',race:1}]})};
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
  failDate='2026-12-18';
  await $('arcAnalysisExtend').onclick();
  assert.equal(methodWeek.requested,14);assert.equal(methodWeek.completed,9);
  assert.equal(methodWeek.stopped,true);
  assert.match($('arcAnalysisStatus').textContent,/未取得日は集計対象外/);
  assert.equal($('arcAnalysisExtend').textContent,'未取得日を再開');
  assert.equal(calls.length,9);
  failDate=null;
  const before=calls.length;
  await $('arcAnalysisExtend').onclick();
  assert.equal(calls.length-before,5);
  assert.equal(methodWeek.completed,14);
  assert.equal(methodWeek.stopped,false);
  const successful=methodWeek.rows.map(r=>r.reviewDay);
  assert.equal(new Set(successful).size,successful.length);
  await $('arcAnalysisExtend').onclick();assert.equal(methodWeek.completed,21);
  await $('arcAnalysisExtend').onclick();assert.equal(methodWeek.completed,28);
  assert.equal($('arcAnalysisExtend').hidden,true);
  const finalCount=calls.length;
  await $('arcAnalysisExtend').onclick();assert.equal(calls.length,finalCount);
  $('arcAnalysisDay').onclick();
  assert.equal(methodScope,'day');assert.equal($('arcAnalysisExtend').hidden,true);
  // Cancelling discards late results and never launches a second request.
  holdDate='2026-12-26';
  const pending=$('arcAnalysisWeek').onclick();
  assert.equal($('arcAnalysisWeek').disabled,true);
  assert.equal($('arcAnalysisExtend').disabled,true);
  const cancelledCount=calls.length;
  $('arcAnalysisDay').onclick();resolvePending();await pending;
  assert.equal(methodScope,'day');
  assert.equal(calls.length,cancelledCount);
  assert.equal($('arcAnalysisWeek').disabled,false);
  // Date validity bound applies to every added date as well as the start.
  assert.equal(methodRangeDates('2026-01-02',28).length,4);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        result=subprocess.run(["node","-e",harness],text=True,capture_output=True)
        self.assertEqual(result.returncode,0,result.stderr)


if __name__=="__main__":
    unittest.main()
