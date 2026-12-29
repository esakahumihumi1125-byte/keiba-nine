"""Selected-date factor capture display on synthetic observations only."""
from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which("node"), "Node required for browser display test")
class FactorCaptureCoverageTests(unittest.TestCase):
    def test_coverage_counts_missing_zero_and_roster_mismatch(self):
        src = (Path(__file__).resolve().parents[1] / "scripts" /
               "owner_auto_forecast_ui.py").read_text(encoding="utf-8")
        self.assertIn('id="autoFactorCaptureCoverageRows"', src)
        self.assertIn('id="autoFactorCaptureRaceCoverage"', src)
        self.assertIn('id="autoFactorRaceCompletenessRows"', src)
        js = src[src.index("const FACTOR_OBS_STORAGE="):
                 src.index("function savedWorkoutLocksDay(day){")]
        harness = r"""
const assert=require('node:assert/strict');
const cache=new Map(),elements=new Map();
const $=id=>{if(!elements.has(id))elements.set(id,{});return elements.get(id);};
const localStorage={getItem:k=>cache.get(k)??null,setItem:(k,v)=>cache.set(k,v)};
""" + js + r"""
function entry(day,race,partial){
 const iso=day.slice(0,4)+'-'+day.slice(4,6)+'-'+day.slice(6);
 const horses=Array.from({length:4},(_,i)=>{
  const slots=Array.from({length:10},()=>['未評価',null]);
  slots[0]=['S',300000];
  if(i===0||!partial)slots[1]=['C',0];
  return {number:i+1,slots};
 });
 return {signature:'a'.repeat(64),snapshot:{
  version:'owner-factor-observation-lock-1',policyVersion:'research-6',
  date:day,track:'東京',race,capturedAt:iso+'T08:00:00+09:00',
  scheduledOffAt:iso+'T12:00:00+09:00',sourceKind:'same-request-seven-factor-research',
  status:'partial',factorKeys:FACTOR_OBS_KEYS,runnerCount:4,horses,researchOnly:true,
  formalScoreReady:false,officialJraVerified:false,actualPurchase:false}};
}
const day='20990101',rows=[entry(day,1,true),entry(day,2,false),entry('20990102',1,true)];
const raw=JSON.stringify(rows);
localStorage.setItem(FACTOR_OBS_STORAGE,raw);
const selected=savedFactorObservations(day).selected;
const c=factorCaptureCoverage(selected);
assert.deepEqual(FACTOR_OBS_MODELED,[0,1,2,3,4,7,8]);
const completeness=factorRaceCompleteness(selected);
assert.equal(completeness.possible,56);assert.equal(completeness.assessed,13);
assert.equal(completeness.fullHeads,0);assert.equal(completeness.fullRaces,0);
assert.deepEqual(completeness.rows[0].gaps[0],{name:'近走',missing:3});
assert.equal(completeness.rows[0].assessed,5);assert.equal(completeness.rows[1].assessed,8);
assert.ok(completeness.rows.every(r=>r.gaps.every(g=>!['血統','枠・斤量','馬体重'].includes(g.name))));
const full=entry(day,4,false);
for(const h of full.snapshot.horses)for(const j of FACTOR_OBS_MODELED)h.slots[j]=['C',0];
validateFactorObservation(full);
const partial=entry(day,3,false);
for(const j of FACTOR_OBS_MODELED)partial.snapshot.horses[0].slots[j]=['C',0];
validateFactorObservation(partial);
const before=JSON.stringify([full,partial]);
const sample=factorRaceCompleteness([full,partial]);
assert.equal(sample.assessed,41);assert.equal(sample.possible,56);
assert.equal(sample.fullHeads,5);assert.equal(sample.fullRaces,1);
assert.deepEqual(sample.rows.map(r=>r.race),[3,4]);assert.deepEqual(sample.rows[1].gaps,[]);
assert.equal(JSON.stringify([full,partial]),before);
renderFactorRaceCompleteness([full,partial]);
assert.match($('autoFactorRaceCompletenessStatus').textContent,/評価済 41\/56枠/);
assert.match($('autoFactorRaceCompletenessRows').textContent,/対象7項目の未評価なし/);
assert.equal(c.heads,8);assert.equal(c.races,2);
assert.equal(c.factors.length,10);
assert.deepEqual(c.factors[0],{name:'調教',assessed:8,complete:2,partial:0,missing:0});
assert.deepEqual(c.factors[1],{name:'近走',assessed:5,complete:1,partial:1,missing:0});
assert.deepEqual(c.factors[2],{name:'コース・距離',assessed:0,complete:0,partial:0,missing:2});
const runners=nums=>nums.map(number=>({number}));
const report={date:day,raceCount:3,races:[
 {track:'東京',race:1,runners:runners([4,2,3,1])},
 {track:'東京',race:2,runners:runners([1,2,3,5])},
 {track:'東京',race:3,runners:runners([1,2,3,4])}
]};
showSavedFactorObservations(day,report);
assert.match($('autoFactorCaptureRaceCoverage').textContent,/馬番一致 1R｜馬番差異 1R｜比較保留 0R｜未保存 1R/);
assert.match($('autoFactorCaptureCoverageRows').textContent,/近走：評価済 5\/8頭｜全頭 1R・一部 1R・未評価 0R/);
assert.equal($('autoFactorCaptureVerify').disabled,false);
assert.match($('autoFactorRaceCompletenessStatus').textContent,/評価済 13\/56枠/);
assert.match($('autoFactorRaceCompletenessRows').textContent,/東京1R：評価済 5\/28枠/);
assert.match($('autoFactorRaceCompletenessRows').textContent,/東京2R：評価済 8\/28枠/);
assert.ok($('autoFactorRaceCompletenessRows').textContent.includes('\n\n'));
assert.equal(localStorage.getItem(FACTOR_OBS_STORAGE),raw);
report.races[0].runners=runners([1,1,3,4]);
showSavedFactorObservations(day,report);
assert.match($('autoFactorCaptureRaceCoverage').textContent,/比較保留 1R/);
showSavedFactorObservations('20990102',report);
assert.match($('autoFactorCaptureRaceCoverage').textContent,/比較は未確認です（保存済み 1R）/);
assert.match($('autoFactorCaptureCoverageRows').textContent,/近走：評価済 1\/4頭/);
assert.match($('autoFactorRaceCompletenessStatus').textContent,/評価済 5\/28枠/);
assert.ok(!$('autoFactorRaceCompletenessRows').textContent.includes('東京2R'));
showSavedFactorObservations('20990103');
assert.match($('autoFactorCaptureCoverageRows').textContent,/精度は未集計/);
assert.match($('autoFactorRaceCompletenessStatus').textContent,/未保存/);
assert.equal($('autoFactorRaceCompletenessRows').textContent,'');
assert.equal($('autoFactorCaptureVerify').disabled,true);
assert.equal(localStorage.getItem(FACTOR_OBS_STORAGE),raw);
localStorage.setItem(FACTOR_OBS_STORAGE,'{broken');
showSavedFactorObservations(day,report);
assert.match($('autoFactorCaptureCoverageRows').textContent,/確認できません/);
assert.match($('autoFactorCaptureRaceCoverage').textContent,/保留/);
assert.match($('autoFactorRaceCompletenessStatus').textContent,/確認できません/);
assert.equal($('autoFactorRaceCompletenessRows').textContent,'');
assert.equal(localStorage.getItem(FACTOR_OBS_STORAGE),'{broken');
"""
        subprocess.run(["node", "-e", harness], check=True,
                       text=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
