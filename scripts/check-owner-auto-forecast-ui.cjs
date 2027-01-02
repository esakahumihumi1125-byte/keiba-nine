/* Owner-only auto-draft mobile UI: synthetic DOM and local receipt preservation. */
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const js=fs.readFileSync('/tmp/keiba-owner-auto-forecast.js','utf8');
{
 const sandbox={};vm.createContext(sandbox);
 const start=js.indexOf('function workoutTop3Research(');
 const end=js.indexOf('function validateWorkoutProviderComparison(',start);
 assert.ok(start>0&&end>start);
 vm.runInContext(js.slice(start,end)+'\nglobalThis.top3Check=workoutTop3Research;',sandbox);
 const check=sandbox.top3Check;
 const rows=[{providerStatus:'complete_provisional_order',comparedRunnerCount:7}];
 const top3Research={method:'training-band-vs-within-band-top3-v1',comparedRaceCount:1,
  improvedRaceCount:1,unchangedRaceCount:0,worsenedRaceCount:0,
  baselineCapturePercent:66.67,refinedCapturePercent:83.33,differencePercentagePoints:16.67,
  researchOnly:true,officialJraVerified:false,modelCalibrated:false,
  resultsSigned:false,newProviderRequests:0};
 assert.equal(check({top3Research},rows)?.comparedRaceCount,1);
 for(const change of [{officialJraVerified:true},{modelCalibrated:true},{resultsSigned:true},
  {comparedRaceCount:2},{improvedRaceCount:2},{differencePercentagePoints:-16.67},
  {refinedCapturePercent:101},{baselineCapturePercent:null},{newProviderRequests:1}]){
  assert.equal(check({top3Research:{...top3Research,...change}},rows),null);
 }
 assert.equal(check({},rows),null);
 assert.equal(check({top3Research},[{providerStatus:'pending',comparedRunnerCount:0}]),null);
}

// Live 10-factor gate status is a verified, read-only progress display.
// A fabricated pass, missing race, stale date, extra row or nonzero ticket
// must NEVER be shown as a real formal score or JRA verification.
{
 const sandbox={};vm.createContext(sandbox);
 const start=js.indexOf('function formalGateShadowStatus(');
 const end=js.indexOf('function renderTenHeader(',start);
 assert.ok(start>0&&end>start);
 vm.runInContext(js.slice(start,end)+'\nglobalThis.formalShadowCheck=formalGateShadowStatus;',sandbox);
 const check=sandbox.formalShadowCheck;
 const original={
  raceCount:1,races:[{track:'東京',race:1,status:'provisional_draft'}],
  formalGateShadow:{
   version:'owner-live-formal-shadow-1',date:'20990101',raceCount:1,
   prestartFormalGateRuns:1,blockedMissingEvidenceRaces:1,
   pastOffRaces:0,rosterOrTimeUnavailableRaces:0,
   verifiedFormalFactorCount:0,verifiedTotalScoreCount:0,
   formalTrifectaCount:0,officialJraVerified:false,
   overallPredictionReady:false,bettingReady:false,
   researchOnly:true,privateOwnerOnly:true,newProviderRequests:0,
   ticketsIssued:0,changesExistingDrafts:false,
   changesExistingReceipts:false,
   races:[{track:'東京',race:1,status:'blocked_missing_verified_evidence',
    formalScoreReady:false,officialJraVerified:false,bettingReady:false}]
  }
 };
 const good=check(original,'20990101');
 assert.match(good,/発走前の照合試験 1\/1R/);
 assert.match(good,/正式採点 0R／正式3連単 0点/);
 assert.match(check({...original,formalGateShadow:undefined},'20990101'),
  /未確認/);
 assert.match(check(original,'20990102'),/未確認/);
 for(const mutate of [
  x=>x.formalTrifectaCount=1,
  x=>x.verifiedTotalScoreCount=1,
  x=>x.officialJraVerified=true,
  x=>x.blockedMissingEvidenceRaces=0,
  x=>x.races.push(structuredClone(x.races[0])),
  x=>x.races[0].track='京都',
  x=>x.races[0].status='review_only',
  x=>x.races[0].formalScoreReady=true,
  x=>x.newProviderRequests=1,
 ]){
  const fake=structuredClone(original);
  mutate(fake.formalGateShadow);
  assert.match(check(fake,'20990101'),/未確認/,
   'inconsistent or upgraded source must fail UI display closed');
 }
 assert.equal(original.formalGateShadow.ticketsIssued,0);
}
// Optional numeric factors must not corrupt older snapshots or promote a total.
{
 const sandbox={draftExpiredOnDevice:()=>false};vm.createContext(sandbox);
 const start=js.indexOf('const AUTO_FACTOR_REASONS=');
 const end=js.indexOf('function renderTenHorse(',start);
 assert.ok(start>=0&&end>start);
 vm.runInContext(js.slice(start,end)+'\nglobalThis.checkAuto=automaticFactorRace;globalThis.checkSeven=sevenFactorRace;globalThis.eligibleResearchFactorPanel=eligibleResearchFactorPanel;',sandbox);
 const score=(weight)=>({score:80,points:weight*.8,grade:'A',weight,reason:'staff_relative_midrank'});
 const row={track:'東京',race:1,postTime:'12:00',status:'scored',reason:null,
  horses:[1,2,3,4].map(number=>({number,factors:{course_distance:{...score(17),reason:'distance_only_match'},ground:{...score(12),reason:'ground_soft_mudder_1'},pace:{...score(17),reason:'pace_balanced'},jockey_stable:score(10),rotation:{...score(1),reason:'rotation_14_56'}}}))};
 const data={automaticFactorScores:{version:'owner-automatic-factor-scores-3',policyVersion:'research-6',
  date:'20990101',maximumPoints:57,factorKeys:['pace','jockey_stable','rotation','course_distance','ground'],capturedAt:'2099-01-01T09:00:00+09:00',
  modelCalibrated:false,officialJraVerified:false,overallPredictionReady:false,
  newProviderRequests:0,races:[row]}};
 const fullRace={postTime:'12:00',runners:[1,2,3,4].map(number=>({number}))};
 const check=value=>sandbox.checkAuto(value,'2099-01-01',
  {...row,runners:fullRace.runners});
 assert.equal(check(data).horses.length,4);
 assert.equal(sandbox.checkAuto(data,'20990101',{...row,runners:fullRace.runners}).horses.length,4);
 const priorDay=structuredClone(data);
 priorDay.automaticFactorScores.capturedAt='2098-12-31T20:00:00+09:00';
 assert.equal(check(priorDay).horses.length,4);
 const utc=structuredClone(data);
 utc.automaticFactorScores.capturedAt='2099-01-01T02:59:00Z';
 assert.equal(check(utc).horses.length,4);
 const visible=sandbox.eligibleResearchFactorPanel;
 // Populated pre-start races must not hide the four-factor drilldown.
 assert.equal(visible(check(data),'2099-01-01',fullRace,false,false),true);
 assert.equal(visible(check(data),'2099-01-01',fullRace,true,false),false);
 assert.equal(visible(check(data),'2099-01-01',fullRace,false,true),false);
 assert.equal(visible(null,'2099-01-01',fullRace,false,false),false);
 assert.equal(check({}),null);
 for(const mutate of [
  x=>x.date='20990102', x=>x.officialJraVerified=true,
  x=>x.capturedAt='2099-01-01T09:00:00',
  x=>x.capturedAt='2099-01-01T12:00:00+09:00',
  x=>x.capturedAt='2099-01-01T03:01:00Z',
  x=>x.capturedAt='2099-01-02T09:00:00+09:00',
  x=>x.races.push(structuredClone(row)),x=>x.races[0].postTime='13:00',
  x=>x.races.push(null), x=>x.races[0].horses[0]=null,
  x=>x.races[0].horses[0]=[],
  x=>x.races[0].horses[1].number=1,
  x=>x.races[0].horses[0].factors.pace.points=17,
  x=>x.races[0].horses[0].factors.pace.grade='S',
  x=>x.races[0].horses[0].factors.pace.score=null,
  x=>x.races[0].horses[0].factors.pace.reason='pace_fast',
  x=>x.races[0].horses[0].factors.pace.reason='pace_course_context_missing',
  x=>x.races[0].horses[0].factors.pace.reason='staff_relative_midrank',
  x=>x.races[0].horses[0].factors.pace={score:null,points:null,grade:'未評価',weight:17,reason:'styles_missing'},
  x=>x.races[0].horses[0].factors.rotation.reason='<script>',
  x=>x.races[0].horses[0].factors.rotation.reason='previous_date_missing',
  x=>x.races[0].horses[0].factors.course_distance.reason='staff_relative_midrank',
  x=>x.races[0].horses[0].factors.ground.reason='ground_good_not_scored',
  x=>x.races[0].horses[0].factors.jockey_stable.reason='distance_only_match',
  x=>x.races[0].horses[0].factors.rotation={score:null,points:null,grade:'未評価',weight:1,reason:'rotation_14_56'},
   x=>x.races[0].horses[0].factors.course_distance.reason='unsafe',
   x=>x.races[0].horses[0].factors.ground.points=12,
   x=>x.races[0].horses[0].factors.ground.reason='fake',
   x=>x.factorKeys.push('invalid'),
 ]){const bad=structuredClone(data);mutate(bad.automaticFactorScores);assert.equal(check(bad),null);}
 for(const [suffix,score,points,grade] of [
  ['match',85,14.45,'S'],['adjacent',65,11.05,'B'],
  ['far',40,6.8,'C'],['versatile',75,12.75,'A']
 ]){
  const secondary=structuredClone(data);
  const reason='distance_secondary_only_'+suffix;
  secondary.automaticFactorScores.races[0].horses[0].factors.course_distance={score,points,grade,weight:17,reason};
  assert.equal(check(secondary).horses[0].factors.course_distance.reason,reason);
  secondary.automaticFactorScores.races[0].horses[0].factors.course_distance=
   {score:null,points:null,grade:'未評価',weight:17,reason};
  assert.equal(check(secondary),null);
 }
 for(const [scenario,score,points,grade] of [
  ['fast',55,9.35,'B'],['slow',70,11.9,'A'],['balanced',67.5,11.475,'B']
 ]){
  const fallback=structuredClone(data);
  const reason='pace_rank_fallback_'+scenario;
  for(const h of fallback.automaticFactorScores.races[0].horses)
   h.factors.pace={score,points,grade,weight:17,reason};
  assert.equal(check(fallback).horses[0].factors.pace.reason,reason);
  const mixed=structuredClone(fallback);
  mixed.automaticFactorScores.races[0].horses[0].factors.pace.reason='pace_balanced';
  assert.equal(check(mixed),null);
  for(const h of fallback.automaticFactorScores.races[0].horses)
   h.factors.pace={score:null,points:null,grade:'未評価',weight:17,reason};
  assert.equal(check(fallback),null);
 }
 const missing=structuredClone(data);
 missing.automaticFactorScores.races[0].horses[0].factors.rotation=
  {score:null,points:null,grade:'未評価',weight:1,reason:'previous_date_missing'};
 assert.equal(check(missing).horses[0].factors.rotation.points,null);
 for(const [reason,score,points,grade] of [
  ['rotation_reference_14_56',80,.8,'A'],
  ['rotation_reference_7_90',65,.65,'B'],
  ['rotation_reference_outside',50,.5,'C']
 ]){
  const reference=structuredClone(data);
  reference.automaticFactorScores.races[0].horses[0].factors.rotation={score,points,grade,weight:1,reason};
  assert.equal(check(reference).horses[0].factors.rotation.reason,reason);
 }
 const conflict=structuredClone(missing);
 conflict.automaticFactorScores.races[0].horses[0].factors.rotation.reason='previous_date_crossfeed_conflict';
 assert.equal(check(conflict).horses[0].factors.rotation.points,null);
 const conflictScored=structuredClone(data);
 conflictScored.automaticFactorScores.races[0].horses[0].factors.rotation.reason='previous_date_crossfeed_conflict';
 assert.equal(check(conflictScored),null);
 missing.automaticFactorScores.races[0].horses[1].factors.ground=
  {score:null,points:null,grade:'未評価',weight:12,reason:'ground_good_not_scored'};
 assert.equal(check(missing).horses[1].factors.ground.points,null);
 const partial=structuredClone(data);
 for(const h of partial.automaticFactorScores.races[0].horses){
  h.factors.pace={score:null,points:null,grade:'未評価',weight:17,reason:'pace_course_unsupported'};
 }
 partial.automaticFactorScores.races[0].horses[0].factors.rotation=
  {score:null,points:null,grade:'未評価',weight:1,reason:'previous_date_order_conflict'};
 const contextMissing=structuredClone(partial);
 for(const h of contextMissing.automaticFactorScores.races[0].horses)
  h.factors.pace.reason='pace_course_context_missing';
 assert.ok(check(contextMissing));
 const mixedMissing=structuredClone(contextMissing);
 mixedMissing.automaticFactorScores.races[0].horses[0].factors.pace.reason='styles_missing';
 assert.equal(check(mixedMissing),null);
 const partialRace=check(partial);
 assert.ok(partialRace,'known unassessed reasons must not hide other factor scores');
 assert.equal(partialRace.horses[0].factors.pace.points,null);
 assert.equal(partialRace.horses[0].factors.rotation.points,null);
 assert.equal(partialRace.horses[0].factors.course_distance.points.toFixed(2),'13.60');
 sandbox.dom=(tag,textContent,className)=>({tag,textContent,className,children:[],
  append(...nodes){this.children.push(...nodes)}});
 vm.runInContext('globalThis.renderFactors=renderAutomaticFactors;',sandbox);
 const partialPanel=sandbox.renderFactors(partialRace);
 assert.match(partialPanel.children[0].textContent,/全頭分 3\/5項目/);
 assert.match(partialPanel.children[2].textContent,/最大57点分の参考採点/);
 assert.match(partialPanel.children[2].textContent,/比較条件が異なります/);
 assert.match(sandbox.renderFactors(check(data)).children[0].textContent,/全頭分 5\/5項目/);
 assert.match(partialPanel.children[1].textContent,/距離 4\/4頭｜展開 0\/4頭/);
 assert.match(partialPanel.children[1].textContent,/ローテ 3\/4頭/);
 assert.ok(partialPanel.children[3].children.some(n=>
  n.textContent?.includes('障害・直線コース')));

 // Independent 3-scenario sensitivity: correct roster, primary score,
 // model tables and front fraction, without changing the primary score.
 const sensitivity=structuredClone(data);
 const sensitivityRow=sensitivity.automaticFactorScores.races[0];
 const triples=[[6.8,10.2,14.45],[9.35,11.9,13.6],
  [14.45,11.9,9.35],[12.75,10.2,6.8]];
 for(let i=0;i<4;i++){
  const q=[40,55,85,75][i];
  sensitivityRow.horses[i].factors.pace={score:q,points:triples[i][0],
   grade:['C','B','S','A'][i],weight:17,reason:'pace_fast'};
 }
 sensitivityRow.paceScenarioStudy={
  version:'owner-pace-scenario-sensitivity-1',primaryScenario:'fast',
  providerScenario:'slow',runnerCount:4,weight:17,researchOnly:true,
  modelCalibrated:false,officialJraVerified:false,predictionReady:false,
  changesExistingScores:false,changesExistingReceipts:false,ticketsIssued:0,
  newProviderRequests:0,horses:triples.map((t,i)=>({number:i+1,
   fastPoints:t[0],balancedPoints:t[1],slowPoints:t[2]}))};
 const findScenario=value=>sandbox.renderFactors(check(value)).children
  .find(x=>x.className==='pace-scenario-study');
 const sensitivityPanel=findScenario(sensitivity);
 assert.ok(sensitivityPanel);
 assert.match(sensitivityPanel.children[0].textContent,/展開3パターン/);
 assert.match(sensitivityPanel.children[1].textContent,/ハイ／JRDB予想ペース：スロー（仮説と異なる）/);
 assert.match(sensitivityPanel.children[3].textContent,/ハイ 6.80／平均 10.20／スロー 14.45｜差 7.65点/);
 assert.match(sensitivityPanel.children[2].textContent,/買い目には反映しません/);
 const indexView=structuredClone(sensitivity);
 indexView.automaticFactorScores.races[0].paceScenarioStudy.indexComparison={
  version:'owner-pace-style-index-comparison-1',scenario:'slow',runnerCount:4,
  sameSource:true,modelCalibrated:false,agreedPairs:6,disagreedPairs:0,tiedPairs:0,
  horses:[11.9,11.05,10.2,9.35].map((v,i)=>({number:i+1,indexPoints:v}))
 };
 const comparison=findScenario(indexView).children.find(x=>x.className==='pace-index-comparison');
 assert.ok(comparison);
 assert.match(comparison.children[1].textContent,/一致 6組／不一致 0組／同点を含む 0組/);
 assert.match(comparison.children[2].textContent,/脚質 14.45点／テン・上がり 11.90点/);
 for(const mutate of [x=>x.scenario='fast',x=>x.agreedPairs=5,x=>x.sameSource=false,
  x=>x.horses[0].indexPoints=12.9,x=>x.horses[0].number=2,x=>x.horses[0].rawIndex=31]){
  const broken=structuredClone(indexView);mutate(broken.automaticFactorScores.races[0].paceScenarioStudy.indexComparison);
  const panel=findScenario(broken);
  assert.ok(panel);assert.equal(panel.children.some(x=>x.className==='pace-index-comparison'),false);
 }
 const consensus=structuredClone(sensitivity);
 consensus.automaticFactorScores.races[0].paceScenarioStudy.providerScenario='fast';
 assert.match(findScenario(consensus).children[1].textContent,/仮説と一致/);
 consensus.automaticFactorScores.races[0].paceScenarioStudy.providerScenario=null;
 assert.match(findScenario(consensus).children[1].textContent,/未確認/);
 for(const change of [
  x=>x.primaryScenario='slow',x=>x.providerScenario='unknown',
  x=>x.horses[0].fastPoints=7,x=>x.horses[0].slowPoints=15,
  x=>x.horses[0].number=2,x=>x.horses.pop(),
  x=>x.predictionReady=true,x=>x.ticketsIssued=1,x=>x.newProviderRequests=1,
  x=>x.changesExistingScores=true,x=>x.runnerCount=9
 ]){
  const bad=structuredClone(sensitivity);
  change(bad.automaticFactorScores.races[0].paceScenarioStudy);
  assert.ok(check(bad));
  assert.equal(findScenario(bad),undefined);
 }
 const fallbackStudy=structuredClone(sensitivity);
 for(const h of fallbackStudy.automaticFactorScores.races[0].horses)
  h.factors.pace.reason='pace_rank_fallback_fast';
 assert.equal(findScenario(fallbackStudy),undefined);
 assert.equal(findScenario(data),undefined,'older server response has no scenario panel');

 // Source-bound 7-factor subtotal: same 4 runners, only research coverage.
 const partialRows=[1,2,3,4].map(number=>({
  number,researchSubtotal:77.6,assessedWeight:90,unassessedWeight:10,
  unassessedFactors:['pedigree','draw_weight','body_condition'],
  finalScore100:null,overallGrade:'未評価',overallRank:null
 }));
 const sevenDay={
  raceCount:1,tenFactorPreview:{races:[{
   track:'東京',race:1,runnerCount:4,horses:[1,2,3,4].map(number=>({
    number,provisionalScoreReady:true,provisionalPoints33:32,
    grades:{training:'S',recent:'A'},
    provisionalBreakdown:{training:30,recent:2}
   }))
  }]},
  sevenFactorCoverage:{
   version:'owner-seven-factor-coverage-1',policyVersion:'research-6',
   date:'20990101',raceCount:1,maximumPossibleAssessedWeight:90,
   remainingUnmappedWeight:10,modelCalibrated:false,
   researchOnly:true,privateOwnerOnly:true,officialJraVerified:false,
   overallPredictionReady:false,publishable:false,bettingReady:false,
   autoPurchase:false,ticketsIssued:0,changesExistingDrafts:false,
   changesExistingReceipts:false,newProviderRequests:0,
   races:[{track:'東京',race:1,status:'partial',horses:partialRows}]
  }
 };
 const provisional={...fullRace,track:'東京',race:1,status:'provisional_draft',
  runners:fullRace.runners.map(h=>({...h,training:'S',recent:'A'}))};
 const researchScore=check(data);
 const good=sandbox.checkSeven(sevenDay,'2099-01-01',provisional,researchScore);
 assert.equal(good.get(1).researchSubtotal,77.6);
 // A prestart 2-factor HOLD may display source evidence without any
 // ranking, betting, purchasing, HMAC ticket or final 100pt grade.
 const heldSeven=structuredClone(sevenDay);
 heldSeven.sevenFactorCoverage.heldPartialRaceCount=1;
 heldSeven.sevenFactorCoverage.heldCoverageNeverRanksOrBets=true;
 heldSeven.sevenFactorCoverage.races[0].status='partial_held';
 heldSeven.sevenFactorCoverage.races[0].heldResearchNeverFormsTickets=true;
 heldSeven.sevenFactorCoverage.races[0].horses[0].researchSubtotal=75.6;
 heldSeven.sevenFactorCoverage.races[0].horses[0].assessedWeight=87;
 heldSeven.sevenFactorCoverage.races[0].horses[0].unassessedWeight=13;
 heldSeven.sevenFactorCoverage.races[0].horses[0].unassessedFactors.push('recent');
 for(const h of heldSeven.tenFactorPreview.races[0].horses){
  h.provisionalScoreReady=false;
  h.provisionalPoints33=null;
  h.provisionalBreakdown={training:null,recent:null};
 }
 heldSeven.tenFactorPreview.races[0].horses[0].grades.recent='未評価';
 const heldRace={...provisional,status:'hold',reason:'missing_factors',
  points:0,amountYen:0,tickets:[],
  runners:provisional.runners.map((h,i)=>({...h,recent:i===0?'未評価':h.recent}))};
 const heldPartial=sandbox.checkSeven(heldSeven,'2099-01-01',heldRace,researchScore);
 assert.equal(heldPartial.get(1).researchSubtotal,75.6);
 assert.equal(heldPartial.get(1).assessedWeight,87);
 assert.equal(heldPartial.get(1).overallRank,null);
 assert.equal(heldPartial.get(1).finalScore100,null);
 assert.equal(sandbox.checkSeven(heldSeven,'2099-01-01',
  {...heldRace,points:4},researchScore),null);
 assert.equal(sandbox.checkSeven(heldSeven,'2099-01-01',
  {...heldRace,reason:'after_provisional_off'},researchScore),null);
 assert.equal(sandbox.checkSeven(heldSeven,'2099-01-02',heldRace,researchScore),null);
 // Remaining three slots are SOURCE availability, not 10pt aptitude.
 const withMaterials=structuredClone(sevenDay);
 withMaterials.sevenFactorCoverage.remainingFactorFieldsOnly=true;
 withMaterials.sevenFactorCoverage.racedayBodyWeightFromDayRead=false;
 for(const h of withMaterials.sevenFactorCoverage.races[0].horses){
  h.remainingMaterialReadiness={
   pedigree:'fields_observed',draw_weight:'fields_missing',
   body_condition:'raceday_bodyweight_not_available'
  };
  h.remainingEvidenceIsNotScore=true;
 }
 const materialFlags=new Map([1,2,3,4].map(number=>[
  number,{pedigree:true,draw_weight:false}
 ]));
 const verified=sandbox.checkSeven(withMaterials,'2099-01-01',
  provisional,researchScore,materialFlags);
 assert.equal(verified.get(1).remainingMaterialReadiness.pedigree,'fields_observed');
 assert.equal(verified.get(1).remainingMaterialReadiness.draw_weight,'fields_missing');
 assert.equal(verified.get(1).remainingMaterialReadiness.body_condition,
  'raceday_bodyweight_not_available');
 assert.equal(verified.get(1).finalScore100,null);
 const wrongSource=new Map(materialFlags);
 wrongSource.set(1,{pedigree:false,draw_weight:false});
 assert.equal(sandbox.checkSeven(withMaterials,'2099-01-01',
  provisional,researchScore,wrongSource),null);
 const forged=structuredClone(withMaterials);
 forged.sevenFactorCoverage.races[0].horses[0].
  remainingMaterialReadiness.body_condition='ready';
 assert.equal(sandbox.checkSeven(forged,'2099-01-01',
  provisional,researchScore,materialFlags),null);
 const changed=structuredClone(sevenDay);
 changed.sevenFactorCoverage.races[0].horses[0].researchSubtotal=88;
 assert.equal(sandbox.checkSeven(changed,'2099-01-01',provisional,researchScore),null);
 const official=structuredClone(sevenDay);
 official.sevenFactorCoverage.officialJraVerified=true;
 assert.equal(sandbox.checkSeven(official,'2099-01-01',provisional,researchScore),null);
 assert.equal(sandbox.checkSeven(sevenDay,'2099-01-02',provisional,researchScore),null);
 assert.equal(sandbox.checkSeven(sevenDay,'2099-01-01',
  {...provisional,status:'hold'},researchScore),null);
}
// Reproduce real Safari HTMLElement.children: HTMLCollection is array-like,
// not an Array and intentionally has no .slice/.filter methods. The former
// top held-R shortcut called card.children.slice(1) and threw after an
// otherwise successful private API response, hiding valid live predictions.
{
 const sandbox={};vm.createContext(sandbox);
 const start=js.indexOf('function quickReferencePicks(');
 const end=js.indexOf('function render(input,day)',start);
 assert.ok(start>0&&end>start);
 vm.runInContext(js.slice(start,end)+
  '\nglobalThis.readPicks=quickReferencePicks;',sandbox);
 const card={children:Object.assign(Object.create(null),{
  length:3,
  0:{className:'',textContent:'東京 1R｜参考'},
  1:{className:'picks',textContent:'1着 1・2番'},
  2:{className:'muted',textContent:'正式予想ではありません'}
 })};
 assert.equal(card.children.slice,undefined);
 const picks=Array.from(sandbox.readPicks(card));
 assert.deepEqual(picks,['1着 1・2番']);
 assert.equal(card.children[1].textContent,'1着 1・2番');
}
// Live optional /tka failures are visible, but never the raw HTTP
// exception, a provider row or a false JRA-verified going assessment.
{
 const sandbox={};vm.createContext(sandbox);
 const start=js.indexOf('const GOING_FAILURE_LABELS=');
 const end=js.indexOf('function recordRetentionStatus(',start);
 assert.ok(start>0&&end>start);
 vm.runInContext(js.slice(start,end)+
  '\n globalThis.sourceReadProof=sourceReadProof;',sandbox);
 const ordinary={
  raceCount:36,sourceReadCount:4,draftCount:5,holdCount:31,
  researchReceiptCount:5,
  raceContext:{conditionProviderReadCount:1,
   conditionProviderFetchStatus:'unavailable',
   conditionProviderFailureCode:'provider_response_contract'}
 };
 const proof=sandbox.sourceReadProof(ordinary);
 assert.match(proof,/基本データ/);
 assert.match(proof,/馬場補助資料は保留/);
 assert.match(proof,/応答形式/);
 assert.match(proof,/馬場12点は無理に採点せず/);
 const bad=structuredClone(ordinary);
 bad.raceContext.conditionProviderFailureCode=
  'provider_response_contract PRIVATE_APIKEY_HORSE_NAME';
 const unknown=sandbox.sourceReadProof(bad);
 assert.match(unknown,/詳細未確認/);
 assert.doesNotMatch(unknown,/PRIVATE_APIKEY/);
 const good=structuredClone(ordinary);
 good.raceContext.conditionProviderFetchStatus='received';
 good.raceContext.conditionProviderFailureCode='none';
 assert.match(sandbox.sourceReadProof(good),/馬場補助資料も受信/);
 assert.match(sandbox.sourceReadProof(good),/JRA公式照合は別/);
}
const STORAGE='keiba-nine-owner-server-receipts-v1';
const CORE_STORAGE='keiba-nine-owner-three-core-receipts-v1';
const FIVE_STORAGE='keiba-nine-owner-five-core-receipts-v1';
const STAFF_STUDY_STORAGE='keiba-nine-owner-staff-study-sessions-v1';
const R6_STORAGE='keiba-nine-owner-research6-draft-receipts-v1';
const SPARSE_STORAGE='keiba-nine-owner-sparse-five-reference-receipts-v1';
const day='20990101', date='2099-01-01';
const pairs=[['S','S',8,'S'],['S','A',7,'A'],['A','A',6,'A'],
 ['A','B',5,'B'],['B','B',4,'B'],['B','C',3,'C'],['C','C',2,'C']];
const runners=pairs.map(([training,recent,twoFactorPoints,twoFactorGrade],i)=>({
 number:i+1,training,recent,twoFactorPoints,twoFactorGrade,
 weightedResearchPoints:30*({S:3,A:2,B:1,C:0}[training])+
                         3*({S:3,A:2,B:1,C:0}[recent]),
 pastFourthCorner:'insufficient',comparisonRank:i+1
}));
const first=[1,2],second=[1,2,3,4,5],third=[1,2,3,4,5,6,7];
const tickets=[];
for(const a of first)for(const b of second)for(const c of third)
 if(a!==b&&a!==c&&b!==c)tickets.push([a,b,c]);
const sortedTickets=tickets.slice().sort((a,b)=>a[0]-b[0]||a[1]-b[1]||a[2]-b[2]);
const POLICY=[
 ['training','調教',30,true],['recent','近走',3,true],
 ['course_distance','コース・距離',17,true],['pace','展開・脚質',17,true],
 ['ground','馬場',12,true],['pedigree','血統',6,false],
 ['draw_weight','枠・斤量',3,false],['jockey_stable','騎手・厩舎',10,false],
 ['rotation','ローテ',1,false],['body_condition','馬体重',1,false]
];
function withTenPreview(r){
 r.tenFactorPreview={
  version:'owner-ten-factor-contract-1',policyVersion:'research-6',
  factorCount:10,totalWeight:100,normalization:'weighted_mean_over_100',
  scoreUnit:'0_to_100',gradeThresholds:{S:85,A:70,B:55},
  researchOnly:true,overallPredictionReady:false,officialJraVerified:false,
  autoPurchase:false,fullPredictionRaceCount:0,
  requiredForOverall:'all_ten_verified_before_start',
  factors:POLICY.map(([key,label,weight,core])=>({key,label,weight,core})),
  raceCount:r.races.length,
  races:r.races.map(row=>({
   track:row.track,race:row.race,runnerCount:row.runners.length,
   overallReady:false,fullTenFactorCount:0,
   sourceGradeMode:'two_factor_provisional_only',
   trainingLedRecheckIsWinPick:false,
   trainingLedRecheckNeeds:['course_distance','pace','ground'],
   trainingLedRecheckNumbers:(row.status==='provisional_draft'
    ?row.runners.filter(h=>['S','A'].includes(h.training)&&
      ['B','C'].includes(h.recent)).map(h=>h.number).sort((a,b)=>a-b):[]),
   horses:row.runners.map(h=>{
    const grades=Object.fromEntries(POLICY.map(([key])=>
     [key,key==='training'?h.training:key==='recent'?h.recent:'未評価']));
    const provisionalWeight=POLICY.reduce((sum,[key,,weight])=>
     sum+(['training','recent'].includes(key)&&grades[key]!=='未評価'?weight:0),0);
    const missing=POLICY.map(([key])=>key).filter(key=>grades[key]==='未評価');
    const priorityMissingFactors=POLICY.filter(([key])=>missing.includes(key))
     .slice().sort((a,b)=>b[2]-a[2]).map(([key])=>key);
    const units={S:3,A:2,B:1,C:0};
    const active=row.status==='provisional_draft';
    const provisionalBreakdown={
     training:active&&grades.training!=='未評価'?units[grades.training]*10:null,
     recent:active&&grades.recent!=='未評価'?units[grades.recent]:null,
    };
    const provisionalScoreReady=Object.values(provisionalBreakdown)
     .every(value=>value!==null);
    return {number:h.number,grades,score:null,overallGrade:'未評価',
     provisionalBreakdown,provisionalScoreReady,
     provisionalPoints33:provisionalScoreReady
      ?provisionalBreakdown.training+provisionalBreakdown.recent:null,
     provisionalMaxPoints:33,
     overallRank:null,verifiedFactorCount:0,
     provisionalFactorCount:['training','recent'].filter(k=>grades[k]!=='未評価').length,
     provisionalWeightCapacity:provisionalWeight,
     unassessedWeightCapacity:100-provisionalWeight,
     verifiedWeightCapacity:0,priorityMissingFactors,missing};
   })
  }))
 };
 return r;
}
function withSourcePassport(r){
 const source=new Map(r.sourceMaterials.races.map(x=>[x.track+'|'+x.race,x]));
 const course=new Map(r.raceContext.races.map(x=>[x.track+'|'+x.race,x]));
 const drafts=new Map(r.races.map(x=>[x.track+'|'+x.race,x]));
 r.sourcePassport={
  version:'owner-day-source-passport-1',policyVersion:'research-6',
  raceCount:r.races.length,sourceAuditAvailable:true,
  observedMaterialRaces:r.sourceMaterials.races.length,
  gradedFactors:0,verifiedPredictions:0,
  independentJraVerified:false,purchaseReady:false,newProviderRequests:0,
  reason:'unvalidated_source_observations_only',
  races:r.tenFactorPreview.races.map(ten=>{
   const id=ten.track+'|'+ten.race,material=source.get(id),context=course.get(id);
   const original=drafts.get(id);
   return {
    track:ten.track,race:ten.race,draftStatus:original.status,
    programmeRunnerCount:material?material.runnerCount:ten.runnerCount,
    provisionalTrainingCount:ten.horses.filter(h=>h.grades.training!=='未評価').length,
    provisionalRecentCount:ten.horses.filter(h=>h.grades.recent!=='未評価').length,
    sourceMaterialsObserved:!!material,
    additionalFieldCounts:material?structuredClone(material.counts):null,
    courseContextPresent:context.courseInfoPresent,
    goingContextPresent:context.goingAvailable,
    raceDayBodyweightVerifiedCount:0,officialJraVerified:false,
    verifiedFactorCount:0,
    unassessedFactorKeys:POLICY.slice(2).map(x=>x[0]),
    completeTenFactorReady:false,independentResultsConnected:false,
    purchaseReady:false
   };
  })
 };
 return r;
}
const research=()=>({
 version:'jrdb-owner-auto-draft-1',date:day,researchOnly:true,
 privateOwnerOnly:true,officialJraVerified:false,
 overallPredictionReady:false,bettingReady:false,autoPurchase:false,
 sourceReadCount:4,unitYen:100,raceCount:1,draftCount:1,holdCount:0,holdReasons:{},
 weightedResearchOrder:'training30_recent3',weightedResearchMax:99,
 weightedResearchPolicy:'research-5',
 serverStamped:true,captureAuditVerified:false,researchReceiptCount:1,
 archiveEnabled:false,archiveRecordCount:0,archiveConflictCount:0,
 raceContext:{
  version:'race-context-1',date:day,raceCount:1,courseInfoPresentCount:1,
  goingAvailableCount:1,raceConditionsVerified:false,predictionReady:false,
  conditionProviderReadCount:1,conditionProviderFetchStatus:'received',
  races:[{
   track:'東京',race:1,surface:'芝',distance_m:2000,turn:'左',
   going:'重',goingAvailable:true,conditionSnapshotPresent:true,
   conditionUpdateRecorded:true,courseInfoPresent:true,
   horseCourseSuitabilityAssessed:false,
   horseGoingSuitabilityAssessed:false,predictionReady:false
  }]
 },
 sourceMaterials:{version:'owner-draft-material-coverage-1',status:'unavailable',
  observedFactorSlots:0,gradedNewFactors:0,officialJraVerified:false,races:[]},
 races:[{
  track:'東京',race:1,status:'provisional_draft',reason:'two_factor_only',
  postTime:'12:00',horseCount:runners.length,
  researchOnly:true,officialJraVerified:false,
  overallPredictionReady:false,bettingReady:false,autoPurchase:false,
  runners,first,second,third,tickets,points:40,amountYen:4000
 }]
});
function resultWith(signature){
 const result=research();
 result.researchReceipts=[{
  signature, snapshot:{
   date,track:'東京',race:1,sourceKind:'prestart-locked',
   actualPurchase:false,lockedAt:'2099-01-01T09:00:00+09:00',
   scheduledOffAt:'2099-01-01T12:00:00+09:00',
   trifectaTickets:sortedTickets,trioTickets:[],
   scheduleVerified:false,predictionVerified:false
  }
 }];
 return withSourcePassport(withTenPreview(result));
}
function heldReasonBreakdownFixture(){
 const result=resultWith('d'.repeat(64)),row=result.races[0];
 // Do not modify shared synthetic runner fixture used by other tests.
 row.runners=structuredClone(row.runners);
 Object.assign(row,{status:'hold',reason:'missing_factors',
  first:[],second:[],third:[],tickets:[],points:0,amountYen:0});
 result.draftCount=0;result.holdCount=1;
 result.holdReasons={missing_factors:1};
 result.researchReceipts=[];result.researchReceiptCount=0;
 const update=(index,missingTraining,missingRecent,reasons)=>{
  const horse=row.runners[index];
  if(missingTraining)horse.training='未評価';
  if(missingRecent)horse.recent='未評価';
  horse.missingReasons=reasons;
  horse.twoFactorGrade='未評価';
  horse.twoFactorPoints=null;
  horse.weightedResearchPoints=null;
  horse.comparisonRank=null;
 };
 update(0,false,true,['only_one_usable_run']);
 update(1,false,true,['no_linked_recent_record']);
 update(2,false,true,['insufficient_scored_runs']);
 update(3,true,true,['missing_training_indices','no_usable_history']);
 update(4,true,false,['no_linked_training_record']);
 // Intact supported C/C is NOT a missing-grade or source shortage.
 return withSourcePassport(withTenPreview(result));
}
function heldTie48Fixture(){
 const data=resultWith('e'.repeat(64)),race=data.races[0];
 const groups=[['S',1],...Array.from({length:4},(_,i)=>['A',i+2]),
               ...Array.from({length:5},(_,i)=>['B',i+6])];
 race.runners=groups.map(([training,number])=>{
  const x={S:3,A:2,B:1}[training],twoFactorPoints=x+2;
  return {number,training,recent:'C',
   twoFactorPoints,twoFactorGrade:twoFactorPoints>=4?'B':'C',
   weightedResearchPoints:30*x,pastFourthCorner:'insufficient',
   comparisonRank:x===3?1:x===2?2:6};
 });
 Object.assign(race,{
  status:'hold',reason:'ambiguous_equal_grade_boundary',
  horseCount:10,first:[],second:[],third:[],tickets:[],
  points:0,amountYen:0
 });
 data.draftCount=0;data.holdCount=1;
 data.holdReasons={ambiguous_equal_grade_boundary:1};
 data.researchReceipts=[];data.researchReceiptCount=0;
 data.heldTie48Research={
  version:'owner-held-tie-48-preview-1',date:day,raceCount:1,
  reviewedPrestartTieHolds:1,unsignedReferenceCount:1,
  races:[{
   track:'東京',race:1,status:'unsplit_complete_two_factor_hold',
   completeRunnerCount:10,allTiedScoreBoundariesUnsplit:true,
   first:[1],second:[1,2,3,4,5],third:[1,2,3,4,5,6,7,8,9,10],
   points:32,researchOnly:true,officialJraVerified:false,
   formalScoreReady:false,predictionReady:false,bettingReady:false,
   receiptIssued:false,actualPurchase:false
  }],
  researchOnly:true,privateOwnerOnly:true,officialJraVerified:false,
  formalTenFactorReady:false,predictionReady:false,bettingReady:false,
  changesExistingDrafts:false,changesExistingReceipts:false,
  newProviderRequests:0,ticketsIssued:0
 };
 return withSourcePassport(withTenPreview(data));
}
function tiedTwoFactorFixture(){
 const data=resultWith('e'.repeat(64)),race=data.races[0];
 race.runners=structuredClone(race.runners);
 const top=race.runners[0];
 for(const i of [1,2]){
  const h=race.runners[i];
  Object.assign(h,{
   training:top.training,recent:top.recent,
   twoFactorGrade:top.twoFactorGrade,twoFactorPoints:top.twoFactorPoints,
   weightedResearchPoints:top.weightedResearchPoints,comparisonRank:1
  });
 }
 Object.assign(race,{status:'hold',reason:'ambiguous_equal_grade_boundary',
  first:[],second:[],third:[],tickets:[],points:0,amountYen:0});
 data.draftCount=0;data.holdCount=1;
 data.holdReasons={ambiguous_equal_grade_boundary:1};
 data.researchReceipts=[];data.researchReceiptCount=0;
 return withSourcePassport(withTenPreview(data));
}
function boundedRecentFixture(){
 // One prestart race has enough training bands to prove the membership
 // groups, even though four recent grades are missing. It MUST remain a
 // held two-factor forecast with zero signed tickets.
 const data=resultWith('a'.repeat(64)),race=data.races[0];
 const bands=[['S','未評価'],['S','C'],['A','未評価'],['A','S'],
              ['B','未評価'],['B','C'],['C','未評価']];
 race.runners=structuredClone(race.runners).map((h,i)=>{
  const [training,recent]=bands[i];
  return {...h,training,recent,twoFactorGrade:'未評価',
   twoFactorPoints:null,weightedResearchPoints:null,comparisonRank:null,
   missingReasons:recent==='未評価'?['no_linked_recent_record']:[]};
 });
 Object.assign(race,{status:'hold',reason:'missing_factors',
  first:[],second:[],third:[],tickets:[],points:0,amountYen:0});
 data.draftCount=0;data.holdCount=1;data.holdReasons={missing_factors:1};
 data.researchReceipts=[];data.researchReceiptCount=0;
 data.uncertainRecentResearch={
  version:'owner-uncertain-recent-preview-1',date:day,raceCount:1,
  reviewedPrestartMissingFactorRaces:1,safeResearchPreviewCount:1,
  races:[{track:'東京',race:1,status:'bounded_recent_uncertainty_only',
   first:[1,2],second:[1,2,4,3],third:[1,2,4,3,5,6,7],
   points:30,missingRecentCount:4,assessedTrainingCount:7,
   eachCutoffProvenForAllRecentGrades:true,
   officialJraVerified:false,formalScoreReady:false,predictionReady:false,
   bettingReady:false,receiptIssued:false,actualPurchase:false}],
  researchOnly:true,privateOwnerOnly:true,independentJraVerified:false,
  officialJraVerified:false,formalTenFactorReady:false,predictionReady:false,
  bettingReady:false,changesExistingDrafts:false,
  changesExistingReceipts:false,newProviderRequests:0,ticketsIssued:0
 };
 return withSourcePassport(withTenPreview(data));
}
function full36RaceDraft(){
 // Three-venue, 36R fixture: 1 prestart signed draft and 35 later holds.
 // Never fabricate historical rankings for post-off races.
 const data=resultWith('a'.repeat(64));
 const first=data.races[0],ten=data.tenFactorPreview.races[0],
  context=data.raceContext.races[0],passport=data.sourcePassport.races[0];
 const coords=['東京','京都','福島'].flatMap(track=>
  Array.from({length:12},(_,i)=>({track,race:i+1})));
 data.races=coords.map(({track,race},i)=>i===0?structuredClone(first):{
  ...structuredClone(first),track,race,status:'hold',
  reason:'after_provisional_off',runners:[],first:[],second:[],third:[],
  tickets:[],points:0,amountYen:0
 });
 data.raceCount=36;data.draftCount=1;data.holdCount=35;
 data.holdReasons={after_provisional_off:35};
 data.tenFactorPreview.races=coords.map(({track,race},i)=>
  i===0?structuredClone(ten):{
   ...structuredClone(ten),track,race,runnerCount:0,horses:[],
   trainingLedRecheckNumbers:[]});
 data.tenFactorPreview.raceCount=36;
 data.raceContext.races=coords.map(({track,race})=>({
  ...structuredClone(context),track,race,
 }));
 data.raceContext.raceCount=36;
 data.raceContext.courseInfoPresentCount=coords.length;
 data.raceContext.goingAvailableCount=coords.length;
 data.sourcePassport.races=coords.map(({track,race},i)=>
  i===0?structuredClone(passport):{
   ...structuredClone(passport),track,race,draftStatus:'hold',
   programmeRunnerCount:0,provisionalTrainingCount:0,
   provisionalRecentCount:0,
  });
 data.sourcePassport.raceCount=36;
 return data;
}
function full36EligibleDrafts(){
 // All 36 slots show a mechanically generated prestart draft, using a
 // synthetic private response only; never imply actual JRA confirmation.
 const data=full36RaceDraft();
 const template=structuredClone(data.races[0]);
 const ten=structuredClone(data.tenFactorPreview.races[0]);
 const passport=structuredClone(data.sourcePassport.races[0]);
 const receipt=structuredClone(data.researchReceipts[0]);
 data.races=data.races.map(row=>({
  ...structuredClone(template),track:row.track,race:row.race,
 }));
 data.tenFactorPreview.races=data.races.map(row=>({
  ...structuredClone(ten),track:row.track,race:row.race,
 }));
 data.sourcePassport.races=data.races.map(row=>({
  ...structuredClone(passport),track:row.track,race:row.race,
 }));
 data.researchReceipts=data.races.map(row=>({
  signature:receipt.signature,
  snapshot:{...structuredClone(receipt.snapshot),track:row.track,race:row.race}
 }));
 data.researchReceiptCount=36;
 data.draftCount=36;data.holdCount=0;data.holdReasons={};
 return data;
}
function full35WithGap(){
 const data=full36RaceDraft();
 const except=x=>!(x.track==='福島'&&x.race===6);
 data.races=data.races.filter(except);
 data.raceCount=35;data.holdCount=34;
 data.holdReasons={after_provisional_off:34};
 data.tenFactorPreview.races=data.tenFactorPreview.races.filter(except);
 data.tenFactorPreview.raceCount=35;
 data.raceContext.races=data.raceContext.races.filter(except);
 data.raceContext.raceCount=35;
 data.raceContext.courseInfoPresentCount=35;
 data.raceContext.goingAvailableCount=35;
 data.sourcePassport.races=data.sourcePassport.races.filter(except);
 data.sourcePassport.raceCount=35;
 return data;
}
function full36MixedHolds(){
 const data=full36RaceDraft();
 data.races[12].reason='missing_factors'; // 京都 1R
 data.races[24].reason='ambiguous_equal_grade_boundary'; // 福島 1R
 data.holdReasons={
  after_provisional_off:33,
  missing_factors:1,
  ambiguous_equal_grade_boundary:1,
 };
 return data;
}
function researchBand(samples,hits,complete){
 if(!complete)return ['未評価','incomplete_history'];
 if(samples<3)return ['未評価','sample_below_three'];
 if(samples===5&&hits===0)return ['C','observed_five_without_top_three'];
 if(hits>=2&&3*hits>=2*samples)return ['S','observed_two_thirds_top_three'];
 if(hits>=1&&3*hits>=samples)return ['A','observed_one_third_top_three'];
 return ['B','observed_limited_top_three'];
}
function populateHistoricalBands(report){
 const history=report.ownerRunnerHistory;
 report.historicalEvidenceBands={
  version:'owner-condition-evidence-hypothesis-1',
  sourceVersion:'owner-runner-course-going-observation-2',
  minComparableSamples:3,courseDistanceWeight:20,goingWeight:12,
  evidenceBandsNotSuitability:true,negativeBandNeverExcludesRebound:true,
  researchOnly:true,privateOwnerOnly:true,officialJraVerified:false,
  overallScoreReady:false,winnerPickReady:false,bettingReady:false,
  raceCount:history.raceCount,
  races:history.races.map(row=>({
   track:row.track,race:row.race,runnerCount:row.runnerCount,
   overallScoreReady:false,winnerPickReady:false,
   runners:row.runners.map(h=>{
    const c=researchBand(h.comparableRuns,h.comparableTopThreeRuns,
     h.historyLookupComplete);
    const g=!h.currentGoingRecorded?['未評価','current_going_unknown']:
     !h.historyLookupComplete||h.knownGoingRuns!==h.comparableRuns
      ?['未評価','incomplete_history']
      :researchBand(h.matchingCurrentGoingRuns,
        h.matchingCurrentGoingTopThreeRuns,true);
    return {number:h.number,courseEvidenceBand:c[0],courseReason:c[1],
      goingEvidenceBand:g[0],goingReason:g[1]};
   })
  }))
 };
 return report;
}
function populatePace(report){
 const paceRaces=report.ownerRunnerHistory.races.map(row=>{
  const proposed=row.runners.map(h=>({
   number:h.number,pastFourthCorner:runners.find(x=>x.number===h.number)
    ?.pastFourthCorner||'insufficient'
  }));
  const count=label=>proposed.filter(x=>x.pastFourthCorner===label).length;
  const front=count('frontObserved'),back=count('backObserved'),
        mixed=count('mixedObserved'),unknown=count('insufficient');
  const adequate=row.runnerCount>=3&&(row.runnerCount-unknown)>=3&&
   5*(row.runnerCount-unknown)>=3*row.runnerCount;
  const scenario=!adequate?'coverage_insufficient':front===0?'no_front_observed':
   front===1?'single_front_observed':front===2?'two_front_observed':
   'multiple_front_observed';
  const rows=proposed.map(v=>{
   let band='未評価',reason='insufficient_position_coverage';
   if(adequate&&v.pastFourthCorner!=='insufficient'){
    if(scenario==='single_front_observed'){
     [band,reason]=v.pastFourthCorner==='frontObserved'?
       ['S','possible_single_front_advantage']:
       ['B','low_observed_front_pressure'];
    }else if(scenario==='two_front_observed'){
     [band,reason]=v.pastFourthCorner==='frontObserved'?
       ['A','two_front_candidates']:['B','uncertain_chase_scenario'];
    }else if(scenario==='multiple_front_observed'){
     [band,reason]=v.pastFourthCorner==='backObserved'?
       ['A','possible_late_run_if_pressured']:
       v.pastFourthCorner==='frontObserved'?
        ['B','multiple_front_candidates']:['B','mixed_position_under_pressure'];
    }else{
     [band,reason]=['未評価','no_observed_front_candidate'];
    }
   }
   return {...v,scenarioFitBand:band,reason};
  });
  return {track:row.track,race:row.race,runnerCount:row.runnerCount,
   frontObserved:front,backObserved:back,mixedObserved:mixed,
   insufficient:unknown,coverageAdequate:adequate,
   pacePressureScenario:scenario,runners:rows,
   paceForecastReady:false,gradeReady:false,bettingReady:false};
 });
 report.paceScenarioHypotheses={
  version:'owner-pace-scenario-hypothesis-1',raceCount:paceRaces.length,
  races:paceRaces,factorWeight:20,minObservedFieldShare:'3/5',
  minObservedRunners:3,researchOnly:true,privateOwnerOnly:true,
  officialJraVerified:false,scenarioNotActualPace:true,
  bandNotVerifiedFactorGrade:true,overallScoreReady:false,
  winnerPickReady:false,bettingReady:false
 };
 return report;
}
function populateReboundReview(report,sourceRunners=runners){
 const results=report.ownerRunnerHistory.races.map(row=>{
  const course=report.historicalEvidenceBands.races.find(
   x=>x.track===row.track&&x.race===row.race);
  const pace=report.paceScenarioHypotheses.races.find(
   x=>x.track===row.track&&x.race===row.race);
  const watch=sourceRunners.filter(h=>['S','A'].includes(h.training)&&
   ['B','C'].includes(h.recent)).map(h=>{
    const c=course.runners.find(x=>x.number===h.number);
    const p=pace.runners.find(x=>x.number===h.number);
    const bands={course_distance:c.courseEvidenceBand,
      pace:p.scenarioFitBand,ground:c.goingEvidenceBand};
    const factors=['course_distance','pace','ground'];
    const supports=factors.filter(k=>['S','A'].includes(bands[k]));
    const missing=factors.filter(k=>bands[k]==='未評価');
    const cross=supports.includes('pace')&&(
      supports.includes('course_distance')||supports.includes('ground'));
    const overlap=!cross&&supports.includes('course_distance')&&
      supports.includes('ground');
    return {number:h.number,trainingProvisional:h.training,
     recentProvisional:h.recent,courseEvidenceBand:bands.course_distance,
     paceScenarioBand:bands.pace,goingEvidenceBand:bands.ground,
     supportingContextFactors:supports,unassessedContextFactors:missing,
     contextSignalCount:supports.length,
     reviewState:cross?'cross_source_review':
       overlap?'overlapping_history_only':'need_more_evidence',
     evidenceOnly:true,winPickReady:false};
   }).sort((a,b)=>a.number-b.number);
   return {track:row.track,race:row.race,runnerCount:row.runnerCount,
    watchCount:watch.length,watch,winPickReady:false,gradedTenFactors:0};
 });
 report.reboundContextReview={
  version:'owner-rebound-context-review-1',policyVersion:'research-5',
  raceCount:results.length,watchCount:results.reduce((n,r)=>n+r.watchCount,0),
  crossSourceReviewCount:results.reduce((n,r)=>n+
    r.watch.filter(h=>h.reviewState==='cross_source_review').length,0),
  races:results,factorWeights:{
   training:30,recent:3,course_distance:20,pace:20,ground:12
  },
  researchOnly:true,privateOwnerOnly:true,officialJraVerified:false,
  overallScoreReady:false,winPickReady:false,bettingReady:false,
  autoPurchase:false,modifiesFrozenPicks:false,
  contextRequiresPaceAndHistory:true,historyOnlySignalsMayOverlap:true
 };
 return report;
}
function populateCapture(report){
 const row=report.reboundContextReview.races[0];
 const originals=row.watch.map(x=>({number:x.number,reviewState:x.reviewState}));
 report.watchCapture={
  version:'owner-rebound-watch-receipt-1',date:day,
  serverSigned:true,officialFeedConnected:false,jraScheduleVerified:false,
  officialResultsVerified:false,actualPurchase:false,purchaseReady:false,
  receiptCount:originals.length?1:0,postOffOrMissingTimeRaces:0,
  receipts:originals.length?[{
   snapshot:{version:'owner-rebound-watch-receipt-1',date:day,
    track:'東京',race:1,sourceKind:'server-prestart-research-watch',
    capturedAt:'2099-01-01T00:00:00+00:00',
    scheduledOffAt:'2099-01-01T03:00:00+00:00',
    watch:originals,researchOnly:true,officialJraVerified:false,
    actualPurchase:false,winnerPickReady:false,captureAuditVerified:false
   },signature:'a'.repeat(64)}]:[]
 };
 return report;
}
function historical(){
 return populateCapture(populateReboundReview(populatePace(populateHistoricalBands({
  version:'bounded-history-1',date:day,predictionReady:false,
  goingSuitabilityAssessed:false,historyComplete:false,
  referencedPastRaces:2,selectedPastRaces:1,deferredPastRaces:1,
  draCalls:1,dkaCalls:1,maxTotalCalls:16,
  privateHistoryFactors:{
   version:'private-course-ground-materials-1',raceCount:1,
   predictionReady:false,bettingReady:false,
   races:[{track:'東京',race:1,runnerCount:7,
    predictionReady:false,bettingReady:false,suitabilityAssessed:false,
    overallRankReady:false,verifiedFactorCount:0,
    observationOnlyFactors:['pace','course_distance','ground'],
    runnersWithComparableCourse:5,runnersWithKnownGoingComparable:3,
    runnersWithWetComparable:2,runnersMatchingCurrentGoing:2,
    runnersWithIncompleteHistory:3}]
  },
  ownerRunnerHistory:{
   version:'owner-runner-course-going-observation-2',raceCount:1,
   researchOnly:true,privateOwnerOnly:true,officialJraVerified:false,
   gradeReady:false,predictionReady:false,bettingReady:false,
   races:[{
    track:'東京',race:1,runnerCount:7,gradeReady:false,
    courseSuitabilityAssessed:false,goingSuitabilityAssessed:false,
    paceForecastReady:false,
    runners:[1,2,3,4,5,6,7].map(number=>({
     number,comparableRuns:number<=5?1:0,
     comparableTopThreeRuns:number===4?1:0,
     knownGoingRuns:number<=3?1:0,
     matchingCurrentGoingRuns:number<=2?1:0,
     matchingCurrentGoingTopThreeRuns:number===2?1:0,
     wetGoingRuns:number<=2?1:0,
     wetTopThreeRuns:number===2?1:0,missingPastProgrammes:0,
     historyLookupComplete:false,currentGoingRecorded:true
    }))
   }]
  },
  realAssessmentPreflight:{
   version:'real-assessment-preflight-1',realGradeReady:false,
   realPredictionReady:false,purchaseReady:false
  }
 }))));
}
function withThreeFactorSourceGaps(report){
 const keys=['course_distance','pace','ground'];
 const source=report.ownerRunnerHistory.races;
 const pmap=new Map(report.paceScenarioHypotheses.races.map(
  r=>[r.track+'|'+r.race,r]));
 const races=source.map(r=>{
  const pace=pmap.get(r.track+'|'+r.race);
  const pByNum=new Map(pace.runners.map(x=>[x.number,x]));
  const observed={
   courseComparableObserved:0,courseHistoryComplete:0,
   currentGoingRecorded:0,sameGoingObserved:0,
   pacePositionObserved:0,paceScenarioObserved:0,
   allThreeSourcesObserved:0
  };
  const gaps={
   noCourseComparableRuns:0,courseHistoryIncomplete:0,
   currentGoingUnknown:0,noSameGoingRuns:0,paceScenarioUnassessed:0
  };
  const min={
   courseDistanceAtLeastThree:0,sameGoingAtLeastThree:0,
   paceScenarioObserved:0,allThreeMinimumStudySamples:0
  };
  const horses=r.runners.map(h=>{
   const p=pByNum.get(h.number),course=h.comparableRuns>0,
    hist=h.historyLookupComplete,ground=h.currentGoingRecorded,
    matched=ground&&h.matchingCurrentGoingRuns>0,
    position=p.pastFourthCorner!=='insufficient',
    scenario=pace.coverageAdequate&&p.scenarioFitBand!=='未評価',
    present={course_distance:course&&hist,pace:scenario,ground:matched&&hist},
    missing=keys.filter(k=>!present[k]),
    samples={course_distance:hist&&h.comparableRuns>=3,
     pace:scenario,ground:hist&&ground&&h.matchingCurrentGoingRuns>=3},
    blockers=[];
   if(!hist)blockers.push('course_history_incomplete');
   if(h.comparableRuns<3)blockers.push('course_sample_below_three');
   if(!ground)blockers.push('current_going_not_recorded');
   if(h.matchingCurrentGoingRuns<3)blockers.push('same_going_sample_below_three');
   if(!scenario)blockers.push('pace_scenario_unobserved');
   observed.courseComparableObserved+=Number(course);
   observed.courseHistoryComplete+=Number(hist);
   observed.currentGoingRecorded+=Number(ground);
   observed.sameGoingObserved+=Number(matched);
   observed.pacePositionObserved+=Number(position);
   observed.paceScenarioObserved+=Number(scenario);
   observed.allThreeSourcesObserved+=Number(course&&hist&&matched&&scenario);
   gaps.noCourseComparableRuns+=Number(!course);
   gaps.courseHistoryIncomplete+=Number(!hist);
   gaps.currentGoingUnknown+=Number(!ground);
   gaps.noSameGoingRuns+=Number(ground&&!matched);
   gaps.paceScenarioUnassessed+=Number(!scenario);
   min.courseDistanceAtLeastThree+=Number(samples.course_distance);
   min.sameGoingAtLeastThree+=Number(samples.ground);
   min.paceScenarioObserved+=Number(samples.pace);
   min.allThreeMinimumStudySamples+=Number(keys.every(k=>samples[k]));
   return {number:h.number,sourcePresent:present,missingSourceFactors:missing,
    allThreeSourcesPresent:missing.length===0,
    minimumStudySamples:samples,allThreeStudySamplesMet:keys.every(k=>samples[k]),
    sampleGaps:blockers,formalGradesVerified:0,
    formalGradeReady:false,officialJraVerified:false,holdoutValidated:false};
  });
  return {track:r.track,race:r.race,runnerCount:r.runnerCount,
   observed,gaps,minimumSampleCoverage:min,
   runners:horses,allThreeAreResearchOnly:true,
   formalGradesVerified:0,bettingReady:false};
 });
 report.research6ThreeFactorSourceGaps={
  version:'owner-research6-three-factor-source-gaps-2',
  policyVersion:'research-6',
  factorWeights:{course_distance:17,pace:17,ground:12},weightTotal:46,
  minimumComparableRuns:3,
  raceCount:races.length,races,extraProviderCalls:0,
  researchOnly:true,privateOwnerOnly:true,officialJraVerified:false,
  courseSuitabilityAssessed:false,paceForecastReady:false,
  goingSuitabilityAssessed:false,formalGradesVerified:0,
  independentTimeCutVerified:false,
  conditionMatchedHoldoutValidated:false,factorRubricsCalibrated:false,
  historicalResultPublicationTimesVerified:false,
  independentSourceFamiliesVerified:false,
  overallPredictionReady:false,bettingReady:false,changesExistingTickets:false
 };
 return report;
}
function withFiveFactor(report){
 const original=report.historicalEvidenceBands.races[0].runners;
 const pace=report.paceScenarioHypotheses.races[0].runners;
 const cards=original.map(row=>{
  const match=pace.find(p=>p.number===row.number);
  const current=runners.find(h=>h.number===row.number);
  return {
   number:row.number,
   bands:{
    training:current.training,recent:current.recent,
    course_distance:row.courseEvidenceBand,
    pace:match.scenarioFitBand,ground:row.goingEvidenceBand
   },
   explanations:{
    course_distance:row.courseReason,
    pace:match.reason,ground:row.goingReason
   },
   actualGradesVerified:0,overallScore:null,overallRank:null
  };
 });
 const keys=['training','recent','course_distance','pace','ground'];
 const weights=[30,3,20,20,12];
 report.fiveFactorHypotheses={
  version:'owner-five-factor-hypotheses-1',policyVersion:'research-5',
  raceCount:1,factors:keys.map((key,i)=>({key,weight:weights[i]})),
  hypothesisBandsNotVerifiedGrades:true,
  materialCoverageDoesNotMeanPrediction:true,
  researchOnly:true,privateOwnerOnly:true,officialJraVerified:false,
  overallPredictionReady:false,verifiedFactorCount:0,
  bettingReady:false,autoPurchase:false,
  races:[{
   track:'東京',race:1,runnerCount:cards.length,
   verifiedFactorCount:0,overallReady:false,bettingReady:false,
   bandsPresentByFactor:Object.fromEntries(keys.map(k=>[
    k,cards.filter(x=>x.bands[k]!=='未評価').length])),
   runners:cards
  }]
 };
 return report;
}
function withTenFactor(report){
 withFiveFactor(report);
 const five=report.fiveFactorHypotheses.races[0].runners;
 const items=five.map(x=>({
  number:x.number,provisionalBands:{...x.bands},
  sourceStates:{
   pedigree:x.number===1?'complete_fields_observed':'partial_fields_observed',
   draw_weight:'complete_fields_observed',
   jockey_stable:'complete_fields_observed',
   rotation:x.number<=4?'days14to55':'unknown',
   body_condition:'race_day_bodyweight_unavailable'
  },
  bodyShapeCodePresent:x.number===1,
  verifiedGrades:0,overallScore:null,overallRank:null
 }));
 const count=key=>items.filter(h=>key==='rotation'
  ?h.sourceStates.rotation!=='unknown':
  key==='body_condition'?false:
   h.sourceStates[key]==='complete_fields_observed').length;
 const weights=Object.fromEntries(POLICY.map(row=>[row[0],row[2]]));
 report.tenFactorSourceInventory={
  version:'owner-ten-factor-source-inventory-1',policyVersion:'research-5',
  raceCount:1,factorCount:10,totalWeight:100,factorWeights:weights,
  independentJraVerified:false,overallPredictionReady:false,
  verifiedGrades:0,researchOnly:true,privateOwnerOnly:true,
  bettingReady:false,autoPurchase:false,
  races:[{
   track:'東京',race:1,runnerCount:items.length,runners:items,
   remainingFieldCoverage:Object.fromEntries(
    ['pedigree','draw_weight','jockey_stable','rotation','body_condition']
      .map(k=>[k,count(k)])),
   verifiedGrades:0,overallReady:false,independentJraVerified:false,
   bettingReady:false
  }]
 };
 return report;
}
function withThreeCore(report){
 withTenFactor(report);
 const coreKeys=['training','course_distance','pace'];
 const weights={training:30,course_distance:20,pace:20};
 const factors=report.fiveFactorHypotheses.races.map(source=>{
  const horses=source.runners.map(h=>{
   const bands=Object.fromEntries(coreKeys.map(k=>[k,h.bands[k]]));
   const missing=coreKeys.filter(k=>bands[k]==='未評価');
   const values={S:3,A:2,B:1,C:0};
   const raw=missing.length?null:coreKeys.reduce(
    (sum,k)=>sum+weights[k]*values[bands[k]],0);
   return {number:h.number,bands,missing,
    observedCoreCount:3-missing.length,
    rawThirdPoints:raw,evidenceScore70:raw===null?null:
     Math.round(raw*100/3)/100,
    scoreIsCalibrated:false,formalScore100:null,
    formalGrade:'未評価',formalRank:null,bettingReady:false};
  });
  const missingByFactor=Object.fromEntries(coreKeys.map(k=>[
   k,horses.filter(h=>h.missing.includes(k)).length
  ]));
  return {track:source.track,race:source.race,
   runnerCount:horses.length,horses,
   completeCoreObserved:horses.filter(h=>h.rawThirdPoints!==null).length,
   missingByFactor,formalGradeReady:false,trifectaReady:false,
   researchOnly:true};
 });
 report.threeCoreResearch={
  version:'owner-three-core-research-1',policyVersion:'research-5',
  raceCount:factors.length,races:factors,
  coreFactorWeights:weights,coreWeightTotal:70,
  factorGradesVerified:0,overallPredictionReady:false,
  formalScoreReady:false,officialJraVerified:false,
  bettingReady:false,autoPurchase:false,changesExistingTickets:false,
  historicalBandsNotCalibrated:true,
  researchOnly:true,privateOwnerOnly:true
 };
 return report;
}
function withFourCore(report){
 withThreeCore(report);
 const factors=['training','course_distance','pace','ground'];
 const weights={training:30,course_distance:20,pace:20,ground:12};
 const values={S:3,A:2,B:1,C:0};
 const rows=report.fiveFactorHypotheses.races.map(five=>{
  const old=report.threeCoreResearch.races.find(
   r=>r.track===five.track&&r.race===five.race);
  const prior=new Map(old.horses.map(h=>[h.number,h]));
  const horses=five.runners.map(row=>{
   const bands=Object.fromEntries(factors.map(k=>[k,row.bands[k]]));
   const missing=factors.filter(k=>bands[k]==='未評価');
   const raw=missing.length?null:factors.reduce(
    (sum,k)=>sum+weights[k]*values[bands[k]],0);
   return {
    number:row.number,bands,missing,
    observedFactorCount:4-missing.length,rawThirdPoints:raw,
    evidenceScore82:raw===null?null:Math.round(raw*100/3)/100,
    scoreIsCalibrated:false,formalScore100:null,
    formalGrade:'未評価',formalRank:null,bettingReady:false
   };
  });
  const missingByFactor=Object.fromEntries(factors.map(k=>[
   k,horses.filter(h=>h.missing.includes(k)).length
  ]));
  return {track:five.track,race:five.race,runnerCount:horses.length,
   horses,completeObserved:horses.filter(h=>h.rawThirdPoints!==null).length,
   missingByFactor,researchOnly:true,formalGradeReady:false,
   trifectaReady:false};
 });
 report.fourCoreResearch={
  version:'owner-four-core-research-1',policyVersion:'research-5',
  raceCount:rows.length,races:rows,factorWeights:weights,
  observedWeightTotal:82,factorGradesVerified:0,
  overallPredictionReady:false,formalScoreReady:false,
  officialJraVerified:false,bettingReady:false,autoPurchase:false,
  changesExistingTickets:false,changesExistingCoreReceipts:false,
  historicalBandsNotCalibrated:true,goingSuitabilityVerified:false,
  researchOnly:true,privateOwnerOnly:true
 };
 return report;
}
function withFiveCore(report){
 withFourCore(report);
 const factors=['training','course_distance','pace','ground','recent'];
 const weights={training:30,course_distance:20,pace:20,ground:12,recent:3};
 const values={S:3,A:2,B:1,C:0};
 const races=report.fiveFactorHypotheses.races.map(five=>{
  const horses=five.runners.map(h=>{
   const bands=Object.fromEntries(factors.map(k=>[k,h.bands[k]]));
   const missing=factors.filter(k=>bands[k]==='未評価');
   const raw=missing.length?null:factors.reduce((sum,k)=>
    sum+weights[k]*values[bands[k]],0);
   return {number:h.number,bands,missing,
    observedFactorCount:5-missing.length,
    rawThirdPoints:raw,
    evidenceScore85:raw===null?null:Math.round(raw*100/3)/100,
    scoreIsCalibrated:false,formalScore100:null,formalGrade:'未評価',
    formalRank:null,bettingReady:false};
  });
  const missingByFactor=Object.fromEntries(factors.map(k=>[
   k,horses.filter(h=>h.missing.includes(k)).length
  ]));
  const buckets=new Map();
  for(const h of horses){
   if(h.rawThirdPoints!==null){
    if(!buckets.has(h.rawThirdPoints))buckets.set(h.rawThirdPoints,[]);
    buckets.get(h.rawThirdPoints).push(h.number);
   }
  }
  return {track:five.track,race:five.race,
   runnerCount:horses.length,horses,
   completeObserved:horses.filter(h=>h.rawThirdPoints!==null).length,
   comparisonGroups:[...buckets.keys()].sort((a,b)=>b-a).map(raw=>({
    rawThirdPoints:raw,numbers:buckets.get(raw).sort((a,b)=>a-b)
   })),
   unassessedNumbers:horses.filter(h=>h.rawThirdPoints===null)
    .map(h=>h.number).sort((a,b)=>a-b),
   comparisonIsFormalRank:false,
   missingByFactor,researchOnly:true,
   formalGradeReady:false,trifectaReady:false};
 });
 report.fiveCoreResearch={
  version:'owner-five-core-research-1',policyVersion:'research-5',
  raceCount:races.length,races,factorWeights:weights,
  observedWeightTotal:85,factorGradesVerified:0,
  overallPredictionReady:false,formalScoreReady:false,
  officialJraVerified:false,bettingReady:false,autoPurchase:false,
  changesExistingTickets:false,changesExistingCoreReceipts:false,
  historicalBandsNotCalibrated:true,recentResultRankNotPrediction:true,
  researchOnly:true,privateOwnerOnly:true
 };
 return report;
}
function withNewWeightFive(report){
 withFiveCore(report);
 const keys=['training','course_distance','pace','ground','recent'],
  weights={training:30,course_distance:17,pace:17,ground:12,recent:3},
  points={S:3,A:2,B:1,C:0};
 const races=report.fiveCoreResearch.races.map(old=>{
  const horses=old.horses.map(h=>{
   const raw=h.missing.length?null:keys.reduce((n,k)=>
    n+weights[k]*points[h.bands[k]],0);
   const cpUnassessed=['course_distance','pace'].some(k=>
    h.bands[k]==='未評価');
   const cpRaw=cpUnassessed?null:
    17*points[h.bands.course_distance]+17*points[h.bands.pace];
   const goingRaw=h.bands.ground==='未評価'?null:
    12*points[h.bands.ground];
   return {number:h.number,bands:{...h.bands},missing:[...h.missing],
    observedFactorCount:h.observedFactorCount,rawThirdPoints:raw,
    evidenceScore79:raw===null?null:Math.round(raw*100/3)/100,
    coursePaceEvidenceRawThirdPoints:cpRaw,
    coursePaceEvidenceScore34:cpRaw===null?null:Math.round(cpRaw*100/3)/100,
    coursePaceEvidenceNotFormalGrade:true,
    goingEvidenceRawThirdPoints:goingRaw,
    goingEvidenceScore12:goingRaw===null?null:Math.round(goingRaw*100/3)/100,
    goingEvidenceNotFormalGrade:true,
    formalScore100:null,formalGrade:'未評価',formalRank:null,
    scoreIsCalibrated:false,bettingReady:false};
  });
  const bins=new Map();
  for(const h of horses){
   if(h.rawThirdPoints===null)continue;
   if(!bins.has(h.rawThirdPoints))bins.set(h.rawThirdPoints,[]);
   bins.get(h.rawThirdPoints).push(h.number);
  }
  return {track:old.track,race:old.race,runnerCount:horses.length,
   horses,completeObserved:horses.filter(h=>h.rawThirdPoints!==null).length,
   missingByFactor:{...old.missingByFactor},
   comparisonGroups:[...bins.keys()].sort((a,b)=>b-a).map(raw=>({
    rawThirdPoints:raw,numbers:bins.get(raw).sort((a,b)=>a-b)
   })),
   unassessedNumbers:horses.filter(h=>h.rawThirdPoints===null)
    .map(h=>h.number).sort((a,b)=>a-b),
   comparisonIsFormalRank:false,researchOnly:true,
   formalGradeReady:false,trifectaReady:false};
 });
 report.newWeightFiveResearch={
  version:'owner-new-weight-five-research-1',
  policyVersion:'research-6',sourcePolicyVersion:'research-5',
  raceCount:races.length,races,factorWeights:weights,
  observedWeightTotal:79,factorGradesVerified:0,
  overallPredictionReady:false,formalScoreReady:false,
  officialJraVerified:false,bettingReady:false,autoPurchase:false,
  researchOnly:true,privateOwnerOnly:true,historicalBandsNotCalibrated:true,
  coursePaceEvidenceNotFormalGrade:true,coursePaceEvidenceWeight:34,
  goingEvidenceNotFormalGrade:true,goingEvidenceWeight:12,
  resultVerified:false,changesExistingTickets:false,
  changesExistingCoreReceipts:false,changesExistingFiveReceipts:false,
  extraProviderCalls:0
 };
 return report;
}
function withRemaining21(report){
 withNewWeightFive(report);
 const keys=['pedigree','draw_weight','jockey_stable','rotation','body_condition'],
  weights={pedigree:6,draw_weight:3,jockey_stable:10,rotation:1,body_condition:1},
  textByFactor={
   pedigree:'父・母父の独立した同条件実績と時系列検証',
   draw_weight:'枠と相対斤量の同条件成績と時系列検証',
   jockey_stable:'騎手・厩舎の条件別成績と馬の能力差調整',
   rotation:'前走間隔に応じた条件別成績と時系列検証',
   body_condition:'発走前の当日馬体重と前走比・JRA独立確認'
  };
 const races=report.newWeightFiveResearch.races.map(five=>{
  const inv=report.tenFactorSourceInventory.races.find(x=>
   x.track===five.track&&x.race===five.race),
   byNumber=new Map(inv.runners.map(x=>[x.number,x]));
  const horses=five.horses.map(h=>{
   const states=byNumber.get(h.number).sourceStates;
   const present=Object.fromEntries(keys.map(k=>[k,
    k==='body_condition'?false:k==='rotation'?
     states[k]!=='unknown':states[k]==='complete_fields_observed']));
   const parent=present.pedigree,staff=present.jockey_stable;
   return {
    number:h.number,
    pedigreeStaffSourceCoverage16:6*Number(parent)+10*Number(staff),
    pedigreeStaffMissingEvidence:{
     pedigree:[...(parent?[]:['parentage_fields_incomplete']),
      'independent_condition_cohort_unavailable','temporal_holdout_not_validated'],
     jockey_stable:[...(staff?[]:['jockey_or_trainer_fields_incomplete']),
      'condition_matched_staff_results_unvalidated','temporal_holdout_not_validated']
    },
    pedigreeStaffGrades:{pedigree:'未評価',jockey_stable:'未評価'},
    pedigreeStaffScores:{pedigree:null,jockey_stable:null},
    pedigreeStaffScoreReady:false,
    research79Observed:h.evidenceScore79!==null,
    research79:h.evidenceScore79,sourceStates:{...states},
    sourceFieldsPresent:present,
    sourceFieldCoverageEquivalent21:keys.reduce((sum,k)=>
     sum+(present[k]?weights[k]:0),0),
    missingSourceFields:keys.filter(k=>!present[k]),
    missingValidation:{...textByFactor},verifiedFactorCount:0,
    formalScore100:null,formalGrade:'未評価',bettingReady:false
   };
  });
  return {track:five.track,race:five.race,runnerCount:horses.length,
   horses,priorSourceFourCompleteCount:horses.filter(h=>
    keys.slice(0,4).every(k=>h.sourceFieldsPresent[k])).length,
   research79ObservedCount:horses.filter(h=>h.research79Observed).length,
   sourceCoverageByFactor:{...inv.remainingFieldCoverage},
   pedigreeParentageCompleteCount:horses.filter(x=>x.sourceFieldsPresent.pedigree).length,
   staffIdentityCompleteCount:horses.filter(x=>x.sourceFieldsPresent.jockey_stable).length,
   bothPedigreeStaffCompleteCount:horses.filter(x=>
    x.sourceFieldsPresent.pedigree&&x.sourceFieldsPresent.jockey_stable).length,
   pedigreeStaffVerifiedGrades:0,
   gradeReady:false,trifectaReady:false};
 });
 report.remaining21SourceGaps={
  version:'owner-remaining21-source-gaps-1',
  policyVersion:'research-6',sourcePolicyVersion:'research-5',
  raceCount:races.length,races,factorWeights:weights,
  remainingWeight:21,initialResearchWeight:79,totalWeight:100,
  pedigreeStaffWeight:16,pedigreeStaffGradesVerified:0,
  independentPedigreeCohortValidated:false,
  conditionMatchedStaffResultsValidated:false,
  outOfTimePerformanceValidated:false,
  priorSourceFourCompleteCount:races.reduce(
   (sum,x)=>sum+x.priorSourceFourCompleteCount,0),
  verifiedFactorCount:0,formallyEvaluatedHorseCount:0,
  officialJraVerified:false,independentResultsVerified:false,
  historicalBandsCalibrated:false,overallPredictionReady:false,
  bettingReady:false,autoPurchase:false,
  researchOnly:true,privateOwnerOnly:true,extraProviderCalls:0,
  changesExistingReceipts:false,changesExistingTickets:false,
  changesExistingRoi:false
 };
 return report;
}
function withResearch6Uncertainty(report){
 withRemaining21(report);
 const w={training:30,recent:3,course_distance:17,pace:17,ground:12,
  pedigree:6,draw_weight:3,jockey_stable:10,rotation:1,body_condition:1},
  five=['training','course_distance','pace','ground','recent'],
  pts={S:3,A:2,B:1,C:0};
 const races=report.newWeightFiveResearch.races.map(r=>{
  const horses=r.horses.map(h=>{
   const missing=five.filter(k=>h.bands[k]==='未評価');
   const unresolved=21+missing.reduce((sum,k)=>sum+w[k],0),
    lower=five.reduce((sum,k)=>sum+
     (h.bands[k]==='未評価'?0:w[k]*pts[h.bands[k]]),0);
   return {
    number:h.number,observedHypothesisFactors:5-missing.length,
    unassessedFiveFactors:missing,unassessedTotalWeight:unresolved,
    jockeyStableStillUnassessedWeight:10,otherUnassessedWeight:unresolved-10,
    lowerResearchRawThirdPoints:lower,
    upperResearchRawThirdPoints:lower+3*unresolved,
    lowerResearchBound:Math.round(lower*100/3)/100,
    upperResearchBound:Math.round((lower+3*unresolved)*100/3)/100,
    formalScore100:null,formalGrade:'未評価',formalRank:null,
    scoreIsCalibrated:false,bettingReady:false
   };
  });
  for(const h of horses){
   h.arithmeticallyAbove=horses.filter(x=>x.number!==h.number&&
    h.lowerResearchRawThirdPoints>x.upperResearchRawThirdPoints)
    .map(x=>x.number);
   h.researchPossibleBestRank=1+horses.filter(x=>x.number!==h.number&&
    x.lowerResearchRawThirdPoints>h.upperResearchRawThirdPoints).length;
   h.researchPossibleWorstRank=1+horses.filter(x=>x.number!==h.number&&
    x.upperResearchRawThirdPoints>=h.lowerResearchRawThirdPoints).length;
  }
  return {track:r.track,race:r.race,runnerCount:horses.length,
   horses,strictAdvantagePairCount:horses.reduce((sum,h)=>
    sum+h.arithmeticallyAbove.length,0),
   researchOnly:true,formalRankReady:false,trifectaReady:false};
 });
 report.research6Uncertainty={
  version:'owner-research6-uncertainty-intervals-1',
  policyVersion:'research-6',raceCount:races.length,races,
  factorWeights:w,observedFactorWeightCeiling:79,alwaysUnassessedWeight:21,
  jockeyStableUnassessedWeight:10,verifiedFactorCount:0,
  formalScoreReady:false,officialJraVerified:false,bettingReady:false,
  autoPurchase:false,researchOnly:true,privateOwnerOnly:true,
  extraProviderCalls:0,changesExistingReceipts:false,
  changesExistingTickets:false,changesExistingRoi:false
 };
 return report;
}
function withResearch6FiveDrafts(report){
 withNewWeightFive(report);
 const study=report.newWeightFiveResearch;
 const races=study.races.map(r=>({
  track:r.track,race:r.race,postTime:'12:00',
  status:'hold',reason:'incomplete_five_factors',
  first:[],second:[],third:[],tickets:[],points:0,amountYen:0,
  completeObserved:r.completeObserved,runnerCount:r.runnerCount,
  rankedResearch:[],researchOnly:true,overallPredictionReady:false,
  officialJraVerified:false,bettingReady:false,autoPurchase:false
 }));
 report.research6FiveDrafts={
  version:'owner-research6-fivecore-drafts-1',
  policyVersion:'research-6',date:day,
  raceCount:races.length,draftCount:0,holdCount:races.length,
  holdReasons:{incomplete_five_factors:races.length},races,
  unitYen:100,researchFactorWeight:79,
  factorWeights:{training:30,course_distance:17,pace:17,ground:12,recent:3},
  remainingUnassessedWeight:21,
  officialJraVerified:false,researchOnly:true,privateOwnerOnly:true,
  overallPredictionReady:false,bettingReady:false,autoPurchase:false,
  actualPurchase:false,extraProviderCalls:0,
  changesExistingReceipts:false,changesExistingTickets:false,
  changesExistingRoi:false
 };
 return report;
}
function withDseUpdateAudit(report, batches=1){
 report.pastResultUpdateAudit={
  version:'owner-dse-update-diagnostic-1',
  source:'already_fetched_private_dse_updated_at',
  observedResponseCount:batches,invalidResponseCount:0,
  observedResultRowCount:batches*7,
  missingUpdateCount:0,dateOnlyCount:batches*7,
  ambiguousUpdateCount:0,timestampBeforeCaptureCount:0,
  timestampAtOrAfterCaptureCount:0,timestampOrderingChecked:true,
  initialPublicationTimeVerified:false,
  sourceTimestampAuthenticityVerified:false,
  historicalResultPublicationTimesVerified:false,
  independentJraVerified:false,officialJraVerified:false,
  formalTenFactorsReady:false,bettingReady:false,
  researchOnly:true,privateOwnerOnly:true,extraProviderCalls:0,
  changesExistingTickets:false,changesExistingReceipts:false,
  changesExistingRoi:false
 };
 return report;
}
function withPastStaffSample(report){
 report.pastStaffSample={
  version:'owner-past-staff-sample-1',status:'joined_private_sample',
  pastRacesSelected:1,providerReadCount:2,
  runnerCount:7,distinctJockeyCount:2,distinctTrainerCount:2,
  distinctPairCount:2,observedFirstPlaceCount:1,observedTop3Count:3,
  sourceFamily:'private_dky_dse_past_race',
  pastResultPublicationVerified:false,independentJraVerified:false,
  jockeyTrainerPerformanceAssessed:false,holdoutValidated:false,
  formalTenPointGrade:'未評価',formalTenPointScore:null,
  predictionReady:false,bettingReady:false,autoPurchase:false,
  actualPurchase:false,researchOnly:true,privateOwnerOnly:true,
  changesExistingReceipts:false,changesExistingTickets:false,
  changesExistingRoi:false
 };
 return report;
}
function withPastStaffBatch(report){
 report.pastStaffBatch={
  version:'owner-past-staff-batch-1',
  requestedRaceLimit:3,selectedPastRaceCount:3,providerReadCount:6,
  providerReadBudget:6,completedJoinRaceCount:3,heldOrIncompleteRaceCount:0,
  providerUnavailable:false,totalJoinedRunnerObservations:21,
  distinctJockeyCount:2,distinctTrainerCount:2,distinctPairCount:2,
  pairsSeenInTwoOrMoreRaces:2,pairRunnerObservations:21,
  observedFirstPlaceCount:3,observedTopThreeCount:9,
  sourceFamily:'private_dky_dse_bounded_races',
  pastResultPublicationVerified:false,independentJraVerified:false,
  fullTenFactorReady:false,jockeyTrainerPerformanceAssessed:false,
  holdoutValidated:false,formalTenPointGrade:'未評価',formalTenPointScore:null,
  predictionReady:false,bettingReady:false,autoPurchase:false,
  actualPurchase:false,researchOnly:true,privateOwnerOnly:true,
  changesExistingReceipts:false,changesExistingTickets:false,
  changesExistingRoi:false,additionalPaidReadsOnlyOnExplicitOptIn:true
 };
 return report;
}
function withSignedStaffStudy(report){
 withPastStaffBatch(report);
 const {note,...summary}=report.pastStaffBatch;
 report.staffStudyCapture={
  signature:'f'.repeat(64),
  snapshot:{
   version:'owner-staff-study-receipt-1',
   date:day,capturedAt:'2026-11-10T11:00:00+09:00',
   sourceKind:'private-server-three-race-aggregate-unverified',
   summary,researchOnly:true,officialJraVerified:false,
   actualPurchase:false,formalTenPointReady:false,
   independentHistoricRaceDedupVerified:false
  }
 };
 return report;
}
function withPedigreePreflight(report){
 withFiveCore(report);
 const inv=report.tenFactorSourceInventory;
 const races=inv.races.map(race=>{
  const horses=race.runners.map(h=>{
   const parentageComplete=h.sourceStates.pedigree==='complete_fields_observed';
   const missingEvidence=(parentageComplete?[]:['parentage_fields_incomplete'])
    .concat(['independent_condition_matched_cohort_unavailable',
     'temporal_holdout_not_validated']);
   return {number:h.number,parentageSourceState:h.sourceStates.pedigree,
    parentageComplete,independentCohortValidated:false,
    conditionMatched:false,outOfTimeCalibrated:false,missingEvidence,
    grade:'未評価',score8:null,bettingReady:false};
  });
  return {track:race.track,race:race.race,runnerCount:race.runnerCount,
   parentageCompleteCount:horses.filter(h=>h.parentageComplete).length,
   independentCohortValidatedCount:0,verifiedPedigreeGrades:0,
   horses,pedigreeScoreReady:false};
 });
 report.pedigreeEvidencePreflight={
  version:'owner-pedigree-evidence-preflight-1',policyVersion:'research-5',
  factor:'pedigree',weight:8,raceCount:races.length,races,
  pedigreeGradesVerified:0,independentCohortAvailable:false,
  temporalValidationComplete:false,researchOnly:true,privateOwnerOnly:true,
  officialJraVerified:false,overallPredictionReady:false,
  bettingReady:false,autoPurchase:false,changesExistingTickets:false,
  changesExistingReceipts:false
 };
 return report;
}
function withSupportSix(report){
 withFiveCore(report);
 const weights={draw_weight:3,jockey_stable:2,rotation:1};
 const gaps={
  draw_weight:['draw_or_carried_weight_missing',
   'field_and_weight_effects_unvalidated','temporal_holdout_not_validated'],
  jockey_stable:['jockey_or_trainer_missing',
   'comparable_personnel_performance_unvalidated','temporal_holdout_not_validated'],
  rotation:['last_run_interval_missing',
   'condition_matched_rotation_effect_unvalidated','temporal_holdout_not_validated']
 };
 const races=report.tenFactorSourceInventory.races.map(race=>{
  const counts=Object.fromEntries(Object.keys(weights).map(k=>[k,0]));
  const horses=race.runners.map(h=>{
   const states=Object.fromEntries(Object.keys(weights).map(k=>[k,h.sourceStates[k]]));
   const present=Object.fromEntries(Object.keys(weights).map(k=>[k,
    k==='rotation'?states[k]!=='unknown':
     states[k]==='complete_fields_observed']));
   for(const k of Object.keys(weights))counts[k]+=Number(present[k]);
   return {number:h.number,sourceStates:states,fieldPresent:present,
    fieldPresenceWeight:Object.keys(weights).reduce((total,k)=>
     total+(present[k]?weights[k]:0),0),
    missingEvidence:Object.fromEntries(Object.keys(weights).map(k=>[k,
     present[k]?gaps[k].slice(1):gaps[k].slice()])),
    grades:Object.fromEntries(Object.keys(weights).map(k=>[k,'未評価'])),
    scores:Object.fromEntries(Object.keys(weights).map(k=>[k,null])),
    conditionalEffectVerified:false,outOfTimeValidated:false,bettingReady:false};
  });
  return {track:race.track,race:race.race,runnerCount:race.runnerCount,
   fieldCompleteCounts:counts,
   allThreeFieldCompleteCount:horses.filter(h=>
    Object.values(h.fieldPresent).every(Boolean)).length,
   verifiedFactorCount:0,scoreReady:false,horses};
 });
 report.supportSixPreflight={
  version:'owner-support-six-preflight-1',policyVersion:'research-5',
  factors:weights,weightTotal:6,raceCount:races.length,races,
  verifiedFactorCount:0,conditionMatchedEffectValidated:false,
  temporalValidationComplete:false,researchOnly:true,privateOwnerOnly:true,
  officialJraVerified:false,overallPredictionReady:false,
  bettingReady:false,autoPurchase:false,
  changesExistingTickets:false,changesExistingReceipts:false
 };
 return report;
}
function mainWorkouts(){
 const runners=Array.from({length:7},(_,i)=>({
  number:i+1,
  mainWorkoutsRecorded:i<5,
  datedWorkoutRecorded:i<3,
  withinSevenDaysRecorded:i<3,
  mainIndexRecorded:i<2,
  finalTimeRecorded:i<2,
  datedIndexTimePairRecorded:i===0,
  priorSevenDaysIndexTimePairRecorded:i===0,
  trainingGrade:'未評価',trainingScore30:null,modelCalibrated:false
 }));
 return {
  version:'owner-main-workout-tch-evidence-1',date:day,raceCount:1,
  races:[{
   track:'東京',race:1,registered:7,sourceWorkoutRows:5,
   runnersWithWorkout:5,runnersWithRecentWorkout:3,
   runnersWithIndex:2,runnersWithFinalTime:2,
   runnersWithDatedIndexTime:1,runnersWithPriorSevenDaysIndexTime:1,runners,
   workoutIndexCalibrated:false,officialJraVerified:false,
   trainingGradeReady:false,trifectaReady:false
  }],
  summary:{workoutRows:5,runnersWithWorkout:5,
   runnersWithRecentWorkout:3,runnersWithIndex:2,
   runnersWithDatedIndexTime:1,runnersWithPriorSevenDaysIndexTime:1},
  priorSevenDaysPairPrestartAvailabilityVerified:false,
  sourceRequestsRequired:['tra','tky','tch'],
  sourceFamily:'jrdb_tch_owner_prestart',
  researchOnly:true,privateOwnerOnly:true,
  horseIdsIncluded:false,rawWorkoutValuesIncluded:false,oddsUsed:false,
  officialJraVerified:false,modelCalibrated:false,
  trainingGradeReady:false,overallPredictionReady:false,bettingReady:false,
  actualPurchase:false,changesExistingTickets:false,
  changesExistingReceipts:false,changesExistingRoi:false,
  additionalPaidReadsAfterSource:0
 };
}
function trainingCrosscheck(){
 const row={track:'東京',race:1,registered:7,tcyComplete:4,tchComplete:3,
   bothComplete:2,tcyOnly:2,tchOnly:1,neither:2,
   tchWorkoutPresent:5,tchRecentWorkoutPresent:3,
   tchPriorWeekComplete:2,bothWithPriorWeekComplete:1,tcyWithoutPriorWeekComplete:3,
   priorWeekCompleteWithoutTcy:1,neitherWithPriorWeekComplete:2,
   bothSourcesForEveryRunner:false,bothSourcesWithPriorWeekForEveryRunner:false,trainingGradeCalibrated:false,
   formalTrainingScore30Ready:false,jraOfficialVerified:false,
   trifectaReady:false};
 return {version:'owner-training-tcy-tch-crosscheck-1',date:day,
   raceCount:1,races:[row],
   summary:Object.fromEntries(['registered','tcyComplete','tchComplete',
     'bothComplete','tcyOnly','tchOnly','neither','tchWorkoutPresent',
     'tchRecentWorkoutPresent','tchPriorWeekComplete','bothWithPriorWeekComplete',
     'tcyWithoutPriorWeekComplete','priorWeekCompleteWithoutTcy','neitherWithPriorWeekComplete'].map(k=>[k,row[k]])),
   priorWeekPrestartAvailabilityVerified:false,
   sourceRequestsRequired:['tra','tky','tcy','tch'],
   researchOnly:true,privateOwnerOnly:true,
   rawWorkoutValuesIncluded:false,horseIdentifiersIncluded:false,
   oddsUsed:false,indexValuesCompared:false,
   jraOfficialVerified:false,trainingGradeCalibrated:false,
   formalTrainingScore30Ready:false,overallPredictionReady:false,
   bettingReady:false,actualPurchase:false,changesExistingTickets:false,
   changesExistingReceipts:false,changesExistingRoi:false,
   additionalProviderRequestsAfterFour:0
 };
}
function trainingHistorical(date='20981230'){
 const rows=[{
  track:'東京',race:1,registered:4,trainingIndexRecorded:4,
  resultRowsMatched:4,numericFinishRecorded:4,runnersWithBoth:4,
  retrospectiveComparisonEligible:true,ineligibleReason:null,
  topIndexWinnerObserved:true,concordantPairs:6,discordantPairs:0,
  officialJraVerified:false,prestartFeatureSnapshotVerified:false,
  outOfTimeValidated:false,bettingReady:false
 },{
  track:'京都',race:1,registered:3,trainingIndexRecorded:3,
  resultRowsMatched:3,numericFinishRecorded:3,runnersWithBoth:3,
  retrospectiveComparisonEligible:false,ineligibleReason:'too_few_runners',
  topIndexWinnerObserved:null,concordantPairs:0,discordantPairs:0,
  officialJraVerified:false,prestartFeatureSnapshotVerified:false,
  outOfTimeValidated:false,bettingReady:false
 }];
 return {
  version:'owner-historical-training-index-check-1',date,raceCount:2,
  races:rows,
  summary:{registered:7,trainingIndexRecorded:7,resultRowsMatched:7,
   numericFinishRecorded:7,runnersWithBoth:7,eligibleRaces:1,
   uniqueIndexTopWon:1,indexFinishConcordantPairs:6,
   indexFinishDiscordantPairs:0},
  ineligibleReasons:{too_few_runners:1},
  sourceRequestsRequired:['dky','dse'],researchOnly:true,
  privateOwnerOnly:true,rawProviderRowsIncluded:false,
  horseNumbersIncluded:false,oddsUsed:false,
  trainingSource:'dky_training_index_not_tcy_tch',
  providerResultSource:'jrdb_dse_not_independent_jra',
  prestartFeatureSnapshotVerified:false,independentJraVerified:false,
  outOfTimeValidated:false,calibrationReady:false,
  formalTrainingScore30Ready:false,overallPredictionReady:false,
  bettingReady:false,actualPurchase:false,
  changesExistingTickets:false,changesExistingReceipts:false,
  changesExistingRoi:false,additionalProviderReadsAfterTwo:0
 };
}
function prestart(){
 const result={
  version:'private-prestart-body-1',date:day,raceCount:1,
  races:[{
   track:'東京',race:1,registered:7,prestartRowsMatched:6,
   prestartRowsMissing:1,bodyWeightRecords:4,weightChangeRecords:3,
   paddockRecords:3,bodyStateCodeRecords:2,providerWithdrawnReports:0,
   runners:Array.from({length:7},(_,i)=>({
    number:i+1,prestartRowMatched:i<6,
    bodyWeightRecorded:i<4,weightChangeRecorded:i<3,
    jraOfficialWeightVerified:false,bodyConditionGrade:'未評価',
    bodyConditionScore1:null,bettingReady:false
   })),
   sourceDataUpdatedAtVerified:false,officialBodyWeightVerified:false,
   bodyConditionGraded:false,realPredictionReady:false,ticketReady:false
  }],
  summary:{matchedRows:6,weightRecords:4,paddockRecords:3,missingRows:1},
  sourceRequestsRequired:['tra','tky','tpd'],rawHorseRecordsIncluded:false,
  oddsUsed:false,officialBodyWeightVerified:false,bodyConditionGraded:false,
  realPredictionReady:false,purchaseReady:false
 };
 const gate={
  version:'owner-body-one-evidence-preflight-1',
  date:day,policyVersion:'research-5',
  factor:'body_condition',weight:1,raceCount:result.raceCount,
  races:result.races.map(row=>({
   track:row.track,race:row.race,runnerCount:row.registered,
   completeMeasuredPairs:row.weightChangeRecords,
   missingMeasuredPairs:row.registered-row.weightChangeRecords,
   verifiedGradeCount:0,scoreReady:false,
   horses:row.runners.map(h=>{
    const gaps=[];
    if(!h.prestartRowMatched)gaps.push('prestart_runner_row_unavailable');
    if(!h.bodyWeightRecorded)gaps.push('body_weight_measurement_missing');
    if(!h.weightChangeRecorded)gaps.push('previous_weight_comparison_missing');
    gaps.push('independent_jra_weight_not_verified',
     'body_condition_effect_not_calibrated','temporal_holdout_not_validated');
    return {
     number:h.number,sourcePairPresent:h.bodyWeightRecorded&&h.weightChangeRecorded,
     missingEvidence:gaps,grade:'未評価',score1:null,
     officialVerified:false,effectValidated:false,
     temporalValidationComplete:false,bettingReady:false
    };
   })
  })),
  verifiedGradeCount:0,officialJraVerified:false,
  sourceTimestampVerified:false,conditionEffectValidated:false,
  outOfTimeValidated:false,overallPredictionReady:false,
  bettingReady:false,autoPurchase:false,researchOnly:true,
  privateOwnerOnly:true,changesExistingTickets:false,
  changesExistingReceipts:false
 };
 result.bodyOneEvidencePreflight=gate;
 return result;
}
function boot({manualWeekday=true,initialClock=null,initialServerRaw=null,seedStorage=null,simulateTimers=false,linkedQuery=''}={}){
 const storage=new Map(seedStorage||[]),elements=new Map(),requests=[];
 const scheduled=new Map();let nextTimerId=1;
 const fakeWindow={
  setTimeout(fn,delay){const id=nextTimerId++;scheduled.set(id,{fn,delay});return id;},
  clearTimeout(id){scheduled.delete(id)}
 };
 let storageWritable=true,writeMode='normal';
 let next=initialServerRaw||resultWith('a'.repeat(64)),autoDraftFailure=null,historicalResponse=historical(),
  historyOk=true,providerCorrupt=false,holdFetch=null,
  prestartResponse=prestart(),prestartOk=true,
  mainWorkoutResponse=mainWorkouts(),mainWorkoutOk=true,
  trainingCrosscheckResponse=trainingCrosscheck(),trainingCrosscheckOk=true,
  historicalTrainingResponse=trainingHistorical(),historicalTrainingOk=true,
  configured=true,connectionOK=true,connectionCount=1,
  receiptVerificationOk=true,coreVerificationOk=true,
  coreProviderCorrupt=false,fiveExposureCorrupt=false,courseStudyCorrupt=false,paceStudyCorrupt=false,groundStudyCorrupt=false,
  archiveReady=false,archiveCorrupt=false,workoutCrossCorrupt=false,
  autoDraftOk=true,autoDraftNonJson=null,autoDraftNetworkFailure=false,
  officialPdfLinks=[{track:'東京',
    url:'https://www.jra.go.jp/keiba/rpdf/2026/sample-tokyo.pdf'}],
  officialPdfOk=true,officialCardOffTime='12:00',officialCardGoing='重',
  officialCardCancellationCue=null,officialCardNumbers=null,
  jraResultOk=true,jraResultCorrupt=false,jraResultNoHit=false,
  officialLinkPrefix='sw01dde01',
  officialLinkOk=true,officialLinkCorrupt=false,
  advanceCalendarCorrupt=false,advanceCalendarDiff=false,
  preflightCorrupt=false,preflightBadKey=false,
  preflightServerDate='20990101';
 let now=initialClock||'2099-01-01T00:00:00Z',onVisibility=null;
 function node(tag){
  return {
   tag,children:[],textContent:'',className:'',value:'',disabled:false,
   dataset:{},onclick:null,role:null,
   append(...children){this.children.push(...children)},
   replaceChildren(...children){this.children=children},
   setAttribute(k,v){this[k]=v},
   querySelectorAll(name){return this.children.filter(x=>x.tag===name)},
  };
 }
 function get(id){if(!elements.has(id))elements.set(id,node('div'));return elements.get(id)}
 const document={
  visibilityState:'visible',
  // The separate inline-preday DOM test covers the optional FREE snapshot.
  // Here isolate the JRDB pipeline request-count invariants.
  getElementById:id=>id==='autoPredayInlineLoad'?null:get(id),
  createElement:node,createDocumentFragment:()=>node('fragment'),
  addEventListener:(name,fn)=>{if(name==='visibilitychange')onVisibility=fn}
 };
 const localStorage={
  getItem:k=>storage.get(k)||null,
  removeItem:k=>storage.delete(k),
  setItem(k,v){
   if(!storageWritable)throw Error('synthetic_quota_exceeded');
   if(writeMode==='silent-drop')return;
   storage.set(k,writeMode==='truncate'?v.slice(0,-1):v);
  },
 };
 const fetch=async(url,options)=>{
  // Free, signed-receipt storage diagnostic. It is not a provider request
  // and must never increment the existing one-read paid JRDB invariant.
  if(url.startsWith('/api/owner-prestart-storage-status?date=')){
   const selected=new URL('http://localhost'+url).searchParams.get('date');
   return {ok:true,json:async()=>({
    version:'owner-prestart-storage-status-2',date:selected,
    archiveEnabled:false,persistentStorageReady:false,
    serverSavedRaceCount:0,verifiedServerSignedRaceCount:0,
    storedRaceCoordinates:[],storedVenueCounts:[],
    completeJraDayVerified:false,
    providerRequests:0,officialJraVerified:false,
    finalResultsConnected:false,actualPurchase:false,
    storageBackend:'none',requiresOwnerSetup:true,
    missingEnvironmentKeys:[
     'KEIBA_OWNER_GOOGLE_ARCHIVE_ENABLED','KEIBA_OWNER_GOOGLE_ARCHIVE_URL',
     'KEIBA_OWNER_GOOGLE_ARCHIVE_TOKEN','KEIBA_OWNER_RECEIPT_SIGNING_SECRET'
    ],additionalPaidServiceRequired:false
   })};
  }
  requests.push({url,options});
  const pause=holdFetch;holdFetch=null;
  if(pause)await pause;
  if(url.startsWith('/api/owner-saturday-preflight?date=')){
   const date=new URL('http://localhost'+url).searchParams.get('date');
   const obj={
    version:'owner-saturday-config-preflight-2',
    date,serverDate:preflightServerDate,serverTimeJst:'09:00',
    serverTimeZone:'Asia/Tokyo',
    privateServiceConfigured:true,jrdbCredentialsPresent:true,
    jrdbCredentialsFormatValid:!preflightBadKey,
    approvedProviderHostConfigured:true,configurationReady:!preflightBadKey,
    selectedDateAlreadyPast:date<preflightServerDate,
    selectedDateIsWeekend:[0,6].includes(
     new Date(date.slice(0,4)+'-'+date.slice(4,6)+'-'+
      date.slice(6,8)+'T12:00:00Z').getUTCDay()),
    providerWeeklyUpdateMayBePending:(()=>{
      const d=new Date(date.slice(0,4)+'-'+date.slice(4,6)+'-'+
       date.slice(6,8)+'T12:00:00Z'),dayOfWeek=d.getUTCDay();
      const weekThursday=new Date(d);
      weekThursday.setUTCDate(d.getUTCDate()+
       (dayOfWeek===0?-3:4-dayOfWeek));
      return [0,6].includes(dayOfWeek)&&
       preflightServerDate<weekThursday.toISOString().slice(0,10).replaceAll('-','');
     })(),
    providerPublicationVerified:false,
    serverClockIndependentlyVerified:false,
    providerConnectionVerified:false,liveRaceFeedVerified:false,
    officialJraVerified:false,formalTenFactorsReady:false,
    archivePersistenceVerified:false,sourceCallsMade:0,
    researchOnly:true,privateOwnerOnly:true,bettingReady:false,
    existingReceiptsChanged:false,existingRoiChanged:false
   };
   if(preflightCorrupt)obj.providerConnectionVerified=true;
   return {ok:true,json:async()=>obj};
  }
  if(url.startsWith('/api/jra/selected-race-card-link?')){
   const q=new URL('http://localhost'+url).searchParams;
   const requested=q.get('date'),track=q.get('track'),race=Number(q.get('race'));
   const venue={札幌:'01',函館:'02',福島:'03',新潟:'04',東京:'05',
    中山:'06',中京:'07',京都:'08',阪神:'09',小倉:'10'}[track];
   const token=officialLinkPrefix+venue+'20990503'+String(race).padStart(2,'0')+
    requested.replaceAll('-','')+'/AB';
   return {ok:officialLinkOk,json:async()=>({
    version:'owner-jra-race-link-resolver-1',date:requested,track,race,
    officialRacecardUrl:officialLinkCorrupt
     ?'https://untrusted.example/JRADB/accessD.html?CNAME='+token
     :'https://app.jra.jp/JRADB/accessD.html?CNAME='+token,
    officialLinkFound:true,officialLinkTargetVerified:false,
    officialRacecardContentsVerified:false,officialStartersVerified:false,
    officialScratchesVerified:false,officialGoingVerified:false,
    officialPostTimeVerified:false,formalTenFactorReady:false,
    bettingReady:false,researchOnly:true,existingReceiptsChanged:false,
    existingTicketsChanged:false,newJrdbRequests:0
   })};
  }
  if(url.startsWith('/api/jra/result-candidate?')){
   const q=new URL('http://localhost'+url).searchParams;
   return {ok:jraResultOk,json:async()=>({
    version:'owner-jra-public-result-probe-1',
    date:q.get('date'),track:q.get('track'),race:Number(q.get('race')),
    trifectaCandidates:[
     {ticket:jraResultNoHit?[18,17,16]:[1,2,3],payoutYen:26050},
     {ticket:[8,7,6],payoutYen:44000}],
    trioCandidates:[{ticket:[1,2,3],payoutYen:1320}],
    payoutMatchesDisplayedPodium:true,
    podiumShape:'one_first_one_second_one_third',
    matchingTrifectaCount:2,matchingTrioCount:1,
    sourceHostAllowlisted:true,visibleRaceIdentityMatched:true,
    payoutLayoutParsed:true,podiumChecked:true,
    officialJraVerified:jraResultCorrupt,
    sourceAuthenticityAttested:false,finalityVerified:false,
    refundsVerified:false,settlementReady:false,officialRoiPercent:null,
    actualPurchase:false,researchOnly:true,sourceReadCount:0,
    changesExistingReceipts:false,changesExistingRoi:false
   })};
  }
  if(url.startsWith('/api/jra/prestart-card-candidate?')){
   const q=new URL('http://localhost'+url).searchParams;
   return {ok:true,json:async()=>({
    version:'owner-jra-prestart-card-candidate-1',
    date:q.get('date'),track:q.get('track'),race:Number(q.get('race')),
    postTimeCandidate:officialCardOffTime,
    courseSurfaceCandidate:'芝',distanceMCandidate:2000,
    goingCandidate:officialCardGoing,goingCandidatePresent:officialCardGoing!==null,
    cancellationCueCandidate:officialCardCancellationCue,
    horseNumbersCandidate:officialCardNumbers,
    officialHostAllowlisted:true,visibleRaceHeaderMatched:true,
    pageContentsParsed:true,independentSourceAuthenticated:false,
    officialStartersVerified:false,officialScratchesVerified:false,
    officialGoingVerified:false,officialPostTimeVerified:false,
    formalTenFactorReady:false,bettingReady:false,
    changesExistingReceipts:false,changesExistingTickets:false,
    newJrdbProviderRequests:0,researchOnly:true
   })};
  }
  if(url.startsWith('/api/jra/advance-programme?')){
   const date=new URL('http://localhost'+url).searchParams.get('date');
   const races=['東京','京都'].flatMap(track=>
    Array.from({length:12},(_,i)=>({
     track,race:i+1,
     postTime:track==='東京'&&i===0
      ?(advanceCalendarDiff?'11:55':'12:00'):'14:00',
     distanceM:track==='東京'&&i===0?2000:1800,
     surface:'芝'
    })));
   return {ok:true,json:async()=>({
    version:'owner-jra-advance-programme-reference-1',date,
    referenceKind:'advance_schedule_not_final_racecard',
    raceCount:24,venueCount:2,races,
    officialFinalCardVerified:advanceCalendarCorrupt,
    officialStartersVerified:false,officialScratchesVerified:false,
    officialGoingVerified:false,officialPostTimeVerified:false,
    predictionReady:false,bettingReady:false,newJrdbRequests:0,
    existingTicketsChanged:false,existingReceiptsChanged:false
   })};
  }
  if(url.startsWith('/api/jra/official-pdf-links?')){
   return {ok:officialPdfOk,json:async()=>({
    version:'jra-official-pdf-link-discovery-1',
    date:new URL('http://localhost'+url).searchParams.get('date'),
    indexUrl:'https://www.jra.go.jp/keiba/rpdf/',
    links:structuredClone(officialPdfLinks),
    linkFound:officialPdfLinks.length>0,pdfContentsRead:false,
    officialRunnerNumbersVerified:false,entryChangeVerified:false,
    predictionReady:false,bettingReady:false,
   })};
  }
  if(url==='/api/setup')return {ok:true,json:async()=>({
   jrdbConfigured:configured,liveConnectionVerified:false,
   realPredictionEnabled:false,prestartBodyEnabled:false
  })};
  if(url.startsWith('/api/jrdb/connection-test?'))return {
   ok:connectionOK,json:async()=>({
    date:day,connectionVerified:true,predictionReady:false,
    providerDataStored:false,programmeCount:connectionCount
   })
  };
  if(url==='/api/jrdb/history')
   return {ok:historyOk,json:async()=>structuredClone(historicalResponse)};
  if(url.startsWith('/api/jrdb/historical-training-check?'))
   return {ok:historicalTrainingOk,
    json:async()=>structuredClone(historicalTrainingResponse)};
  if(url.startsWith('/api/jrdb/training-source-crosscheck?'))
   return {ok:trainingCrosscheckOk&&url.endsWith('date='+day),
    json:async()=>structuredClone(trainingCrosscheckResponse)};
  if(url.startsWith('/api/jrdb/main-workout-evidence?'))
   return {ok:mainWorkoutOk&&url.endsWith('date='+day),
    json:async()=>structuredClone(mainWorkoutResponse)};
  if(url.startsWith('/api/jrdb/prestart-body?'))
   return {ok:prestartOk&&url.endsWith('date='+day),
    json:async()=>structuredClone(prestartResponse)};
  if(url.startsWith('/api/owner-archive-read?')){
   if(!archiveReady)return {ok:true,json:async()=>({
    archiveEnabled:false,persistentStorageReady:false,available:false,
    raceCount:0,receipts:[],actualPurchase:false,
    officialScheduleVerified:false,captureAuditVerified:false,
    officialFeedConnected:false
   })};
   const requested=new URL('http://localhost'+url).searchParams.get('date');
   const rows=JSON.parse(storage.get(STORAGE)||'[]').filter(
    r=>r.snapshot.date===requested);
   const saved=structuredClone(rows);
   if(archiveCorrupt&&saved.length)saved[0].snapshot.trifectaTickets[0][0]=19;
   return {ok:true,json:async()=>({
    archiveEnabled:true,persistentStorageReady:true,available:saved.length>0,
    raceCount:saved.length,receipts:saved,actualPurchase:false,
    officialScheduleVerified:false,captureAuditVerified:false,
    officialFeedConnected:false
   })};
  }
  if(url==='/api/owner-100yen-verify-receipts'){
   const args=JSON.parse(options.body);
   const signed=args.receipts;
   const valid=receiptVerificationOk&&Array.isArray(signed)&&signed.length>0&&
    signed.every(x=>x.signature==='a'.repeat(64));
   return {ok:valid,json:async()=>valid?{
    available:true,serverSigned:true,captureAuditVerified:false,
    officialScheduleVerified:false,officialFeedConnected:false,
    review:{version:'keiba-100yen-review-1',unitYen:100,actualPurchase:false,
      reviewedRaces:0,pendingRaces:signed.length,totalInvestedYen:0,
      totalReturnedYen:0,roiPercent:null,
      races:signed.map(x=>({status:'pending',track:x.snapshot.track,
       race:x.snapshot.race,date:x.snapshot.date,
       trifectaPoints:x.snapshot.trifectaTickets.length,
       trioPoints:x.snapshot.trioTickets.length,
       investedYen:null,returnedYen:null}))}
   }:{error:'server_authorization_failure'}};
  }
  if(url==='/api/owner-staff-study-verify'){
   const req=JSON.parse(options.body||'{}');
   const ok=Array.isArray(req.receipts)&&req.receipts.length>0&&
    req.receipts.every(x=>x.signature==='f'.repeat(64));
   return {ok,json:async()=>ok?{
    version:'owner-staff-study-verify-1',
    serverSigned:true,verifiedDateCount:req.receipts.length,
    researchOnly:true,privateOwnerOnly:true,
    independentHistoricRaceDedupVerified:false,
    officialJraVerified:false,formalTenPointReady:false,
    bettingReady:false,actualPurchase:false,sourceProviderReadCount:0
   }:{error:'invalid signature'}};
  }
  if(url==='/api/owner-research6-payoff-review'){
   const args=JSON.parse(options.body);
   const p=args.receipts[0].snapshot,day=args.date;
   const ok=args.receipts.length===1&&args.receipts[0].signature==='e'.repeat(64);
   return {ok,json:async()=>ok?{
    version:'owner-research6-payoff-review-1',researchWeight:79,serverSigned:true,
    date:day.slice(0,4)+'-'+day.slice(4,6)+'-'+day.slice(6),unitYen:100,
    source:'research6-79-jrdb-thj-reference',providerReadCount:1,
    raceCount:1,observedRaces:1,pendingRaces:0,pendingStakeYen:0,
    reviewedInvestedYen:p.amountYen,reviewedReturnedYen:26050,
    reviewedProfitYen:26050-p.amountYen,reviewedRoiPercent:651.25,
    providerMatchedRaces:1,researchOnly:true,privateOwnerOnly:true,
    officialJraVerified:false,payoutOfficiallyVerified:false,actualPurchase:false,
    predictionReady:false,changesExistingReceipts:false,changesExistingRoi:false,
    writesPersistentResults:false,races:[{track:p.track,race:p.race,
     status:'provider_observed',trifectaPoints:p.points,investedYen:p.amountYen,
     returnedYen:26050,providerMatchedTickets:1,officialJraVerified:false}]
   }:{error:'invalid'}};
  }
  if(url==='/api/owner-research6-draft-verify'){
   const args=JSON.parse(options.body);
   const ok=Array.isArray(args.receipts)&&args.receipts.length>0&&
    args.receipts.every(x=>x.signature==='e'.repeat(64));
   return {ok,json:async()=>ok?{
    version:'owner-research6-draft-verify-1',
    serverSigned:true,recordCount:args.receipts.length,
    researchOnly:true,privateOwnerOnly:true,
    officialJraVerified:false,independentJraScheduleVerified:false,
    formalPredictionReady:false,resultComparisonReady:false,
    bettingReady:false,actualPurchase:false,autoPurchase:false
   }:{error:'bad_signature'}};
  }
  if(url==='/api/owner-sparse-five-verify'){
   const args=JSON.parse(options.body||'{}');
   const ok=Array.isArray(args.receipts)&&args.receipts.length>0&&
    args.receipts.every(x=>x.signature==='f'.repeat(64));
   return {ok,json:async()=>ok?{
    version:'owner-sparse-five-verify-1',serverSigned:true,
    recordCount:args.receipts.length,
    researchOnly:true,privateOwnerOnly:true,officialJraVerified:false,
    formalPredictionReady:false,resultComparisonReady:false,
    bettingReady:false,actualPurchase:false,newProviderReads:0
   }:{error:'bad_signature'}};
  }
  if(url==='/api/owner-three-core-verify'){
   const args=JSON.parse(options.body);
   const valid=coreVerificationOk&&Array.isArray(args.receipts)&&
    args.receipts.every(x=>x.signature==='c'.repeat(64));
   return {ok:valid,json:async()=>valid?{
    version:'owner-three-core-verify-1',serverSigned:true,
    recordCount:args.receipts.length,researchOnly:true,privateOwnerOnly:true,
    officialJraVerified:false,independentJraScheduleVerified:false,
    calibrationReady:false,resultComparisonReady:false,bettingReady:false,
    autoPurchase:false,actualPurchase:false
   }:{error:'signature_mismatch'}};
  }
  if(url==='/api/owner-three-core-provider-check'){
   const args=JSON.parse(options.body);
   const snap=args.receipts[0].snapshot,first=snap.horses[0];
   const scores={training:{S:0,A:0,B:0,C:0},
    course_distance:{S:0,A:0,B:0,C:0},pace:{S:0,A:0,B:0,C:0}};
   for(const k of Object.keys(scores))scores[k][first.bands[k]]++;
   return {ok:true,json:async()=>({
    version:'owner-three-core-provider-observation-1',
    date:args.date,sourceKind:'jrdb-tse-unverified-podium-observation',
    providerSourceReadCount:1,raceCount:args.receipts.length,
    races:args.receipts.map((receipt,i)=>{
     const p=receipt.snapshot;
     return {
      track:p.track,race:p.race,
      providerStatus:i===0?'podium_observed':'pending',
      observedPodiumNumbers:i===0?[first.number,2,3]:null,
      scoredRunnerCount:p.horses.length,
      winnerStudyScore70:i===0?first.rawThirdPoints/3:null,
      winnerStudyBands:i===0?structuredClone(first.bands):null,
      studiedWinnerObserved:i===0?true:null,
      officialVerified:coreProviderCorrupt?true:false,
      predictionHitVerified:null
     };
    }),
    observedRaceCount:1,observedStudiedWinnerCount:1,
    winnerBandCounts:scores,verifiedRaceCount:0,confirmedHitCount:null,
    officialJraVerified:false,jraIndependentConfirmation:false,
    officialFeedConnected:false,outcomeCalibrationReady:false,
    modelAccuracyPercent:null,bettingReady:false,actualPurchase:false,
    payoutVerified:false,roiPercent:null,
    historicalBandsNotCalibrated:true,
    sourceIncompleteCouldChange:true,researchOnly:true,privateOwnerOnly:true
   })};
  }
  if(url==='/api/owner-workout-order-provider-check'){
   const req=JSON.parse(options.body||'{}'),bands=['S','A','B','C'];
   const total=Object.fromEntries(bands.map(b=>[b,{
    concordant:0,discordant:0,equalIndexExcluded:0
   }]));
   const keys=['S>A','S>B','S>C','A>B','A>C','B>C'];
   const allCross=Object.fromEntries(keys.map(k=>[k,{
    concordant:0,discordant:0
   }]));
   const races=req.receipts.map(entry=>{
    const p=entry.snapshot;
    const counts=Object.fromEntries(bands.map(b=>[b,{
     concordant:0,discordant:0,equalIndexExcluded:0
    }]));
    for(const b of bands){
     const peers=p.horses.filter(h=>h.trainingBand===b);
     for(let i=0;i<peers.length;i++)for(let j=i+1;j<peers.length;j++){
      const key=peers[i].withinBandRank===peers[j].withinBandRank?
       'equalIndexExcluded':'concordant';
      counts[b][key]++;total[b][key]++;
     }
    }
    const cross=Object.fromEntries(keys.map(k=>{
     const [a,b]=k.split('>');
     const amount=p.horses.filter(h=>h.trainingBand===a).length*
       p.horses.filter(h=>h.trainingBand===b).length;
     allCross[k].concordant+=amount;
     return [k,{concordant:amount,discordant:0}];
    }));
    if(workoutCrossCorrupt)cross['S>A'].concordant++;
    return {track:p.track,race:p.race,
     providerStatus:'complete_provisional_order',
     comparedRunnerCount:p.raceRunnerCount,pairCounts:counts,
     crossBandPairs:cross,
     officialJraVerified:false,predictionVerified:false};
   });
   const pairObservationReceipts=req.receipts.map((entry,i)=>({
    signature:'9'.repeat(64),snapshot:{
     version:'owner-workout-pair-observation-receipt-1',
     date:req.date,track:entry.snapshot.track,race:entry.snapshot.race,
     sourceKind:'jrdb-tse-provisional-workout-pairs',
     observedAt:'2099-01-01T13:00:00+09:00',
     scheduledOffAt:entry.snapshot.scheduledOffAt,
     prestartSignature:entry.signature,
     runnerCount:entry.snapshot.raceRunnerCount,
     pairCounts:structuredClone(races[i].pairCounts),
     researchOnly:true,officialJraVerified:false,
     resultSourceComplete:true,sourcePublicationVerified:false,
     modelCalibrated:false,predictionReady:false,actualPurchase:false
    }
   }));
   const crossBandObservationReceipts=req.receipts.map((entry,i)=>({
    signature:'3'.repeat(64),snapshot:{
     version:'owner-workout-cross-band-observation-1',
     date:req.date,track:entry.snapshot.track,race:entry.snapshot.race,
     sourceKind:'jrdb-tse-cross-band-training-research',
     observedAt:'2099-01-01T13:00:00+09:00',
     scheduledOffAt:entry.snapshot.scheduledOffAt,
     prestartSignature:entry.signature,
     runnerCount:entry.snapshot.raceRunnerCount,
     crossBandPairs:structuredClone(races[i].crossBandPairs),
     researchOnly:true,officialJraVerified:false,
     resultSourceComplete:true,sourcePublicationVerified:false,
     modelCalibrated:false,predictionReady:false,actualPurchase:false
    }
   }));
   return {ok:true,json:async()=>({
    pairObservationReceipts,
    pairObservationReceiptCount:pairObservationReceipts.length,
    crossBandObservationReceipts,
    crossBandObservationReceiptCount:crossBandObservationReceipts.length,
    version:'owner-workout-order-provider-pairs-1',date:req.date,
    sourceKind:'jrdb-tse-provisional-workout-order-pair-review',
    sourceReadCount:1,raceCount:races.length,races,
    studiedRaceCount:races.length,observedPairsByTrainingBand:total,
    observedCrossBandPairs:allCross,
    top3Research:{method:'training-band-vs-within-band-top3-v1',
     comparedRaceCount:races.filter(r=>r.comparedRunnerCount>=4).length,
     improvedRaceCount:races.filter(r=>r.comparedRunnerCount>=4).length,
     unchangedRaceCount:0,worsenedRaceCount:0,baselineCapturePercent:66.67,
     refinedCapturePercent:83.33,differencePercentagePoints:16.67,
     researchOnly:true,officialJraVerified:false,modelCalibrated:false,
     resultsSigned:false,newProviderRequests:0},
    crossBandHypothesisOnly:true,crossBandResultsSigned:false,
    sourceReadsForCrossBand:0,
    officialJraVerified:false,accuracyVerified:false,
    calibrationReady:false,scoreReady:false,newScoringRubric:false,
    bettingReady:false,predictionReady:false,
    actualPurchase:false,roiPercent:null,payoutVerified:false,
    researchOnly:true,privateOwnerOnly:true
   })};
  }
  if(url==='/api/owner-workout-cross-band-verify'){
   const req=JSON.parse(options.body||'{}');
   const valid=req.receipts?.length>0&&req.receipts?.length===
    req.prestartReceipts?.length&&req.receipts?.every(entry=>
     entry.signature==='3'.repeat(64)&&req.prestartReceipts.some(x=>
      x.signature===entry.snapshot.prestartSignature&&
      x.snapshot.track===entry.snapshot.track&&
      x.snapshot.race===entry.snapshot.race));
   return {ok:!!valid,json:async()=>valid?{
    version:'owner-workout-cross-band-verify-1',date:req.date,
    verifiedRaceCount:req.receipts.length,serverSigned:true,
    researchOnly:true,privateOwnerOnly:true,providerCalls:0,
    officialJraVerified:false,calibrationReady:false,
    formalTrainingScore30Ready:false,bettingReady:false,
    actualPurchase:false,changesExistingReceipts:false
   }:{error:'invalid synthetic cross-band signature'}};
  }
  if(url==='/api/owner-workout-pair-verify'){
   const req=JSON.parse(options.body||'{}');
   const ok=req.prestartReceipts?.length===req.receipts?.length&&
    req.receipts?.every(row=>req.prestartReceipts.some(p=>
     p.signature===row.snapshot.prestartSignature&&
     p.snapshot.track===row.snapshot.track&&
     p.snapshot.race===row.snapshot.race));
   return {ok,json:async()=>ok?{
    version:'owner-workout-pair-verify-1',date:req.date,
    verifiedRaceCount:req.receipts.length,serverSigned:true,
    researchOnly:true,privateOwnerOnly:true,providerCalls:0,
    officialJraVerified:false,calibrationReady:false,
    formalPredictionReady:false,bettingReady:false,
    changesExistingReceipts:false
   }:{error:'invalid synthetic signature'}};
  }
  if(url==='/api/owner-five-core-provider-check'){
   const args=JSON.parse(options.body);
   const snap=args.receipts[0].snapshot,first=snap.horses[0];
   const keys=['training','course_distance','pace','ground','recent'],
    counts=Object.fromEntries(keys.map(k=>[
     k,{S:0,A:0,B:0,C:0}
    ]));
   for(const k of keys)counts[k][first.bands[k]]++;
   const exposures=Object.fromEntries(keys.map(k=>[k,{S:0,A:0,B:0,C:0}]));
   for(const h of snap.horses)for(const k of keys)exposures[k][h.bands[k]]++;
   if(fiveExposureCorrupt)exposures.training.S++;
   // Full-field fixture: horse 1 wins but pace ranks it last, all else equal.
   const full=snap.raceRunnerCount===4&&snap.horses.length===4;
   const n=full?1:0;
   const paceMetric=(metric)=>({
    withoutPacePercent:full?75:null,
    withPacePercent:full?(metric==='winner'?0:66.67):null,
    differencePercentagePoints:full?(metric==='winner'?-75:-8.33):null,
    improvedRaceCount:0,unchangedRaceCount:0,worsenedRaceCount:n
   });
   const groundMetric=(metric)=>{
    const rate=full?(metric==='winner'?0:66.67):null;
    const unchanged={differencePercentagePoints:full?0:null,
     improvedRaceCount:0,unchangedRaceCount:n,worsenedRaceCount:0};
    return {withoutGroundPercent:rate,reference12Percent:rate,
     approvedRaw15Percent:rate,referenceVsWithout:{...unchanged},
     approvedVsReference:{...unchanged,
      ...(groundStudyCorrupt?{differencePercentagePoints:99}:{})}};
   };
   return {ok:true,json:async()=>({
    version:'owner-five-core-provider-observation-1',
    date:args.date,sourceKind:'jrdb-tse-unverified-five-core-observation',
    providerSourceReadCount:1,raceCount:args.receipts.length,
    races:args.receipts.map((receipt,i)=>({
     track:receipt.snapshot.track,race:receipt.snapshot.race,
     providerStatus:i===0?'podium_observed':'pending',
     observedPodiumNumbers:i===0?[first.number,2,3]:null,
     scoredRunnerCount:receipt.snapshot.horses.length,
     winnerStudyScore85:i===0?Math.round(first.rawThirdPoints*100/3)/100:null,
     winnerStudyBands:i===0?structuredClone(first.bands):null,
     studiedWinnerObserved:i===0?true:null,
     officialVerified:coreProviderCorrupt?true:false,
     predictionHitVerified:null
    })),
    observedRaceCount:1,observedStudiedWinnerCount:1,
    observedStudiedRunnerCount:snap.horses.length,
    winnerBandCounts:counts,observedResearchBandExposureCounts:exposures,
    pairedFactorResearch:{
     version:'owner-fixed-factor-pair-comparison-1',
     raceCount:n,runnerCount:4*n,pairCount:6*n,
     weights:{training:30,recent:3,course_distance:17,pace:17,ground:12},
     models:Object.fromEntries(['training_only','current_five','without_training',
      'without_recent','without_course_distance','without_pace','without_ground']
      .map(k=>[k,{concordant:0,
       discordant:full&&!['training_only','without_pace'].includes(k)?3:0,
       tied:full?(['training_only','without_pace'].includes(k)?6:3):0}])),
     sameFullRaceSample:true,tiesKeptSeparate:true,officialJraVerified:false,
     modelCalibrated:false,changesExistingReceipts:false,newProviderRequests:0
    },
    courseDistanceTop3Research:{
     version:'owner-course-distance-top3-ablation-1',comparedRaceCount:n,
     improvedRaceCount:0,unchangedRaceCount:n,worsenedRaceCount:0,
     withoutCourseCapturePercent:courseStudyCorrupt?0:full?66.67:null,
     withCourseCapturePercent:full?66.67:null,differencePercentagePoints:full?0:null,
     courseWeight:17,tiesUniform:true,sameFullRaceSample:true,
     officialJraVerified:false,modelCalibrated:false,researchOnly:true,
     resultsSigned:false,newProviderRequests:0,changesExistingReceipts:false
    },
    paceTop3Research:{
     version:'owner-pace-top3-ablation-1',comparedRaceCount:n,
     podiumCapture:paceMetric('podium'),
     winnerInTop3:{...paceMetric('winner'),
      ...(paceStudyCorrupt?{withPacePercent:99}: {})},
     paceWeight:17,tiesUniform:true,sameFullRaceSample:true,
     officialJraVerified:false,modelCalibrated:false,researchOnly:true,
     resultsSigned:false,newProviderRequests:0,changesExistingReceipts:false
    },
    groundTop3Research:{
     version:'owner-ground-top3-sensitivity-1',comparedRaceCount:n,
     podiumCapture:groundMetric('podium'),winnerInTop3:groundMetric('winner'),
     referenceGroundWeight:12,approvedRawGroundWeight:15,tiesUniform:true,
     sameFullRaceSample:true,officialJraVerified:false,modelCalibrated:false,
     researchOnly:true,resultsSigned:false,newProviderRequests:0,
     changesExistingReceipts:false,actualGoingVerified:false
    },
    verifiedRaceCount:0,confirmedHitCount:null,
    officialJraVerified:false,jraIndependentConfirmation:false,
    officialFeedConnected:false,outcomeCalibrationReady:false,
    modelAccuracyPercent:null,bettingReady:false,actualPurchase:false,
    payoutVerified:false,roiPercent:null,historicalBandsNotCalibrated:true,
    sourceIncompleteCouldChange:true,researchOnly:true,privateOwnerOnly:true
   })};
  }
  if(url==='/api/owner-rebound-verify'){
   const args=JSON.parse(options.body);
   return {ok:true,json:async()=>({
    available:true,serverSigned:true,jraScheduleVerified:false,
    officialFeedConnected:false,
    review:{reviewedRaces:0,pendingRaces:args.receipts.length,
      outcomeCalibrationReady:false}
   })};
  }
  if(url==='/api/owner-rebound-provider-check'){
   const args=JSON.parse(options.body);
   const snap=args.receipts[0].snapshot;
   const horse=snap.watch[0];
   return {ok:true,json:async()=>({
    version:'owner-rebound-provider-check-1',date:args.date,
    sourceKind:'jrdb-tse-provider-observation',
    providerSourceReadCount:1,raceCount:args.receipts.length,
    races:args.receipts.map((receipt,i)=>({
     track:receipt.snapshot.track,race:receipt.snapshot.race,
     watchCount:receipt.snapshot.watch.length,
     providerStatus:i===0?'first_place_observed':'pending',
     observedFirstNumber:i===0?horse.number:null,
     observedFirstInWatch:i===0?true:null,
     observedFirstInPriorityWatch:i===0?
      horse.reviewState==='cross_source_review':null,
     officialVerified:false,confirmedWatchHit:null,
     confirmedPredictionHit:null
    })),
    observedRaceCount:1,observedFirstInWatchCount:1,
    observedFirstInPriorityCount:horse.reviewState==='cross_source_review'?1:0,
    verifiedRaceCount:0,verifiedWatchHitCount:null,
    officialJraVerified:providerCorrupt?true:false,
    jraIndependentConfirmation:false,officialFeedConnected:false,
    outcomeCalibrationReady:false,bettingReady:false,actualPurchase:false,
    payoutVerified:false,roiPercent:null,
    sourceIncompleteCouldChange:true,researchOnly:true,
    privateOwnerOnly:true
   })};
  }
  if(url.startsWith('/api/jrdb/owner-auto-draft?')&&autoDraftNetworkFailure)
   throw TypeError('synthetic untrusted transport error');
  if(url.startsWith('/api/jrdb/owner-auto-draft?')&&autoDraftNonJson)
   return {ok:autoDraftNonJson===200,status:autoDraftNonJson,
    json:async()=>{throw SyntaxError('synthetic non-JSON gateway body');}};
  if(url.startsWith('/api/jrdb/owner-auto-draft?')&&autoDraftFailure)
   return {ok:false,json:async()=>structuredClone(autoDraftFailure)};
  if(url.startsWith('/api/jrdb/owner-auto-draft?')&&!autoDraftOk)
   return {ok:false,json:async()=>({error:'temporary_provider_unavailable'})};
  return {ok:true,json:async()=>structuredClone(next)};
 };
 class FakeDate extends Date{
  constructor(...args){super(...(args.length?args:[now]))}
 }
 const context={document,localStorage,fetch,Intl,URL,location:{search:linkedQuery},Date:FakeDate,JSON,Set,Map,Number,
  String,Array,Error,Promise,Object};
 if(simulateTimers){context.setTimeout=fakeWindow.setTimeout;
  context.clearTimeout=fakeWindow.clearTimeout;}
 vm.runInNewContext(js,context);
 if(!initialClock)get('autoDay').value=date;
 // Most legacy scenarios intentionally press the manual weekday action.
 // A separate regression below verifies that page load alone uses no paid API.
 if(manualWeekday)get('autoRun').onclick();
 return {get,storage,requests,setStorageWritable:x=>storageWritable=x,
  setStorageWriteMode:x=>writeMode=x,
  setServer:x=>next=withTenPreview(x),
  setServerRaw:x=>next=x,
  setJraResultOk:x=>jraResultOk=x,
  setJraResultCorrupt:x=>jraResultCorrupt=x,
  setJraResultNoHit:x=>jraResultNoHit=x,
  setAutoDraftOk:x=>autoDraftOk=x,
  setAutoDraftNonJson:x=>autoDraftNonJson=x,
  setAutoDraftNetworkFailure:x=>autoDraftNetworkFailure=x,
  setAutoDraftFailure:x=>autoDraftFailure=x,
  setHistorical:x=>historicalResponse=x,setHistoryOk:x=>historyOk=x,
  setPrestart:x=>prestartResponse=x,setPrestartOk:x=>prestartOk=x,
  setMainWorkout:x=>mainWorkoutResponse=x,
  setMainWorkoutOk:x=>mainWorkoutOk=x,
  setTrainingCrosscheck:x=>trainingCrosscheckResponse=x,
  setTrainingCrosscheckOk:x=>trainingCrosscheckOk=x,
  setHistoricalTraining:x=>historicalTrainingResponse=x,
  setHistoricalTrainingOk:x=>historicalTrainingOk=x,
  setConfigured:x=>configured=x,setConnectionOK:x=>connectionOK=x,
  setReceiptVerificationOk:x=>receiptVerificationOk=x,
  setCoreVerificationOk:x=>coreVerificationOk=x,
  setCoreProviderCorrupt:x=>coreProviderCorrupt=x,
  setFiveExposureCorrupt:x=>fiveExposureCorrupt=x,
  setCourseStudyCorrupt:x=>courseStudyCorrupt=x,
  setPaceStudyCorrupt:x=>paceStudyCorrupt=x,
  setGroundStudyCorrupt:x=>groundStudyCorrupt=x,
  setArchiveReady:x=>archiveReady=x,
  setArchiveCorrupt:x=>archiveCorrupt=x,
  setWorkoutCrossCorrupt:x=>workoutCrossCorrupt=x,
  setOfficialPdfLinks:x=>officialPdfLinks=x,
  setOfficialPdfOk:x=>officialPdfOk=x,
  setOfficialCardOffTime:x=>officialCardOffTime=x,
  setOfficialCardGoing:x=>officialCardGoing=x,
  setOfficialCardCancellationCue:x=>officialCardCancellationCue=x,
  setOfficialCardNumbers:x=>officialCardNumbers=x,
  setOfficialLinkPrefix:x=>officialLinkPrefix=x,
  setOfficialLinkOk:x=>officialLinkOk=x,
  setOfficialLinkCorrupt:x=>officialLinkCorrupt=x,
  setAdvanceCalendarCorrupt:x=>advanceCalendarCorrupt=x,
  setAdvanceCalendarDiff:x=>advanceCalendarDiff=x,
  setPreflightCorrupt:x=>preflightCorrupt=x,
  setPreflightBadKey:x=>preflightBadKey=x,
  setPreflightServerDate:x=>preflightServerDate=x,
  setConnectionCount:x=>connectionCount=x,
  setProviderCorrupt:x=>providerCorrupt=x,
  waitNextFetch:promise=>{holdFetch=promise},
  advanceClock:iso=>{now=iso},resume:()=>{if(onVisibility)onVisibility()},
  timerCount:()=>scheduled.size,
  fireTimer:()=>{const item=scheduled.entries().next().value;if(!item)return false;
   scheduled.delete(item[0]);item[1].fn();return true}};
}
(async()=>{
 // Normal Saturdays and Sundays issue exactly one request on page entry.
 // The fake upstream returns an old date, so no new ticket is stored.
 const saturdayLanding=boot({manualWeekday:false,
  initialClock:'2099-01-02T15:00:00Z'}); // 2099-01-03 00:00 JST
 const sundayLanding=boot({manualWeekday:false,
  initialClock:'2099-01-03T15:00:00Z'}); // 2099-01-04 00:00 JST
 await new Promise(r=>setImmediate(r));
 for(const [view,iso,compact] of [
  [saturdayLanding,'2099-01-03','20990103'],
  [sundayLanding,'2099-01-04','20990104']]){
  assert.equal(view.get('autoDay').value,iso);
  // The *selected* day is highlighted, not always Saturday.
  assert.equal(view.get('autoSaturdayQuick').dataset.selected,
   String(iso==='2099-01-03'));
  assert.equal(view.get('autoSundayQuick').dataset.selected,
   String(iso==='2099-01-04'));
  assert.equal(view.requests.length,1,
   'opening a normal weekend day makes one guarded data request');
  assert.equal(view.requests[0].url,
   '/api/jrdb/owner-auto-draft?date='+compact);
  assert.equal(view.storage.has(STORAGE),false,
   'mismatched old provider data must not become a new signed record');
 }
 const linked=boot({manualWeekday:false,initialClock:'2099-01-03T01:00:00Z',linkedQuery:'?date=2099-01-04'});
 await new Promise(r=>setImmediate(r));
 assert.equal(linked.get('autoDay').value,'2099-01-04');
 assert.equal(linked.requests.length,0);
 linked.advanceClock('2099-01-04T01:00:00Z');linked.resume();
 assert.equal(linked.get('autoDay').value,'2099-01-04');
 assert.equal(linked.requests.length,0);
 const sameDayLink=boot({manualWeekday:false,initialClock:'2099-01-03T01:00:00Z',linkedQuery:'?date=2099-01-03'});
 await new Promise(r=>setImmediate(r));
 assert.equal(sameDayLink.requests.length,0,'a dated link is navigation only even on a race day');
 // Friday must NOT claim tomorrow's provisional forecast is ready,
 // nor perform a paid read until the owner taps the single Saturday action.
 const friday=boot({manualWeekday:false,
  initialClock:'2099-01-02T08:15:00Z'}); // Fri 17:15 JST
 await new Promise(r=>setImmediate(r));
 assert.equal(friday.get('autoDay').value,'2099-01-02');
 assert.match(friday.get('autoSelectedDayLabel').textContent,/2099-01-02（金）/);
 assert.match(friday.get('autoSaturdayQuick').textContent,/01\/03（土）/);
 assert.match(friday.get('autoSundayQuick').textContent,/01\/04（日）/);
 assert.equal(friday.requests.length,0);
 assert.match(friday.get('autoStatus').textContent,
  /明日 2099-01-03.*まだ取得していません/);
 assert.match(friday.get('autoOperationalNext').textContent,/有料照会0回/);
 // The DOM fixture stubs static HTML button labels; check the live
 // Friday guidance and actual button click/HTTP behavior instead.
 assert.match(friday.get('autoStatus').textContent,/土曜の予想を取得・表示（1回）/);
 await friday.get('autoSaturdayQuick').onclick();
 assert.equal(friday.get('autoDay').value,'2099-01-03');
 assert.equal(friday.get('autoSaturdayQuick').dataset.selected,'true');
 assert.equal(friday.get('autoSundayQuick').dataset.selected,'false');
 assert.equal(friday.requests.length,1);
 assert.equal(friday.requests[0].url,
  '/api/jrdb/owner-auto-draft?date=20990103');
 assert.equal(friday.storage.has(STORAGE),false);

 // New year 2027: the JRA meeting is Mon/Tue, not Jan 2/3.
 // Never call the provider for a confirmed non-meeting day or on page open.
 for(const clock of ['2027-01-01T00:00:00Z','2027-01-02T00:00:00Z','2027-01-03T00:00:00Z']){
  const newYear=boot({manualWeekday:false,initialClock:clock});
  await new Promise(r=>setImmediate(r));
  assert.equal(newYear.get('autoDay').value,'2027-01-04');
  assert.match(newYear.get('autoSaturdayQuick').textContent,/01\/04（月）/);
  assert.match(newYear.get('autoSundayQuick').textContent,/01\/05（火）/);
  assert.match(newYear.get('autoStatus').textContent,/自動照会0回/);
  assert.equal(newYear.requests.length,0);
  newYear.get('autoSunday').onclick();
  assert.equal(newYear.get('autoDay').value,'2027-01-05');
  assert.equal(newYear.requests.length,0);
  newYear.get('autoDay').value='2027-01-02';
  newYear.get('autoDay').onchange();
  await newYear.get('autoRun').onclick();
  assert.match(newYear.get('autoStatus').textContent,/JRA開催なし/);
  assert.equal(newYear.requests.length,0);
 }
 const yearEarly=boot({manualWeekday:false,initialClock:'2027-01-01T00:00:00Z'});
 await new Promise(r=>setImmediate(r));
 await yearEarly.get('autoSaturdayQuick').onclick();
 assert.equal(yearEarly.requests.length,0);
 assert.match(yearEarly.get('autoStatus').textContent,/2027-01-03以降/);
 const yearReady=boot({manualWeekday:false,initialClock:'2027-01-03T00:00:00Z'});
 await new Promise(r=>setImmediate(r));
 await yearReady.get('autoSaturdayQuick').onclick();
 assert.equal(yearReady.requests.length,1);
 assert.equal(yearReady.requests[0].url,'/api/jrdb/owner-auto-draft?date=20270104');
 const yearTuesday=boot({manualWeekday:false,initialClock:'2027-01-04T00:00:00Z'});
 await new Promise(r=>setImmediate(r));
 assert.equal(yearTuesday.requests.length,0);
 await yearTuesday.get('autoSundayQuick').onclick();
 assert.equal(yearTuesday.requests.length,1);
 assert.equal(yearTuesday.requests[0].url,'/api/jrdb/owner-auto-draft?date=20270105');

 // Opt-in 5-factor history on a real Saturday LOCAL morning. The
 // source date matches the selected JST day; no network at page load
 // without a user-owned persisted consent, and no uncontrolled repeats.
 const AUTO_FIVE_CONSENT='keiba-nine-owner-five-weekend-consent-v1';
 const AUTO_FIVE_ONCE='keiba-nine-owner-five-weekend-attempt-v1';
 const weekendFixture=JSON.parse(JSON.stringify(resultWith('a'.repeat(64)))
  .replaceAll('20990101','20990103').replaceAll('2099-01-01','2099-01-03'));
 const weekendClock='2099-01-03T00:00:00Z'; // Saturday 09:00 JST
 const plainWeekend=boot({manualWeekday:false,initialClock:weekendClock,
  initialServerRaw:weekendFixture});
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(plainWeekend.get('autoFiveWeekendOptIn').checked,false);
 assert.equal(plainWeekend.requests.filter(x=>x.url==='/api/jrdb/history').length,0);
 assert.equal(plainWeekend.storage.has(AUTO_FIVE_ONCE),false);
 const consentWeekend=boot({manualWeekday:false,initialClock:weekendClock,
  initialServerRaw:weekendFixture,
  seedStorage:new Map([[AUTO_FIVE_CONSENT,'enabled']])});
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(consentWeekend.get('autoFiveWeekendOptIn').checked,true);
 assert.equal(consentWeekend.storage.get(AUTO_FIVE_ONCE),'20990103');
 assert.equal(consentWeekend.requests.filter(x=>x.url==='/api/jrdb/history').length,1,
  'persistent explicit opt-in causes at most one 16-call historic check');
 assert.match(consentWeekend.get('autoFiveWeekendStatus').textContent,
  /自動追加照合を1回試行|自動追加照合を1回実行済み/);
 assert.equal(consentWeekend.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 const reloadWeekend=boot({manualWeekday:false,initialClock:weekendClock,
  initialServerRaw:weekendFixture,seedStorage:consentWeekend.storage});
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(reloadWeekend.requests.filter(x=>x.url==='/api/jrdb/history').length,0,
  'reopened iPhone never repeats a paid history read for the same day');
 assert.equal(reloadWeekend.storage.get(AUTO_FIVE_ONCE),'20990103');
 const switched=boot({manualWeekday:false,initialClock:weekendClock,
  initialServerRaw:weekendFixture});
 await new Promise(resolve=>setImmediate(resolve));
 switched.get('autoFiveWeekendOptIn').checked=true;
 switched.get('autoFiveWeekendOptIn').onchange();
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(switched.storage.get(AUTO_FIVE_CONSENT),'enabled');
 assert.equal(switched.requests.filter(x=>x.url==='/api/jrdb/history').length,1,
  'one direct user opt-in runs once if a prestart daily feed is already loaded');
 switched.get('autoFiveWeekendOptIn').checked=false;
 switched.get('autoFiveWeekendOptIn').onchange();
 assert.equal(switched.storage.has(AUTO_FIVE_CONSENT),false);
 assert.equal(switched.requests.filter(x=>x.url==='/api/jrdb/history').length,1);
 const afterOffWeekend=boot({manualWeekday:false,
  initialClock:'2099-01-03T10:00:00Z',
  initialServerRaw:weekendFixture,
  seedStorage:new Map([[AUTO_FIVE_CONSENT,'enabled']])});
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(afterOffWeekend.requests.filter(x=>x.url==='/api/jrdb/history').length,0,
  'after provisional off, opt-in cannot turn a past race into new forecast');
 assert.equal(afterOffWeekend.storage.has(AUTO_FIVE_ONCE),false);
 const withExtraStaff=boot({manualWeekday:false,
  initialClock:weekendClock,initialServerRaw:weekendFixture,
  seedStorage:new Map([[AUTO_FIVE_CONSENT,'enabled']])});
 withExtraStaff.get('autoHistoryStaffSample').checked=true;
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(withExtraStaff.requests.filter(x=>x.url==='/api/jrdb/history').length,0,
  'optional staff lookup cannot break auto five-factor 16-request limit');
 assert.equal(withExtraStaff.storage.has(AUTO_FIVE_ONCE),false);
 // Explain the existing missing-factor hold by fixed source reason codes,
 // never by inventing a zero grade or running more billed provider queries.
 const gapsView=boot({manualWeekday:false});
 await new Promise(r=>setImmediate(r));
 const already=heldReasonBreakdownFixture();
 already.races[0].runners[0].recentObserved={
  datedRuns:1,completedRuns:1,topThreeObserved:1,
  fourthCornerObserved:1,late3fObserved:1
 };
 gapsView.setServerRaw(already);
 await gapsView.get('autoRun').onclick();
 assert.match(gapsView.get('autoSummary').textContent,/研究用自動案 0R／見送り 1R/);
 assert.match(gapsView.get('autoEasyPulse').textContent,
  /全1R｜研究用下書き 0R｜見送り 1R/);
 assert.match(gapsView.get('autoRaceQuickSummary').textContent,
  /全1R｜研究用下書き 0R｜見送り 1R/);
 assert.match(gapsView.get('autoMissingFactorSummary').textContent,
  /近走未評価 4頭/);
 assert.match(gapsView.get('autoMissingFactorSummary').textContent,
  /評価可能な過去走1走のみ 1頭/);
 assert.match(gapsView.get('autoMissingFactorSummary').textContent,
  /近走資料の馬別照合なし 1頭/);
 assert.match(gapsView.get('autoMissingFactorSummary').textContent,
  /着順・指数ペア不足 1頭/);
 assert.match(gapsView.get('autoMissingFactorSummary').textContent,
  /評価に使える過去走なし 1頭/);
 assert.match(gapsView.get('autoMissingFactorSummary').textContent,
  /調教未評価 2頭/);
 assert.match(gapsView.get('autoMissingFactorSummary').textContent,
  /両方未評価 1頭/);
 assert.equal(gapsView.get('autoMissingFactorRaces').children.length,1);
 assert.match(gapsView.get('autoMissingFactorRaces').children[0].textContent,
  /東京 1R｜調教未評価 2頭／近走未評価 4頭／両方 1頭/);
 assert.equal(gapsView.get('autoRaces').children[0].children.length,1);
 assert.equal(gapsView.requests.length,1);
 assert.equal(gapsView.storage.has(STORAGE),false);
 assert.match(gapsView.get('autoTrackWorkouts').textContent,
  /馬別の仮評価を表示できる 1\/1R/);
 const gapRace=gapsView.get('autoRaces').children[0].children[0];
 const gapStudy=gapRace.children.find(x=>x.className==='race-study');
 assert.ok(gapStudy);
 assert.match(gapStudy.children[2].textContent,/近走未評価：4頭/);
 assert.match(gapRace.children[0].textContent,/見送り｜調教S 2頭・A 1頭/);
 assert.equal(gapRace.children.some(x=>x.className==='formation'),false);
 // Missing 3-point recent form is a FULL possible interval, not C/0.
 // This makes the training signal readable without inventing official
 // scores, issuing new tickets, or leaking paid runner histories.
 const missingHorsePanel=gapRace.children.find(x=>x.className==='horse-research');
 assert.ok(missingHorsePanel);
 const rows=missingHorsePanel.children.filter(x=>x.className==='runner');
 assert.equal(rows.length,7);
 // Only the held-race DISPLAY changes; compare by exact horse number
 // and assert workout bands S,A,B,C,unknown appear in that order.
 assert.deepEqual(rows.map(x=>x.children[0].textContent),
  ['1番','2番','3番','6番','7番','4番','5番']);
 const shown=(n)=>rows.find(x=>x.children[0].textContent===n+'番');
 assert.match(shown(1).children.map(x=>x.textContent).join('|'),
  /2項目研究の推定可能範囲 90〜99\/99/);
 assert.match(shown(1).children.map(x=>x.textContent).join('|'),
  /JRDBで確認できた過去走 1走／着順確認 1走／確認できた直近最大3走で3着以内 1回/);
 assert.match(shown(1).children.map(x=>x.textContent).join('|'),
  /近走ランクは未評価のまま/);
 assert.match(shown(3).children.map(x=>x.textContent).join('|'),
  /2項目研究の推定可能範囲 60〜69\/99/);
 assert.match(shown(4).children.map(x=>x.textContent).join('|'),
  /2項目研究の推定可能範囲 0〜99\/99/);
 assert.match(shown(5).children.map(x=>x.textContent).join('|'),
  /2項目研究の推定可能範囲 3〜93\/99/);
 assert.equal(shown(6).children.some(x=>/研究の推定可能範囲/.test(x.textContent)),false);
 assert.match(missingHorsePanel.children[1].textContent,
  /見送りRは調教S→A→B→C→未評価の順に参考表示/);
 assert.equal(gapsView.requests.length,1);
 assert.equal(gapsView.storage.has(STORAGE),false);
 // Corrupt count-only data is never displayed or written as a wager.
 const unsafeEvidence=boot({manualWeekday:false});
 await new Promise(r=>setImmediate(r));
 const invalidEvidence=heldReasonBreakdownFixture();
 invalidEvidence.races[0].runners[0].recentObserved={
  datedRuns:1,completedRuns:1,topThreeObserved:2,
  fourthCornerObserved:0,late3fObserved:1
 };
 unsafeEvidence.setServerRaw(invalidEvidence);
 await unsafeEvidence.get('autoRun').onclick();
 assert.match(unsafeEvidence.get('autoStatus').textContent,/確認できません|安全な自動生成ができません/);
 assert.equal(unsafeEvidence.storage.has(STORAGE),false);
 assert.equal(unsafeEvidence.requests.length,1);
 gapsView.get('autoDay').value='2099-01-02';
 gapsView.get('autoDay').onchange();
 assert.match(gapsView.get('autoMissingFactorSummary').textContent,/開催日を取得すると/);
 assert.equal(gapsView.get('autoMissingFactorRaces').children.length,0);
 assert.match(gapsView.get('autoTrackWorkouts').textContent,/未取得/);
 assert.equal(gapsView.requests.length,1);

 // Ordinary weekdays now render without triggering a possibly billed JRDB
 // request. An explicit user press still works for a holiday race meeting.
 const weekday=boot({manualWeekday:false});
 await new Promise(r=>setImmediate(r));
 assert.equal(weekday.requests.length,0);
 assert.match(weekday.get('autoStatus').textContent,/平日はJRDBの自動照会を控えています/);
 assert.match(weekday.get('autoMorningStatus').textContent,/有料照会0回/);
 await weekday.get('autoRun').onclick();
 assert.equal(weekday.requests.length,1);
 assert.match(weekday.get('autoStatus').textContent,/発走前の研究用暫定案 1Rを確認/);
 const a=boot();
 // Visiting an ordinary weekday requires the explicit run used by this fixture.
 await new Promise(r=>setImmediate(r));
 assert.equal(a.requests.length,1);
 assert.match(a.get('autoStatus').textContent,
  /発走前の研究用暫定案 1Rを確認/);
 assert.match(a.get('autoReadProof').textContent,
  /番組あり・資料照会完了.*4回照会/);
 assert.match(a.get('autoReadProof').textContent,/研究用3連単 1R/);
 assert.match(a.get('autoTrackWorkouts').textContent,
  /馬別の仮評価を表示できる 1\/1R/);
 const studyRace=a.get('autoRaces').children[0].children[0];
 const spot=studyRace.children.find(node=>node.className==='race-study');
 assert.ok(spot,'every race with runner evidence has S/A chips');
 assert.match(spot.children[0].textContent,/調教S（仮）：1番・2番/);
 assert.match(spot.children[1].textContent,/調教A（仮）：3番・4番/);
 assert.match(spot.children[2].textContent,/近走未評価：0頭/);
 const handoff=studyRace.children.find(node=>node.className==='manual-entry-link');
 assert.ok(handoff,'race-only manual 3連単 notebook link is present');
 assert.equal(handoff.href,
  '/my-tickets#select=v1&date=2099-01-01&track=%E6%9D%B1%E4%BA%AC&race=1');
 assert.equal(a.requests.length,1,'study chips and manual link incur no JRDB read');
 // A valid same-day response shows ONLY this device's receipt time.
 // Reopening the PWA updates the stale warning, never performs paid reads
 // or rewrites the original prestart receipt.
 const freshness=boot();
 await new Promise(r=>setImmediate(r));
 assert.match(freshness.get('autoSnapshotAge').textContent,
  /受信時刻の目安.*09:00.*約0分前/);
 const freshnessCalls=freshness.requests.length,
  freshnessReceipt=freshness.storage.get(STORAGE);
 freshness.advanceClock('2099-01-01T00:16:00Z');
 freshness.resume();
 assert.match(freshness.get('autoSnapshotAge').textContent,
  /受信から15分以上・再確認推奨.*約16分前/);
 assert.equal(freshness.requests.length,freshnessCalls);
 assert.equal(freshness.storage.get(STORAGE),freshnessReceipt);
 freshness.get('autoDay').value='2099-01-02';
 freshness.get('autoDay').onchange();
 assert.match(freshness.get('autoSnapshotAge').textContent,/受信時刻：未取得/);
 assert.equal(freshness.requests.length,freshnessCalls);
 assert.equal(freshness.storage.get(STORAGE),freshnessReceipt);
 assert.match(fs.readFileSync('scripts/owner_auto_forecast_ui.py','utf8'),
  /id="autoSnapshotAge"/);
 assert.equal(a.get('autoRun').disabled,false);
 assert.equal(a.get('autoHistoryAudit').disabled,false);
 assert.match(a.get('autoTenStatus').textContent,/最大33点.*展開17・騎手厩舎10・ローテ1.*総合100点の採点は未完成/);
 const scoreCard=a.get('autoRaces').children[0].children[0];
 const scorePanel=scoreCard.children.find(x=>x.className==='ten-horse');
 // Ten-factor horse details render beneath the synthetic race card.
 const allScored=[];
 function scanScored(node){
  if(node.className==='ten-horse')allScored.push(node);
  for(const child of node.children||[])scanScored(child);
 }
 scanScored(scoreCard);
 assert.ok(allScored.length>=1,'provisional numeric score must render for the owner');
 assert.match(allScored[0].children[0].textContent,/暫定 33\/33点.*総合 未評価/);
 assert.match(allScored[0].children[2].textContent,/調教 30\/30点.*近走 3\/3点/);
 const firstCard=a.get('autoRaces').children[0].children[0];
 assert.match(firstCard.children[0].textContent,/1着候補 1・2番/);
 assert.equal(firstCard.children[2].className,'formation',
  'newest eligible trifecta is visible before horse-by-horse analysis');
 assert.equal(firstCard.children.filter(x=>x.className==='formation').length,1);
 const topHorsePanel=firstCard.children.find(x=>x.className==='horse-research');
 assert.ok(topHorsePanel);
 assert.equal(topHorsePanel.tag,'details');
 assert.equal(topHorsePanel.open,undefined);
 assert.match(topHorsePanel.children[0].textContent,/馬ごとの調教・近走の仮評価を見る（7頭）/);
 assert.match(topHorsePanel.children[1].textContent,/調教30：近走3での仮順位/);
 const beforeHorsePanel=a.requests.length,originalTickets=a.storage.get(STORAGE);
 topHorsePanel.open=true;
 assert.equal(a.requests.length,beforeHorsePanel);
 assert.equal(a.storage.get(STORAGE),originalTickets);
 const firstFormation=firstCard.children.find(x=>x.className==='formation');
 assert.ok(firstFormation,'verified 3連単 has a prominent formation card');
 const ticketBreakdown=firstFormation.children.at(-1);
 assert.equal(ticketBreakdown.tag,'details');
 assert.equal(ticketBreakdown.open,undefined,'40 combinations start collapsed');
 assert.match(ticketBreakdown.children[0].textContent,/全40点の組合せを見る/);
 assert.equal(ticketBreakdown.children[1].className,'ticket-list');
 assert.match(ticketBreakdown.children[1].textContent,/1→2→3/);
 assert.match(a.get('autoDraftShortcut').textContent,/買い目あり 1Rだけ見る（東京 1R）/);
 const beforeShortcuts=a.requests.length,receiptAtShortcut=a.storage.get(STORAGE);
 a.get('autoDraftShortcut').onclick();
 assert.equal(a.requests.length,beforeShortcuts);
 assert.equal(a.storage.get(STORAGE),receiptAtShortcut);
 assert.match(a.get('autoViewingStatus').textContent,/選択中：東京 1R/);
 assert.equal(a.get('autoRaces').children[0].children.length,1);
 assert.equal(a.get('autoRaces').children[0].children[0].open,true,
  'single-draft shortcut opens the existing horse-number formation');
 assert.match(a.get('autoJraCrosscheck').textContent,/独立照合 0R（未実施）/);
 assert.match(a.get('autoJraCrosscheck').textContent,/JRDBの開催場 1場（東京）/);
 assert.match(a.get('autoJraCrosscheck').textContent,/リンク発見も馬番・取消・馬場・発走時刻の一致を証明しません/);
 // Public publishing times are only a clock-based guidance, with NO paid read.
 const guide=boot();
 await new Promise(r=>setImmediate(r));
 const guideRequests=guide.requests.length;
 guide.get('autoDay').value='2099-01-03'; // Saturday, fake now: Jan 1 (Thu morning JST).
 guide.get('autoDay').onchange();
 assert.match(guide.get('autoJraReleaseGuide').textContent,/2099-01-01 16時すぎ/);
 // JRA official FAQ: Friday 9am for the 2026 Nov 15 G1, not all races.
 const g1NoNetwork=boot({manualWeekday:false,
  initialClock:'2026-11-12T04:50:00Z'});
 const g1Before=g1NoNetwork.requests.length;
 g1NoNetwork.get('autoDay').value='2026-11-15';
 g1NoNetwork.get('autoDay').onchange();
 assert.match(g1NoNetwork.get('autoJraReleaseGuide').textContent,
  /エリザベス女王杯（GⅠ）.*2026-11-13 9時すぎが発表目安/);
 assert.match(g1NoNetwork.get('autoJraReleaseGuide').textContent,
  /その他のレースは通常10時すぎ/);
 assert.match(g1NoNetwork.get('autoJraReleaseGuide').textContent,
  /自動照合していません（0R）/);
 assert.match(g1NoNetwork.get('autoJraReleaseGuide').textContent,
  /前日発売を行う土日重賞も金曜日9時すぎが発表目安/);
 // Ordinary Sunday cards publish on the preceding Saturday; G1 is an exception.
 const usualSunday=boot({manualWeekday:false,
  initialClock:'2099-01-01T00:00:00Z'});
 usualSunday.get('autoDay').value='2099-01-04';
 usualSunday.advanceClock('2099-01-01T08:00:00Z'); // Thu 17:00 JST.
 usualSunday.get('autoDay').onchange();
 assert.match(usualSunday.get('autoJraReleaseGuide').textContent,
  /2099-01-03 10時すぎが通常目安/);
 assert.equal(g1NoNetwork.requests.length,g1Before,
  'official release guide must never fetch JRDB or claim verified JRA');
 assert.match(fs.readFileSync('scripts/owner_auto_forecast_ui.py','utf8'),
  /id="autoOfficialWebCard" href="https:\/\/www\.jra\.go\.jp\/keiba\/"/);
 g1NoNetwork.advanceClock('2026-11-13T00:16:00Z');
 g1NoNetwork.get('autoDay').onchange();
 assert.match(g1NoNetwork.get('autoJraReleaseGuide').textContent,
  /9時すぎの発表目安は経過（掲載・取消の確認は別）/);
 assert.match(g1NoNetwork.get('autoJraReleaseGuide').textContent,
  /馬番付きは 2026-11-14 10時すぎが通常目安/);
 const regularSaturday=boot({manualWeekday:false,
  initialClock:'2026-11-12T04:50:00Z'});
 regularSaturday.get('autoDay').value='2026-11-14';
 regularSaturday.advanceClock('2026-11-12T08:00:00Z'); // Thu 17:00 JST.
 regularSaturday.get('autoDay').onchange();
 assert.doesNotMatch(regularSaturday.get('autoJraReleaseGuide').textContent,
  /エリザベス女王杯/);
 assert.match(regularSaturday.get('autoJraReleaseGuide').textContent,
  /2026-11-13 10時すぎが通常目安/);
 assert.match(regularSaturday.get('autoJraReleaseGuide').textContent,
  /前日発売を行う土日重賞も金曜日9時すぎが発表目安/);
 assert.doesNotMatch(usualSunday.get('autoJraReleaseGuide').textContent,
  /前日発売を行う土日重賞/);
 assert.match(guide.get('autoJraCrosscheck').textContent,/JRDBの開催場 0場/);
 assert.equal(guide.requests.length,guideRequests);
 guide.advanceClock('2099-01-02T06:00:00Z');
 guide.get('autoDay').onchange();
 assert.match(guide.get('autoJraReleaseGuide').textContent,/通常公開目安は経過/);
 assert.equal(guide.requests.length,guideRequests);
 guide.get('autoDay').value='2099-01-05'; // weekday rule is explicitly unknown
 guide.get('autoDay').onchange();
 assert.match(guide.get('autoJraReleaseGuide').textContent,/平日・変則開催/);
 guide.get('autoDay').value='2099-01-32';
 guide.get('autoDay').onchange();
 assert.match(guide.get('autoJraReleaseGuide').textContent,/開催日が不正/);
 // Date shortcuts are local UI only, never an extra paid query.
 const weekend=boot();
 await new Promise(r=>setImmediate(r));
 const beforeWeekendCalls=weekend.requests.length;
 const preservedWeekend=weekend.storage.get(STORAGE);
 weekend.get('autoSaturday').onclick();
 assert.equal(weekend.get('autoDay').value,'2099-01-03');
 assert.equal(weekend.requests.length,beforeWeekendCalls);
 assert.match(weekend.get('autoStatus').textContent,
  /2099-01-03を選択しました.*追加照会はまだ/);
 assert.match(weekend.get('autoReadProof').textContent,/まだ照会していません/);
 assert.equal(weekend.get('autoDraftShortcut').textContent,'買い目あり：未取得');
 assert.equal(weekend.get('autoDraftShortcut').onclick,null);
 assert.match(weekend.get('autoJraReleaseGuide').textContent,/2099-01-01 16時すぎ/);
 weekend.get('autoSunday').onclick();
 assert.equal(weekend.get('autoDay').value,'2099-01-04');
 assert.match(weekend.get('autoSelectedDayLabel').textContent,/2099-01-04（日）/);
 weekend.get('autoDay').value='2099-01-10';weekend.get('autoDay').onchange();
 assert.equal(weekend.get('autoSaturdayQuick').dataset.selected,'false');
 assert.equal(weekend.get('autoSundayQuick').dataset.selected,'false');
 assert.match(weekend.get('autoSelectedDayLabel').textContent,/2099-01-10（土）/);
 assert.equal(weekend.requests.length,beforeWeekendCalls);
 assert.equal(weekend.storage.get(STORAGE),preservedWeekend);
 assert.equal(weekend.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 assert.match(weekend.get('autoJraCrosscheck').textContent,/JRDBの開催場 0場/);
 // The official JRA schedule has an exceptional three-day race
 // programme on 2026-11-21/22/23. Only the CONFIRMED Monday can appear:
 // normal Mondays must not cost an accidental JRDB lookup.
 const mondayEarly=boot({manualWeekday:false,
  initialClock:'2026-11-17T00:00:00Z'}); // Tuesday 09:00 JST
 await new Promise(r=>setImmediate(r));
 assert.equal(mondayEarly.get('autoMondayQuick').hidden,false);
 assert.equal(mondayEarly.get('autoMondayQuick').disabled,false);
 assert.equal(mondayEarly.get('autoMonday').hidden,false);
 const mondayEarlyReads=mondayEarly.requests.length;
 const mondayEarlyStored=mondayEarly.storage.get(STORAGE);
 await mondayEarly.get('autoMondayQuick').onclick();
 assert.equal(mondayEarly.requests.length,mondayEarlyReads,
  'the Monday shortcut never reads paid JRDB before Friday');
 assert.match(mondayEarly.get('autoStatus').textContent,/金曜以降/);
 mondayEarly.get('autoMonday').onclick();
 assert.equal(mondayEarly.get('autoDay').value,'2026-11-23');
 assert.equal(mondayEarly.get('autoMondayQuick').dataset.selected,'true');
 assert.equal(mondayEarly.requests.length,mondayEarlyReads,
  'date-only Monday never calls the paid provider');
 assert.equal(mondayEarly.storage.get(STORAGE),mondayEarlyStored);
 const mondayFriday=boot({manualWeekday:false,
  initialClock:'2026-11-20T00:00:00Z'}); // Friday 09:00 JST
 await new Promise(r=>setImmediate(r));
 const mondayFriReads=mondayFriday.requests.length;
 await mondayFriday.get('autoMondayQuick').onclick();
 assert.equal(mondayFriday.get('autoDay').value,'2026-11-23');
 assert.equal(mondayFriday.requests.length,mondayFriReads+1);
 assert.equal(mondayFriday.requests.at(-1).url,
  '/api/jrdb/owner-auto-draft?date=20261123');
 assert.equal(mondayFriday.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 assert.equal(mondayFriday.get('autoMondayQuick').disabled,false);
 // Tuesday Nov 24 now sees the officially confirmed Nov 30 Tokyo
 // reorganisation. A date-only shortcut stays free; the billed one-tap
 // remains gated until the prescribed pre-meeting window.
 const mondayReorg=boot({manualWeekday:false,
  initialClock:'2026-11-24T00:00:00Z'});
 await new Promise(r=>setImmediate(r));
 assert.equal(mondayReorg.get('autoMondayQuick').hidden,false);
 assert.equal(mondayReorg.get('autoMondayQuick').disabled,false);
 assert.equal(mondayReorg.get('autoMonday').hidden,false);
 const reorgReads=mondayReorg.requests.length;
 await mondayReorg.get('autoMondayQuick').onclick();
 assert.equal(mondayReorg.requests.length,reorgReads,
  'Nov 30 cannot trigger paid read on Nov 24');
 mondayReorg.get('autoMonday').onclick();
 assert.equal(mondayReorg.get('autoDay').value,'2026-11-30');
 assert.equal(mondayReorg.requests.length,reorgReads);
 assert.equal(mondayReorg.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // Once Nov 30 has passed, an ordinary Monday is NOT inferred.
 const noMonday=boot({manualWeekday:false,
  initialClock:'2026-12-01T00:00:00Z'});
 await new Promise(r=>setImmediate(r));
 assert.equal(noMonday.get('autoMondayQuick').hidden,true);
 assert.equal(noMonday.get('autoMondayQuick').disabled,true);
 assert.equal(noMonday.get('autoMonday').hidden,true);
 const noMondayReads=noMonday.requests.length;
 await noMonday.get('autoMondayQuick').onclick();
 noMonday.get('autoMonday').onclick();
 assert.equal(noMonday.requests.length,noMondayReads);
 assert.match(noMonday.get('autoStatus').textContent,/JRA開催は未確認/);
 // One-tap Saturday: NO fetch before Thursday, ONE guarded JRDB
 // request when eligible, and no mutation of previously signed tickets.
 const early=boot();
 await new Promise(r=>setImmediate(r));
 early.advanceClock('2098-12-31T10:00:00Z'); // Wednesday 19:00 JST
 const earlyBefore=early.requests.length,earlySaved=early.storage.get(STORAGE);
 await early.get('autoSaturdayQuick').onclick();
 assert.equal(early.requests.length,earlyBefore);
 assert.match(early.get('autoStatus').textContent,/木曜以降/);
 assert.equal(early.storage.get(STORAGE),earlySaved);
 const quick=boot();
 await new Promise(r=>setImmediate(r));
 const quickSaved=quick.storage.get(STORAGE),quickBefore=quick.requests.length;
 let unsuccessfulScrolls=0;
 quick.get('forecastRacesSection').scrollIntoView=()=>unsuccessfulScrolls++;
 await quick.get('autoSaturdayQuick').onclick();
 assert.equal(quick.get('autoDay').value,'2099-01-03');
 assert.equal(quick.requests.length,quickBefore+1,
  'quick Saturday makes one draft API request, not setup + probe + draft');
 assert.equal(quick.requests.at(-1).url,
  '/api/jrdb/owner-auto-draft?date=20990103');
 assert.equal(quick.requests.at(-1).options.credentials,'same-origin');
 assert.equal(quick.storage.get(STORAGE),quickSaved,
  'mismatched synthetic provider day must not corrupt first-write receipts');
 assert.equal(quick.get('autoSaturdayQuick').disabled,false);
 assert.equal(quick.get('autoRun').disabled,false);
 assert.equal(unsuccessfulScrolls,0,'wrong-day provider response never scrolls to an old race');
 assert.equal(quick.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // For a correctly dated Saturday response, one tap both loads and
 // first-writes its own signed prestart draft. Repeated one-tap presses
 // reuse the verified in-memory result without another paid API request.
 const successQuick=boot();
 await new Promise(r=>setImmediate(r));
 const saturdayRaw=JSON.parse(JSON.stringify(resultWith('f'.repeat(64)))
  .replaceAll('20990101','20990103')
  .replaceAll('2099-01-01','2099-01-03'));
 successQuick.setServerRaw(saturdayRaw);
 let oneTapScrolls=0;
 successQuick.get('forecastRacesSection').scrollIntoView=(opts)=>{
  assert.equal(opts.block,'start');oneTapScrolls++;
 };
 const beforeSuccess=successQuick.requests.length;
 await successQuick.get('autoSaturdayQuick').onclick();
 assert.equal(oneTapScrolls,1,
  'manual Saturday 1-tap takes iPhone straight to checked race list');
 assert.equal(successQuick.get('autoDay').value,'2099-01-03');
 assert.equal(successQuick.get('autoRacePick').value,'東京|1');
 assert.match(successQuick.get('autoViewingStatus').textContent,
  /選択中：東京 1R/,
  'with one safe draft, Saturday 1-tap must open the actionable 1R card');
 assert.equal(successQuick.requests.length,beforeSuccess+1);
 assert.match(successQuick.get('autoStatus').textContent,
  /発走前の研究用暫定案 1Rを確認/);
 const saturdayStored=JSON.parse(successQuick.storage.get(STORAGE));
 assert.equal(saturdayStored.length,2);
 assert.equal(saturdayStored.filter(x=>x.snapshot.date==='2099-01-03').length,1);
 assert.equal(saturdayStored.filter(x=>x.snapshot.date==='2099-01-01').length,1);
 const firstWrite=successQuick.storage.get(STORAGE);
 await successQuick.get('autoSaturdayQuick').onclick();
 assert.equal(successQuick.requests.length,beforeSuccess+1);
 assert.equal(successQuick.storage.get(STORAGE),firstWrite);
 assert.match(successQuick.get('autoStatus').textContent,
  /土曜データ取得済み.*追加のJRDB照会は0回/);
 assert.equal(oneTapScrolls,2,'cached one-tap reopens list without JRDB requests');
 assert.equal(successQuick.get('autoRacePick').value,'東京|1',
  'same-day verified in-memory result must reopen the focused 1R');
 // Cached Saturday data is still a historical prestart research record
 // after the clock reaches off-time. Even the top status must not falsely
 // advertise 1R as an active draft when one-tap reopens the local result.
 successQuick.advanceClock('2099-01-03T03:01:00Z'); // Saturday 12:01 JST
 const afterOffReads=successQuick.requests.length;
 await successQuick.get('autoSaturdayQuick').onclick();
 assert.equal(successQuick.requests.length,afterOffReads);
 assert.equal(oneTapScrolls,2,
  'post-off one-tap must not jump to a stale draft');
 assert.equal(successQuick.storage.get(STORAGE),firstWrite);
 assert.match(successQuick.get('autoSummary').textContent,/研究用自動案 0R/);
 assert.match(successQuick.get('autoMorningStatus').textContent,
  /発走前の研究用3連単下書き 0R/);
 assert.match(successQuick.get('autoOperationalNext').textContent,
  /発走時刻経過・新案0R/);
 assert.equal(successQuick.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // One-tap response can legitimately contain zero JRDB programme races
 // before the weekly feed. Repeat taps MUST NOT silently make a second
 // potentially billed provider lookup, even for 0R, while the explicit
 // reanalysis button remains available for when the real feed updates.
 const zeroQuick=boot();
 await new Promise(r=>setImmediate(r));
 const saturdayZero=structuredClone(saturdayRaw);
 saturdayZero.sourceReadCount=1;
 saturdayZero.races=[];saturdayZero.raceCount=0;
 saturdayZero.draftCount=0;saturdayZero.holdCount=0;
 saturdayZero.holdReasons={};saturdayZero.researchReceipts=[];
 saturdayZero.researchReceiptCount=0;
 saturdayZero.tenFactorPreview.races=[];
 saturdayZero.tenFactorPreview.raceCount=0;
 saturdayZero.raceContext.races=[];
 saturdayZero.raceContext.raceCount=0;
 saturdayZero.raceContext.courseInfoPresentCount=0;
 saturdayZero.raceContext.goingAvailableCount=0;
 saturdayZero.raceContext.conditionProviderReadCount=0;
 saturdayZero.raceContext.conditionProviderFetchStatus='unavailable';
 withSourcePassport(saturdayZero);
 zeroQuick.setServerRaw(saturdayZero);
 const zeroBefore=zeroQuick.requests.length;
 const zeroStored=zeroQuick.storage.get(STORAGE);
 await zeroQuick.get('autoSaturdayQuick').onclick();
 assert.equal(zeroQuick.get('autoDay').value,'2099-01-03');
 assert.equal(zeroQuick.requests.length,zeroBefore+1);
 assert.match(zeroQuick.get('autoStatus').textContent,
  /番組0R・予想未作成/);
 assert.equal(zeroQuick.storage.get(STORAGE),zeroStored);
 await zeroQuick.get('autoSaturdayQuick').onclick();
 assert.equal(zeroQuick.requests.length,zeroBefore+1,
  'a repeated 0R one-tap must not re-query a possibly paid API');
 assert.match(zeroQuick.get('autoStatus').textContent,
  /土曜番組0R・取得済み.*追加のJRDB照会は0回/);
 assert.match(zeroQuick.get('autoStatus').textContent,
  /全場・全Rを再分析する/);
 assert.equal(zeroQuick.storage.get(STORAGE),zeroStored);
 // Successful nonempty owner research is kept only as the original
 // sealed, prestart iPhone receipts. Reopening the UI in 20 minutes is a
 // local history view, not a new forecast and not a new paid /tra read.
 const fixedMarkerKey='keiba-nine-owner-recent-fixed-day-read-v1';
 const saturdayOpened=boot({manualWeekday:false,
  initialClock:'2099-01-02T15:00:00Z',initialServerRaw:saturdayRaw});
 await new Promise(r=>setImmediate(r));
 assert.equal(saturdayOpened.requests.length,1);
 const firstSatReceipts=saturdayOpened.storage.get(STORAGE);
 assert.equal(JSON.parse(firstSatReceipts).length,1);
 const fixedMarker=JSON.parse(saturdayOpened.storage.get(fixedMarkerKey));
 assert.deepEqual(Object.keys(fixedMarker).sort(),['at','day','fixedCount']);
 assert.equal(fixedMarker.day,'20990103');
 assert.equal(fixedMarker.fixedCount,1);
 assert.equal(typeof fixedMarker.at,'number');
 assert.equal(saturdayOpened.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 assert.equal(saturdayOpened.get('autoFixedQuickRaces').children.length,1);
 assert.equal(saturdayOpened.get('autoFixedQuickPanel').open,false,
  'newly available forecasts take priority over saved history cards');
 const saturdayReturn=boot({manualWeekday:false,
  initialClock:'2099-01-02T15:08:00Z',
  initialServerRaw:saturdayRaw,seedStorage:saturdayOpened.storage});
 await new Promise(r=>setImmediate(r));
 assert.equal(saturdayReturn.requests.length,0,
  'return within 20min must reuse fixed tickets without paid provider read');
 assert.equal(saturdayReturn.storage.get(STORAGE),firstSatReceipts);
 assert.equal(saturdayReturn.get('autoRaces').children.length,0,
  'local receipt view must never imply a freshly generated score/ranking');
 assert.equal(saturdayReturn.get('autoHistory').children.length,1);
 // The owner actually sees the 1/2/3-place horses on reopening,
 // rather than a blank main race page and a hidden history at the bottom.
 const fixedPanel=saturdayReturn.get('autoFixedQuickPanel');
 const cards=saturdayReturn.get('autoFixedQuickRaces').children;
 assert.equal(fixedPanel.open,true);
 assert.equal(cards.length,1);
 assert.match(saturdayReturn.get('autoFixedQuickTitle').textContent,/固定：1R/);
 assert.match(saturdayReturn.get('autoFixedQuickStatus').textContent,/署名は未検証.*実購入なし/);
 assert.match(cards[0].children[0].textContent,/東京 1R.*3連単 40点/);
 assert.match(cards[0].children[1].textContent,/1着に含む：1番・2番/);
 assert.match(cards[0].children[2].textContent,/2着に含む/);
 assert.match(cards[0].children[3].textContent,/3着に含む/);
 assert.match(cards[0].children[4].children[0].textContent,/固定した 40点/);
 assert.match(cards[0].children[4].children[1].textContent,/1→2→3/);
 assert.equal(saturdayReturn.get('autoRaces').children.length,0,
  'history card is isolated from fresh automatic forecasts');
 assert.match(saturdayReturn.get('autoSummary').textContent,/新規未取得｜端末内の発走前固定 1R/);
 assert.match(saturdayReturn.get('autoStatus').textContent,
  /固定履歴を表示.*自動JRDB再照会0回.*未検証/);
 assert.equal(saturdayReturn.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // Explicit refresh stays possible and never replaces the original ticket.
 await saturdayReturn.get('autoRun').onclick();
 assert.equal(saturdayReturn.requests.length,1);
 assert.equal(saturdayReturn.storage.get(STORAGE),firstSatReceipts);
 assert.equal(saturdayReturn.get('autoRaces').children.length,1);
 // The one-tap Saturday button shares the same guard across navigations.
 const saturdayQuickFromFixed=boot({manualWeekday:false,
  initialClock:'2099-01-02T15:08:00Z',
  initialServerRaw:saturdayRaw,seedStorage:saturdayOpened.storage});
 await new Promise(r=>setImmediate(r));
 assert.equal(saturdayQuickFromFixed.requests.length,0);
 await saturdayQuickFromFixed.get('autoSaturdayQuick').onclick();
 assert.equal(saturdayQuickFromFixed.requests.length,0);
 assert.equal(saturdayQuickFromFixed.get('autoDay').value,'2099-01-03');
 assert.match(saturdayQuickFromFixed.get('autoStatus').textContent,
  /土曜・固定履歴を表示.*再照会0回/);
 assert.equal(saturdayQuickFromFixed.storage.get(STORAGE),firstSatReceipts);
 assert.equal(saturdayQuickFromFixed.get('autoFixedQuickRaces').children.length,1);
 // The date switch must never leave another day's stored picks visible.
 saturdayQuickFromFixed.get('autoDay').value='2099-01-04';
 saturdayQuickFromFixed.get('autoDay').onchange();
 assert.equal(saturdayQuickFromFixed.get('autoFixedQuickRaces').children.length,0);
 assert.equal(saturdayQuickFromFixed.get('autoFixedQuickPanel').open,false);
 assert.equal(saturdayQuickFromFixed.storage.get(STORAGE),firstSatReceipts);
 // An invalid cross-day ledger must never be replayed as a valid pick.
 const corruptedSeed=new Map(saturdayOpened.storage);
 const corruptedItems=JSON.parse(corruptedSeed.get(STORAGE));
 corruptedItems.push({...corruptedItems[0],snapshot:{
  ...corruptedItems[0].snapshot,date:'2099-01-04',
  trifectaTickets:[[1,1,2]]}});
 corruptedSeed.set(STORAGE,JSON.stringify(corruptedItems));
 const corruptFixed=boot({manualWeekday:false,
  initialClock:'2099-01-02T15:08:00Z',initialServerRaw:saturdayRaw,
  seedStorage:corruptedSeed});
 await new Promise(r=>setImmediate(r));
 assert.equal(corruptFixed.get('autoFixedQuickRaces').children.length,0);
 assert.match(corruptFixed.get('autoFixedQuickStatus').textContent,/不整合/);
 assert.equal(corruptFixed.storage.get(STORAGE),JSON.stringify(corruptedItems));
 assert.equal(corruptFixed.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // Expired or invalid markers must never suppress fresh day retrieval.
 const staleSat=boot({manualWeekday:false,
  initialClock:'2099-01-02T15:21:00Z',
  initialServerRaw:saturdayRaw,seedStorage:saturdayOpened.storage});
 await new Promise(r=>setImmediate(r));
 assert.equal(staleSat.requests.length,1);
 for(const tampered of [
  '{"day":"20990104","at":'+fixedMarker.at+',"fixedCount":1}',
  '{"day":"20990103","at":0,"fixedCount":1}',
  '{"day":"20990103","at":'+(fixedMarker.at+3600000)+',"fixedCount":1}',
  '{"day":"20990103","at":'+fixedMarker.at+',"fixedCount":36}',
  '{"day":"20990103","at":'+fixedMarker.at+',"fixedCount":1,"extra":true}',
  '{"day":"20990103","at":"invalid","fixedCount":1}',
  '{"day":"20990103","at":',
 ]){
  const seed=new Map(saturdayOpened.storage);
  seed.set(fixedMarkerKey,tampered);
  const fresh=boot({manualWeekday:false,
   initialClock:'2099-01-02T15:01:00Z',
   initialServerRaw:saturdayRaw,seedStorage:seed});
  await new Promise(r=>setImmediate(r));
  assert.equal(fresh.requests.length,1,'untrusted marker must never block a read');
 }
 const missingLocked=new Map(saturdayOpened.storage);
 missingLocked.delete(STORAGE);
 const noReceipt=boot({manualWeekday:false,
  initialClock:'2099-01-02T15:01:00Z',
  initialServerRaw:saturdayRaw,seedStorage:missingLocked});
 await new Promise(r=>setImmediate(r));
 assert.equal(noReceipt.requests.length,1,
  'a marker without actual prestart sealed receipts is not sufficient');
 // The owner can inspect all available evidence and per-venue readiness
 // without calling another (possibly paid) provider endpoint.
 const acceptanceReads=saturdayOpened.requests.length;
 await saturdayOpened.get('autoAcceptanceCheck').onclick();
 const acceptance=saturdayOpened.get('autoAcceptanceReport').textContent;
 assert.equal(saturdayOpened.requests.length,acceptanceReads);
 assert.match(acceptance,/JRDB番組：1R/);
 assert.match(acceptance,/東京：番組1\/12R／下書き1R／見送り0R/);
 assert.match(acceptance,/端末の発走前固定研究記録：1R/);
 assert.match(acceptance,/研究用3連単下書き：1R／見送り：0R／署名付き記録の受信：1R/);
 assert.match(acceptance,/正式10項目.*未完成/);
 assert.match(acceptance,/JRA公式.*独立照合：未完成/);
 assert.match(acceptance,/JRDB追加照会0回・買い目変更0件/);
 assert.doesNotMatch(acceptance,/[0-9a-f]{64}/);
 assert.doesNotMatch(acceptance,/PRIVATE-|horse_id|API_KEY|racekey/);
 const cachedOnly=boot({manualWeekday:false,
  initialClock:'2099-01-02T15:08:00Z',
  initialServerRaw:saturdayRaw,seedStorage:saturdayOpened.storage});
 await new Promise(r=>setImmediate(r));
 const cachedReads=cachedOnly.requests.length;
 assert.equal(cachedReads,0);
 await cachedOnly.get('autoAcceptanceCheck').onclick();
 const cachedAcceptance=cachedOnly.get('autoAcceptanceReport').textContent;
 assert.equal(cachedOnly.requests.length,cachedReads);
 assert.match(cachedAcceptance,/端末の発走前固定研究記録：1R/);
 assert.match(cachedAcceptance,/今回のJRDB取得：未実施/);
 assert.doesNotMatch(cachedAcceptance,/JRDB番組：1R/);
 // Three venues can be counted from 36 validated synthetic programme
 // slots without inventing the JRA's actual official race schedule.
 const saturday36=JSON.parse(JSON.stringify(full36RaceDraft())
  .replaceAll('20990101','20990103')
  .replaceAll('2099-01-01','2099-01-03'));
 const fullDayBoot=boot({manualWeekday:false,
  initialClock:'2099-01-02T15:00:00Z',initialServerRaw:saturday36});
 await new Promise(r=>setImmediate(r));
 const before36=fullDayBoot.requests.length;
 await fullDayBoot.get('autoAcceptanceCheck').onclick();
 const fullDayText=fullDayBoot.get('autoAcceptanceReport').textContent;
 assert.equal(fullDayBoot.requests.length,before36);
 assert.match(fullDayText,/JRDB番組：36R/);
 assert.match(fullDayText,/東京：番組12\/12R/);
 assert.match(fullDayText,/京都：番組12\/12R/);
 assert.match(fullDayText,/福島：番組12\/12R/);
 assert.match(fullDayText,/研究用3連単下書き：1R／見送り：35R/);
 assert.doesNotMatch(fullDayText,/[\d]{1,2}→[\d]{1,2}→[\d]{1,2}/);
 // Per-runner source completeness can be rendered with NO additional
 // paid call. These flags are source-column presence, never S/A/B/C.
 const annotated=resultWith('a'.repeat(64));
 const fieldKeys=['pedigree','draw_weight','jockey_stable','rotation','past_corner'];
 annotated.runnerSourceEvidence={
  version:'owner-runner-source-hints-1',raceCount:1,observedRaceCount:1,
  unavailableRaceCount:0,factorFields:fieldKeys,
  verifiedNewFactorCount:0,officialJraVerified:false,
  overallPredictionReady:false,bettingReady:false,
  researchOnly:true,privateOwnerOnly:true,newProviderRequests:0,
  rawSourceRowsIncluded:false,
  races:[{track:'東京',race:1,status:'observed',
   runners:annotated.races[0].runners.map(h=>({
    number:h.number,verifiedFactorCount:0,
    observed:{pedigree:h.number===1,draw_weight:true,
     jockey_stable:false,rotation:true,past_corner:false}
   }))}]
 };
 // A foreground iPhone screen must stop showing a fresh formation at
 // the provisional off without waiting for a tap or making another paid read.
 // The timer only updates the rendered DOM; signed history is immutable.
 const autoExpiry=boot({simulateTimers:true});
 await new Promise(r=>setImmediate(r));
 assert.equal(autoExpiry.timerCount(),1);
 assert.equal(autoExpiry.get('autoRaces').children[0].children[0].children
   .filter(x=>x.className==='formation').length,1);
 const timerWrites=autoExpiry.storage.get(STORAGE);
 const timerRequests=autoExpiry.requests.length;
 autoExpiry.advanceClock('2099-01-01T03:00:01Z'); // 12:00:01 JST, at/after off.
 autoExpiry.fireTimer();
 assert.equal(autoExpiry.requests.length,timerRequests,
   'scheduled expiry must not make a JRDB or other network request');
 assert.equal(autoExpiry.storage.get(STORAGE),timerWrites,
   'scheduled expiry must not change the first signed receipt');
 assert.equal(autoExpiry.timerCount(),0);
 assert.equal(autoExpiry.get('autoRaces').children[0].children[0].children
   .filter(x=>x.className==='formation').length,0);
 assert.match(autoExpiry.get('autoMorningStatus').textContent,
   /発走前の研究用3連単下書き 0R/);
 assert.match(autoExpiry.get('autoStatus').textContent,/自動で非表示/);
 assert.equal(autoExpiry.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // A date switch cancels the scheduled callback so it cannot bring back
 // an old date or its prestart pick after the user has changed meetings.
 const cancelExpiry=boot({simulateTimers:true});
 await new Promise(r=>setImmediate(r));
 assert.equal(cancelExpiry.timerCount(),1);
 const cancelWrites=cancelExpiry.storage.get(STORAGE);
 cancelExpiry.get('autoDay').value='2099-01-03';
 cancelExpiry.get('autoDay').onchange();
 assert.equal(cancelExpiry.timerCount(),0);
 assert.equal(cancelExpiry.fireTimer(),false);
 assert.equal(cancelExpiry.get('autoRaces').children.length,0);
 assert.equal(cancelExpiry.storage.get(STORAGE),cancelWrites);
 assert.equal(cancelExpiry.requests.length,1);
 // Public JRA URL candidates are one explicit owner gesture only.
 // Comparing time/course never writes receipts or changes owner wagers.
 const cardView=boot();
 await new Promise(r=>setImmediate(r));
 const cardButton=cardView.get('autoOfficialCardCheck');
 const cardBefore=cardView.requests.length;
 await cardButton.onclick(); // No selected R: never fetch.
 assert.equal(cardView.requests.length,cardBefore);
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/先に開催日の予想から1Rを選び/);
 const cardSelect=cardView.get('autoRacePick');
 cardSelect.value='東京|1';cardSelect.onchange();
 cardView.get('autoOfficialCardUrl').value=
  'https://sp.jra.jp/JRADB/accessD.html?CNAME=sw01ddd0108209901010120990101%2F91';
 const frozenCard=cardView.storage.get(STORAGE);
 await cardButton.onclick();
 assert.equal(cardView.requests.length,cardBefore+1);
 assert.match(cardView.requests.at(-1).url,/^\/api\/jra\/prestart-card-candidate\?/);
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/発走時刻候補は一致/);
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/距離候補は一致/);
  assert.match(cardView.get('autoOfficialCardStatus').textContent,/芝・ダート等候補は一致/);
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/馬場状態候補は一致（正式照合ではない）/);
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/取消の有無は未確認/);
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/馬番候補は未確認（照合保留）/);
 cardView.setOfficialCardNumbers([1,2,3,4,5,6,7]);
 await cardButton.onclick();
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/馬番候補は一致（正式出走確定ではない）/);
 cardView.setOfficialCardNumbers([1,2,3,4,5,6,8]);
 await cardButton.onclick();
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/【馬番差異】/);
 cardView.setOfficialCardNumbers([1,1,2]);
 await cardButton.onclick();
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/候補を照合できませんでした/);
 cardView.setOfficialCardNumbers(null);
 await cardButton.onclick(); // Restore a valid read-only result after malformed-candidate test.
 assert.equal(cardView.storage.get(STORAGE),frozenCard);
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/出走馬・取消・馬場・公式データの真正性と最新性は未照合/);
 cardView.setOfficialCardCancellationCue(true);
 await cardButton.onclick();
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/【取消注意】/);
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/必ず公式サイトで出走馬を再確認/);
 assert.equal(cardView.storage.get(STORAGE),frozenCard);
 cardView.setOfficialCardCancellationCue(false);
 await cardButton.onclick();
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/候補を照合できませんでした/);
 cardView.setOfficialCardCancellationCue(null);
 cardView.setOfficialCardGoing('稍重');
 await cardButton.onclick();
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/馬場状態候補に差あり（要確認）/);
 cardView.setOfficialCardGoing(null);
 await cardButton.onclick();
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/馬場状態候補は未確認（照合保留）/);
 cardView.setOfficialCardGoing('不正');
 await cardButton.onclick();
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/候補を照合できませんでした/);
 cardView.setOfficialCardGoing('重');
 assert.equal(cardView.storage.get(STORAGE),frozenCard);
 cardView.setOfficialCardOffTime('13:00');
 await cardButton.onclick();
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/発走時刻候補に差あり/);
 assert.equal(cardView.storage.get(STORAGE),frozenCard);
 assert.equal(cardView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 cardView.get('autoDay').value='2099-01-02';
 cardView.get('autoDay').onchange();
 assert.match(cardView.get('autoOfficialCardStatus').textContent,/開催日を変更しました.*未確認/);
 assert.equal(cardView.storage.get(STORAGE),frozenCard);
 // One opt-in, free public JRA *advance* calendar checks all 24
 // scheduled positions against the already-loaded JRDB snapshot. This
 // does NOT fetch paid data, sign tickets, or mark an official racecard.
 const calendar=boot();
 await new Promise(r=>setImmediate(r));
 const calendarBtn=calendar.get('autoAdvanceCompare');
 const calendarStored=calendar.storage.get(STORAGE);
 const advanceRaceHeading=()=>{
  let heading='';
  const walk=node=>{
   if(!node)return;
   if(node.tag==='summary'&&/^東京 1R /.test(node.textContent))
    heading=node.textContent;
   for(const child of node.children||[])walk(child);
  };
  walk(calendar.get('autoRaces'));
  return heading;
 };
 const calendarStart=calendar.requests.length;
 await calendarBtn.onclick();
 assert.equal(calendar.requests.length,calendarStart+1);
 assert.match(calendar.requests.at(-1).url,/^\/api\/jra\/advance-programme\?/);
 assert.match(calendar.get('autoAdvanceStatus').textContent,/JRA事前番組 24R/);
 assert.match(calendar.get('autoAdvanceStatus').textContent,/予定と一致 3項目/);
 assert.match(calendar.get('autoAdvanceStatus').textContent,/差異 0項目/);
 assert.match(calendar.get('autoAdvanceStatus').textContent,/番組不一致 23R/);
 assert.match(calendar.get('autoAdvanceStatus').textContent,/未比較 69項目/);
 assert.equal(calendar.get('autoAdvanceDifferences').children.length,23);
 assert.match(calendar.get('autoAdvanceDifferences').children[0].textContent,
  /東京 2R.*JRDB受信番組にないレース/);
 assert.equal(calendar.get('autoAdvanceDirect').href,
  'https://www.jra.go.jp/keiba/'); // Synthetic year 2099 intentionally unsupported.
 assert.equal(calendar.storage.get(STORAGE),calendarStored);
 assert.match(advanceRaceHeading(),/^東京 1R /);
 assert.doesNotMatch(advanceRaceHeading(),/JRA事前予定差異/,
  'matching advance schedule must not claim final JRA verification');
 calendar.setAdvanceCalendarDiff(true);
 await calendarBtn.onclick();
 assert.match(advanceRaceHeading(),/JRA事前予定差異・要確認/);
 assert.match(calendar.get('autoAdvanceStatus').textContent,/差異 1項目/);
 assert.ok(calendar.get('autoAdvanceDifferences').children.some(x=>
  /東京 1R.*発走時刻：JRDB 12:00／JRA予定 11:55/.test(x.textContent)));
 assert.equal(calendar.storage.get(STORAGE),calendarStored);
 calendar.setAdvanceCalendarCorrupt(true);
 await calendarBtn.onclick();
 assert.match(calendar.get('autoAdvanceStatus').textContent,/自動取得できませんでした/);
 assert.equal(calendar.get('autoAdvanceDifferences').children.length,0);
 assert.doesNotMatch(advanceRaceHeading(),/JRA事前予定差異/,
  'failed calendar refresh must clear an old race-level warning');
 calendar.get('autoDay').value='2099-01-02';
 calendar.get('autoDay').onchange();
 assert.match(calendar.get('autoAdvanceStatus').textContent,/未比較/);
 assert.equal(calendar.get('autoAdvanceDifferences').children.length,0);
 assert.equal(calendar.get('autoAdvanceDirect').href,'https://www.jra.go.jp/keiba/');
 assert.equal(calendar.storage.get(STORAGE),calendarStored);
 // One iPhone tap discovers a JRA official link and compares the
 // already-loaded JRDB time/course. Zero new paid /jrdb calls or writes.
 const discover=boot();
 await new Promise(r=>setImmediate(r));
 const discoverBtn=discover.get('autoOfficialCardDiscover');
 const discoveryBefore=discover.requests.length;
 await discoverBtn.onclick();
 assert.equal(discover.requests.length,discoveryBefore);
 assert.match(discover.get('autoOfficialCardLinkStatus').textContent,
  /先に開催日のレースを1R選んでください/);
 const target=discover.get('autoRacePick');
 target.value='東京|1';target.onchange();
 const frozen=discover.storage.get(STORAGE);
 await discoverBtn.onclick();
 assert.equal(discover.requests.length,discoveryBefore+2);
 assert.match(discover.requests.at(-2).url,
  /^\/api\/jra\/selected-race-card-link\?/);
 assert.match(discover.requests.at(-1).url,
  /^\/api\/jra\/prestart-card-candidate\?/);
 assert.match(discover.get('autoOfficialCardLinkStatus').textContent,
  /JRA公式サイト内の選択Rリンクを発見/);
 assert.match(discover.get('autoOfficialCardStatus').textContent,
  /発走時刻候補は一致/);
 assert.match(discover.get('autoOfficialCardResolved').href,
  /^https:\/\/app\.jra\.jp\/JRADB\/accessD\.html\?/);
 assert.equal(discover.get('autoOfficialCardUrl').value,
  discover.get('autoOfficialCardResolved').href);
 assert.equal(discover.storage.get(STORAGE),frozen);
 assert.equal(discover.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // Older JRA ddd-style official links must also pass the browser-side
 // identity check, without needing any new JRDB paid calls.
 discover.setOfficialLinkPrefix('sw01ddd01');
 const beforeVariant=discover.requests.length;
 await discoverBtn.onclick();
 assert.equal(discover.requests.length,beforeVariant+2);
 assert.match(discover.get('autoOfficialCardResolved').href,/sw01ddd01/);
 assert.match(discover.get('autoOfficialCardStatus').textContent,
  /発走時刻候補は一致/);
 assert.equal(discover.storage.get(STORAGE),frozen);
 discover.setOfficialLinkPrefix('sw01dde01');
 // An untrusted link must never open or trigger the candidate comparison.
 discover.setOfficialLinkCorrupt(true);
 const beforeCorrupt=discover.requests.length;
 await discoverBtn.onclick();
 assert.equal(discover.requests.length,beforeCorrupt+1);
 assert.match(discover.get('autoOfficialCardLinkStatus').textContent,
  /安全に特定できませんでした/);
 assert.equal(discover.get('autoOfficialCardResolved').href,
  'https://www.jra.go.jp/keiba/');
 assert.equal(discover.storage.get(STORAGE),frozen);
 // Changing day discards a previously discovered link.
 discover.get('autoDay').value='2099-01-02';
 discover.get('autoDay').onchange();
 assert.match(discover.get('autoOfficialCardLinkStatus').textContent,/未検索/);
 assert.equal(discover.get('autoOfficialCardUrl').value,'');
 assert.equal(discover.requests.length,beforeCorrupt+1);
 // Already-loaded private JRDB data: surface every prestart workout S/A
 // in a compact tap-to-open list without treating holds as bettable picks.
 const workoutDigest=boot();
 await new Promise(r=>setImmediate(r));
 const workoutRows=workoutDigest.get('autoWorkoutQuickRows').children;
 assert.equal(workoutRows.length,1);
 assert.match(workoutRows[0].textContent,/東京1R｜調教S 1・2番／A 3・4番/);
 const workoutJump=workoutDigest.get('autoWorkoutQuickOpen');
 assert.equal(workoutJump.disabled,false);
 assert.match(workoutJump.textContent,/参考 1R/);
 const beforeJumpReads=workoutDigest.requests.length;
 const beforeJumpStore=workoutDigest.storage.get(STORAGE);
 workoutJump.onclick();
 assert.equal(workoutDigest.get('autoResearchTools').open,true);
 assert.equal(workoutDigest.get('autoWorkoutQuickPanel').open,true);
 assert.equal(workoutDigest.requests.length,beforeJumpReads);
 assert.equal(workoutDigest.storage.get(STORAGE),beforeJumpStore);
 assert.match(workoutDigest.get('autoWorkoutQuickStatus').textContent,
  /発走予定時刻前の調教S\/A参考 1R/);
 const workoutRequests=workoutDigest.requests.length;
 const workoutStore=workoutDigest.storage.get(STORAGE);
 workoutRows[0].onclick();
 assert.equal(workoutDigest.get('autoRacePick').value,'東京|1');
 assert.equal(workoutDigest.requests.length,workoutRequests);
 assert.equal(workoutDigest.storage.get(STORAGE),workoutStore);
 assert.equal(workoutDigest.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // Stale still-open buttons fail closed when local provisional off passes.
 workoutDigest.get('autoRacePick').value='';
 workoutDigest.advanceClock('2099-01-01T04:00:00Z'); // JST 13:00
 workoutRows[0].onclick();
 assert.equal(workoutDigest.get('autoRacePick').value,'');
 assert.match(workoutDigest.get('autoWorkoutQuickStatus').textContent,
  /発走済みの研究案は再表示しません/);
 assert.equal(workoutDigest.requests.length,workoutRequests);
 workoutDigest.get('autoDay').value='2099-01-02';
 workoutDigest.get('autoDay').onchange();
 assert.equal(workoutDigest.get('autoWorkoutQuickRows').children.length,0);
 assert.match(workoutDigest.get('autoWorkoutQuickStatus').textContent,/未取得/);
 assert.equal(workoutDigest.get('autoWorkoutQuickOpen').disabled,true);
 assert.equal(workoutDigest.get('autoWorkoutQuickOpen').onclick,null);
 const evidenceView=boot({initialServerRaw:annotated});
 await new Promise(r=>setImmediate(r));
 assert.equal(evidenceView.requests.length,1);
 const evidenceCard=evidenceView.get('autoRaces').children[0].children[0];
 const evidencePanel=evidenceCard.children.find(x=>x.className==='horse-research');
 const firstTenDetail=evidencePanel.children.find(x=>x.className==='ten-horse');
 assert.ok(firstTenDetail);
 assert.match(firstTenDetail.children.map(x=>x.textContent).join('|'),
  /JRDB資料の有無：血統（父・母父） 資料あり／枠・負担重量 資料あり/);
 assert.match(firstTenDetail.children.map(x=>x.textContent).join('|'),
  /騎手・厩舎の名前 資料不足／前走からの間隔 資料あり／過去4角位置 資料不足/);
 assert.match(firstTenDetail.children.map(x=>x.textContent).join('|'),
  /資料ありは適性や能力の評価ではありません.*馬体重当日値は未確認/);
 const matrix=evidenceView.get('autoTenEvidenceMatrix').textContent;
 assert.match(matrix,/【10項目・100点｜実データ確認表】/);
 assert.equal(matrix.split('\n').filter(line=>line.includes('｜正式採点は未評価')).length,10);
 assert.match(matrix,/調教 30点｜調教の仮ランク 7\/7頭/);
 assert.match(matrix,/近走 3点｜近走の仮ランク 7\/7頭/);
 assert.match(matrix,/コース・距離 17点｜1\/1R/);
 assert.match(matrix,/展開・脚質 17点｜過去4角位置の記録 0\/7頭/);
 assert.match(matrix,/馬場 12点｜1\/1R/);
 assert.match(matrix,/血統 6点｜父・母父の記録 1\/7頭/);
 assert.match(matrix,/枠・斤量 3点｜枠・斤量の記録 7\/7頭/);
 assert.match(matrix,/騎手・厩舎 10点｜騎手・厩舎名の記録 0\/7頭/);
 assert.match(matrix,/ローテ 1点｜前走間隔の記録 7\/7頭/);
 assert.match(matrix,/馬体重 1点｜当日馬体重の実測値・前走比は未検証/);
 assert.match(matrix,/JRA公式の出走馬・取消・馬場・発走時刻は未照合/);
 assert.match(matrix,/追加JRDB照会0回/);
 assert.match(matrix,/【次に確認する資料（配点が大きい順・能力得点ではない）】/);
 const priorityRows=matrix.split('\n').filter(line=>/：記録未確認/.test(line));
 assert.equal(priorityRows.length,3,'show only three source gaps in the prioritized quick list');
 assert.match(priorityRows[0],/展開・脚質 17点：記録未確認 7\/7頭/);
 assert.match(priorityRows[1],/騎手・厩舎 10点：記録未確認 7\/7頭/);
 assert.match(priorityRows[2],/血統 6点：記録未確認 6\/7頭/);
 assert.match(matrix,/別途必須：当日馬体重の実測確認・JRA公式4点の独立照合/);
 assert.doesNotMatch(matrix,/PRIVATE-|racekey|test-original|[a-f0-9]{64}/);
 const evidenceGaps=evidenceView.get('autoEvidenceGapReport').textContent;
 assert.match(evidenceGaps,/発走前の下書き：1R／馬別資料の照合：7頭/);
 assert.match(evidenceGaps,/展開17点の参考：過去4角 0\/7頭/);
 assert.match(evidenceGaps,/騎手・厩舎10点：名前の記録 0\/7頭/);
 assert.match(evidenceGaps,/血統6点：父・母父 1\/7頭/);
 assert.match(evidenceGaps,/枠・斤量3点：両方の記録 7\/7頭/);
 assert.match(evidenceGaps,/ローテ1点：前走日の記録 7\/7頭/);
 assert.match(evidenceGaps,/正式総合100点：未作成.*JRDB追加照会0回/);
 assert.doesNotMatch(evidenceGaps,/\b[A-Fa-f0-9]{64}\b|PRIVATE-|racekey/);
 const evidenceReadCount=evidenceView.requests.length;
 assert.equal(evidenceReadCount,1);
 const originalEvidenceLock=evidenceView.storage.get(STORAGE);
 const corruptedEvidence=structuredClone(annotated);
 corruptedEvidence.runnerSourceEvidence.races[0].runners[0].observed.pedigree='yes';
 evidenceView.setServerRaw(corruptedEvidence);
 await evidenceView.get('autoRun').onclick();
 assert.equal(evidenceView.requests.length,evidenceReadCount+1);
 assert.match(evidenceView.get('autoStatus').textContent,
  /安全な自動生成ができません|確認できません/);
 assert.equal(evidenceView.storage.get(STORAGE),originalEvidenceLock);
 // A missing extra source section keeps the older, guarded forecast usable.
 const noExtraEvidence=boot({initialServerRaw:resultWith('a'.repeat(64))});
 await new Promise(r=>setImmediate(r));
 assert.equal(noExtraEvidence.requests.length,1);
 assert.match(noExtraEvidence.get('autoEvidenceGapReport').textContent,
  /馬別の追加資料は照合保留/);
 assert.match(noExtraEvidence.get('autoStatus').textContent,
  /発走前の研究用暫定案 1Rを確認/);
 // A successful, zero-race weekend read must stop duplicate automatic
 // /tra calls when the owner leaves and reopens the page within 30 min.
 // No licensed body/rows or ticket contents enter the reload marker.
 const emptyKey='keiba-nine-owner-empty-programme-read-v1';
 const fridayLate='2099-01-02T15:00:00Z'; // JST Saturday midnight
 const firstEmptyLoad=boot({manualWeekday:false,
  initialClock:fridayLate,initialServerRaw:saturdayZero});
 await new Promise(r=>setImmediate(r));
 assert.equal(firstEmptyLoad.requests.length,1);
 assert.equal(firstEmptyLoad.requests[0].url,
  '/api/jrdb/owner-auto-draft?date=20990103');
 assert.match(firstEmptyLoad.get('autoSnapshotAge').textContent,
  /番組0R・配信状況未確認.*開催なしと断定できません/);
 const initialEmptyCalls=firstEmptyLoad.requests.length;
 const initialEmptyStore=firstEmptyLoad.storage.get(STORAGE);
 firstEmptyLoad.advanceClock('2099-01-02T15:16:00Z');
 firstEmptyLoad.resume();
 assert.match(firstEmptyLoad.get('autoSnapshotAge').textContent,
  /番組0R・受信15分以上.*約16分前/);
 assert.equal(firstEmptyLoad.requests.length,initialEmptyCalls,
  'zero-programme age check must make no second paid provider request');
 assert.equal(firstEmptyLoad.storage.get(STORAGE),initialEmptyStore,
  'zero-programme check must never modify earlier frozen tickets');
 const marker=JSON.parse(firstEmptyLoad.storage.get(emptyKey));
 assert.deepEqual(Object.keys(marker).sort(),['at','day']);
 assert.equal(marker.day,'20990103');
 assert.equal(typeof marker.at,'number');
 assert.equal(firstEmptyLoad.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 const zeroAcceptanceReads=firstEmptyLoad.requests.length;
 await firstEmptyLoad.get('autoAcceptanceCheck').onclick();
 const zeroAcceptance=firstEmptyLoad.get('autoAcceptanceReport').textContent;
 assert.equal(firstEmptyLoad.requests.length,zeroAcceptanceReads);
 assert.match(zeroAcceptance,/JRDB番組：0R/);
 assert.match(firstEmptyLoad.get('autoEvidenceGapReport').textContent,
  /番組0R：資料を集計できません/);
 const emptyMatrix=firstEmptyLoad.get('autoTenEvidenceMatrix').textContent;
 assert.match(emptyMatrix,/番組0R：未集計。開催なしとは判定しません/);
 assert.doesNotMatch(emptyMatrix,/仮ランク 0\/0頭|記録 0\/0頭/);
 assert.match(emptyMatrix,/追加JRDB照会0回/);
 assert.doesNotMatch(emptyMatrix,/記録未確認 0\/0頭|：記録未確認 0\/0R/);
 assert.match(zeroAcceptance,/今回のJRDB主要ソース照会：1回（番組のみ）/);
 assert.match(zeroAcceptance,/番組0Rは配信前・取得不備・開催なしを区別できません/);
 assert.match(zeroAcceptance,/研究用3連単下書き：0R／見送り：0R/);
 assert.match(zeroAcceptance,/端末の発走前固定研究記録：0R/);
 assert.doesNotMatch(zeroAcceptance,/正式10項目の実証済み総合予想：完成/);
 const reloadEmpty=boot({manualWeekday:false,
  initialClock:'2099-01-02T15:04:00Z',
  initialServerRaw:saturdayRaw,seedStorage:firstEmptyLoad.storage});
 await new Promise(r=>setImmediate(r));
 assert.equal(reloadEmpty.requests.length,0,
  'weekend reload inside 30 minutes must not re-bill 0R /tra');
 assert.match(reloadEmpty.get('autoStatus').textContent,
  /前回の番組0Rを確認済み.*30分以内/);
 assert.match(reloadEmpty.get('autoOperationalNext').textContent,/追加照会0回/);
 assert.equal(reloadEmpty.storage.has(STORAGE),false,
  'a 0R read and its reload marker must not mint research receipts');
 assert.equal(reloadEmpty.get('autoRaces').children.length,0,
  '0R marker must not create or replay any unverified formation');
 await reloadEmpty.get('autoRun').onclick();
 assert.equal(reloadEmpty.requests.length,1,
  'an explicit manual reanalysis still works after new JRDB publishing');
 assert.equal(reloadEmpty.storage.has(emptyKey),false,
  'populated programme clears the empty-day auto throttle');
 assert.match(reloadEmpty.get('autoStatus').textContent,/研究用暫定案 1Rを確認/);
 const afterUpdateReload=boot({manualWeekday:false,
  initialClock:'2099-01-02T15:05:00Z',initialServerRaw:saturdayRaw,
  seedStorage:reloadEmpty.storage});
 await new Promise(r=>setImmediate(r));
 assert.equal(afterUpdateReload.requests.length,0,
  'a successful 1R fetch should now show fixed receipts without paid reread');
 assert.match(afterUpdateReload.get('autoStatus').textContent,
  /固定履歴を表示.*自動JRDB再照会0回/);
 assert.equal(afterUpdateReload.storage.get(STORAGE),
  reloadEmpty.storage.get(STORAGE),
  'a 0R-to-1R manual update must retain its immutable prestart receipt');
 // 0R markers with wrong day, clock rollback, stale timestamp or
 // corrupted JSON are never trusted as evidence of a prior read.
 for(const corrupted of [
  '{"day":"20990104","at":0}',
  '{"day":"20990103","at":0}',
  '{"day":"20990103","at":"not_time"}',
  '{"day":"20990103","at":'+(marker.at+3600000)+'}',
  '{"day":"20990103","at":',
 ]){
  const seeded=new Map([[emptyKey,corrupted]]);
  const bad=boot({manualWeekday:false,
   initialClock:'2099-01-02T15:03:00Z',initialServerRaw:saturdayRaw,
   seedStorage:seeded});
  await new Promise(r=>setImmediate(r));
  assert.equal(bad.requests.length,1,'corrupt marker never blocks a read');
 }
 // When JRDB really updates later, ONE deliberate manual reanalysis
 // can retrieve the populated Saturday report and seal the first-write.
 zeroQuick.setServerRaw(saturdayRaw);
 await zeroQuick.get('autoRun').onclick();
 assert.equal(zeroQuick.requests.length,zeroBefore+2);
 assert.match(zeroQuick.get('autoStatus').textContent,
  /発走前の研究用暫定案 1Rを確認/);
 const storedAfterUpdate=JSON.parse(zeroQuick.storage.get(STORAGE));
 assert.equal(storedAfterUpdate.length,2);
 assert.equal(storedAfterUpdate.filter(x=>x.snapshot.date==='2099-01-03').length,1);
 assert.equal(zeroQuick.storage.has('keiba-nine-owner-real-purchases-v1'),false);

 // Sunday has its own one-tap path, the same Thurs gate, no repeat
 // provider reads, immutable prestart receipts, and 0R cache protection.
 await early.get('autoSundayQuick').onclick();
 assert.equal(early.requests.length,earlyBefore);
 assert.match(early.get('autoStatus').textContent,/日曜.*木曜以降/);
 assert.equal(early.storage.get(STORAGE),earlySaved);
 const sunday=boot();
 await new Promise(r=>setImmediate(r));
 const sundayRaw=JSON.parse(JSON.stringify(resultWith('e'.repeat(64)))
  .replaceAll('20990101','20990104')
  .replaceAll('2099-01-01','2099-01-04'));
 sunday.setServerRaw(sundayRaw);
 const sundayBefore=sunday.requests.length;
 const sundayOld=sunday.storage.get(STORAGE);
 await sunday.get('autoSundayQuick').onclick();
 assert.equal(sunday.get('autoDay').value,'2099-01-04');
 assert.equal(sunday.requests.length,sundayBefore+1);
 assert.equal(sunday.requests.at(-1).url,
  '/api/jrdb/owner-auto-draft?date=20990104');
 assert.equal(sunday.requests.at(-1).options.credentials,'same-origin');
 const sundaySaved=sunday.storage.get(STORAGE);
 assert.notEqual(sundaySaved,sundayOld);
 assert.equal(JSON.parse(sundaySaved).length,2);
 assert.equal(JSON.parse(sundaySaved).filter(x=>
  x.snapshot.date==='2099-01-04').length,1);
 await sunday.get('autoSundayQuick').onclick();
 assert.equal(sunday.requests.length,sundayBefore+1,
  'repeated Sunday quick must reuse the in-memory report');
 assert.equal(sunday.storage.get(STORAGE),sundaySaved);
 assert.match(sunday.get('autoStatus').textContent,
  /日曜データ取得済み.*追加のJRDB照会は0回/);
 sunday.advanceClock('2099-01-04T03:01:00Z');
 await sunday.get('autoSundayQuick').onclick();
 assert.equal(sunday.requests.length,sundayBefore+1);
 assert.equal(sunday.storage.get(STORAGE),sundaySaved);
 assert.match(sunday.get('autoSummary').textContent,/研究用自動案 0R/);
 assert.equal(sunday.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 const zeroSunday=boot();
 await new Promise(r=>setImmediate(r));
 const zeroSundayRaw=JSON.parse(JSON.stringify(saturdayZero)
  .replaceAll('20990103','20990104')
  .replaceAll('2099-01-03','2099-01-04'));
 zeroSunday.setServerRaw(zeroSundayRaw);
 const zeroSundayBefore=zeroSunday.requests.length;
 const zeroSundaySaved=zeroSunday.storage.get(STORAGE);
 await zeroSunday.get('autoSundayQuick').onclick();
 assert.equal(zeroSunday.requests.length,zeroSundayBefore+1);
 assert.match(zeroSunday.get('autoStatus').textContent,/番組0R・予想未作成/);
 await zeroSunday.get('autoSundayQuick').onclick();
 assert.equal(zeroSunday.requests.length,zeroSundayBefore+1);
 assert.match(zeroSunday.get('autoStatus').textContent,/日曜番組0R・取得済み/);
 assert.equal(zeroSunday.storage.get(STORAGE),zeroSundaySaved);
 // If a regular request is already outstanding, no second billed
 // Saturday request is started or the existing date silently altered.
 const pendingView=boot();
 await new Promise(r=>setImmediate(r));
 let unblock;
 const suspended=new Promise(resolve=>{unblock=resolve;});
 pendingView.waitNextFetch(suspended);
 const inFlight=pendingView.get('autoRun').onclick();
 const pendingBefore=pendingView.requests.length;
 await pendingView.get('autoSaturdayQuick').onclick();
 assert.equal(pendingView.requests.length,pendingBefore);
 assert.equal(pendingView.get('autoDay').value,date);
 assert.match(pendingView.get('autoStatus').textContent,/JRDB照会中/);
 unblock();
 await inFlight;
 // JRDB connection probe is a deliberate, independently limited action.
 assert.equal(a.requests.filter(r=>r.url==='/api/setup').length,0);
 assert.equal(a.requests.filter(r=>
  r.url.startsWith('/api/jrdb/connection-test?')).length,0);
 const receiptBeforeConnection=a.storage.get(STORAGE);
 await a.get('autoConnectionCheck').onclick();
 assert.equal(a.requests.filter(r=>r.url==='/api/setup').length,1);
 const sourceChecks=a.requests.filter(r=>
  r.url.startsWith('/api/jrdb/connection-test?'));
 assert.equal(sourceChecks.length,1);
 assert.equal(sourceChecks[0].url,'/api/jrdb/connection-test?date='+day);
 assert.equal(sourceChecks[0].options.credentials,'same-origin');
 assert.match(a.get('autoConnectionStatus').textContent,/接続成功：1R/);
 assert.equal(a.storage.get(STORAGE),receiptBeforeConnection);
 a.setConfigured(false);
 await a.get('autoConnectionCheck').onclick();
 assert.equal(a.requests.filter(r=>
  r.url.startsWith('/api/jrdb/connection-test?')).length,1);
 assert.match(a.get('autoConnectionStatus').textContent,/設定が未完了/);
 a.setConfigured(true);
 a.setConnectionOK(false);
 await a.get('autoConnectionCheck').onclick();
 assert.match(a.get('autoConnectionStatus').textContent,/接続確認ができません/);
 a.setConnectionOK(true);
 a.setConnectionCount(0);
 await a.get('autoConnectionCheck').onclick();
 assert.match(a.get('autoConnectionStatus').textContent,/開催レース0件/);
 const requestsBeforeWrongDate=a.requests.length;
 a.get('autoDay').value='2099-02-31';
 await a.get('autoConnectionCheck').onclick();
 assert.equal(a.requests.length,requestsBeforeWrongDate);
 assert.match(a.get('autoConnectionStatus').textContent,/正しく選択/);
 a.get('autoDay').value=date;
 assert.equal(a.storage.get(STORAGE),receiptBeforeConnection);
 // JRA PDF discovery must be explicitly requested, use the chosen
 // day, render only official PDF links, and never claim runner verification.
 const jraButton=a.get('autoOfficialPdf');
 assert.equal(a.requests.filter(r=>
  r.url.startsWith('/api/jra/official-pdf-links?')).length,0);
 const picksBeforePdf=a.storage.get(STORAGE),requestsBeforePdf=a.requests.length;
 await jraButton.onclick();
 assert.equal(a.requests.length,requestsBeforePdf+1);
 const officialReq=a.requests.find(r=>
  r.url.startsWith('/api/jra/official-pdf-links?'));
 assert.equal(officialReq.url,'/api/jra/official-pdf-links?date=2099-01-01');
 assert.equal(officialReq.options.credentials,'same-origin');
 assert.equal(officialReq.options.headers['X-Keiba-Request'],'private');
 assert.equal(a.get('autoOfficialPdfLinks').children.length,1);
 assert.equal(a.get('autoOfficialPdfLinks').children[0].href,
  'https://www.jra.go.jp/keiba/rpdf/2026/sample-tokyo.pdf');
 assert.equal(a.get('autoOfficialPdfLinks').children[0].rel,
  'noopener noreferrer');
 assert.match(a.get('autoJraCrosscheck').textContent,/JRA公式PDFリンク 1場分/);
 assert.match(a.get('autoJraCrosscheck').textContent,/リンク未検出 0場/);
 assert.match(a.get('autoJraCrosscheck').textContent,/独立照合 0R（未実施）/);
 assert.match(a.get('autoOfficialPdfStatus').textContent,/馬番・取消・馬場・発走時刻は自動照合していません/);
 assert.equal(a.storage.get(STORAGE),picksBeforePdf);
 a.setOfficialPdfLinks([]);
 await jraButton.onclick();
 assert.match(a.get('autoOfficialPdfStatus').textContent,/まだ検出できません/);
 assert.equal(a.get('autoOfficialPdfLinks').children.length,0);
 assert.match(a.get('autoJraCrosscheck').textContent,/リンク未検出 1場（東京）/);
 assert.match(a.get('autoJraCrosscheck').textContent,/リンク未検出は開催なしを意味せず/);
 for(const bad of [
  'https://evil.test/keiba/rpdf/card.pdf',
  'http://www.jra.go.jp/keiba/rpdf/card.pdf',
  'https://www.jra.go.jp/keiba/rpdf/card.pdf?spoof=1',
  'https://www.jra.go.jp/keiba/rpdf/card.html',
 ]){
  a.setOfficialPdfLinks([{track:'東京',url:bad}]);
  await jraButton.onclick();
  assert.equal(a.get('autoOfficialPdfLinks').children.length,0);
  assert.match(a.get('autoOfficialPdfStatus').textContent,/確認できませんでした/);
 }
 a.setOfficialPdfLinks([
  {track:'東京',url:'https://www.jra.go.jp/keiba/rpdf/2026/sample-a.pdf'},
  {track:'東京',url:'https://www.jra.go.jp/keiba/rpdf/2026/sample-b.pdf'},
 ]);
 await jraButton.onclick();
 assert.equal(a.get('autoOfficialPdfLinks').children.length,0);
 assert.match(a.get('autoOfficialPdfStatus').textContent,/確認できませんでした/);
 a.setOfficialPdfLinks([
  {track:'東京',url:'https://www.jra.go.jp/keiba/rpdf/2026/sample-tokyo.pdf'},
 ]);
 a.setOfficialPdfOk(false);
 await jraButton.onclick();
 assert.equal(a.get('autoOfficialPdfLinks').children.length,0);
 assert.match(a.get('autoJraCrosscheck').textContent,/JRA公式PDFリンクは未検索/);
 a.setOfficialPdfOk(true);
 assert.equal(a.storage.get(STORAGE),picksBeforePdf);
 assert.equal(a.requests.filter(r=>
  r.url.startsWith('/api/jrdb/owner-auto-draft?')).length,1);
 // Separate iPhone instance: switching dates while an official HTML
 // index request is slow must not restore an old day's links. Keep the
 // primary fixture's history state intact for existing research tests.
 const pdfStale=boot();
 await new Promise(r=>setImmediate(r));
 const localBeforeStale=pdfStale.storage.get(STORAGE);
 let releaseJra;
 const pauseJra=new Promise(resolve=>{releaseJra=resolve});
 pdfStale.waitNextFetch(pauseJra);
 const lateJra=pdfStale.get('autoOfficialPdf').onclick();
 assert.equal(pdfStale.get('autoOfficialPdf').disabled,true);
 pdfStale.get('autoDay').value='2099-01-02';
 pdfStale.get('autoDay').onchange();
 assert.equal(pdfStale.get('autoOfficialPdf').disabled,false);
 assert.equal(pdfStale.get('autoOfficialPdfLinks').children.length,0);
 releaseJra();
 await lateJra;
 assert.equal(pdfStale.get('autoOfficialPdfLinks').children.length,0);
 assert.match(pdfStale.get('autoOfficialPdfStatus').textContent,/未確認/);
 assert.equal(pdfStale.storage.get(STORAGE),localBeforeStale);
 // No paid body source read until an explicit owner click.
 assert.equal(a.requests.filter(x=>x.url.startsWith('/api/jrdb/prestart-body?')).length,0);
 const beforeBody=a.storage.get(STORAGE);
 // Same horse, race and day: annotate only the existing research heading.
 const bodyHeading=()=>{
  const heads=[];
  const walk=node=>{
   if(!node)return;
   if(node.tag==='summary'&&/^1番：.*総合 未評価/.test(node.textContent))
    heads.push(node);
   for(const child of node.children||[])walk(child);
  };
  walk(a.get('autoRaces'));
  return heads[0]||null;
 };
 const originalBodyHeading=bodyHeading();
 assert.ok(originalBodyHeading,'the existing 1番 source heading must exist');
 const beforeHeadingText=originalBodyHeading.textContent;
 assert.doesNotMatch(beforeHeadingText,/JRDB直前馬体/);
 await a.get('autoPrestartBody').onclick();
 assert.match(bodyHeading().textContent,/JRDB直前馬体：体重＋前走比あり/);
 assert.match(bodyHeading().textContent,/JRA未照合・馬体1点は未評価/);
 const bodyRequests=a.requests.filter(x=>x.url.startsWith('/api/jrdb/prestart-body?'));
 assert.equal(bodyRequests.length,1);
 assert.equal(bodyRequests[0].url,'/api/jrdb/prestart-body?date='+day);
 assert.equal(bodyRequests[0].options.credentials,'same-origin');
 assert.equal(a.get('autoPrestartRaces').children.length,1);
 assert.match(a.get('autoPrestartStatus').textContent,/馬体重記録 4頭/);
 assert.match(a.get('autoPrestartStatus').textContent,/資料ペア 3頭/);
 assert.match(a.get('autoPrestartStatus').textContent,/馬体1点は未評価/);
 assert.match(a.get('autoPrestartRaces').children[0].children[1].textContent,/JRA公式未確認/);
 const bodyPanel=a.get('autoPrestartRaces').children[0].children[2];
 assert.match(bodyPanel.children[0].textContent,/馬番別の資料を見る/);
 assert.match(bodyPanel.children[1].textContent,/1番｜馬体重 記録あり／前走比 記録あり/);
 assert.match(bodyPanel.children[7].textContent,/7番｜馬体重 未取得／前走比 未取得/);
 const bodyGate=a.get('autoPrestartRaces').children[0].children[3];
 assert.match(bodyGate.children[0].textContent,/採点準備：体重＋前走比あり 3\/7頭/);
 assert.match(bodyGate.children[1].textContent,/記録があっても採点しません/);
 assert.match(bodyGate.children[2].textContent,/1番｜体重＋前走比 記録あり/);
 assert.match(bodyGate.children[8].textContent,/7番｜体重＋前走比 不足/);
 assert.match(bodyGate.children[8].textContent,/直前情報行なし/);
 assert.equal(a.storage.get(STORAGE),beforeBody);
 const wrongBody=prestart();
 wrongBody.races[0].bodyWeightRecords=18;
 a.setPrestart(wrongBody);
 await a.get('autoPrestartBody').onclick();
 assert.equal(a.get('autoPrestartRaces').children.length,0);
 assert.match(a.get('autoPrestartStatus').textContent,/照合できません/);
 assert.equal(bodyHeading().textContent,beforeHeadingText,
  'failed body source verification must clear old badges');
 assert.equal(a.storage.get(STORAGE),beforeBody);
 // A valid-but-different race must not attach to Tokyo 1R horses.
 const movedBody=prestart();
 movedBody.races[0].track='京都';
 movedBody.bodyOneEvidencePreflight.races[0].track='京都';
 a.setPrestart(movedBody);
 await a.get('autoPrestartBody').onclick();
 assert.equal(a.get('autoPrestartRaces').children.length,1);
 assert.equal(bodyHeading().textContent,beforeHeadingText);
 assert.equal(a.storage.get(STORAGE),beforeBody);
 // Reject forged points, official proof and mismatched counts/horse numbers.
 for(const mutate of [
  h=>h.races[0].runners[0].bodyConditionScore1=1,
  h=>h.races[0].runners[0].bodyConditionGrade='S',
  h=>h.races[0].runners[0].jraOfficialWeightVerified=true,
  h=>h.races[0].runners[0].weightChangeRecorded=false,
  h=>h.races[0].runners[1].number=1,
  h=>h.races[0].runners[6].bodyWeightRecorded=true,
  h=>h.bodyOneEvidencePreflight.races[0].completeMeasuredPairs=7,
  h=>h.bodyOneEvidencePreflight.races[0].horses[0].score1=1,
  h=>h.bodyOneEvidencePreflight.races[0].horses[0].grade='S',
  h=>h.bodyOneEvidencePreflight.races[0].horses[0].officialVerified=true,
  h=>h.bodyOneEvidencePreflight.races[0].horses[6].sourcePairPresent=true,
  h=>h.bodyOneEvidencePreflight.races[0].horses[6].missingEvidence=[],
  h=>h.bodyOneEvidencePreflight.races[0].horses[1].number=1,
  h=>h.bodyOneEvidencePreflight.races[0].race=2,
 ]){
  const forged=prestart();mutate(forged);
  a.setPrestart(forged);
  await a.get('autoPrestartBody').onclick();
  assert.equal(a.get('autoPrestartRaces').children.length,0);
  assert.match(a.get('autoPrestartStatus').textContent,/照合できません/);
  assert.equal(a.storage.get(STORAGE),beforeBody);
 }
 a.setPrestart(prestart());
 a.get('autoDay').value='2099-01-02';
 const callsBefore=a.requests.length;
 await a.get('autoPrestartBody').onclick();
 // The authenticated server rejects the mismatched day before reading JRDB.
 assert.equal(a.requests.length,callsBefore+1);
 assert.match(a.get('autoPrestartStatus').textContent,/照合できません/);
 a.get('autoDay').value=date;
 // History has strict user opt-in. Automatic page load must not fetch it.
 assert.equal(a.requests.filter(r=>r.url==='/api/jrdb/history').length,0);
 const oldRecord=a.storage.get(STORAGE);
 await a.get('autoHistoryAudit').onclick();
 assert.equal(a.requests.filter(r=>r.url==='/api/jrdb/history').length,1);
 assert.equal(a.requests.filter(r=>r.url==='/api/owner-rebound-verify').length,1);
 const capturedFirst=a.storage.get('keiba-nine-owner-rebound-watch-receipts-v1');
 assert.ok(capturedFirst);
 assert.equal(JSON.parse(capturedFirst).length,1);
 assert.match(a.get('autoHistoryWatchSave').textContent,/新規 1R/);
 assert.equal(a.get('autoWatchResultCheck').disabled,false);
 assert.equal(a.requests.filter(r=>
  r.url==='/api/owner-rebound-provider-check').length,0,
  'never fetch postrace results automatically');
 await a.get('autoWatchResultCheck').onclick();
 assert.equal(a.requests.filter(r=>
  r.url==='/api/owner-rebound-provider-check').length,1);
 const providerRequest=a.requests.find(r=>
  r.url==='/api/owner-rebound-provider-check');
 assert.equal(providerRequest.options.method,'POST');
 assert.equal(providerRequest.options.credentials,'same-origin');
 assert.deepEqual(Object.keys(JSON.parse(providerRequest.options.body)).sort(),
  ['date','receipts']);
 assert.match(a.get('autoWatchResultStatus').textContent,/JRA公式照合が未完了/);
 assert.match(a.get('autoWatchResultRaces').children[0].children[1].textContent,
  /JRA公式未確認/);
 assert.equal(a.storage.get('keiba-nine-owner-rebound-watch-receipts-v1'),
  capturedFirst);
 a.setProviderCorrupt(true);
 await a.get('autoWatchResultCheck').onclick();
 assert.equal(a.get('autoWatchResultRaces').children.length,0);
 assert.match(a.get('autoWatchResultStatus').textContent,/暫定照合ができません/);
 assert.equal(a.storage.get('keiba-nine-owner-rebound-watch-receipts-v1'),
  capturedFirst);
 a.setProviderCorrupt(false);
 const auditRequest=a.requests.find(r=>r.url==='/api/jrdb/history');
 assert.equal(auditRequest.options.method,'POST');
 assert.equal(auditRequest.options.credentials,'same-origin');
 assert.equal(JSON.parse(auditRequest.options.body).limit,8);
 assert.equal(JSON.parse(auditRequest.options.body).date,day);
 assert.equal(a.get('autoHistoryAuditRaces').children.length,1);
 assert.match(a.get('autoHistoryAuditStatus').textContent,/予想・購入・保存済み/);
 const historyCard=a.get('autoHistoryAuditRaces').children[0];
 const horsePanel=historyCard.children.find(x=>x.tag==='details'&&
  /馬番ごとの同条件実績/.test(x.children[0]?.textContent||''));
 assert.ok(horsePanel);
 assert.equal(horsePanel.children.length,8);
 assert.match(horsePanel.children[4].textContent,/4番.*3着以内 1回/);
 assert.match(horsePanel.children[4].textContent,/巻き返し再審査対象/);
 assert.match(horsePanel.children[4].textContent,/研究目安 未評価/);
 assert.match(historyCard.children[4].textContent,/過去4角の観測/);
 assert.match(historyCard.children[4].textContent,/位置取りの資料不足/);
 assert.match(horsePanel.children[4].textContent,/展開シナリオの研究目安 未評価/);
 const reboundPanel=historyCard.children.find(x=>x.tag==='details'&&
  /巻き返し再審査/.test(x.children[0]?.textContent||''));
 assert.ok(reboundPanel);
 assert.match(reboundPanel.children[1].textContent,/4番.*調教 A・近走 B/);
 assert.match(reboundPanel.children[1].textContent,/根拠不足/);
 assert.match(reboundPanel.children[1].textContent,/買い目変更なし/);
 // The provisional 3-to-5-run good-condition score is NOT a real
 // ranking, ticket or 10-factor score.
 // Five-factor overlay must match already-validated source hypotheses
 // and cannot mutate saved research tickets or claim a 10-factor score.
 a.setHistorical(withFiveFactor(historical()));
 await a.get('autoHistoryAudit').onclick();
 const fivePanel=a.get('autoHistoryAuditRaces').children[0].children.find(
  x=>x.tag==='details'&&/馬番別5項目/.test(x.children[0]?.textContent||''));
 assert.ok(fivePanel);
 assert.equal(fivePanel.children.length,9);
 assert.match(fivePanel.children[2].textContent,/1番｜調教 S／近走 S/);
 assert.match(fivePanel.children[2].textContent,/研究用・総合点なし/);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 // Ten-source inventory: all ten slots can be inspected without turning
 // a present field into a grade or modifying an earlier signed 3連単.
 a.setHistorical(withTenFactor(historical()));
 await a.get('autoHistoryAudit').onclick();
 const tenPanel=a.get('autoHistoryAuditRaces').children[0].children.find(
  x=>x.tag==='details'&&/10項目の資料状況/.test(x.children[0]?.textContent||''));
 assert.ok(tenPanel);
 assert.equal(tenPanel.children.length,10);
 assert.match(tenPanel.children[2].textContent,/1番｜血統 資料あり/);
 assert.match(tenPanel.children[2].textContent,/当日馬体重未取得/);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 // The 70-weight three-core trial consumes the existing validated
 // historical source only. Missing pace/course is never extrapolated.
 const beforeThree=a.requests.length;
 a.setHistorical(withThreeCore(historical()));
 await a.get('autoHistoryAudit').onclick();
 const threePanel=a.get('autoHistoryAuditRaces').children[0].children.find(
  x=>x.tag==='details'&&/重点3項目の研究用70点/.test(x.children[0]?.textContent||''));
 assert.ok(threePanel);
 assert.equal(threePanel.children.length,10);
 assert.match(threePanel.children[1].textContent,/総合100点・勝率・正式順位ではありません/);
 assert.match(threePanel.children[2].textContent,/正式な採点項目としては未承認/);
 assert.match(threePanel.children[3].textContent,/1番｜調教 S／コース 未評価／展開 未評価/);
 assert.match(threePanel.children[3].textContent,/研究用未評価/);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 assert.equal(a.requests.filter(x=>x.url.startsWith('/api/jrdb/owner-auto-draft?')).length,1);
 assert.equal(a.requests.filter(x=>x.url==='/api/jrdb/history').length,4);
 // The fourth ground factor uses the same pre-validated going
 // observation, without writing any first-lock 70-point signed study.
 const beforeFour=a.requests.length,oldCore=a.storage.get(CORE_STORAGE);
 a.setHistorical(withFourCore(historical()));
 await a.get('autoHistoryAudit').onclick();
 const fourPanel=a.get('autoHistoryAuditRaces').children[0].children.find(
  x=>x.tag==='details'&&/重点4項目の研究用82点/.test(
   x.children[0]?.textContent||''));
 assert.ok(fourPanel);
 assert.equal(fourPanel.children.length,10);
 assert.match(fourPanel.children[1].textContent,/重・不良への実戦対応能力/);
 assert.match(fourPanel.children[2].textContent,/根拠の未確認は0点やCではなく未評価/);
 assert.match(fourPanel.children[3].textContent,/1番｜調教 S／コース 未評価／展開 未評価／馬場/);
 assert.match(fourPanel.children[3].textContent,/研究用未評価/);
 const fourRequests=a.requests.slice(beforeFour);
 assert.equal(fourRequests.filter(r=>r.url==='/api/jrdb/history').length,1);
 assert.equal(fourRequests.filter(r=>
  r.url.startsWith('/api/jrdb/owner-auto-draft?')).length,0);
 assert.ok(fourRequests.every(r=>[
  '/api/jrdb/history','/api/owner-rebound-verify'
 ].includes(r.url)),'no new paid reads for ground study');
 assert.equal(a.storage.get(CORE_STORAGE),oldCore);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 // Fifth recent factor is only three weight; unchanged source calls
 // and the first-write historical study and 3連単 never change.
 const beforeFive=a.requests.length,coreBeforeFive=a.storage.get(CORE_STORAGE);
 a.setHistorical(withFiveCore(historical()));
 await a.get('autoHistoryAudit').onclick();
 const quickCard=a.get('autoHistoryAuditRaces').children[0];
 const quickSummary=quickCard.children.find(x=>x.tag==='p'&&
  /研究85点比較/.test(x.textContent));
 assert.ok(quickSummary,'85-point evidence has a visible, zero-extra-click summary');
 assert.match(quickSummary.textContent,/5項目がそろう馬は0頭/);
 assert.match(quickSummary.textContent,/未評価 7頭/);
 assert.match(quickSummary.textContent,/正式な良い馬順・勝率・買い目ではありません/);
 const fiveCorePanel=a.get('autoHistoryAuditRaces').children[0].children.find(
  x=>x.tag==='details'&&/重点5項目の研究用85点/.test(
   x.children[0]?.textContent||''));
 assert.ok(fiveCorePanel);
 assert.equal(fiveCorePanel.children.length,11);
 assert.match(fiveCorePanel.children[1].textContent,/近走の最大影響は3点だけ/);
 const evidenceOrder=fiveCorePanel.children.at(-1);
 assert.match(evidenceOrder.children[0].textContent,/研究用85点の比較順/);
 assert.match(evidenceOrder.children[1].textContent,/同点は並列・未評価は除外/);
 assert.match(evidenceOrder.children[2].textContent,/比較順は付けられません/);
 assert.match(evidenceOrder.children[3].textContent,/未評価・比較順から除外/);
 assert.match(evidenceOrder.children[3].textContent,/1番/);
 assert.match(fiveCorePanel.children[2].textContent,/残る15点は血統8・枠斤量3/);
 assert.match(fiveCorePanel.children[3].textContent,/1番｜調教 S／近走 S／コース 未評価／展開 未評価／馬場/);
 assert.match(fiveCorePanel.children[3].textContent,/研究用未評価/);

 // Remaining 15-weight source coverage is NOT a 100-point grade.
 const remainingPanel=a.get('autoHistoryAuditRaces').children[0].children.find(
  x=>x.tag==='details'&&/10項目の資料状況/.test(
   x.children[0]?.textContent||''));
 assert.ok(remainingPanel);
 assert.match(remainingPanel.children[1].textContent,/総合点・馬券は未確定/);
 assert.match(remainingPanel.children[2].textContent,
  /1番｜血統 資料あり.*資料カバー配点相当 20\/21（実得点ではない）.*不足 当日馬体重/);
 assert.match(remainingPanel.children.at(-1).textContent,/資料カバーは最大20\/21/);
 assert.match(remainingPanel.children.at(-1).textContent,
  /能力点・予想スコア・S\/A\/B\/Cではありません/);
 assert.match(remainingPanel.children.at(-1).textContent,/正式100点の残り21点/);
 assert.doesNotMatch(remainingPanel.children[2].textContent,/14\/15/);

 // Parentage completeness is not a validated eight-weight performance grade.
 const pedigreeBefore=a.requests.length;
 a.setHistorical(withPedigreePreflight(historical()));
 await a.get('autoHistoryAudit').onclick();
 const pedigreePanel=a.get('autoHistoryAuditRaces').children[0].children.find(
  x=>x.tag==='details'&&/血統の資料確認（旧方式8点／現行100点配分は6点）/.test(
   x.children[0]?.textContent||''));
 assert.ok(pedigreePanel);
 assert.match(pedigreePanel.children[1].textContent,/血統S\/A\/B\/Cも現行6点の実得点も付けません/);
 assert.match(pedigreePanel.children[2].textContent,/血統の能力評価まで確認できた馬 0\/7頭/);
 assert.match(pedigreePanel.children[3].textContent,/1番｜父・母父 両方あり.*血統6点 未評価/);
 assert.equal(a.requests.slice(pedigreeBefore).filter(
  r=>r.url==='/api/jrdb/history').length,1);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 assert.equal(a.storage.get(CORE_STORAGE),coreBeforeFive);
 for(const mutate of [
  h=>h.pedigreeEvidencePreflight.races[0].horses[0].score8=8,
  h=>h.pedigreeEvidencePreflight.races[0].horses[0].grade='S',
  h=>h.pedigreeEvidencePreflight.independentCohortAvailable=true,
  h=>h.pedigreeEvidencePreflight.races[0].parentageCompleteCount=7,
  h=>h.pedigreeEvidencePreflight.races[0].horses[0].missingEvidence=[],
 ]){
  const invalid=withPedigreePreflight(historical());mutate(invalid);
  a.setHistorical(invalid);
  await a.get('autoHistoryAudit').onclick();
  assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
  assert.match(a.get('autoHistoryAuditStatus').textContent,/照合ができません/);
  assert.equal(a.storage.get(STORAGE),oldRecord);
 }
 const fiveCalls=a.requests.slice(beforeFive,pedigreeBefore);
 assert.equal(fiveCalls.filter(x=>x.url==='/api/jrdb/history').length,1);
 assert.equal(fiveCalls.filter(x=>x.url.startsWith('/api/jrdb/owner-auto-draft?')).length,0);
 assert.ok(fiveCalls.every(x=>['/api/jrdb/history','/api/owner-rebound-verify'].includes(x.url)));
 assert.equal(a.storage.get(CORE_STORAGE),coreBeforeFive);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 // research-6 has a separate, opt-in 79-weight 5-factor comparison.
 // It must never promote, re-sign, mutate or replace the legacy 85 study.
 const existing85=a.storage.get(FIVE_STORAGE),reqBefore79=a.requests.length;
 a.setHistorical(withNewWeightFive(historical()));
 await a.get('autoHistoryAudit').onclick();
 const new79Card=a.get('autoHistoryAuditRaces').children[0];
 const new79Quick=new79Card.children.find(x=>x.tag==='p'&&
  /新配点79点研究比較/.test(x.textContent));
 assert.ok(new79Quick);
 assert.match(new79Quick.textContent,/未評価 7頭/);
 assert.match(new79Quick.textContent,/正式100点の総合評価・予想順位・買い目ではありません/);
 const panel79=new79Card.children.find(x=>x.tag==='details'&&
  /新配点5項目79点の研究比較/.test(x.children[0]?.textContent||''));
 assert.ok(panel79);
 assert.match(panel79.children[1].textContent,/コース17点＋展開17点、馬場12点の研究参考得点/);
 assert.match(panel79.children[2].textContent,/コース距離17／展開脚質17/);
 assert.match(panel79.children[3].textContent,/残り21点分の評価/);
 assert.match(panel79.children[4].textContent,/1番｜調教 S／近走 S／コース 未評価/);
 assert.match(panel79.children[4].textContent,/研究参考値 未算出/);
 assert.match(panel79.children[4].textContent,/馬場の研究参考値 未算出/);
 assert.match(panel79.children[4].textContent,/5項目研究用未評価/);
 assert.equal(a.requests.slice(reqBefore79).filter(x=>
  x.url==='/api/jrdb/history').length,1);
 assert.equal(a.storage.get(FIVE_STORAGE),existing85);
 assert.equal(a.storage.get(CORE_STORAGE),coreBeforeFive);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 for(const mutate of [
  h=>h.newWeightFiveResearch.races[0].horses[0].evidenceScore79=79,
  h=>h.newWeightFiveResearch.races[0].horses[0].coursePaceEvidenceScore34=34,
  h=>h.newWeightFiveResearch.coursePaceEvidenceWeight=79,
  h=>h.newWeightFiveResearch.races[0].horses[0].goingEvidenceScore12=12,
  h=>h.newWeightFiveResearch.goingEvidenceWeight=34,
  h=>h.newWeightFiveResearch.factorWeights.pace=20,
  h=>h.newWeightFiveResearch.races[0].horses[0].formalScore100=79,
  h=>h.newWeightFiveResearch.races[0].comparisonGroups=[{rawThirdPoints:237,numbers:[1]}],
  h=>h.newWeightFiveResearch.sourcePolicyVersion='research-6',
  h=>h.newWeightFiveResearch.officialJraVerified=true,
 ]){
  const fake=withNewWeightFive(historical());mutate(fake);
  a.setHistorical(fake);
  await a.get('autoHistoryAudit').onclick();
  assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
  assert.match(a.get('autoHistoryAuditStatus').textContent,/照合ができません/);
  assert.equal(a.storage.get(FIVE_STORAGE),existing85);
  assert.equal(a.storage.get(STORAGE),oldRecord);
 }
 a.setHistorical(withNewWeightFive(historical()));
 await a.get('autoHistoryAudit').onclick();

 // The new course 17 / pace 17 / ground 12 source report is shown
 // only after cross-checking every runner and count against prior history.
 const beforeThreeSource=a.requests.filter(r=>r.url==='/api/jrdb/history').length,
  oldBeforeThreeSource=a.storage.get(STORAGE);
 a.setHistorical(withThreeFactorSourceGaps(historical()));
 await a.get('autoHistoryAudit').onclick();
 const threeSourceCard=a.get('autoHistoryAuditRaces').children[0];
 const threeSourcePanel=threeSourceCard.children.find(x=>x.tag==='details'&&
  /コース17・展開17・馬場12/.test(x.children[0]?.textContent||''));
 assert.ok(threeSourcePanel,'show 46-point source gap panel on verified owner races');
 const threeText=threeSourcePanel.children.map(x=>x.textContent).join(' ');
 assert.match(threeText,/正式/);
 assert.match(threeText,/資料/);
 assert.match(threeText,/最低3走/);
 assert.match(threeText,/資料確認の配点相当 [0-9]+\/46（能力点ではない）/);
 assert.match(threeText,/研究用最低サンプル確認相当 [0-9]+\/46（採点ではない）/);
 assert.match(threeText,/次に確認：/);
 assert.doesNotMatch(threeText,/正式46点：S|正式46点：A/);
 assert.equal(a.requests.filter(r=>r.url==='/api/jrdb/history').length,
  beforeThreeSource+1,'only the explicit existing history lookup');
 assert.equal(a.storage.get(STORAGE),oldBeforeThreeSource);
 for(const mutate of [
  h=>h.research6ThreeFactorSourceGaps.races[0].runners[0]
   .sourcePresent.course_distance=true,
  h=>h.research6ThreeFactorSourceGaps.races[0].observed.sameGoingObserved+=1,
  h=>h.research6ThreeFactorSourceGaps.factorWeights.pace=20,
  h=>h.research6ThreeFactorSourceGaps.minimumComparableRuns=1,
  h=>h.research6ThreeFactorSourceGaps
   .races[0].runners[0].minimumStudySamples.ground=true,
  h=>h.research6ThreeFactorSourceGaps
   .races[0].runners[0].sampleGaps=[],
  h=>h.research6ThreeFactorSourceGaps
   .races[0].minimumSampleCoverage.allThreeMinimumStudySamples=7,
  h=>h.research6ThreeFactorSourceGaps.historicalResultPublicationTimesVerified=true,
  h=>h.research6ThreeFactorSourceGaps.factorRubricsCalibrated=true,
  h=>h.research6ThreeFactorSourceGaps.races[0].runners[0]
   .formalGradeReady=true
 ]){
  const invalid=withThreeFactorSourceGaps(historical());
  mutate(invalid);
  a.setHistorical(invalid);
  await a.get('autoHistoryAudit').onclick();
  assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
  assert.equal(a.storage.get(STORAGE),oldBeforeThreeSource);
 }
 a.setHistorical(withNewWeightFive(historical()));
 await a.get('autoHistoryAudit').onclick();
 // Remaining research-6 21 is only presence, never a 100-point score.
 const beforeGap=a.requests.length,old85=a.storage.get(FIVE_STORAGE);
 a.setHistorical(withRemaining21(historical()));
 await a.get('autoHistoryAudit').onclick();
 const gapCard=a.get('autoHistoryAuditRaces').children[0];
 const gapPanel=gapCard.children.find(x=>x.tag==='details'&&
  /新配点：残り21点の資料不足/.test(x.children[0]?.textContent||''));
 assert.ok(gapPanel);
 assert.match(gapPanel.children[1].textContent,/騎手厩舎10/);
 assert.match(gapPanel.children[2].textContent,/正式能力評価は未完了/);
 assert.match(gapPanel.children[3].textContent,/血統6点・騎手厩舎10点の採点前チェック/);
 assert.match(gapPanel.children[3].textContent,/16点の正式採点は0点分（未評価）/);
 assert.match(gapPanel.children[4].textContent,
  /1番｜新79点研究 未評価｜残り21点の資料カバー配点相当 20\/21（得点ではない）/);
 assert.match(gapPanel.children[4].textContent,/基本資料 16\/16（能力点ではない）/);
 assert.match(gapPanel.children[4].textContent,/資料不足：当日馬体重/);
 assert.match(gapPanel.children.at(-1).textContent,/JRA公式出走/);
 assert.equal(a.requests.slice(beforeGap).filter(x=>
  x.url==='/api/jrdb/history').length,1);
 assert.equal(a.storage.get(FIVE_STORAGE),old85);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 for(const mutate of [
  h=>h.remaining21SourceGaps.factorWeights.jockey_stable=2,
  h=>h.remaining21SourceGaps.pedigreeStaffGradesVerified=1,
  h=>h.remaining21SourceGaps.races[0].horses[0].pedigreeStaffScores.jockey_stable=10,
  h=>h.remaining21SourceGaps.races[0].horses[0].pedigreeStaffSourceCoverage16=6,
  h=>h.remaining21SourceGaps.races[0].bothPedigreeStaffCompleteCount=0,
  h=>h.remaining21SourceGaps.races[0].horses[0].pedigreeStaffMissingEvidence.pedigree=[],
  h=>h.remaining21SourceGaps.races[0].horses[0].formalScore100=80,
  h=>h.remaining21SourceGaps.races[0].horses[0].sourceFieldCoverageEquivalent21=21,
  h=>h.remaining21SourceGaps.races[0].horses[0].sourceFieldsPresent.body_condition=true,
  h=>h.remaining21SourceGaps.races[0].horses[0].sourceStates.rotation='unknown',
  h=>h.remaining21SourceGaps.races[0].horses[0].missingSourceFields=[],
  h=>h.remaining21SourceGaps.races[0].research79ObservedCount=7,
  h=>h.remaining21SourceGaps.officialJraVerified=true,
 ]){
  const invalid=withRemaining21(historical());mutate(invalid);
  a.setHistorical(invalid);
  await a.get('autoHistoryAudit').onclick();
  assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
  assert.match(a.get('autoHistoryAuditStatus').textContent,/照合ができません/);
  assert.equal(a.storage.get(STORAGE),oldRecord);
  assert.equal(a.storage.get(FIVE_STORAGE),old85);
 }
 // Research-6 mathematical intervals are not full 100-point grades.
 const beforeInterval=a.requests.length,old85Interval=a.storage.get(FIVE_STORAGE);
 a.setHistorical(withResearch6Uncertainty(historical()));
 await a.get('autoHistoryAudit').onclick();
 const intervalCard=a.get('autoHistoryAuditRaces').children[0];
 const intervalPanel=intervalCard.children.find(x=>x.tag==='details'&&
  /新配点100点・未評価項目による順位変動シミュレーション/.test(
   x.children[0]?.textContent||''));
 assert.ok(intervalPanel);
 assert.match(intervalPanel.children[1].textContent,/騎手・厩舎だけで10点/);
 assert.match(intervalPanel.children[1].textContent,/正式100点の採点・勝率・予想順位・買い目ではありません/);
 assert.match(intervalPanel.children[3].textContent,/1番｜研究用の100点仮定幅/);
 assert.match(intervalPanel.children[3].textContent,/騎手厩舎10点含む/);
 assert.match(intervalPanel.children[3].textContent,/正式評価：未評価/);
 assert.equal(a.requests.slice(beforeInterval).filter(x=>
  x.url==='/api/jrdb/history').length,1);
 assert.equal(a.storage.get(FIVE_STORAGE),old85Interval);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 for(const mutate of [
  h=>h.research6Uncertainty.factorWeights.jockey_stable=2,
  h=>h.research6Uncertainty.races[0].horses[0].lowerResearchBound=-1,
  h=>h.research6Uncertainty.races[0].horses[0].upperResearchRawThirdPoints=999,
  h=>h.research6Uncertainty.races[0].horses[0].formalScore100=95,
  h=>h.research6Uncertainty.races[0].horses[0].formalGrade='S',
  h=>h.research6Uncertainty.races[0].horses[0].researchPossibleBestRank=0,
  h=>h.research6Uncertainty.races[0].strictAdvantagePairCount=-1,
  h=>h.research6Uncertainty.officialJraVerified=true,
 ]){
  const invalid=withResearch6Uncertainty(historical());mutate(invalid);
  a.setHistorical(invalid);
  await a.get('autoHistoryAudit').onclick();
  assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
  assert.match(a.get('autoHistoryAuditStatus').textContent,/照合ができません/);
  assert.equal(a.storage.get(FIVE_STORAGE),old85Interval);
  assert.equal(a.storage.get(STORAGE),oldRecord);
 }
 // Research6 five-factor 3連単 preview holds every incomplete race.
 const beforeFiveDraft=a.requests.length,oldFiveDraft=a.storage.get(FIVE_STORAGE);
 a.setHistorical(withResearch6FiveDrafts(historical()));
 await a.get('autoHistoryAudit').onclick();
 const testCard=a.get('autoHistoryAuditRaces').children[0];
 const fiveDraftPanel=testCard.children.find(x=>x.tag==='details'&&
  /新配点79点から作る3連単研究用下書き/.test(
   x.children[0]?.textContent||''));
 assert.ok(fiveDraftPanel);
 assert.match(fiveDraftPanel.children[1].textContent,/血統6・枠斤量3・騎手厩舎10/);
 assert.match(fiveDraftPanel.children[2].textContent,/買い目は保留/);
 assert.match(fiveDraftPanel.children[2].textContent,/5項目が全頭そろっていない/);
 assert.equal(a.requests.slice(beforeFiveDraft).filter(x=>
  x.url==='/api/jrdb/history').length,1);
 assert.equal(a.storage.get(FIVE_STORAGE),oldFiveDraft);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 for(const mutate of [
  h=>h.research6FiveDrafts.factorWeights.pace=20,
  h=>h.research6FiveDrafts.races[0].points=40,
  h=>h.research6FiveDrafts.races[0].tickets=[[1,2,3]],
  h=>h.research6FiveDrafts.races[0].status='five_factor_research_draft',
  h=>h.research6FiveDrafts.races[0].rankedResearch=[{number:1,research79:79}],
  h=>h.research6FiveDrafts.races[0].reason='unknown_reason',
  h=>h.research6FiveDrafts.draftCount=1,
  h=>h.research6FiveDrafts.officialJraVerified=true,
 ]){
  const forged=withResearch6FiveDrafts(historical());mutate(forged);
  a.setHistorical(forged);
  await a.get('autoHistoryAudit').onclick();
  assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
  assert.match(a.get('autoHistoryAuditStatus').textContent,/照合ができません/);
  assert.equal(a.storage.get(FIVE_STORAGE),oldFiveDraft);
  assert.equal(a.storage.get(STORAGE),oldRecord);
 }
 // Extra historical staff analysis is OPT-IN only, +2 private JRDB reads,
 // never used for true 10-point grades, purchase or old immutable tickets.
 const beforeExtra=a.requests.length,oldFixed85=a.storage.get(FIVE_STORAGE);
 a.get('autoHistoryStaffSample').checked=true;
 a.setHistorical(withPastStaffSample(historical()));
 await a.get('autoHistoryAudit').onclick();
 const extraReq=a.requests.slice(beforeExtra).find(x=>x.url==='/api/jrdb/history');
 assert.ok(extraReq);
 assert.equal(JSON.parse(extraReq.options.body).staffSample,true);
 assert.match(a.get('autoHistoryStaffStatus').textContent,/過去1Rを資料結合：7頭/);
 assert.match(a.get('autoHistoryStaffStatus').textContent,/同一ペア2組/);
 assert.match(a.get('autoHistoryStaffStatus').textContent,/正式10点の採点・JRA公式照合は未完了/);
 assert.equal(a.storage.get(FIVE_STORAGE),oldFixed85);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 for(const change of [
  h=>h.pastStaffSample.formalTenPointScore=10,
  h=>h.pastStaffSample.formalTenPointGrade='S',
  h=>h.pastStaffSample.independentJraVerified=true,
  h=>h.pastStaffSample.distinctPairCount=19,
  h=>h.pastStaffSample.providerReadCount=3,
  h=>h.pastStaffSample.status='verified_10pt',
 ]){
  const forged=withPastStaffSample(historical());change(forged);
  a.setHistorical(forged);
  await a.get('autoHistoryAudit').onclick();
  assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
  assert.match(a.get('autoHistoryAuditStatus').textContent,/照合ができません/);
  assert.equal(a.storage.get(FIVE_STORAGE),oldFixed85);
  assert.equal(a.storage.get(STORAGE),oldRecord);
 }
 // Live /dse diagnostic is a sibling to staff results, never a signed
 // performance score or an extra provider fetch.
 const beforeDseReads=a.requests.filter(x=>x.url==='/api/jrdb/history').length;
 a.setHistorical(withDseUpdateAudit(withPastStaffSample(historical())));
 await a.get('autoHistoryAudit').onclick();
 assert.match(a.get('autoHistoryStaffStatus').textContent,/更新日時：時刻付き0件/);
 assert.match(a.get('autoHistoryStaffStatus').textContent,/日付のみ7件/);
 assert.match(a.get('autoHistoryStaffStatus').textContent,/初回公表日時ではなく/);
 assert.equal(a.requests.filter(x=>x.url==='/api/jrdb/history').length,
  beforeDseReads+1);
 assert.equal(a.storage.get(FIVE_STORAGE),oldFixed85);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 for(const mutate of [
  x=>x.pastResultUpdateAudit.initialPublicationTimeVerified=true,
  x=>x.pastResultUpdateAudit.extraProviderCalls=1,
  x=>x.pastResultUpdateAudit.dateOnlyCount=18,
  x=>x.pastResultUpdateAudit.observedResponseCount=2,
  x=>x.pastResultUpdateAudit.timestampBeforeCaptureCount=3,
 ]){
  const invalid=withDseUpdateAudit(withPastStaffSample(historical()));
  mutate(invalid);
  a.setHistorical(invalid);
  await a.get('autoHistoryAudit').onclick();
  assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
  assert.equal(a.storage.get(STORAGE),oldRecord);
 }
 a.setHistorical(withPastStaffSample(historical()));
 await a.get('autoHistoryAudit').onclick();
 // Three-race mode is still a separately selected, explicitly paid opt-in.
 a.get('autoHistoryStaffSample').checked=true;
 a.get('autoHistoryStaffRaceLimit').value='3';
 const beforeBatch=a.requests.length;
 a.setHistorical(withPastStaffBatch(historical()));
 await a.get('autoHistoryAudit').onclick();
 const batchRequest=a.requests.slice(beforeBatch).find(x=>
  x.url==='/api/jrdb/history');
 assert.deepEqual(JSON.parse(batchRequest.options.body),
  {date:day,limit:8,staffSample:true,staffBatchRaces:3});
 assert.match(a.get('autoHistoryStaffStatus').textContent,/過去3Rのうち資料結合3R・保留0R/);
 assert.match(a.get('autoHistoryStaffStatus').textContent,/追加照会6\/6回/);
 assert.match(a.get('autoHistoryStaffStatus').textContent,/2R以上に登場：2組/);
 assert.match(a.get('autoHistoryStaffStatus').textContent,/10点採点・公式結果・回収率には未使用/);
 assert.equal(a.storage.get(FIVE_STORAGE),oldFixed85);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 for(const mutate of [
  x=>x.pastStaffBatch.formalTenPointScore=10,
  x=>x.pastStaffBatch.formalTenPointGrade='S',
  x=>x.pastStaffBatch.providerReadCount=7,
  x=>x.pastStaffBatch.pairsSeenInTwoOrMoreRaces=19,
  x=>x.pastStaffBatch.completedJoinRaceCount=4,
  x=>x.pastStaffBatch.observedFirstPlaceCount=2,
  x=>x.pastStaffBatch.independentJraVerified=true,
  x=>x.pastStaffBatch.changesExistingRoi=true,
  x=>x.pastStaffBatch.distinctPairCount=25,
 ]){
  const corrupt=withPastStaffBatch(historical());mutate(corrupt);
  a.setHistorical(corrupt);
  await a.get('autoHistoryAudit').onclick();
  assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
  assert.match(a.get('autoHistoryAuditStatus').textContent,/照合ができません/);
  assert.equal(a.storage.get(FIVE_STORAGE),oldFixed85);
  assert.equal(a.storage.get(STORAGE),oldRecord);
 }
 // Returning to single-race retains the old response shape and budget.
 a.get('autoHistoryStaffRaceLimit').value='1';
 a.setHistorical(withPastStaffSample(historical()));
 const oldRequest=a.requests.length;
 await a.get('autoHistoryAudit').onclick();
 const oneReq=a.requests.slice(oldRequest).find(x=>x.url==='/api/jrdb/history');
 assert.equal(JSON.parse(oneReq.options.body).staffBatchRaces,undefined);
 assert.match(a.get('autoHistoryStaffStatus').textContent,/過去1Rを資料結合：7頭/);
 // A signed redacted 3R study is verified first, then first-write by
 // target date. Rechecking the SAME day cannot replace its initial summary.
 a.get('autoHistoryStaffSample').checked=true;
 a.get('autoHistoryStaffRaceLimit').value='3';
 a.setHistorical(withSignedStaffStudy(historical()));
 const old85BeforeStaff=a.storage.get(FIVE_STORAGE);
 await a.get('autoHistoryAudit').onclick();
 const storedStaff=a.storage.get(STAFF_STUDY_STORAGE);
 assert.ok(storedStaff);
 assert.equal(JSON.parse(storedStaff).length,1);
 assert.equal(JSON.parse(storedStaff)[0].snapshot.summary.providerReadCount,6);
 assert.match(a.get('autoHistoryStaffArchiveStatus').textContent,/開催日別に初回固定/);
 assert.equal(a.get('autoHistoryStaffArchiveList').children.length,1);
 assert.equal(a.get('autoHistoryStaffArchiveVerify').disabled,false);
 await a.get('autoHistoryStaffArchiveVerify').onclick();
 assert.match(a.get('autoHistoryStaffArchiveVerifyStatus').textContent,/1日分の署名を検証/);
 assert.equal(a.storage.get(STAFF_STUDY_STORAGE),storedStaff);
 assert.equal(a.storage.get(FIVE_STORAGE),old85BeforeStaff);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 a.setHistorical(withSignedStaffStudy(historical()));
 await a.get('autoHistoryAudit').onclick();
 assert.equal(a.storage.get(STAFF_STUDY_STORAGE),storedStaff,
  'repeat history cannot overwrite signed aggregate for same date');
 for(const mutate of [
  x=>x.staffStudyCapture.snapshot.summary.providerReadCount=7,
  x=>x.staffStudyCapture.snapshot.summary.formalTenPointScore=10,
  x=>x.staffStudyCapture.snapshot.summary.independentJraVerified=true,
  x=>x.staffStudyCapture.snapshot.summary.pairsSeenInTwoOrMoreRaces=99,
  x=>x.staffStudyCapture.snapshot.date='20261102',
  x=>x.staffStudyCapture.snapshot.formalTenPointReady=true,
 ]){
  const bad=withSignedStaffStudy(historical());mutate(bad);
  a.setHistorical(bad);
  await a.get('autoHistoryAudit').onclick();
  assert.equal(a.storage.get(STAFF_STUDY_STORAGE),storedStaff);
  assert.equal(a.storage.get(STORAGE),oldRecord);
 }
 // Default remains zero staff queries; the request has no staffSample field.
 a.get('autoHistoryStaffSample').checked=false;
 const afterExtra=a.requests.length;
 a.setHistorical(historical());
 await a.get('autoHistoryAudit').onclick();
 const ordinary=a.requests.slice(afterExtra).find(x=>x.url==='/api/jrdb/history');
 assert.ok(ordinary);
 assert.equal(JSON.parse(ordinary.options.body).staffSample,undefined);
 assert.match(a.get('autoHistoryStaffStatus').textContent,/追加の騎手・厩舎照会なし/);
 // Supporting six-weight factors: source fields are not real six points.
 const beforeSix=a.requests.length;
 a.setHistorical(withSupportSix(historical()));
 await a.get('autoHistoryAudit').onclick();
 const supportPanel=a.get('autoHistoryAuditRaces').children[0].children.find(
  x=>x.tag==='details'&&/枠斤量・騎手厩舎・ローテの資料（旧6点／現行14点）/.test(
   x.children[0]?.textContent||''));
 assert.ok(supportPanel);
 assert.match(supportPanel.children[1].textContent,/実得点は0点ではなく未評価/);
 assert.match(supportPanel.children[2].textContent,/能力評価を検証できた馬 0\/7頭/);
 assert.match(supportPanel.children[3].textContent,
  /1番｜枠斤量 資料あり.*現行配点の資料カバー相当 14\/14（実得点ではない）.*正式14点 未評価/);
 assert.equal(a.requests.slice(beforeSix).filter(
  x=>x.url==='/api/jrdb/history').length,1);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 assert.equal(a.storage.get(CORE_STORAGE),coreBeforeFive);
 for(const mutate of [
  h=>h.supportSixPreflight.races[0].horses[0].scores.draw_weight=3,
  h=>h.supportSixPreflight.races[0].horses[0].grades.jockey_stable='S',
  h=>h.supportSixPreflight.races[0].horses[0].fieldPresenceWeight=0,
  h=>h.supportSixPreflight.races[0].allThreeFieldCompleteCount=0,
  h=>h.supportSixPreflight.races[0].horses[0].missingEvidence.rotation=[],
  h=>h.supportSixPreflight.conditionMatchedEffectValidated=true,
 ]){
  const invalid=withSupportSix(historical());mutate(invalid);
  a.setHistorical(invalid);
  await a.get('autoHistoryAudit').onclick();
  assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
  assert.match(a.get('autoHistoryAuditStatus').textContent,/照合ができません/);
  assert.equal(a.storage.get(STORAGE),oldRecord);
 }
 // A forged 85-point figure or injected formal readiness fails closed.
 for(const mutate of [
  h=>h.fiveCoreResearch.races[0].horses[0].evidenceScore85=85,
  h=>h.fiveCoreResearch.races[0].horses[0].formalScore100=85,
  h=>h.fiveCoreResearch.recentResultRankNotPrediction=false,
  h=>h.fiveCoreResearch.factorWeights.recent=30,
  h=>h.fiveCoreResearch.races[0].comparisonGroups=[{rawThirdPoints:255,numbers:[1]}],
  h=>h.fiveCoreResearch.races[0].unassessedNumbers=[],
  h=>h.fiveCoreResearch.races[0].comparisonIsFormalRank=true,
 ]){
  const invalid=withFiveCore(historical());mutate(invalid);
  a.setHistorical(invalid);
  await a.get('autoHistoryAudit').onclick();
  assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
  assert.match(a.get('autoHistoryAuditStatus').textContent,/照合ができません/);
  assert.equal(a.storage.get(STORAGE),oldRecord);
  assert.equal(a.storage.get(CORE_STORAGE),coreBeforeFive);
 }
 // A forged numeric 82-point mark must be rejected before any card.
 const forgedFour=withFourCore(historical());
 forgedFour.fourCoreResearch.races[0].horses[0].evidenceScore82=82;
 a.setHistorical(forgedFour);
 await a.get('autoHistoryAudit').onclick();
 assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
 assert.match(a.get('autoHistoryAuditStatus').textContent,/照合ができません/);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 assert.equal(a.storage.get(CORE_STORAGE),oldCore);
 // A forged numeric 70/70 despite an unobserved core must fail closed.
 const forgedCore=withThreeCore(historical());
 forgedCore.threeCoreResearch.races[0].horses[0].evidenceScore70=70;
 a.setHistorical(forgedCore);
 await a.get('autoHistoryAudit').onclick();
 assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
 assert.match(a.get('autoHistoryAuditStatus').textContent,/照合ができません/);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 const tamperedTen=withTenFactor(historical());
 tamperedTen.tenFactorSourceInventory.races[0].runners[0]
  .sourceStates.body_condition='good_bodyweight';
 a.setHistorical(tamperedTen);
 await a.get('autoHistoryAudit').onclick();
 assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
 assert.match(a.get('autoHistoryAuditStatus').textContent,/照合ができません/);
 const alteredFive=withFiveFactor(historical());
 alteredFive.fiveFactorHypotheses.races[0].runners[0].bands.ground='S';
 a.setHistorical(alteredFive);
 await a.get('autoHistoryAudit').onclick();
 assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
 assert.match(a.get('autoHistoryAuditStatus').textContent,/照合ができません/);
 a.setHistorical(historical());
 const positive=historical();
 positive.historyComplete=true;
 positive.referencedPastRaces=3;
 positive.selectedPastRaces=3;
 positive.deferredPastRaces=0;
 positive.draCalls=3;
 positive.dkaCalls=2;
 positive.privateHistoryFactors.races[0].runnersWithIncompleteHistory=0;
 for(const h of positive.ownerRunnerHistory.races[0].runners)
  h.historyLookupComplete=true;
 const rebound=positive.ownerRunnerHistory.races[0].runners[3];
 rebound.comparableRuns=3;
 rebound.comparableTopThreeRuns=2;
 rebound.knownGoingRuns=3;
 rebound.matchingCurrentGoingRuns=3;
 rebound.matchingCurrentGoingTopThreeRuns=2;
 rebound.wetGoingRuns=3;
 rebound.wetTopThreeRuns=2;
 positive.privateHistoryFactors.races[0].runnersWithKnownGoingComparable=4;
 positive.privateHistoryFactors.races[0].runnersMatchingCurrentGoing=3;
 positive.privateHistoryFactors.races[0].runnersWithWetComparable=3;
 positive.courseConditionBreakdown={
  version:'owner-course-condition-breakdown-1',raceCount:1,distanceWindowM:200,
  researchOnly:true,privateOwnerOnly:true,officialJraVerified:false,
  formalGradeReady:false,predictionReady:false,changesExistingScores:false,
  changesExistingReceipts:false,newProviderRequests:0,
  races:positive.ownerRunnerHistory.races.map(r=>({track:r.track,race:r.race,
   runnerCount:r.runnerCount,runners:r.runners.map(h=>{
    const zero={runs:0,finishObserved:0,topThree:0};
    return {number:h.number,sameVenueExact:h.number===4?
     {runs:1,finishObserved:1,topThree:1}:{...zero},
     sameVenueNear:h.number===4?{runs:1,finishObserved:1,topThree:0}:{...zero},
     otherComparable:{runs:h.number===4?1:h.comparableRuns,
      finishObserved:h.number===4?1:h.comparableTopThreeRuns,
      topThree:h.number===4?1:h.comparableTopThreeRuns}};
   })}))
 };
 populateCapture(populateReboundReview(populateHistoricalBands(positive)));
 a.setHistorical(positive);
 await a.get('autoHistoryAudit').onclick();
 const reviewed=a.get('autoHistoryAuditRaces').children[0];
 const horseRows=reviewed.children.find(x=>x.tag==='details'&&
  /馬番ごとの同条件実績/.test(x.children[0]?.textContent||''));
 const oldCourseLine=horseRows.children.find(x=>x.textContent?.startsWith('4番｜同条件'));
 assert.match(oldCourseLine.textContent,/コース好走実績の研究目安 S/);
 assert.match(oldCourseLine.textContent,/今回馬場の研究目安 S/);
 assert.match(oldCourseLine.textContent,/総合点と買い目には不反映/);
 const conditionLine=horseRows.children.find(x=>x.textContent?.startsWith('4番｜同場・同距離・同回り'));
 assert.match(conditionLine.textContent,/同場・同距離・同回り 1走（着順確認 1走／3着以内 1回）/);
 assert.match(conditionLine.textContent,/同場・同回りの近い距離 1走（着順確認 1走／3着以内 0回）/);
 assert.match(horseRows.children.find(x=>x.textContent?.startsWith('1番｜同場・同距離・同回り')).textContent,
  /その他の同芝ダート・±200m 1走（着順確認 0走／3着以内 0回）/);
 // Headcount-normalized observations are additive and independently
 // guarded: a bad optional mean must never erase the legacy group counts.
 const normalizedHistory=structuredClone(positive);
 const normalizedRunner=normalizedHistory.courseConditionBreakdown.races[0].runners[3];
 normalizedRunner.sameVenueExact={runs:2,finishObserved:2,topThree:2};
 normalizedRunner.otherComparable={runs:0,finishObserved:0,topThree:0};
 normalizedRunner.relativeFinish={sameVenueExact:{sampleCount:2,meanPercent:87.5},
  sameVenueNear:{sampleCount:1,meanPercent:null},otherComparable:{sampleCount:0,meanPercent:null}};
 a.setHistorical(normalizedHistory);
 await a.get('autoHistoryAudit').onclick();
 let normalizedRows=a.get('autoHistoryAuditRaces').children[0].children.find(x=>x.tag==='details'&&
  /馬番ごとの同条件実績/.test(x.children[0]?.textContent||''));
 assert.match(normalizedRows.children.find(x=>x.textContent?.startsWith('4番｜番組頭数基準')).textContent,
  /同場同距離 2走・87.5%／同場近距離 1走・平均保留/);
 for(const mutate of [x=>x.sameVenueExact.sampleCount=3,x=>x.sameVenueExact.meanPercent=101,
  x=>x.sameVenueNear.meanPercent=50,x=>x.otherComparable.sampleCount=-1]){
  const broken=structuredClone(normalizedHistory);mutate(broken.courseConditionBreakdown.races[0].runners[3].relativeFinish);
  a.setHistorical(broken);await a.get('autoHistoryAudit').onclick();
  normalizedRows=a.get('autoHistoryAuditRaces').children[0].children.find(x=>x.tag==='details'&&
   /馬番ごとの同条件実績/.test(x.children[0]?.textContent||''));
  assert.ok(normalizedRows.children.some(x=>x.textContent?.startsWith('4番｜同場・同距離・同回り')));
  assert.equal(normalizedRows.children.some(x=>x.textContent?.startsWith('4番｜番組頭数基準')),false);
 }
 a.setHistorical(positive);await a.get('autoHistoryAudit').onclick();
 const correlated=reviewed.children.find(x=>x.tag==='details'&&
  /巻き返し再審査/.test(x.children[0]?.textContent||''));
 assert.match(correlated.children[1].textContent,/同一過去走に基づく材料のみ/);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 assert.equal(a.storage.get('keiba-nine-owner-rebound-watch-receipts-v1'),
  capturedFirst,'newer result must not replace first watch receipt');
 assert.match(a.get('autoHistoryWatchSave').textContent,/既存 1R/);
 a.setHistorical(historical());
 assert.match(a.get('autoHistoryAuditRaces').children[0].children[1].textContent,/5\/7頭/);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 // A forged supplementary count hides ONLY that comparison, not old history.
 const suspiciousCondition=structuredClone(positive);
 suspiciousCondition.courseConditionBreakdown.races[0].runners[3].sameVenueExact.runs=2;
 a.setHistorical(suspiciousCondition);
 await a.get('autoHistoryAudit').onclick();
 const stillValid=a.get('autoHistoryAuditRaces').children[0];
 const oldHistory=stillValid.children.find(x=>x.tag==='details'&&
  /馬番ごとの同条件実績/.test(x.children[0]?.textContent||''));
 assert.ok(oldHistory);
 assert.equal(oldHistory.children.some(x=>x.textContent?.includes('同場・同距離・同回り')),false);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 // Invalid observations must never render or rewrite frozen research.
 const malformed=historical();
 malformed.privateHistoryFactors.races[0].runnersWithComparableCourse=99;
 a.setHistorical(malformed);
 await a.get('autoHistoryAudit').onclick();
 assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
 assert.match(a.get('autoHistoryAuditStatus').textContent,/照合ができません/);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 const badHypothesis=historical();
 badHypothesis.historicalEvidenceBands.races[0].runners[0].courseEvidenceBand='S';
 a.setHistorical(badHypothesis);
 await a.get('autoHistoryAudit').onclick();
 assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 const badPaceBand=historical();
 badPaceBand.paceScenarioHypotheses.races[0].runners[0].scenarioFitBand='S';
 a.setHistorical(badPaceBand);
 await a.get('autoHistoryAudit').onclick();
 assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 const badFrontCount=historical();
 badFrontCount.paceScenarioHypotheses.races[0].frontObserved=7;
 a.setHistorical(badFrontCount);
 await a.get('autoHistoryAudit').onclick();
 assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
 const badCapture=historical();
 badCapture.watchCapture.receipts[0].snapshot.watch[0].reviewState='cross_source_review';
 a.setHistorical(badCapture);
 await a.get('autoHistoryAudit').onclick();
 assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
 assert.equal(a.storage.get('keiba-nine-owner-rebound-watch-receipts-v1'),capturedFirst);
 const badReview=historical();
 badReview.reboundContextReview.races[0].watch[0].reviewState='cross_source_review';
 a.setHistorical(badReview);
 await a.get('autoHistoryAudit').onclick();
 assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 const badJoin=historical();
 badJoin.reboundContextReview.races[0].watch[0].recentProvisional='S';
 a.setHistorical(badJoin);
 await a.get('autoHistoryAudit').onclick();
 assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
 const mismatchedHorse=historical();
 mismatchedHorse.ownerRunnerHistory.races[0].runners[0].number=18;
 a.setHistorical(mismatchedHorse);
 await a.get('autoHistoryAudit').onclick();
 assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
 assert.equal(a.storage.get(STORAGE),oldRecord);
 const badDate=historical();
 badDate.date='20990102';
 a.setHistorical(badDate);
 await a.get('autoHistoryAudit').onclick();
 assert.equal(a.get('autoHistoryAuditRaces').children.length,0);
 a.setHistorical(historical());
 a.setHistoryOk(false);
 await a.get('autoHistoryAudit').onclick();
 assert.match(a.get('autoHistoryAuditStatus').textContent,/照合ができません/);
 a.setHistoryOk(true);
 assert.match(a.requests[0].url,/\/api\/jrdb\/owner-auto-draft\?date=20990101$/);
 assert.equal(a.requests[0].options.headers['X-Keiba-Request'],'private');
 assert.equal(a.get('autoSummary').textContent.includes('1R中、研究用自動案 1R'),true);
 assert.equal(a.get('autoTenWeights').children.length,10);
 assert.match(a.get('autoRaces').children[0].children[0].children
  .find(x=>x.className==='horse-research').children[1].textContent,
  /調教30：近走3での仮順位/);
 assert.match(a.get('autoTenStatus').textContent,/総合100点の採点は未完成/);
 assert.match(a.get('autoSummary').textContent,/馬場資料の存在 1R/);
 assert.match(a.get('autoSourceSummary').textContent,/資料進捗：1R中/);
 assert.match(a.get('autoSourceSummary').textContent,/調教の仮評価がある馬 7頭/);
 assert.match(a.get('autoSourceSummary').textContent,/近走 7頭/);
 assert.match(a.get('autoSourceSummary').textContent,/コース条件 1R/);
 assert.match(a.get('autoSourceSummary').textContent,/当日馬場資料 1R/);
 assert.match(a.get('autoSourceSummary').textContent,/正式採点0\/10/);
 assert.match(a.get('autoSourceSummary').textContent,/買い目は変更しません/);
 assert.match(a.get('autoSourceSummary').textContent,/元資料が照合保留/);
 // All 36 source passports are already validated from the same source
 // fetch, so the owner gets a one-glance missing-R breakdown for ten-factor
 // development without another charged lookup or any formal grade.
 const sourceDay=boot();
 await new Promise(r=>setImmediate(r));
 const sourceReport=full36EligibleDrafts();
 sourceReport.sourceMaterials={
  version:'owner-draft-material-coverage-1',status:'observed',
  observedFactorSlots:8,gradedNewFactors:0,officialJraVerified:false,
  races:sourceReport.races.map((race,i)=>({
   track:race.track,race:race.race,runnerCount:7,
   counts:{pedigree:i===0?6:7,drawWeight:7,
    rotation:i%2===0?7:6,personnel:i<6?0:7,
    body:0,pastCorner:6}
  }))
 };
 sourceReport.sourceMaterials.races[0].sourceSignals={
  runningStyle:7,surfaceAptitude:6,distanceAptitude:5,
  goingAptitude:4,paceIndices:3
 };
 withSourcePassport(sourceReport);
 sourceDay.setServerRaw(sourceReport);
 const callsBeforeSource=sourceDay.requests.length;
 await sourceDay.get('autoRun').onclick();
 assert.equal(sourceDay.requests.length,callsBeforeSource+1);
 assert.match(sourceDay.get('autoSourceSummary').textContent,/照合済み36Rのみ/);
 assert.match(sourceDay.get('autoSourceSummary').textContent,/騎手・厩舎 6R/);
 assert.match(sourceDay.get('autoSourceSummary').textContent,/父・母父 1R/);
 assert.match(sourceDay.get('autoSourceSummary').textContent,/枠・斤量 0R/);
 assert.match(sourceDay.get('autoSourceSummary').textContent,/ローテ 18R/);
 assert.match(sourceDay.get('autoSourceSummary').textContent,/過去4角の記録 36R/);
 assert.match(sourceDay.get('autoSourceSummary').textContent,/当日馬体重は別の直前情報が必要/);
 assert.match(sourceDay.get('autoSourceSummary').textContent,/正式得点ではありません/);
 const firstSourceRace=sourceDay.get('autoRaces').children[0].children[0];
 assert.ok(firstSourceRace.children.some(x=>
  /JRDBの追加指標の有無.*脚質コード 7\/7頭.*テン・ペース・上がり・位置指数の4項目 3\/7頭/.test(x.textContent)),
  'supplemental pace/aptitude counts appear only as ungraded source availability');

 assert.equal(JSON.parse(sourceDay.storage.get(STORAGE)).length,36);
 assert.equal(sourceDay.storage.has('keiba-nine-owner-real-purchases-v1'),false);

 assert.match(a.get('autoMorningStatus').textContent,/2099-01-01：番組 1R/);
 assert.match(a.get('autoMorningStatus').textContent,/研究用3連単下書き 1R／見送り 0R/);
 assert.match(a.get('autoMorningStatus').textContent,/10項目本採点.*未完了/);
 assert.match(a.get('autoMorningStatus').textContent,/サーバー永続保存は未設定/);
 assert.match(a.get('autoOperationalNext').textContent,/研究用下書きあり/);
 assert.match(a.get('autoOperationalNext').textContent,/全1R中、研究用3連単 1R／見送り 0R/);
 assert.match(a.get('autoOperationalNext').textContent,/JRA公式の出走・取消・馬場・発走時刻は未照合/);
 assert.match(a.get('autoProgrammeCoverage').textContent,/JRDB番組：1R／1場/);
 assert.match(a.get('autoProgrammeCoverage').textContent,/東京 1\/12R（1〜12R中未検出候補 2R/);
 assert.match(a.get('autoProgrammeCoverage').textContent,/未検出は開催中止・取消を意味しません/);
 assert.match(a.get('autoRecordSafety').textContent,/この端末に 1R（署名は未検証）/);
 assert.match(a.get('autoRecordSafety').textContent,/サーバー永続保存は未設定/);
 const quickSingle=a.get('autoVenues').children.at(-1);
 assert.equal(quickSingle.dataset.mode,'drafts');
 assert.match(quickSingle.textContent,/下書きのみ 1R/);
 const requestsBeforeDraftOnly=a.requests.length;
 const receiptsBeforeDraftOnly=a.storage.get(STORAGE);
 quickSingle.onclick();
 assert.equal(a.get('autoRaces').children[0].children.length,1);
 assert.match(a.get('autoViewingStatus').textContent,/下書き 1Rを表示/);
 assert.equal(quickSingle['aria-pressed'],'true');
 assert.equal(a.requests.length,requestsBeforeDraftOnly);
 assert.equal(a.storage.get(STORAGE),receiptsBeforeDraftOnly);
 a.get('autoVenues').children[0].onclick();
 assert.equal(quickSingle['aria-pressed'],'false');
 // iPhone selector shows one race without refetching or editing a receipt.
 const selector=a.get('autoRacePick');
 assert.equal(selector.disabled,false);
 assert.equal(selector.children.length,2);
 assert.equal(selector.children[1].value,'東京|1');
 const originalRequests=a.requests.length;
 const frozenBeforeSelection=a.storage.get(STORAGE);
 selector.value='東京|1';
 selector.onchange();
 assert.match(a.get('autoViewingStatus').textContent,/選択中：東京 1R/);
 assert.equal(a.get('autoRaces').children[0].children.length,1);
 assert.equal(a.get('autoRaces').children[0].children[0].open,true);
 assert.equal(a.requests.length,originalRequests);
 assert.equal(a.storage.get(STORAGE),frozenBeforeSelection);
 selector.value='不正|19';
 selector.onchange();
 assert.equal(selector.value,'');
 assert.match(a.get('autoViewingStatus').textContent,/全場 1R/);
 assert.equal(a.requests.length,originalRequests);
 assert.equal(a.storage.get(STORAGE),frozenBeforeSelection);
 a.get('autoVenues').children[1].onclick();
 assert.match(a.get('autoViewingStatus').textContent,/東京 1R/);
 assert.equal(selector.value,'');
 a.get('autoVenues').children[0].onclick();
 assert.match(a.get('autoViewingStatus').textContent,/全場 1R/);

 assert.match(a.get('autoRaces').children[0].children[0].children[1].textContent,
  /芝／2000m／左／重（JRDB資料）/);
 assert.match(a.get('autoRaces').children[0].children[0].children[3].textContent,
  /過去4角の位置取り観測/);
 const firstDetail=a.get('autoRaces').children[0].children[0];
 const compactHorseRows=firstDetail.children.find(x=>x.className==='horse-research');
 assert.ok(compactHorseRows);
 assert.equal(compactHorseRows.children.filter(x=>x.className==='ten-horse').length,7);
 const firstTen=compactHorseRows.children.find(x=>x.className==='ten-horse');
 assert.match(firstTen.children[0].textContent,/総合 未評価/);
 assert.equal(firstTen.children[1].children.length,10);
 const watchText=a.get('autoRaces').children[0].children[0].children
  .map(x=>x.textContent||'').join(' ');
 assert.match(watchText,/巻き返し条件の確認待ち/);
 assert.match(watchText,/コース距離・展開・馬場を確認/);
 assert.match(firstTen.children[1].children[0].children[1].textContent,/S（仮）/);
 assert.match(firstTen.children[1].children[2].children[1].textContent,/未評価/);
 const sourcePanel=firstDetail.children.find(x=>x.className==='source-passport');
 assert.ok(sourcePanel);
 assert.match(sourcePanel.children[0].textContent,/正式採点0\/10/);
 assert.match(sourcePanel.children[1].textContent,/調教の仮評価 7頭/);
 assert.match(sourcePanel.children[2].textContent,/件数は照合保留/);
 assert.match(sourcePanel.children[3].textContent,/当日馬場情報 あり/);
 assert.match(sourcePanel.children[4].textContent,/未評価の8項目/);
 assert.match(sourcePanel.children[4].textContent,/コース・距離17点/);
  assert.match(sourcePanel.children[4].textContent,/展開・脚質17点/);
  assert.match(sourcePanel.children[4].textContent,/血統6点/);
  assert.match(sourcePanel.children[4].textContent,/騎手・厩舎10点/);
 assert.match(sourcePanel.children[4].textContent,/馬体重1点/);
 const nextSteps=sourcePanel.children[5];
 assert.equal(nextSteps.className,'source-next');
 assert.match(nextSteps.children[0].textContent,/次に確認する資料/);
 assert.match(nextSteps.children[1].textContent,/血統・枠斤量・騎手厩舎・ローテ/);
 assert.match(nextSteps.children[2].textContent,/当日馬体重の確認/);
 assert.match(nextSteps.children[3].textContent,/根拠に基づく採点/);
 assert.match(nextSteps.children[4].textContent,/JRA公式.*独立照合/);
 assert.match(sourcePanel.children[6].textContent,/JRA公式.*未接続/);
 // Owner sees only a fixed reason label for each held race, never
 // licensed source values. One malformed stage must fail closed and preserve
 // the original signed ticket without touching actual purchase records.
 for(const [stage,label] of [
  ['entries','出走馬・登録頭数'],['training','調教資料の整合性'],
  ['recent','近走資料の整合性'],['runner_join','調教と近走の馬番照合']
 ]){
  const flagged=boot();
  await new Promise(r=>setImmediate(r));
  const d=full36RaceDraft();
  d.races[1].reason='missing_research';
  d.races[1].reviewStage=stage;
  d.holdReasons={after_provisional_off:34,missing_research:1};
  flagged.setServerRaw(d);
  const signedBefore=flagged.storage.get(STORAGE);
  await flagged.get('autoRun').onclick();
  flagged.get('autoVenues').children[0].onclick(); // Explicitly show all 36.
  const tokyoGroup=flagged.get('autoRaces').children[0];
  const heldSecond=tokyoGroup.children[1];
  assert.match(heldSecond.children.map(x=>x.textContent||'').join(' '),
   new RegExp('要確認：'+label));
  assert.equal(flagged.storage.get(STORAGE),signedBefore);
  assert.equal(flagged.storage.has('keiba-nine-owner-real-purchases-v1'),false);
  d.races[1].reviewStage='PRIVATE-RAW-WORKOUT-ERROR';
  flagged.setServerRaw(d);
  await flagged.get('autoRun').onclick();
  assert.equal(flagged.storage.get(STORAGE),signedBefore);
  assert.equal(flagged.get('autoRaces').children.length,0);
  assert.match(flagged.get('autoSavedStatus').textContent,/再分析に失敗/);
 }
 // An explicit JRDB withdrawal is NOT an official JRA result and
 // must be a whole-race hold, not a newly-generated trifecta. Preserve the
 // previous fixed HMAC receipt; do not silently declare it safe to wager.
 const scratched=boot();
 await new Promise(r=>setImmediate(r));
 const scratchDay=full36RaceDraft();
 scratchDay.races[1].reason='provider_withdrawal';
 scratchDay.holdReasons={after_provisional_off:34,provider_withdrawal:1};
 scratched.setServerRaw(scratchDay);
 const originalHmac=scratched.storage.get(STORAGE);
 await scratched.get('autoRun').onclick();
 scratched.get('autoVenues').children[0].onclick(); // Inspect held R.
 const scratchDetail=scratched.get('autoRaces').children[0].children[1];
 const scratchText=scratchDetail.children.map(x=>x.textContent||'').join(' ');
 assert.match(scratchText,/出走取消の報告あり/);
 assert.match(scratchText,/以前の固定買い目があっても有効とは限りません/);
 assert.equal(scratched.storage.get(STORAGE),originalHmac);
 assert.equal(scratched.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // A missing /tra headcount cannot be silently inferred from /tky
 // observed horses. The held race stays at 0 points, and a previously
 // sealed research receipt for another race must not be overwritten.
 const noRoster=boot();
 await new Promise(r=>setImmediate(r));
 const rosterDay=full36RaceDraft();
 rosterDay.races[1].reason='unconfirmed_runner_count';
 rosterDay.races[1].horseCount=null;
 rosterDay.holdReasons={after_provisional_off:34,unconfirmed_runner_count:1};
 noRoster.setServerRaw(rosterDay);
 const oldRosterReceipt=noRoster.storage.get(STORAGE);
 await noRoster.get('autoRun').onclick();
 noRoster.get('autoVenues').children[0].onclick(); // Inspect held R.
 const rosterDetail=noRoster.get('autoRaces').children[0].children[1];
 const rosterText=rosterDetail.children.map(x=>x.textContent||'').join(' ');
 assert.match(rosterText,/JRDB番組の登録頭数が未確認/);
 assert.equal(noRoster.storage.get(STORAGE),oldRosterReceipt);
 assert.equal(noRoster.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // Partial /tra,/tky,/tcy,/tze coverage: one race's source fields
 // survive even if 35 others have no safe optional material observation.
 // No source count may masquerade as a verified 10-factor grade.
 const partialView=boot();
 await new Promise(r=>setImmediate(r));
 const partialDay=full36RaceDraft();
 const counts={pedigree:3,drawWeight:6,rotation:5,
  personnel:6,body:4,pastCorner:6};
 partialDay.sourceMaterials={
  version:'owner-draft-material-coverage-1',status:'partial',
  observedFactorSlots:8,gradedNewFactors:0,officialJraVerified:false,
  races:[{track:'東京',race:1,runnerCount:7,counts}]
 };
 withSourcePassport(partialDay);
 partialView.setServerRaw(partialDay);
 const earlierPartial=partialView.storage.get(STORAGE);
 await partialView.get('autoRun').onclick();
 partialView.get('autoVenues').children[0].onclick(); // Inspect held R.
 assert.match(partialView.get('autoSummary').textContent,/1\/36Rを確認/);
 const firstPartial=partialView.get('autoRaces').children[0].children[0];
 const secondPartial=partialView.get('autoRaces').children[0].children[1];
 assert.match(firstPartial.children.map(x=>x.textContent||'').join(' '),
  /資料の有無（採点ではない）/);
 assert.match(secondPartial.children.map(x=>x.textContent||'').join(' '),
  /追加8項目の資料確認は未完了/);
 assert.match(partialView.get('autoTenStatus').textContent,/総合100点の採点は未完成/);
 assert.equal(partialView.storage.get(STORAGE),earlierPartial);
 assert.equal(partialView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // /tra returned zero races: no false "no racing" assertion, no
 // unread 3-source claim, no new receipt or stored real purchase.
 const emptyFeed=boot();
 await new Promise(r=>setImmediate(r));
 const noProgramme=resultWith('e'.repeat(64));
 noProgramme.sourceReadCount=1;
 noProgramme.races=[];noProgramme.raceCount=0;
 noProgramme.draftCount=0;noProgramme.holdCount=0;
 noProgramme.holdReasons={};noProgramme.researchReceipts=[];
 noProgramme.researchReceiptCount=0;
 noProgramme.tenFactorPreview.races=[];
 noProgramme.tenFactorPreview.raceCount=0;
 noProgramme.raceContext.races=[];
 noProgramme.raceContext.raceCount=0;
 noProgramme.raceContext.courseInfoPresentCount=0;
 noProgramme.raceContext.goingAvailableCount=0;
 noProgramme.raceContext.conditionProviderReadCount=0;
 noProgramme.raceContext.conditionProviderFetchStatus='unavailable';
 withSourcePassport(noProgramme);
 emptyFeed.setServerRaw(noProgramme);
 const beforeEmpty=emptyFeed.storage.get(STORAGE);
 await emptyFeed.get('autoRun').onclick();
 assert.match(emptyFeed.get('autoMorningStatus').textContent,
  /JRDB番組0R。開催なし・提供前・資料不足の区別は未確認/);
 assert.match(emptyFeed.get('autoProgrammeCoverage').textContent,
  /開催なしとは断定できません/);
 assert.match(emptyFeed.get('autoSummary').textContent,
  /0R中、研究用自動案 0R／見送り 0R/);
 assert.match(emptyFeed.get('autoReadProof').textContent,
  /番組0R・予想未作成.*照会 1回/);
 assert.match(emptyFeed.get('autoReadProof').textContent,
  /出走馬・調教・近走・馬場は照会していません/);
 assert.match(emptyFeed.get('autoStatus').textContent,
  /番組0R・予想未作成/);
 assert.doesNotMatch(emptyFeed.get('autoStatus').textContent,
  /暫定評価を自動生成しました|開催なしが確定/);
 assert.equal(emptyFeed.storage.get(STORAGE),beforeEmpty);
 assert.equal(emptyFeed.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 const tamperedPassport=resultWith('c'.repeat(64));
 tamperedPassport.sourcePassport.races[0].verifiedFactorCount=10;
 a.setServerRaw(tamperedPassport);
 const beforePassportFail=a.storage.get(STORAGE);
 await a.get('autoRun').onclick();
 assert.match(a.get('autoTenStatus').textContent,/確認できません/);
 assert.equal(a.storage.get(STORAGE),beforePassportFail);
 assert.match(a.get('autoSourceSummary').textContent,/取得に失敗しました/);
 assert.match(a.get('autoMorningStatus').textContent,/新しい暫定予想は表示していません/);
 assert.match(a.get('autoOperationalNext').textContent,/取得失敗・新規予想なし/);
 assert.match(a.get('autoProgrammeCoverage').textContent,/取得失敗：開催場別R数は確認できません/);
 assert.match(a.get('autoRecordSafety').textContent,/新規記録なし/);
 assert.match(a.get('autoFixedConsistency').textContent,/再分析結果は未確認/);
 // Do not rerun the original receipt: first-write-wins is intentional.
 // The next test below supplies its own response and preserves this record.
 assert.match(a.get('autoSavedStatus').textContent,/再分析に失敗.*固定済み研究記録 1R/);
 assert.equal(a.get('autoRaces').children.length,0);
 assert.equal(a.get('autoVenues').children.length,0);
 assert.equal(a.get('autoHoldReasons').children.length,0);

 // Save-first: iPhone quota refusal must hide unpersisted 3連単.
 const quota=boot();
 await new Promise(resolve=>setImmediate(resolve));
 quota.storage.delete(STORAGE);
 quota.setStorageWritable(false);
 await quota.get('autoRun').onclick();
 assert.equal(quota.storage.has(STORAGE),false);
 assert.equal(quota.get('autoRaces').children.length,0);
 assert.equal(quota.get('autoVenues').children.length,0);
 assert.equal(quota.get('autoRacePick').disabled,true);
 assert.match(quota.get('autoStatus').textContent,/端末保存失敗/);
 assert.match(quota.get('autoSavedStatus').textContent,/保存はできませんでした/);
 assert.match(quota.get('autoOperationalNext').textContent,/端末保存失敗/);
 assert.equal(quota.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // A retry BEFORE the off time makes a single immutable original.
 quota.setStorageWritable(true);
 await quota.get('autoRun').onclick();
 assert.equal(JSON.parse(quota.storage.get(STORAGE)).length,1);
 assert.equal(quota.get('autoRaces').children.length,1);
 assert.ok(quota.get('autoRaces').children[0].children[0].children.some(
  x=>x.className==='formation'));
 assert.match(quota.get('autoSavedStatus').textContent,/新規 1R/);
 // Some WebKit storage failures may not throw. The exact new JSON
 // must round-trip before a betting-style research formation is visible.
 for(const mode of ['silent-drop','truncate']){
  const roundTrip=boot();
  await new Promise(resolve=>setImmediate(resolve));
  roundTrip.storage.delete(STORAGE);
  roundTrip.setStorageWriteMode(mode);
  await roundTrip.get('autoRun').onclick();
  assert.equal(roundTrip.get('autoRaces').children.length,0);
  assert.equal(roundTrip.get('autoRacePick').disabled,true);
  assert.match(roundTrip.get('autoStatus').textContent,/端末保存失敗/);
  assert.match(roundTrip.get('autoSavedStatus').textContent,/保存はできませんでした/);
  assert.equal(roundTrip.storage.has('keiba-nine-owner-real-purchases-v1'),false);
  if(mode==='silent-drop'){
   assert.equal(roundTrip.storage.has(STORAGE),false);
   roundTrip.setStorageWriteMode('normal');
   await roundTrip.get('autoRun').onclick();
   assert.equal(JSON.parse(roundTrip.storage.get(STORAGE)).length,1);
   assert.ok(roundTrip.get('autoRaces').children[0].children[0].children.some(
    x=>x.className==='formation'));
  }else{
   assert.throws(()=>JSON.parse(roundTrip.storage.get(STORAGE)));
   // Do not automatically overwrite a corrupted receipt: backup/recovery
   // requires an explicit owner decision and no new postoff ticket.
   roundTrip.setStorageWriteMode('normal');
   const corrupted=roundTrip.storage.get(STORAGE);
   await roundTrip.get('autoRun').onclick();
   assert.equal(roundTrip.storage.get(STORAGE),corrupted);
   assert.equal(roundTrip.get('autoRaces').children.length,0);
  }
 }
 // A silently ignored 36R write must preserve the one *earlier* signed
 // race, while withholding all 35 newly generated formations.
 const staleWrite=boot();
 await new Promise(resolve=>setImmediate(resolve));
 const originalSingle=staleWrite.storage.get(STORAGE);
 staleWrite.setServerRaw(full36EligibleDrafts());
 staleWrite.setStorageWriteMode('silent-drop');
 await staleWrite.get('autoRun').onclick();
 assert.equal(staleWrite.storage.get(STORAGE),originalSingle);
 assert.equal(staleWrite.get('autoRaces').children.length,0);
 assert.equal(staleWrite.get('autoHistory').children.length,1);
 assert.match(staleWrite.get('autoHistoryStatus').textContent,/固定 1R/);
 assert.match(staleWrite.get('autoStatus').textContent,/端末保存失敗/);
 assert.equal(staleWrite.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 staleWrite.setStorageWriteMode('normal');
 await staleWrite.get('autoRun').onclick();
 assert.equal(JSON.parse(staleWrite.storage.get(STORAGE)).length,36);
 assert.match(staleWrite.get('autoFixedConsistency').textContent,/一致 36R/);
 assert.equal(staleWrite.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // A provisional draft without its server signature cannot be shown.
 const unsigned=boot();
 await new Promise(resolve=>setImmediate(resolve));
 unsigned.storage.delete(STORAGE);
 const noSignature=resultWith('a'.repeat(64));
 noSignature.researchReceipts=[];
 noSignature.researchReceiptCount=0;
 unsigned.setServerRaw(noSignature);
 await unsigned.get('autoRun').onclick();
 assert.equal(unsigned.storage.has(STORAGE),false);
 assert.equal(unsigned.get('autoRaces').children.length,0);
 assert.match(unsigned.get('autoSavedStatus').textContent,/保存はできませんでした/);
 const firstSave=JSON.parse(a.storage.get(STORAGE));
 assert.equal(firstSave.length,1);
 // A receipt with the correct horses but an off-time that differs
 // from the race in the validated draft cannot be shown or stored.
 const timeShift=boot();
 await new Promise(resolve=>setImmediate(resolve));
 timeShift.storage.delete(STORAGE);
 const wrongOff=resultWith('a'.repeat(64));
 wrongOff.researchReceipts[0].snapshot.scheduledOffAt=
  '2099-01-01T13:00:00+09:00';
 timeShift.setServerRaw(wrongOff);
 await timeShift.get('autoRun').onclick();
 assert.equal(timeShift.storage.has(STORAGE),false);
 assert.equal(timeShift.get('autoRaces').children.length,0);
 assert.match(timeShift.get('autoSavedStatus').textContent,/保存はできませんでした/);
 assert.equal(timeShift.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // A malformed or repeated receipt from ANOTHER DATE must stop any new
 // appends without deleting the existing archive or touching purchases.
 const crossDay=boot();
 await new Promise(r=>setImmediate(r));
 const base=JSON.parse(crossDay.storage.get(STORAGE));
 const foreign=structuredClone(base[0]);
 foreign.snapshot.date='2099-01-02';
 foreign.snapshot.lockedAt='2099-01-02T09:00:00+09:00';
 foreign.snapshot.scheduledOffAt='2099-01-02T12:00:00+09:00';
 const validCrossDay=JSON.stringify([...base,foreign]);
 crossDay.storage.set(STORAGE,validCrossDay);
 await crossDay.get('autoRun').onclick();
 assert.equal(crossDay.storage.get(STORAGE),validCrossDay);
 assert.match(crossDay.get('autoSavedStatus').textContent,/新規 0R/);
 assert.equal(crossDay.get('autoRaces').children[0].children[0].children.some(
  x=>x.className==='formation'),true);
 for(const mutated of [
  [...base,foreign,structuredClone(foreign)],
  [...base,{...foreign,signature:'invalid-signature'}],
  [...base,{...foreign,snapshot:{
   ...foreign.snapshot,trifectaTickets:[[1,2,3],[1,2,3]]
  }}],
  [...base,{...foreign,snapshot:{
   ...foreign.snapshot,lockedAt:'2099-01-02T13:00:00+09:00'
  }}],
 ]){
  const saved=JSON.stringify(mutated);
  crossDay.storage.set(STORAGE,saved);
  await crossDay.get('autoRun').onclick();
  assert.equal(crossDay.storage.get(STORAGE),saved,
   'invalid past ledger must remain untouched for owner recovery');
  assert.match(crossDay.get('autoSavedStatus').textContent,/保存はできませんでした/);
  assert.match(crossDay.get('autoRecordSafety').textContent,/新規固定失敗/);
  assert.match(crossDay.get('autoFixedConsistency').textContent,/保存記録の確認が必要/);
  assert.equal(crossDay.get('autoRaces').children.length,0,
   'failed persistent receipt gate must not render any new race card');
  assert.equal(crossDay.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 }
 crossDay.storage.set(STORAGE,validCrossDay);
 assert.match(a.get('autoHistoryStatus').textContent,/固定 1R/);
 assert.equal(a.get('autoHistory').children.length,1);
 const history=a.get('autoHistory').children[0];
 assert.match(history.children[0].textContent,/3連単 40点/);
 assert.match(history.children[2].textContent,/1着候補：1・2番/);
 assert.match(history.children[5].textContent,/1→2→3/);
 assert.equal(firstSave[0].signature,'a'.repeat(64));
 assert.equal(firstSave[0].snapshot.trifectaTickets.length,40);
 // Authenticated on-demand verification of frozen receipts is deliberately
 // stateless. The client may not mistake it for persistent server storage,
 // actual purchases, ROI or an independently confirmed race schedule.
 const verifyBtn=a.get('autoReceiptVerify');
 assert.equal(a.get('autoDay').value,date);
 const requestsBeforeProof=a.requests.length;
 const unchangedBeforeProof=a.storage.get(STORAGE);
 assert.match(a.get('autoReceiptVerifyStatus').textContent,/未確認/);
 await verifyBtn.onclick();
 const receiptProofs=a.requests.filter(x=>
  x.url==='/api/owner-100yen-verify-receipts');
 assert.equal(receiptProofs.length,1);
 assert.equal(a.requests.length,requestsBeforeProof+1);
 assert.equal(receiptProofs[0].options.method,'POST');
 assert.equal(receiptProofs[0].options.credentials,'same-origin');
 assert.equal(receiptProofs[0].options.headers['X-Keiba-Request'],'private');
 assert.equal(receiptProofs[0].options.headers['Content-Type'],'application/json');
 assert.deepEqual(Object.keys(JSON.parse(receiptProofs[0].options.body)).sort(),
  ['date','receipts']);
 assert.match(a.get('autoReceiptVerifyStatus').textContent,/照合成功：1R/);
 assert.match(a.get('autoReceiptVerifyStatus').textContent,/サーバー保存は未検証/);
 assert.equal(a.storage.get(STORAGE),unchangedBeforeProof);
 a.setReceiptVerificationOk(false);
 await verifyBtn.onclick();
 assert.match(a.get('autoReceiptVerifyStatus').textContent,/確認できませんでした/);
 assert.equal(a.storage.get(STORAGE),unchangedBeforeProof);
 a.setReceiptVerificationOk(true);
 // A locally modified ticket must never be silently accepted by the server.
 const replacedRecord=JSON.parse(unchangedBeforeProof);
 replacedRecord[0].signature='f'.repeat(64);
 a.storage.set(STORAGE,JSON.stringify(replacedRecord));
 await verifyBtn.onclick();
 assert.match(a.get('autoReceiptVerifyStatus').textContent,/確認できませんでした/);
 assert.equal(a.storage.get(STORAGE),JSON.stringify(replacedRecord));
 a.storage.set(STORAGE,unchangedBeforeProof);
 // A selected day without receipts never sends any verification request.
 a.get('autoDay').value='2099-01-02';
 a.get('autoDay').onchange();
 const afterDaySwitch=a.requests.length;
 await verifyBtn.onclick();
 assert.equal(a.requests.length,afterDaySwitch);
 assert.match(a.get('autoReceiptVerifyStatus').textContent,/ありません/);
 a.get('autoDay').value='2099-01-01';
 a.get('autoDay').onchange();
 assert.equal(a.storage.get(STORAGE),unchangedBeforeProof);

 // Server archive viewer must be strictly opt-in and must never
 // create/replace research receipts, or claim disabled Postgres is enabled.
 assert.equal(a.requests.filter(x=>x.url.startsWith('/api/owner-archive-read?')).length,0);
 const savedBeforeArchive=a.storage.get(STORAGE);
 const archiveBtn=a.get('autoArchiveRead');
 await archiveBtn.onclick();
 assert.match(a.get('autoArchiveStatus').textContent,/永続保存は未設定/);
 assert.equal(a.get('autoArchiveRaces').children.length,0);
 assert.equal(a.storage.get(STORAGE),savedBeforeArchive);
 let archiveCalls=a.requests.filter(x=>
  x.url.startsWith('/api/owner-archive-read?'));
 assert.equal(archiveCalls.length,1);
 assert.equal(archiveCalls[0].url,'/api/owner-archive-read?date=2099-01-01');
 assert.equal(archiveCalls[0].options.credentials,'same-origin');
 a.setArchiveReady(true);
 await archiveBtn.onclick();
 archiveCalls=a.requests.filter(x=>
  x.url.startsWith('/api/owner-archive-read?'));
 assert.equal(archiveCalls.length,2);
 assert.match(a.get('autoArchiveStatus').textContent,/サーバー保存済みの研究記録 1R/);
 assert.match(a.get('autoArchiveStatus').textContent,/iPhoneには書き戻していません/);
 assert.equal(a.get('autoArchiveRaces').children.length,1);
 assert.match(a.get('autoArchiveRaces').children[0].children[0].textContent,/東京 1R.*40点/);
 assert.equal(a.storage.get(STORAGE),savedBeforeArchive);
 a.setArchiveCorrupt(true);
 await archiveBtn.onclick();
 assert.match(a.get('autoArchiveStatus').textContent,/安全に確認できません/);
 assert.equal(a.get('autoArchiveRaces').children.length,0);
 assert.equal(a.storage.get(STORAGE),savedBeforeArchive);
 a.setArchiveCorrupt(false);
 a.get('autoDay').value='2099-01-02';
 a.get('autoDay').onchange();
 const archiveBeforeDate=a.requests.length;
 await archiveBtn.onclick();
 assert.equal(a.requests.length,archiveBeforeDate+1);
 assert.match(a.get('autoArchiveStatus').textContent,/この開催日のサーバー保存済み/);
 a.get('autoDay').value='2099-01-01';
 a.get('autoDay').onchange();
 assert.equal(a.storage.get(STORAGE),savedBeforeArchive);
 // A later forecast is NOT allowed to overwrite the earlier frozen receipt.
 a.setServer(resultWith('b'.repeat(64)));
 await a.get('autoRun').onclick();
 assert.equal(JSON.parse(a.storage.get(STORAGE))[0].signature,'a'.repeat(64));
 assert.match(a.get('autoSavedStatus').textContent,/新規 0R/);
 assert.equal(a.get('autoHistory').children.length,1);
 assert.match(a.get('autoFixedConsistency').textContent,/今回の暫定案と馬番が一致 1R/);
 // Real Saturday failure mode: the provider returns a NEW but perfectly
 // shaped 40-point formation after a prior signed 40-point first write.
 // The newer formation must NOT be mistaken for the frozen prestart picks.
 const changed=resultWith('c'.repeat(64));
 const secondChanged=[1,2,3,4,6];
 const laterTickets=[];
 for(const firstNumber of [1,2])
  for(const secondNumber of secondChanged)
   for(const thirdNumber of [1,2,3,4,5,6,7])
    if(new Set([firstNumber,secondNumber,thirdNumber]).size===3)
     laterTickets.push([firstNumber,secondNumber,thirdNumber]);
 assert.equal(laterTickets.length,40);
 changed.races[0].second=secondChanged;
 changed.races[0].tickets=laterTickets;
 changed.researchReceipts[0].snapshot.trifectaTickets=structuredClone(laterTickets);
 const fixedBeforeConflict=a.storage.get(STORAGE),callsBeforeConflict=a.requests.length;
 a.setServerRaw(changed);
 await a.get('autoRun').onclick();
 assert.equal(a.requests.length,callsBeforeConflict+1);
 assert.equal(a.storage.get(STORAGE),fixedBeforeConflict);
 assert.match(a.get('autoSavedStatus').textContent,/新規 0R/);
 assert.match(a.get('autoFixedConsistency').textContent,/買い目の不一致 1R/);
 assert.match(a.get('autoMorningStatus').textContent,
  /発走前の研究用3連単下書き 0R/);
 assert.match(a.get('autoMorningStatus').textContent,
  /固定済み記録との不一致・確認保留で新案非表示 1R/);
 assert.match(a.get('autoStatus').textContent,
  /固定記録の確認が必要・新案非表示/);
 assert.doesNotMatch(a.get('autoStatus').textContent,
  /発走前の研究用暫定案 1Rを確認/);
 assert.match(a.get('autoOperationalNext').textContent,/固定記録の確認が必要/);
 assert.match(a.get('autoOperationalNext').textContent,/照合保留・不一致 1R/);
 assert.match(a.get('autoFixedConsistency').textContent,/最初の買い目を確認/);
 assert.equal(a.get('autoVenues').children.some(x=>x.dataset.mode==='drafts'),false);
 assert.match(a.get('autoSummary').textContent,/研究用自動案 0R/);
 const changedCard=a.get('autoRaces').children[0].children[0];
 assert.equal(changedCard.children.some(x=>x.className==='formation'),false);
 assert.ok(changedCard.children.some(x=>
  /以前の固定買い目と不一致/.test(x.textContent)),
  'manual entry link does not conceal the immutable original receipt warning');
 assert.equal(a.get('autoHistory').children.length,1);
 assert.match(a.get('autoHistory').children[0].children[5].textContent,/1→2→3/);
 a.setServer(resultWith('b'.repeat(64)));
 await a.get('autoRun').onclick();
 assert.match(a.get('autoFixedConsistency').textContent,/今回の暫定案と馬番が一致 1R/);
 assert.equal(a.get('autoRaces').children[0].children[0].children.some(x=>x.className==='formation'),true);
 assert.equal(a.storage.get(STORAGE),fixedBeforeConflict);
 // An actual JRDB HTTP failure must show an error instead of stale new
 // picks while leaving first-write tickets readable for backup/signing.
 a.setAutoDraftOk(false);
 const reqBeforeNetworkError=a.requests.length;
 await a.get('autoRun').onclick();
 assert.equal(a.requests.length,reqBeforeNetworkError+1);
 assert.equal(a.get('autoRaces').children.length,0);
 assert.equal(a.get('autoVenues').children.length,0);
 assert.match(a.get('autoMorningStatus').textContent,/新しい暫定予想は表示していません/);
 assert.match(a.get('autoOperationalNext').textContent,/取得失敗・新規予想なし/);
 assert.match(a.get('autoProgrammeCoverage').textContent,/取得失敗：開催場別R数は確認できません/);
 assert.match(a.get('autoRecordSafety').textContent,/新規記録なし/);
 assert.match(a.get('autoSavedStatus').textContent,/再分析に失敗.*固定済み研究記録 1R/);
 assert.match(a.get('autoHistoryStatus').textContent,/発走前固定 1R/);
 assert.equal(a.get('autoHistory').children.length,1);
 assert.equal(a.storage.get(STORAGE),fixedBeforeConflict);
 a.setAutoDraftOk(true);
 await a.get('autoRun').onclick();
 assert.match(a.get('autoFixedConsistency').textContent,/今回の暫定案と馬番が一致 1R/);
 assert.equal(a.storage.get(STORAGE),fixedBeforeConflict);
 // Invalid graded/threshold payloads must never be rendered as 10-factor
 // finished predictions or be saved as new signed receipts.
 const beforeInvalidTen=a.storage.get(STORAGE);
 const badTen=resultWith('a'.repeat(64));
 badTen.tenFactorPreview.factors[0].weight=99;
 a.setServerRaw(badTen);
 await a.get('autoRun').onclick();
 assert.match(a.get('autoTenStatus').textContent,/確認できません/);
 assert.equal(a.get('autoTenWeights').children.length,0);
 assert.equal(a.storage.get(STORAGE),beforeInvalidTen);
 // Declared factor weights must agree with the actual 10-slot grades,
 // not just the headline policy weights. Reject tampered readiness reports
 // without touching the already-frozen first receipt.
 const badWeightCapacity=resultWith('a'.repeat(64));
 badWeightCapacity.tenFactorPreview.races[0].horses[0].unassessedWeightCapacity=0;
 a.setServerRaw(badWeightCapacity);
 await a.get('autoRun').onclick();
 assert.match(a.get('autoTenStatus').textContent,/確認できません/);
 assert.equal(a.storage.get(STORAGE),beforeInvalidTen);
 const badMissingPriority=resultWith('a'.repeat(64));
 badMissingPriority.tenFactorPreview.races[0].horses[0].priorityMissingFactors.reverse();
 a.setServerRaw(badMissingPriority);
 await a.get('autoRun').onclick();
 assert.match(a.get('autoTenStatus').textContent,/確認できません/);
 assert.equal(a.storage.get(STORAGE),beforeInvalidTen);
 // A corrupt current-going source must not be displayed as a trusted
 // racing condition or cause any new receipt write.
 const badCondition=resultWith('a'.repeat(64));
 badCondition.raceContext.races[0].going='unsupported';
 a.setServerRaw(badCondition);
 await a.get('autoRun').onclick();
 assert.match(a.get('autoTenStatus').textContent,/確認できません/);
 assert.equal(a.storage.get(STORAGE),beforeInvalidTen);
 // Venue and R are not enough: a forged prior-day condition must be
 // rejected before any new receipt is stored or forecast is displayed.
 const wrongGoingDate=resultWith('a'.repeat(64));
 wrongGoingDate.raceContext.date='2098-12-31';
 a.setServerRaw(wrongGoingDate);
 await a.get('autoRun').onclick();
 assert.match(a.get('autoTenStatus').textContent,/確認できません/);
 assert.equal(a.storage.get(STORAGE),beforeInvalidTen);
 // A bad response signature must not mutate frozen picks or purchases.
 const corrupted=resultWith('not-an-authentic-signature');
 a.setServer(corrupted);
 const before=a.storage.get(STORAGE);
 await a.get('autoRun').onclick();
 assert.equal(a.storage.get(STORAGE),before);
 assert.match(a.get('autoSavedStatus').textContent,/保存はできませんでした/);
 assert.match(a.get('autoRecordSafety').textContent,/端末への新規固定失敗/);
 assert.equal(a.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // A malformed runner source holds only that race and never saves tickets.
 const bad=research();
 bad.races=[{...bad.races[0],status:'hold',reason:'invalid_two_factor',
  validationIssue:'runner_shape',runners:[],first:[],second:[],third:[],
  tickets:[],points:0,amountYen:0}];
 bad.draftCount=0;bad.holdCount=1;bad.holdReasons={invalid_two_factor:1};
 bad.researchReceipts=[];bad.researchReceiptCount=0;
 a.setServer(bad);
 await a.get('autoRun').onclick();
 assert.match(a.get('autoRaces').children[0].children[0].children[2].textContent,/馬番別資料の形式/);
 assert.equal(a.storage.get(STORAGE),before);
 // An older archived formation wins over a changed reanalysis. No newer
 // selection is exposed as a draft or written to this device.
 const conflict=research();
 conflict.races=[{...conflict.races[0],status:'hold',
   reason:'archived_earlier_draft',runners:[],first:[],second:[],
   third:[],tickets:[],points:0,amountYen:0}];
 conflict.draftCount=0;conflict.holdCount=1;
 conflict.holdReasons={archived_earlier_draft:1};
 conflict.archiveEnabled=true;conflict.archiveRecordCount=1;
 conflict.archiveConflictCount=1;
 conflict.researchReceipts=[];conflict.researchReceiptCount=0;
 a.setServer(conflict);
 await a.get('autoRun').onclick();
 assert.match(a.get('autoSummary').textContent,/既存の固定買い目を優先 1R/);
 assert.match(a.get('autoRaces').children[0].children[0].children[2].textContent,/先にサーバーへ固定済み/);
 assert.equal(a.storage.get(STORAGE),before);
 // No new prestart forecast means no new record, not a fabricated loss.
 const empty=research();
 empty.races=[{...empty.races[0],status:'hold',reason:'after_provisional_off',
  first:[],second:[],third:[],tickets:[],points:0,amountYen:0}];
 empty.draftCount=0;empty.holdCount=1;empty.holdReasons={after_provisional_off:1};
 empty.researchReceipts=[];empty.researchReceiptCount=0;
 a.setServer(empty);
 await a.get('autoRun').onclick();
 assert.equal(a.storage.get(STORAGE),before);
 assert.match(a.get('autoSavedStatus').textContent,/ありません/);
 assert.match(a.get('autoMorningStatus').textContent,/研究用3連単下書き 0R／見送り 1R/);
 assert.match(a.get('autoOperationalNext').textContent,/全1R見送り/);
 assert.match(a.get('autoOperationalNext').textContent,/主な理由：発走済み 1R/);
 assert.match(a.get('autoOperationalNext').textContent,/無理に3連単を作りません/);
 assert.match(a.get('autoMorningStatus').textContent,/買い目を無理に作りません/);
 assert.equal(a.get('autoVenues').children.filter(x=>x.dataset.mode==='drafts').length,0);
 // A date switch while a slow fetch is in flight must remain operable,
 // and older data must not silently overwrite the selected day's status.
 const b=boot();
 await new Promise(r=>setImmediate(r));
 let release;
 const pause=new Promise(resolve=>{release=resolve});
 b.waitNextFetch(pause);
 const stale=b.get('autoRun').onclick();
 assert.equal(b.get('autoRun').disabled,true);
 b.get('autoDay').value='2099-01-02';
 b.get('autoDay').onchange();
 assert.equal(b.get('autoRun').disabled,false);
 assert.equal(b.get('autoHistoryAudit').disabled,true);
 assert.equal(b.get('autoHistoryAuditRaces').children.length,0);
 assert.equal(b.get('autoWatchResultCheck').disabled,true);
 assert.match(b.get('autoSavedStatus').textContent,/ありません/);
 assert.equal(b.get('autoHistory').children.length,0);
 release();
 await stale;
 assert.equal(b.get('autoSummary').textContent,'未取得');
 assert.match(b.get('autoProgrammeCoverage').textContent,/まだ確認していません/);
 assert.match(b.get('autoRecordSafety').textContent,/まだ確認していません/);
 assert.match(b.get('autoOperationalNext').textContent,/当日の取得結果を確認中/);
 assert.match(b.get('autoMorningStatus').textContent,/取得結果を確認中/);
 b.get('autoDay').value='2099-01-01';
 b.get('autoDay').onchange();
 assert.match(b.get('autoSavedStatus').textContent,/固定済み研究記録 1R/);
 assert.equal(b.get('autoHistory').children.length,1);
 assert.equal(b.get('autoRun').disabled,false);
 // A long-running PWA that crosses midnight should select the new JST day
 // exactly once when visible, without background polling.
 const c=boot();
 await new Promise(r=>setImmediate(r));
 const nextDay=resultWith('d'.repeat(64));
 nextDay.date='20990102';
 nextDay.raceContext.date='20990102'; // same target day on live API response
 nextDay.researchReceipts[0].snapshot.date='2099-01-02';
 nextDay.researchReceipts[0].snapshot.lockedAt='2099-01-02T09:00:00+09:00';
 nextDay.researchReceipts[0].snapshot.scheduledOffAt='2099-01-02T12:00:00+09:00';
 c.setServer(nextDay);
 c.advanceClock('2099-01-01T16:00:00Z');
 c.resume();
 await new Promise(r=>setImmediate(r));
 assert.equal(c.get('autoDay').value,'2099-01-02');
 assert.equal(c.requests.length,1,
  'weekday midnight resume does not trigger a paid query');
 // Jan 2 in the fixture is Friday, when the next day's Saturday preview
 // is now advertised without any hidden provider read.
 assert.match(c.get('autoStatus').textContent,/金曜・明日 2099-01-03/);
 await c.get('autoRun').onclick();
 assert.equal(c.requests.length,2,'manual weekday race query still works');
 assert.equal(c.get('autoHistory').children.length,1);
 c.resume();
 assert.equal(c.requests.length,2);
 // A deliberately chosen old date cannot be replaced by resume events.
 c.get('autoDay').value='2099-01-01';c.get('autoDay').onchange();
 c.advanceClock('2099-01-02T16:00:00Z');
 c.resume();
 assert.equal(c.get('autoDay').value,'2099-01-01');
 assert.equal(c.requests.length,2);
 // A full Sunday: 36 race selectors, no extra JRDB calls or synthetic
 // post-off grades. Selecting a different track never mutates first-write
 // receipt, nor can a malformed stale selection choose another race.
 const full=boot();
 await new Promise(r=>setImmediate(r));
 full.setServerRaw(full36RaceDraft());
 await full.get('autoRun').onclick();
 assert.match(full.get('autoSummary').textContent,/36R中、研究用自動案 1R／見送り 35R/);
 // A real-looking 36R day should initially show its single research
 // draft, rather than 35 holds ahead of the actual candidate.
 assert.equal(full.get('autoRaces').children[0].children.length,1);
 assert.match(full.get('autoViewingStatus').textContent,/下書き 1Rを表示/);
 assert.equal(full.get('autoVenues').children.at(-1)['aria-pressed'],'true');
 assert.equal(full.get('autoRaces').children[0].children[0].children.some(
  x=>x.className==='formation'),true);
 assert.match(full.get('autoTrackWorkouts').textContent,
  /馬別の仮評価を表示できる 1\/36R/);
 // The all-venue tab must still expose every held race without an API call.
 const beforeExpand=full.requests.length;
 full.get('autoVenues').children[0].onclick();
 assert.equal(full.requests.length,beforeExpand);
 assert.equal(full.get('autoRaces').children[0].children.length,36);
 const heldRace=full.get('autoRaces').children[0].children[1];
 const heldManual=heldRace.children.find(node=>node.className==='manual-entry-link');
 assert.equal(heldManual.href,
  '/my-tickets#select=v1&date=2099-01-01&track=%E6%9D%B1%E4%BA%AC&race=2');
 assert.match(heldRace.children[0].textContent,/見送り/);
 assert.equal(heldRace.children.some(x=>x.className==='formation'),false);
 const fullBeforeShortcut=full.requests.length;
 const fullBeforeStore=full.storage.get(STORAGE);
 assert.match(full.get('autoDraftShortcut').textContent,/買い目あり 1Rだけ見る（東京 1R）/);
 full.get('autoDraftShortcut').onclick();
 assert.equal(full.get('autoRaces').children[0].children.length,1);
 assert.match(full.get('autoViewingStatus').textContent,/選択中：東京 1R/);
 assert.equal(full.get('autoRaces').children[0].children[0].open,true);
 assert.equal(full.requests.length,fullBeforeShortcut);
 assert.equal(full.storage.get(STORAGE),fullBeforeStore);
 full.get('autoVenues').children[0].onclick(); // Restore all 36 for prior tests.
 assert.equal(full.get('autoRaces').children[0].children.length,36);
 assert.match(full.get('autoMorningStatus').textContent,/番組 36R／発走前の研究用3連単下書き 1R／見送り 35R/);
 assert.match(full.get('autoOperationalNext').textContent,/全36R中、研究用3連単 1R／見送り 35R/);
 assert.match(full.get('autoMorningStatus').textContent,/サーバー永続保存は未設定/);
 assert.match(full.get('autoHoldBreakdown').textContent,
  /見送り 35Rの内訳.*暫定発走時刻経過 35R/);

 assert.match(full.get('autoProgrammeCoverage').textContent,/JRDB番組：36R／3場/);
 for(const venue of ['東京','京都','福島'])
  assert.match(full.get('autoProgrammeCoverage').textContent,
   new RegExp(venue+' 12\\/12R（1〜12Rすべて検出）'));
 assert.match(full.get('autoRecordSafety').textContent,/この端末に 1R（署名は未検証）/);
 const draftOnly36=full.get('autoVenues').children.at(-1);
 assert.match(draftOnly36.textContent,/下書きのみ 1R/);
 const beforeDraftFilter36=full.requests.length;
 const beforeDraftStore36=full.storage.get(STORAGE);
 draftOnly36.onclick();
 assert.equal(full.get('autoRaces').children[0].children.length,1);
 assert.match(full.get('autoRaces').children[0].children[0].children[0].textContent,/東京 1R 研究用自動案 40点/);
 assert.equal(full.requests.length,beforeDraftFilter36);
 assert.equal(full.storage.get(STORAGE),beforeDraftStore36);
 full.get('autoVenues').children[0].onclick();
 const all36=full.get('autoRacePick');
 assert.equal(all36.disabled,false);
 assert.equal(all36.children.length,37);
 assert.match(full.get('autoViewingStatus').textContent,/全場 36R/);
 const paidRequestsBeforePick=full.requests.length;
 const archivedBeforePick=full.storage.get(STORAGE);
 all36.value='京都|12';
 all36.onchange();
 assert.equal(full.get('autoRaces').children[0].children.length,1);
 assert.match(full.get('autoViewingStatus').textContent,/京都 12R/);
 assert.match(full.get('autoRaces').children[0].children[0].children[0].textContent,/京都 12R 見送り/);
 const heldPanel=full.get('autoRaces').children[0].children[0].children.find(
  x=>x.className==='source-passport');
 assert.ok(heldPanel);
 assert.match(heldPanel.children[0].textContent,/正式採点0\/10/);
 const nextHeld=heldPanel.children.find(x=>x.className==='source-next');
 assert.ok(nextHeld);
 assert.ok(!nextHeld.children.some(x=>/調教の仮評価不足 0頭/.test(x.textContent||'')));
 assert.equal(full.requests.length,paidRequestsBeforePick);
 assert.equal(full.storage.get(STORAGE),archivedBeforePick);
 full.get('autoVenues').children[1].onclick();
 assert.equal(all36.value,'');
 assert.match(full.get('autoViewingStatus').textContent,/東京 12R/);
 assert.equal(full.get('autoRaces').children[0].children.length,12);
 full.get('autoVenues').children[0].onclick();
 assert.equal(full.get('autoRaces').children[0].children.length,36);
 assert.equal(full.requests.length,paidRequestsBeforePick);
 assert.equal(full.storage.get(STORAGE),archivedBeforePick);
 // A smaller one-venue 12R day with only one eligible draft must also
 // open on that draft; 11 held races stay available from the 全場 tab.
 // Navigating either view must neither re-read JRDB nor mutate receipts.
 const smallDay=full36RaceDraft();
 smallDay.races=smallDay.races.slice(0,12);
 smallDay.raceCount=12;smallDay.draftCount=1;smallDay.holdCount=11;
 smallDay.holdReasons={after_provisional_off:11};
 smallDay.tenFactorPreview.races=smallDay.tenFactorPreview.races.slice(0,12);
 smallDay.tenFactorPreview.raceCount=12;
 smallDay.raceContext.races=smallDay.raceContext.races.slice(0,12);
 smallDay.raceContext.raceCount=12;
 smallDay.raceContext.courseInfoPresentCount=12;
 smallDay.raceContext.goingAvailableCount=12;
 smallDay.sourcePassport.races=smallDay.sourcePassport.races.slice(0,12);
 smallDay.sourcePassport.raceCount=12;
 const small=boot();
 await new Promise(r=>setImmediate(r));
 small.setServerRaw(smallDay);
 await small.get('autoRun').onclick();
 assert.match(small.get('autoSummary').textContent,/12R中、研究用自動案 1R／見送り 11R/);
 assert.equal(small.get('autoRaces').children[0].children.length,1);
 assert.match(small.get('autoViewingStatus').textContent,/下書き 1Rを表示/);
 const smallRequests=small.requests.length;
 const smallStore=small.storage.get(STORAGE);
 small.get('autoVenues').children[0].onclick();
 assert.equal(small.get('autoRaces').children[0].children.length,12);
 small.get('autoVenues').children.at(-1).onclick();
 assert.equal(small.get('autoRaces').children[0].children.length,1);
 assert.equal(small.requests.length,smallRequests);
 assert.equal(small.storage.get(STORAGE),smallStore);
 assert.equal(small.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // Simulate the largest prestart page payload from the private HTTP
 // service: 36 separate 40-point receipts. After a refresh, none may grow,
 // turn into an actual purchase, or be hidden by a duplicated receipt.
 const allDrafts=boot();
 await new Promise(r=>setImmediate(r));
 allDrafts.setServerRaw(full36EligibleDrafts());
 const priorAll=allDrafts.storage.get(STORAGE);
 const requestsBefore36=allDrafts.requests.length;
 await allDrafts.get('autoRun').onclick();
 assert.equal(allDrafts.requests.length,requestsBefore36+1);
 assert.match(allDrafts.get('autoSummary').textContent,/36R中、研究用自動案 36R／見送り 0R/);
 assert.match(allDrafts.get('autoOperationalNext').textContent,/研究用下書きあり/);
 assert.match(allDrafts.get('autoProgrammeCoverage').textContent,/36R／3場/);
 assert.equal(allDrafts.get('autoRacePick').children.length,37);
 assert.equal(allDrafts.get('autoVenues').children.find(x=>
  x.dataset.mode==='drafts')?.textContent,'下書きのみ 36R');
 const nextDraft=allDrafts.get('autoNextDraft');
 assert.equal(nextDraft.disabled,false);
 assert.match(nextDraft.textContent,/次の下書きRへ（暫定発走時刻順）/);
 const beforeNextReads=allDrafts.requests.length;
 const beforeNextStore=allDrafts.storage.get(STORAGE);
 nextDraft.onclick();
 assert.equal(allDrafts.get('autoRacePick').value,'東京|1');
 assert.equal(allDrafts.get('autoRaces').children[0].children.length,1);
 assert.match(allDrafts.get('autoViewingStatus').textContent,/東京 1R/);
 nextDraft.onclick();
 assert.equal(allDrafts.get('autoRacePick').value,'東京|2');
 assert.equal(allDrafts.requests.length,beforeNextReads);
 assert.equal(allDrafts.storage.get(STORAGE),beforeNextStore);
 const frozen36=allDrafts.storage.get(STORAGE);
 const saved36=JSON.parse(frozen36);
 assert.equal(saved36.length,36);
 assert.equal(new Set(saved36.map(x=>x.snapshot.date+'|'+
  x.snapshot.track+'|'+x.snapshot.race)).size,36);
 assert.ok(saved36.every(x=>x.snapshot.trifectaTickets.length===40&&
  x.snapshot.actualPurchase===false));
 assert.equal(allDrafts.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 assert.match(allDrafts.get('autoSavedStatus').textContent,/新規 35R/);
 assert.match(allDrafts.get('autoFixedConsistency').textContent,/一致 36R/);
 allDrafts.get('autoRacePick').value='福島|12';
 allDrafts.get('autoRacePick').onchange();
 assert.match(allDrafts.get('autoViewingStatus').textContent,/福島 12R/);
 assert.equal(nextDraft.disabled,true,'last eligible draft has no next race');
 assert.match(nextDraft.textContent,/最後の下書きRです/);
 assert.equal(allDrafts.requests.length,beforeNextReads);
 assert.equal(allDrafts.storage.get(STORAGE),frozen36);
 const selectedCard=allDrafts.get('autoRaces').children[0].children[0];
 assert.ok(selectedCard.children.some(x=>x.className==='formation'));
 assert.equal(allDrafts.storage.get(STORAGE),frozen36);
 await allDrafts.get('autoRun').onclick();
 assert.equal(allDrafts.storage.get(STORAGE),frozen36);
 assert.match(allDrafts.get('autoSavedStatus').textContent,/新規 0R/);
 assert.equal(JSON.parse(allDrafts.storage.get(STORAGE)).length,36);
 assert.match(allDrafts.get('autoFixedConsistency').textContent,/一致 36R/);
 assert.equal(allDrafts.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // A real race day has different provisional off-times across venues.
 // Navigation must use the earlier cross-venue time, not Tokyo/京都/福島
 // programme listing order. No provider call, re-sign or purchase on tap.
 const orderedDay=full36EligibleDrafts();
 for(const [track,race,off] of [['京都',1,'10:00'],['福島',1,'11:00']]){
  const entry=orderedDay.races.find(r=>r.track===track&&r.race===race);
  const signed=orderedDay.researchReceipts.find(r=>
   r.snapshot.track===track&&r.snapshot.race===race);
  assert.ok(entry&&signed);
  entry.postTime=off;
  signed.snapshot.scheduledOffAt='2099-01-01T'+off+':00+09:00';
 }
 const timeNav=boot({manualWeekday:false,initialServerRaw:orderedDay});
 await timeNav.get('autoRun').onclick();
 const timeNavStore=timeNav.storage.get(STORAGE),timeNavReads=timeNav.requests.length;
 const nextOff=timeNav.get('autoNextDraft');
 assert.equal(nextOff.disabled,false);
 assert.match(nextOff.textContent,/暫定発走時刻順/);
 nextOff.onclick();
 assert.equal(timeNav.get('autoRacePick').value,'京都|1');
 nextOff.onclick();
 assert.equal(timeNav.get('autoRacePick').value,'福島|1');
 nextOff.onclick();
 assert.equal(timeNav.get('autoRacePick').value,'東京|1');
 assert.equal(timeNav.requests.length,timeNavReads);
 assert.equal(timeNav.storage.get(STORAGE),timeNavStore);
 assert.equal(timeNav.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // Equal 30:3 provisional scores are displayed as WHOLE groups.
 // The panel must not split a triple top tier into false 2-horse picks,
 // must not issue any receipt, or trigger new paid history calls.
 const tied=boot({initialServerRaw:tiedTwoFactorFixture()});
 await new Promise(r=>setImmediate(r));
 const tiedRace=tied.get('autoRaces').children[0].children[0];
 const tiedPanel=tiedRace.children.find(x=>x.className==='tie-group-study');
 assert.ok(tiedPanel,'a held tie needs a separate read-only group study');
 assert.match(tiedPanel.children[0].textContent,/同点の馬番グループを見る/);
 assert.match(tiedPanel.children[1].textContent,/仮比較第1群：1番・2番・3番（同評価・群内順位なし）/);
 assert.equal(tiedRace.children.some(x=>x.className==='formation'),false);
 assert.equal(tied.storage.has(STORAGE),false);
 assert.equal(tied.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 assert.equal(tied.requests.length,1,'tie display must not read a second source');
 const tiedPast=boot({
  initialServerRaw:tiedTwoFactorFixture(),
  initialClock:'2099-01-01T04:00:00Z'
 });
 await new Promise(r=>setImmediate(r));
 const pastRace=tiedPast.get('autoRaces').children[0].children[0];
 assert.equal(pastRace.children.some(x=>x.className==='tie-group-study'),false,
  'elapsed provisional off-time may not reconstruct a new tie study');
 assert.equal(tiedPast.storage.has(STORAGE),false);
 // 40-point historical cutoffs remain held. An unsigned 32-shape
 // exists when exactly ONE S leads four tied A + five tied B horses.
 // None of the signed tickets or 100-yen ROI is altered.
 const tied48=boot({initialServerRaw:heldTie48Fixture()});
 await new Promise(r=>setImmediate(r));
 const tied48Rows=tied48.get('autoHeldTie48Races').children;
 assert.equal(tied48Rows.length,1);
 assert.match(tied48Rows[0].children[0].textContent,/東京 1R.*研究用 32通り/);
 assert.match(tied48Rows[0].children[1].textContent,
  /1着候補 1／2着候補 1・2・3・4・5／3着候補 1・2・3・4・5・6・7・8・9・10/);
 assert.match(tied48.get('autoHeldTie48Hint').textContent,/48点以内参考 1R/);
 assert.equal(tied48.get('autoSummary').textContent.includes('見送り 1R'),true);
 assert.equal(tied48.storage.has(STORAGE),false);
 assert.equal(tied48.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 assert.equal(tied48.requests.length,1,'tie helper uses no additional provider call');
 const timer48=boot({simulateTimers:true,initialServerRaw:heldTie48Fixture()});
 await new Promise(r=>setImmediate(r));
 assert.equal(timer48.get('autoHeldTie48Races').children.length,1);
 assert.equal(timer48.timerCount(),1,
  'held-only research previews must arm a provisional off timer');
 const tieReads=timer48.requests.length;
 timer48.advanceClock('2099-01-01T03:00:01Z');
 timer48.fireTimer();
 assert.equal(timer48.get('autoHeldTie48Races').children.length,0);
 assert.equal(timer48.timerCount(),0);
 assert.equal(timer48.requests.length,tieReads,
  'the held preview timer may not make any provider calls');
 assert.equal(timer48.storage.has(STORAGE),false);
 const late48=boot({initialServerRaw:heldTie48Fixture(),
  initialClock:'2099-01-01T03:00:00Z'});
 await new Promise(r=>setImmediate(r));
 assert.equal(late48.get('autoHeldTie48Races').children.length,0);
 const forged48=heldTie48Fixture();
 forged48.heldTie48Research.races[0].second=[1,2,3,4];
 const bad48=boot({initialServerRaw:forged48});
 await new Promise(r=>setImmediate(r));
 assert.equal(bad48.get('autoHeldTie48Races').children.length,0);
 assert.equal(bad48.storage.has(STORAGE),false);
 // Source HTTP success is NOT evidence of present /tcy workout rows.
 // Distinguish empty source, wrong race keys, and identity mismatches.
 const deliveryFixture=(state)=>{
  const o=resultWith('f'.repeat(64));
  o.trainingSourceDelivery={
   version:'owner-training-source-delivery-1',date:day,raceCount:1,
   sourceReadCount:4,entryRowsReturned:7,entriesMatchedDayProgramme:7,
   trainingRowsReturned:0,trainingRowsKnownRace:0,
   trainingRowsCurrentRaceDate:0,trainingRacesWithRows:0,
   trainingLinkedRunners:0,trainingRunnersWithBothIndices:0,
   trainingRacesWithBothIndices:0,trainingIdentityConflicts:0,
   trainingDuplicateRunnerRows:0,recentRowsReturned:7,
   recentRowsCurrentRaceDate:7,status:state,
   researchOnly:true,privateOwnerOnly:true,officialJraVerified:false,
   scoreReady:false,predictionReady:false,bettingReady:false,
   newProviderRequests:0,retainedLicensedRows:false,
   changesExistingDrafts:false,changesExistingReceipts:false
  };
  return o;
 };
 const emptyWorkout=boot({initialServerRaw:deliveryFixture('training_empty_response')});
 await new Promise(r=>setImmediate(r));
 assert.match(emptyWorkout.get('autoTrainingFeedStatus').textContent,
  /出走馬 7頭／調教応答 0行.*両指数あり 0頭/);
 assert.match(emptyWorkout.get('autoTrainingFeedStatus').textContent,
  /原因は未特定/);
 assert.equal(emptyWorkout.requests.length,1);
 const wrongKeyWorkout=deliveryFixture('training_no_current_race');
 wrongKeyWorkout.trainingSourceDelivery.trainingRowsReturned=7;
 const wrongKeyView=boot({initialServerRaw:wrongKeyWorkout});
 await new Promise(r=>setImmediate(r));
 assert.match(wrongKeyView.get('autoTrainingFeedStatus').textContent,
  /レースキーと一致する行は0件/);
 const mismatchWorkout=deliveryFixture('training_identity_conflict');
 Object.assign(mismatchWorkout.trainingSourceDelivery,{
  trainingRowsReturned:7,trainingRowsKnownRace:7,
  trainingRowsCurrentRaceDate:7,trainingRacesWithRows:1,
  trainingIdentityConflicts:7
 });
 const mismatchView=boot({initialServerRaw:mismatchWorkout});
 await new Promise(r=>setImmediate(r));
 assert.match(mismatchView.get('autoTrainingFeedStatus').textContent,
  /馬番・IDに不整合または重複あり/);
 const invalidWorkout=deliveryFixture('training_index_rows_present');
 invalidWorkout.trainingSourceDelivery.trainingRunnersWithBothIndices=8;
 const invalidView=boot({initialServerRaw:invalidWorkout});
 await new Promise(r=>setImmediate(r));
 assert.match(invalidView.get('autoTrainingFeedStatus').textContent,
  /安全に検証できません/);
 assert.equal(invalidView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 assert.equal(invalidView.requests.length,1,
  'source diagnosis cannot fetch more provider rows');
 // /tky carries a DIFFERENT analyst training index even if /tcy
 // has no two-index workout grade. Surface its observed-only order for
 // held races, but never convert it into a training30 score or tickets.
 const tkyStudy=heldReasonBreakdownFixture();
 tkyStudy.tkyTrainingStudy={
  version:'owner-tky-training-index-study-2',date:day,raceCount:1,
  studiedRaceCount:1,
  races:[{
   track:'東京',race:1,rosterCount:7,observedCount:5,
   unassessedCount:2,arrowObservedCount:5,arrowUnobservedCount:2,
   rankingScope:'tky_arrow_first_index_descriptive_only',
   comparableDirectionPairs:9,disagreeDirectionPairs:5,
   arrows:[
    {number:5,condition:'デキ抜群'},
    {number:2,condition:'上昇'},
    {number:3,condition:'上昇'},
    {number:1,condition:'やや下降'},
    {number:7,condition:'デキ落ち'},
   ],
   runners:[
    {number:1,observedRank:1},
    {number:2,observedRank:2},
    {number:3,observedRank:2},
    {number:5,observedRank:4},
    {number:7,observedRank:5}
   ]
  }],
  sourceMetric:'tky_training_index_and_training_arrow',
  trainingArrowPriority:true,trainingSourceDistinctFromTcy:true,
  researchOnly:true,privateOwnerOnly:true,officialJraVerified:false,
  modelCalibrated:false,training30Ready:false,
  predictionReady:false,bettingReady:false,ticketsIssued:0,
  newProviderRequests:0,changesExistingDrafts:false,
  changesExistingReceipts:false,rawIndicesIncluded:false
 };
 const tkyView=boot({initialServerRaw:tkyStudy});
 await new Promise(r=>setImmediate(r));
 const tkyRows=tkyView.get('autoTkyTrainingRows').children;
 assert.equal(tkyRows.length,1);
 assert.match(tkyRows[0].children[0].textContent,/調教矢印 5頭／指数 5頭（全7頭）/);
 assert.match(tkyRows[0].children[1].textContent,
  /調教矢印を優先：5番 デキ抜群／2番 上昇／3番 上昇／1番 やや下降／7番 デキ落ち/);
 assert.match(tkyRows[0].children[2].textContent,
  /数値順.*1位 1番／2位 2番／2位 3番／4位 5番／5位 7番/);
 assert.match(tkyRows[0].children[3].textContent,/JRDBは調教矢印の評価を数値指数より優先/);
 assert.match(tkyRows[0].children[3].textContent,/指数不明 2頭/);
 assert.match(tkyRows[0].children[3].textContent,
  /順序が逆の組 5／9組/);
 assert.match(tkyView.get('autoTkyTrainingStatus').textContent,/参考情報が確認できた 1R/);
 assert.equal(tkyView.get('autoSummary').textContent.includes('見送り 1R'),true);
 assert.equal(tkyView.storage.has(STORAGE),false);
 assert.equal(tkyView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 assert.equal(tkyView.requests.length,1,'tky training study may not fetch extra paid sources');
 const arrowOnlyStudy=structuredClone(tkyStudy);
 const arrowOnlyRow=arrowOnlyStudy.tkyTrainingStudy.races[0];
 arrowOnlyRow.runners=[];
 arrowOnlyRow.observedCount=0;
 arrowOnlyRow.unassessedCount=7;
 arrowOnlyRow.comparableDirectionPairs=0;
 arrowOnlyRow.disagreeDirectionPairs=0;
 const arrowOnly=boot({initialServerRaw:arrowOnlyStudy});
 await new Promise(r=>setImmediate(r));
 assert.equal(arrowOnly.get('autoTkyTrainingRows').children.length,1);
 assert.match(arrowOnly.get('autoTkyTrainingRows').children[0].children[1].textContent,
  /調教矢印を優先.*デキ抜群/);
 assert.match(arrowOnly.get('autoTkyTrainingRows').children[0].children[2].textContent,
  /調教指数の数値比較は資料不足/);
 assert.match(arrowOnly.get('autoTkyTrainingRows').children[0].children[3].textContent,
  /方向比較できた組はありません/);
 assert.equal(arrowOnly.requests.length,1);
 const badDirectionStudy=structuredClone(tkyStudy);
 badDirectionStudy.tkyTrainingStudy.races[0].disagreeDirectionPairs=10;
 const badDirection=boot({initialServerRaw:badDirectionStudy});
 await new Promise(r=>setImmediate(r));
 assert.equal(badDirection.get('autoTkyTrainingRows').children.length,0);
 assert.match(badDirection.get('autoTkyTrainingStatus').textContent,/照合が一致せず非表示/);
 assert.equal(badDirection.storage.has(STORAGE),false);
 assert.equal(badDirection.requests.length,1);
 // Source-complete /tky expert arrows can add an UNSIGNED, distinctly
 // marked research-only formation without claiming missing /tcy grades.
 const fullArrow=structuredClone(tkyStudy);
 fullArrow.races[0].horseCount=7;
 fullArrow.tkyTrainingStudy.races[0]={
  track:'東京',race:1,rosterCount:7,observedCount:7,
  unassessedCount:0,arrowObservedCount:7,arrowUnobservedCount:0,
  rankingScope:'tky_arrow_first_index_descriptive_only',
  comparableDirectionPairs:0,disagreeDirectionPairs:0,
  arrows:[
   {number:1,condition:'デキ抜群'},
   {number:2,condition:'デキ抜群'},
   {number:3,condition:'上昇'},
   {number:4,condition:'上昇'},
   {number:5,condition:'平行線'},
   {number:6,condition:'平行線'},
   {number:7,condition:'やや下降'}
  ],
  runners:[1,2,3,4,5,6,7].map(n=>({number:n,observedRank:n}))
 };
 fullArrow.tkyArrowFormationPreview={
  version:'owner-tky-arrow-formation-preview-1',date:day,raceCount:1,
  reviewedPrestartStudies:1,safeReferenceCount:1,
  races:[{
   track:'東京',race:1,status:'unsigned_arrow_first_research',
   first:[1,2],second:[1,2,3,4,5],third:[1,2,3,4,5,6,7],
   points:40,rosterCount:7,arrowObservedCount:7,indexObservedCount:7,
   rankingScope:'arrow_then_index_rank',partialIndexIgnored:false,
   tiedSourceTiersNotSplit:true,researchOnly:true,
   officialJraVerified:false,formalScoreReady:false,
   predictionReady:false,bettingReady:false,
   receiptIssued:false,actualPurchase:false
  }],
  researchOnly:true,privateOwnerOnly:true,officialJraVerified:false,
  formalTenFactorReady:false,predictionReady:false,bettingReady:false,
  newProviderRequests:0,ticketsIssued:0,
  changesExistingDrafts:false,changesExistingReceipts:false
 };
 const expertView=boot({initialServerRaw:fullArrow});
 await new Promise(r=>setImmediate(r));
 const expertCards=expertView.get('autoTkyArrowFormationRows').children;
 assert.equal(expertCards.length,1,
  expertView.get('autoTkyArrowFormationStatus').textContent);
 assert.match(expertCards[0].children[0].textContent,/40点の署名なし参考/);
 assert.match(expertCards[0].children[1].textContent,/1着 1番・2番/);
 assert.match(expertCards[0].children[2].textContent,
  /2着 1番・2番・3番・4番・5番/);
 assert.match(expertCards[0].children[3].textContent,/3着 .*7番/);
 assert.equal(expertView.storage.has(STORAGE),false);
 assert.equal(expertView.requests.length,1,'no extra paid call for arrow research');
 const partialIndex=structuredClone(fullArrow);
 partialIndex.tkyTrainingStudy.races[0].runners.pop();
 partialIndex.tkyTrainingStudy.races[0].observedCount=6;
 partialIndex.tkyTrainingStudy.races[0].unassessedCount=1;
 partialIndex.tkyArrowFormationPreview.races[0].indexObservedCount=6;
 partialIndex.tkyArrowFormationPreview.races[0].rankingScope='arrow_only';
 partialIndex.tkyArrowFormationPreview.races[0].partialIndexIgnored=true;
 // Without the last numeric rank, tied-arrow 5/6 cannot be split.
 // Keep them together through second=third=6: 2*(6-1)*(6-2)=40.
 partialIndex.tkyArrowFormationPreview.races[0].second=[1,2,3,4,5,6];
 partialIndex.tkyArrowFormationPreview.races[0].third=[1,2,3,4,5,6];
 partialIndex.tkyArrowFormationPreview.races[0].points=40;
 const arrowSparseView=boot({initialServerRaw:partialIndex});
 await new Promise(r=>setImmediate(r));
 assert.equal(arrowSparseView.get('autoTkyArrowFormationRows').children.length,1);
 assert.match(arrowSparseView.get('autoTkyArrowFormationRows').children[0].children[4].textContent,
  /指数に欠測があるため全頭で指数順位は使わず矢印のみ/);
 const forgedArrowPick=structuredClone(fullArrow);
 forgedArrowPick.tkyArrowFormationPreview.races[0].first=[2,1];
 const rejectedArrowPick=boot({initialServerRaw:forgedArrowPick});
 await new Promise(r=>setImmediate(r));
 assert.equal(rejectedArrowPick.get('autoTkyArrowFormationRows').children.length,0);
 assert.match(rejectedArrowPick.get('autoTkyArrowFormationStatus').textContent,
  /不整合があり非表示/);
 const expiredArrow=boot({initialServerRaw:fullArrow,
  initialClock:'2099-01-01T03:00:01Z'});
 await new Promise(r=>setImmediate(r));
 assert.equal(expiredArrow.get('autoTkyArrowFormationRows').children.length,0);
 assert.equal(expiredArrow.storage.has(STORAGE),false);
 const tkyTimer=boot({simulateTimers:true,initialServerRaw:heldReasonBreakdownFixture()});
 await new Promise(r=>setImmediate(r));
 // Without tky evidence, held races cannot arm a made-up order timer.
 assert.equal(tkyTimer.get('autoTkyTrainingRows').children.length,0);
 const tkyLate=boot({initialServerRaw:structuredClone(tkyStudy),
  initialClock:'2099-01-01T03:00:01Z'});
 await new Promise(r=>setImmediate(r));
 assert.equal(tkyLate.get('autoTkyTrainingRows').children.length,0);
 const tkyArmed=boot({simulateTimers:true,initialServerRaw:structuredClone(tkyStudy)});
 await new Promise(r=>setImmediate(r));
 assert.equal(tkyArmed.timerCount(),1);
 const tkyReads=tkyArmed.requests.length;
 tkyArmed.advanceClock('2099-01-01T03:00:01Z');
 tkyArmed.fireTimer();
 assert.equal(tkyArmed.get('autoTkyTrainingRows').children.length,0);
 assert.equal(tkyArmed.requests.length,tkyReads);
 assert.equal(tkyArmed.storage.has(STORAGE),false);
 const forgedTky=structuredClone(tkyStudy);
 forgedTky.tkyTrainingStudy.races[0].runners[2].observedRank=1;
 const tkyBad=boot({initialServerRaw:forgedTky});
 await new Promise(r=>setImmediate(r));
 assert.equal(tkyBad.get('autoTkyTrainingRows').children.length,0);
 assert.match(tkyBad.get('autoTkyTrainingStatus').textContent,/照合が一致せず非表示/);
 const forgedArrow=structuredClone(tkyStudy);
 forgedArrow.tkyTrainingStudy.races[0].arrows[0].condition='根拠なしS';
 const badArrow=boot({initialServerRaw:forgedArrow});
 await new Promise(r=>setImmediate(r));
 assert.equal(badArrow.get('autoTkyTrainingRows').children.length,0);
 assert.match(badArrow.get('autoTkyTrainingStatus').textContent,
  /照合が一致せず非表示/);
 const wrongSeverity=structuredClone(tkyStudy);
 wrongSeverity.tkyTrainingStudy.races[0].arrows.reverse();
 const badSeverity=boot({initialServerRaw:wrongSeverity});
 await new Promise(r=>setImmediate(r));
 assert.equal(badSeverity.get('autoTkyTrainingRows').children.length,0);
 assert.equal(badSeverity.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // Single-index research is isolated from the paired training grade and
 // only displayed for linked, incomplete index records.
 const singleIndex=heldReasonBreakdownFixture();
 singleIndex.races[0].runners[4].missingReasons=['missing_training_indices'];
 withSourcePassport(withTenPreview(singleIndex));
 singleIndex.workoutSingleIndexComparison={
  version:'owner-workout-single-index-comparison-1',date:day,raceCount:1,
  studiedRaceCount:1,weight:30,researchOnly:true,privateOwnerOnly:true,
  modelCalibrated:false,formalGradeReady:false,officialJraVerified:false,
  sourcePublicationTimeVerified:false,predictionReady:false,bettingReady:false,
  ticketsIssued:0,newProviderRequests:0,changesExistingReceipts:false,
  rawIndicesIncluded:false,
  races:[{track:'東京',race:1,postTime:singleIndex.races[0].postTime,
   runnerCount:7,metric:'workout_only',runners:[30,25,17.5,17.5,10,5,0].map(
    (v,i)=>({number:i+1,observedRank:[1,2,3,3,5,6,7][i],researchPoints30:v}))}]
 };
 const singlePanel=view=>view.get('autoRaces').children[0]?.children[0]?.children
  .find(x=>x.className==='single-workout-index-research');
 for(const metric of ['workout_only','finish_only']){
  const sample=structuredClone(singleIndex);
  sample.workoutSingleIndexComparison.races[0].metric=metric;
  const view=boot({initialServerRaw:sample});
  await new Promise(r=>setImmediate(r));
  const panel=singlePanel(view);
  assert.ok(panel);
  assert.match(panel.children[0].textContent,metric==='workout_only'?/追切指数のみ/:/仕上指数のみ/);
  assert.equal(panel.children[3].textContent,'3番：3位・17.50 / 30点');
  assert.equal(panel.children[4].textContent,'4番：3位・17.50 / 30点');
  assert.match(panel.children.at(-1).textContent,/正式調教評価・総合点・買い目・保存記録には反映しません/);
  assert.equal(view.storage.has(STORAGE),false);
  assert.equal(view.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 }
 for(const change of [
  x=>x.races[0].runners[2].researchPoints30=18,
  x=>x.races[0].runners[2].observedRank=2,
  x=>x.races[0].runners[0].number=2,
  x=>x.races[0].metric='mixed',
  x=>x.races[0].postTime='01:00',
  x=>x.formalGradeReady=true,
  x=>x.date='20980101'
 ]){
  const bad=structuredClone(singleIndex);change(bad.workoutSingleIndexComparison);
  const view=boot({initialServerRaw:bad});
  await new Promise(r=>setImmediate(r));
  assert.ok(view.get('autoRaces').children.length);
  assert.equal(singlePanel(view),undefined);
 }
 const noLink=structuredClone(singleIndex);
 noLink.races[0].runners[4].missingReasons=['no_linked_training_record'];
 withSourcePassport(withTenPreview(noLink));
 const noLinkView=boot({initialServerRaw:noLink});
 await new Promise(r=>setImmediate(r));
 assert.equal(singlePanel(noLinkView),undefined);
 const singleAfter=boot({initialServerRaw:singleIndex,initialClock:'2099-01-01T03:00:00Z'});
 await new Promise(r=>setImmediate(r));
 assert.equal(singlePanel(singleAfter),undefined);
 // Real /tcy workout-index ordering stays within the same provisional
 // S/A/B/C grade. It is NOT a new win ranking or fabricated 30-point score.
 const indexOrder=resultWith('a'.repeat(64));
 indexOrder.workoutIndexOrder={
  version:'owner-workout-index-order-1',date:day,raceCount:1,
  studiedRaceCount:1,
  researchOnly:true,privateOwnerOnly:true,scoreReady:false,
  officialJraVerified:false,predictionReady:false,bettingReady:false,
  sourcePublicationTimeVerified:false,rawIndexesIncluded:false,
  ticketsIssued:0,newProviderRequests:0,changesExistingReceipts:false,
  races:[{track:'東京',race:1,runnerCount:7,
   rankingScope:'workout_index_within_band_only',
   differentIndexPairsWithinBand:2,exactTiePairsWithinBand:2,
   runners:[
    {number:1,trainingBand:'S',withinBandRank:1},
    {number:2,trainingBand:'S',withinBandRank:2},
    {number:3,trainingBand:'A',withinBandRank:1},
    {number:4,trainingBand:'A',withinBandRank:1},
    {number:5,trainingBand:'B',withinBandRank:1},
    {number:6,trainingBand:'B',withinBandRank:2},
    {number:7,trainingBand:'C',withinBandRank:1},
   ]}]
 };
 const indexView=boot({initialServerRaw:indexOrder});
 await new Promise(r=>setImmediate(r));
 const indexCard=indexView.get('autoRaces').children[0].children[0];
 const indexPanel=indexCard.children.find(x=>x.className==='real-workout-band-order');
 assert.ok(indexPanel);
 assert.match(indexPanel.children[0].textContent,/同評価内を指数で比較/);
 assert.match(indexPanel.children[1].textContent,/S評価内の指数順：1番（同S内1位）／2番（同S内2位）/);
 assert.match(indexPanel.children.at(-1).textContent,/正式な換算点は表示していません/);
 assert.equal(indexView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 const indexAfter=boot({
  initialServerRaw:structuredClone(indexOrder),
  initialClock:'2099-01-01T03:00:00Z'
 });
 await new Promise(r=>setImmediate(r));
 const afterCard=indexAfter.get('autoRaces').children[0].children[0];
 assert.equal(afterCard.children.some(x=>x.className==='real-workout-band-order'),false,
  'after provisional post time, new granular index order is hidden');
 const numericOrder=structuredClone(indexOrder);
 numericOrder.workoutNumericComparison={
  version:'owner-workout-numeric-comparison-1',date:day,raceCount:1,
  studiedRaceCount:1,weight:30,researchOnly:true,privateOwnerOnly:true,
  modelCalibrated:false,formalGradeReady:false,officialJraVerified:false,
  sourcePublicationTimeVerified:false,predictionReady:false,
  newProviderRequests:0,changesExistingReceipts:false,
  races:[{track:'東京',race:1,postTime:numericOrder.races[0].postTime,
   runnerCount:7,runners:[30,25,17.5,17.5,10,5,0].map(
    (v,i)=>({number:i+1,trainingResearch30:v}))}]
 };
 const componentData=structuredClone(numericOrder);
 componentData.workoutNumericComparison.races[0].componentRanks=Array.from({length:7},(_,i)=>({
  number:i+1,workoutRank:i+1,finishRank:7-i,lastWeekRank:i<2?1:i+1
 }));
 const validComponentView=boot({initialServerRaw:componentData});
 await new Promise(r=>setImmediate(r));
 const componentPanel=validComponentView.get('autoRaces').children[0].children[0]
  .children.find(x=>x.className==='real-workout-band-order');
 const subpanel=componentPanel.children.find(x=>x.className==='workout-component-ranks');
 assert.ok(subpanel);
 assert.ok(subpanel.children.some(x=>x.textContent==='1番：追切 1位／仕上 7位／1週前 1位'));
 for(const mutate of [
  x=>x[0].lastWeekRank=null,x=>x[0].number=2,x=>x[0].workoutRank=3,
  x=>x[0].finishRank=0,x=>x[0].rawIndex=90
 ]){
  const bad=structuredClone(componentData);mutate(bad.workoutNumericComparison.races[0].componentRanks);
  const invalid=boot({initialServerRaw:bad});await new Promise(r=>setImmediate(r));
  const panel=invalid.get('autoRaces').children[0].children[0].children.find(x=>x.className==='real-workout-band-order');
  assert.ok(panel.children.some(x=>x.textContent==='1番：30.00 / 30点'));
  assert.equal(panel.children.some(x=>x.className==='workout-component-ranks'),false);
 }
 const numericView=boot({initialServerRaw:numericOrder});
 await new Promise(r=>setImmediate(r));
 const numericPanel=numericView.get('autoRaces').children[0].children[0]
  .children.find(x=>x.className==='real-workout-band-order');
 assert.ok(numericPanel.children.some(x=>x.textContent==='1番：30.00 / 30点'));
 assert.ok(numericPanel.children.some(x=>x.textContent.includes('指数の原数値・正式な換算点は表示していません。')));
 assert.equal(numericPanel.children.some(x=>x.textContent.includes('換算30点は出していません。')),false);
 assert.ok(numericPanel.children.some(x=>x.textContent==='3番：17.50 / 30点'));
 assert.ok(numericPanel.children.some(x=>x.textContent==='4番：17.50 / 30点'));
 assert.equal(numericView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 for(const change of [
  x=>x.races[0].runners[2].trainingResearch30=18,
  x=>x.races[0].runners[1].number=1,
  x=>x.formalGradeReady=true,
  x=>x.races[0].postTime='01:00'
 ]){
  const bad=structuredClone(numericOrder);change(bad.workoutNumericComparison);
  const invalidNumeric=boot({initialServerRaw:bad});
  await new Promise(r=>setImmediate(r));
  const panel=invalidNumeric.get('autoRaces').children[0].children[0]
   .children.find(x=>x.className==='real-workout-band-order');
  assert.ok(panel);
  assert.equal(panel.children.some(x=>x.textContent==='1番：30.00 / 30点'),false);
 }
 // All horses are in the same workout band, and all recent marks are
 // unknown: the old band-based model cannot separate them. The distinct
 // observed workout ranks in the complete, validated alternate model can.
 const numericSparse=boundedRecentFixture();
 const ns=numericSparse.races[0];
 ns.runners=ns.runners.map(h=>({...h,training:'S',recent:'未評価',
  missingReasons:['no_usable_history']}));
 numericSparse.uncertainRecentResearch.races=[];
 numericSparse.uncertainRecentResearch.safeResearchPreviewCount=0;
 numericSparse.workoutIndexOrder=structuredClone(indexOrder.workoutIndexOrder);
 Object.assign(numericSparse.workoutIndexOrder.races[0],{
  differentIndexPairsWithinBand:21,exactTiePairsWithinBand:0,
  runners:ns.runners.map((h,i)=>({number:h.number,trainingBand:'S',withinBandRank:i+1}))
 });
 numericSparse.workoutNumericComparison=structuredClone(numericOrder.workoutNumericComparison);
 numericSparse.workoutNumericComparison.races[0].runners=ns.runners.map(
  (h,i)=>({number:h.number,trainingResearch30:30-5*i}));
 withSourcePassport(withTenPreview(numericSparse));
 const numericSparseView=boot({simulateTimers:true,initialServerRaw:numericSparse});
 await new Promise(r=>setImmediate(r));
 const numericSparseCards=numericSparseView.get('autoUncertainRecentRaces').children;
 assert.equal(numericSparseCards.length,1);
 assert.match(numericSparseCards[0].children[0].textContent,/調教指数の相対比較・近走不足の参考 40通り/);
 assert.match(numericSparseCards[0].children[1].textContent,
  /1着候補 1・2／2着候補 1・2・3・4・5／3着候補 1・2・3・4・5・6・7/);
 assert.match(numericSparseCards[0].children[2].textContent,/署名なし参考/);
 assert.equal(numericSparseView.storage.has(STORAGE),false);
 assert.equal(numericSparseView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 assert.equal(numericSparseView.timerCount(),1);
 const reads=numericSparseView.requests.length;
 numericSparseView.advanceClock('2099-01-01T03:00:01Z');
 numericSparseView.fireTimer();
 assert.equal(numericSparseView.get('autoUncertainRecentRaces').children.length,0);
 assert.equal(numericSparseView.requests.length,reads);
 assert.equal(numericSparseView.storage.has(STORAGE),false);
 // Tampered numeric source or tied actual ranks must not create a fallback.
 const badNumericSparse=structuredClone(numericSparse);
 badNumericSparse.workoutNumericComparison.races[0].runners[0].trainingResearch30=29;
 const invalidSparseNumeric=boot({initialServerRaw:badNumericSparse});
 await new Promise(r=>setImmediate(r));
 assert.equal(invalidSparseNumeric.get('autoUncertainRecentRaces').children.length,0);
 const numericTied=structuredClone(numericSparse);
 Object.assign(numericTied.workoutIndexOrder.races[0],{
  differentIndexPairsWithinBand:0,exactTiePairsWithinBand:21,
  runners:ns.runners.map(h=>({number:h.number,trainingBand:'S',withinBandRank:1}))
 });
 numericTied.workoutNumericComparison.races[0].runners=ns.runners.map(
  h=>({number:h.number,trainingResearch30:15}));
 const tiedNumeric=boot({initialServerRaw:numericTied});
 await new Promise(r=>setImmediate(r));
 assert.equal(tiedNumeric.get('autoUncertainRecentRaces').children.length,0);
 // The primary bounded-band preview must never be replaced by an alternate.
 const preserved=boundedRecentFixture();
 preserved.workoutIndexOrder=structuredClone(indexOrder.workoutIndexOrder);
 preserved.workoutNumericComparison=structuredClone(numericOrder.workoutNumericComparison);
 const preservedView=boot({initialServerRaw:preserved});
 await new Promise(r=>setImmediate(r));
 assert.equal(preservedView.get('autoUncertainRecentRaces').children.length,1);
 assert.match(preservedView.get('autoUncertainRecentRaces').children[0].children[0].textContent,
  /不足近走でも候補範囲が不変/);
 const numericAfter=boot({initialServerRaw:numericOrder,initialClock:'2099-01-01T03:00:00Z'});
 await new Promise(r=>setImmediate(r));
 assert.equal(numericAfter.get('autoRaces').children[0].children[0].children
  .some(x=>x.className==='real-workout-band-order'),false);
 const forgedOrder=structuredClone(indexOrder);
 forgedOrder.workoutIndexOrder.races[0].runners[0].trainingBand='C';
 const invalidIndex=boot({initialServerRaw:forgedOrder});
 await new Promise(r=>setImmediate(r));
 assert.equal(invalidIndex.get('autoRaces').children.length,0,
  'an inconsistent index band must fail validation before render');
 assert.equal(invalidIndex.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // Server-signed prestart workout ranks are first-written separately,
 // never inserted into wager receipts. Only an explicit button may ask
 // for one provider-result read after the owner's original data fetch.
 const lockedStudy=structuredClone(indexOrder);
 const lockedSnapshot={
  version:'owner-workout-order-lock-1',date:day,track:'東京',race:1,
  sourceKind:'prestart-workout-index-order',
  capturedAt:'2099-01-01T09:00:00+09:00',
  scheduledOffAt:'2099-01-01T12:00:00+09:00',raceRunnerCount:7,
  horses:indexOrder.workoutIndexOrder.races[0].runners
   .map(h=>({...h})).sort((a,b)=>a.number-b.number),
  researchOnly:true,officialJraVerified:false,
  modelCalibrated:false,predictionReady:false,actualPurchase:false
 };
 lockedStudy.workoutOrderReceiptCount=1;
 lockedStudy.workoutOrderReceipts=[{
  snapshot:lockedSnapshot,signature:'b'.repeat(64)
 }];
 const LOCK_KEY='keiba-nine-owner-workout-order-locks-v1';
 const lockedView=boot({initialServerRaw:lockedStudy});
 await new Promise(r=>setImmediate(r));
 await lockedView.get('autoRun').onclick();
 const lockedRows=JSON.parse(lockedView.storage.get(LOCK_KEY));
 assert.equal(lockedRows.length,1);
 assert.deepEqual(lockedRows[0].snapshot.horses,lockedSnapshot.horses);
 assert.equal(lockedView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 assert.equal(lockedView.get('autoWorkoutProviderCheck').disabled,false);
 assert.match(lockedView.get('autoWorkoutLockStatus').textContent,
  /初回記録を維持 1R/,
  'the prestart auto-read fixed the original research rank, and a second tap cannot replace it');
 assert.equal(lockedView.requests.filter(x=>
  x.url==='/api/owner-workout-order-provider-check').length,0,
  'normal forecast display may not auto-request paid results');
 await lockedView.get('autoWorkoutProviderCheck').onclick();
 assert.equal(lockedView.requests.filter(x=>
  x.url==='/api/owner-workout-order-provider-check').length,1);
 assert.match(lockedView.get('autoWorkoutProviderStatus').textContent,
  /JRDB暫定着順の全頭照合 1\/1R/);
 assert.match(lockedView.get('autoWorkoutProviderSummary').children[0].textContent,
  /指数順と暫定着順が一致 2組／不一致 0組／元の指数同点で判定対象外 1組/);
 assert.equal(lockedView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 const aggregate=lockedView.get('autoWorkoutProviderSummary').children;
 assert.ok(aggregate.some(x=>/調教・上位3頭捕捉率（同一1R）：S\/A\/B\/Cのみ 66\.67% → 同ランク内指数順 83\.33%/.test(x.textContent)),
  'top3 capture comparison uses the same one already authorized result read');
 assert.ok(aggregate.some(x=>/異なる調教ランクの順序：/.test(x.textContent)),
  'cross-band comparison is available using same one result read');
 assert.ok(aggregate.some(x=>x.tag==='details'),
  'six different S/A/B/C grade-order pairs are inspectable');
 assert.equal(lockedView.requests.filter(x=>
  x.url==='/api/owner-workout-order-provider-check').length,1,
  'cross-band analysis reuses existing result read, no new JRDB call');
 const CROSS_KEY='keiba-nine-owner-workout-cross-band-observations-v1';
 const signedCross=JSON.parse(lockedView.storage.get(CROSS_KEY));
 assert.equal(signedCross.length,1);
 assert.equal(signedCross[0].snapshot.prestartSignature,lockedRows[0].signature);
 assert.equal(signedCross[0].snapshot.crossBandPairs['S>A'].concordant,
  4,'cross-band counts match frozen training bands');
 assert.match(lockedView.get('autoWorkoutCrossHistory').textContent,
  /1開催日・1R／上位評価が先着/);
 assert.equal(lockedView.get('autoWorkoutCrossVerify').disabled,false);
 const beforeCrossVerification=lockedView.requests.filter(x=>
  x.url==='/api/owner-workout-order-provider-check').length;
 await lockedView.get('autoWorkoutCrossVerify').onclick();
 assert.match(lockedView.get('autoWorkoutCrossVerifyStatus').textContent,
  /署名を検証済み。JRDB追加照会0回/);
 assert.equal(lockedView.requests.filter(x=>
  x.url==='/api/owner-workout-order-provider-check').length,
  beforeCrossVerification,
  'cross-band HMAC verification cannot add a paid JRDB call');
 const PAIR_KEY='keiba-nine-owner-workout-pair-observations-v1';
 const firstPairs=JSON.parse(lockedView.storage.get(PAIR_KEY));
 assert.equal(firstPairs.length,1);
 assert.equal(firstPairs[0].snapshot.prestartSignature,lockedRows[0].signature);
 assert.match(lockedView.get('autoWorkoutPairHistory').textContent,
  /1開催日・1R／同ランク内の指数順と着順が一致 2組、不一致 0組、指数同点 1組/);
 assert.equal(lockedView.get('autoWorkoutPairVerify').disabled,false);
 const readsBeforeVerify=lockedView.requests.filter(r=>
  r.url==='/api/owner-workout-order-provider-check').length;
 await lockedView.get('autoWorkoutPairVerify').onclick();
 assert.match(lockedView.get('autoWorkoutPairVerifyStatus').textContent,/追加取得0回/);
 assert.equal(lockedView.requests.filter(r=>
  r.url==='/api/owner-workout-order-provider-check').length,readsBeforeVerify,
  'signature verification may not fetch provider outcomes');
 await lockedView.get('autoWorkoutProviderCheck').onclick();
 assert.equal(lockedView.storage.get(PAIR_KEY),JSON.stringify(firstPairs),
  'same race re-read must not overwrite signed first provisional result');
 assert.equal(lockedView.storage.get(CROSS_KEY),JSON.stringify(signedCross),
  'same race re-read must not overwrite first signed cross-band result');
 assert.match(lockedView.get('autoWorkoutProviderStatus').textContent,/前回の記録を保持 1R/);
 const forgedCross=boot({manualWeekday:false,
  seedStorage:[[LOCK_KEY,JSON.stringify(lockedRows)]]});
 forgedCross.setWorkoutCrossCorrupt(true);
 forgedCross.get('autoDay').value=date;
 forgedCross.get('autoDay').onchange();
 await forgedCross.get('autoWorkoutProviderCheck').onclick();
 assert.match(forgedCross.get('autoWorkoutProviderStatus').textContent,
  /安全に比較できませんでした/);
 assert.equal(forgedCross.storage.has(PAIR_KEY),false,
  'impossible cross-band denominators must not save a signed outcome');
 const secondStudy=structuredClone(lockedStudy);
 secondStudy.workoutOrderReceipts[0].signature='c'.repeat(64);
 const rerun=boot({initialServerRaw:secondStudy,
  seedStorage:[[LOCK_KEY,JSON.stringify(lockedRows)]]});
 await new Promise(r=>setImmediate(r));
 await rerun.get('autoRun').onclick();
 assert.equal(rerun.storage.get(LOCK_KEY),JSON.stringify(lockedRows),
  'a later reanalysis must never overwrite an earlier prestart rank lock');
 assert.match(rerun.get('autoWorkoutLockStatus').textContent,/初回記録を維持 1R/);
 const wrongLock=structuredClone(lockedStudy);
 wrongLock.workoutOrderReceipts[0].snapshot.horses[0].trainingBand='C';
 const badLockView=boot({initialServerRaw:wrongLock});
 await new Promise(r=>setImmediate(r));
 await badLockView.get('autoRun').onclick();
 assert.equal(badLockView.storage.has(LOCK_KEY),false);
 assert.equal(badLockView.get('autoWorkoutProviderCheck').disabled,true);
 assert.match(badLockView.get('autoWorkoutLockStatus').textContent,
  /初回固定に失敗/);
 // The owner can now compare an older JRA public result CANDIDATE
 // with the FIRST saved 3連単 100-yen research ticket. It must never
 // settle ROI, add a post-off bet, or modify the fixed HMAC ledger.
 const resultsView=boot({manualWeekday:false});
 await new Promise(r=>setImmediate(r));
 await resultsView.get('autoRun').onclick();
 const resultStorage=resultsView.storage.get(STORAGE);
 assert.ok(resultStorage,'fixture has one signed first-issued receipt');
 const resultCount=resultsView.requests.length;
 assert.equal(resultsView.get('autoResultSavedRace').disabled,false);
 assert.equal(resultsView.get('autoResultSavedRace').value,'東京|1');
 assert.equal(resultsView.get('autoResultSavedRace').children.length,1);
 resultsView.get('autoRacePick').value='東京|1'; // unrelated active day picker
 resultsView.get('autoResultCandidateUrl').value=
  'https://www.jra.go.jp/JRADB/accessS.html?CNAME=pw01sde0105209901010120990101%2FAB';
 await resultsView.get('autoResultCandidateCheck').onclick();
 assert.equal(resultsView.requests.length,resultCount,
  'a result cannot be probed before even provisional start time');
 assert.match(resultsView.get('autoResultCandidateStatus').textContent,/発走後のみ/);
 resultsView.advanceClock('2099-01-01T03:30:00Z'); // 12:30 JST
 await resultsView.get('autoResultCandidateCheck').onclick();
 assert.equal(resultsView.requests.length,resultCount+2);
 assert.equal(resultsView.requests.at(-2).url,
  '/api/owner-100yen-verify-receipts');
 assert.equal(resultsView.requests.at(-2).options.method,'POST');
 assert.equal(JSON.parse(resultsView.requests.at(-2).options.body).receipts.length,1);
 assert.match(resultsView.requests.at(-1).url,/^\/api\/jra\/result-candidate\?/);
 assert.match(resultsView.get('autoResultCandidateStatus').textContent,/最初の固定3連単 40点/);
 assert.match(resultsView.get('autoResultCandidateStatus').textContent,/一致 1点/);
 assert.match(resultsView.get('autoResultCandidateStatus').textContent,/26,050円/);
 assert.match(resultsView.get('autoResultCandidateStatus').textContent,/参考差額 \+22,050円/);
 assert.match(resultsView.get('autoResultCandidateStatus').textContent,/参考回収率 651\.3%/);
 assert.match(resultsView.get('autoResultCandidateStatus').textContent,/返還・結果変更は未反映/);
 assert.match(resultsView.get('autoResultCandidateStatus').textContent,/署名は本人用サーバーで検証済み/);
 assert.match(resultsView.get('autoResultCandidateStatus').textContent,/公式的中・損益・回収率の記録は未計算/);
 // The candidate page may not match any ticket. Do NOT treat this as
 // an official loss, do not show a provisional 0% ROI and don't store it.
 const beforeNoMatch=resultsView.requests.length;
 resultsView.setJraResultNoHit(true);
 await resultsView.get('autoResultCandidateCheck').onclick();
 assert.equal(resultsView.requests.length,beforeNoMatch+2);
 assert.match(resultsView.get('autoResultCandidateStatus').textContent,/一致 0点/);
 assert.match(resultsView.get('autoResultCandidateStatus').textContent,/外れ・損失・回収率は未確定/);
 assert.doesNotMatch(resultsView.get('autoResultCandidateStatus').textContent,/参考回収率/);
 assert.equal(resultsView.storage.get(STORAGE),resultStorage);
 resultsView.setJraResultNoHit(false);
 // No JRA source read on bad HMAC: the one-tap path fails closed
 // even when the local snapshot is syntactically valid.
 const beforeRejectedProof=resultsView.requests.length;
 resultsView.setReceiptVerificationOk(false);
 await resultsView.get('autoResultCandidateCheck').onclick();
 assert.equal(resultsView.requests.length,beforeRejectedProof+1);
 assert.equal(resultsView.requests.at(-1).url,
  '/api/owner-100yen-verify-receipts');
 assert.match(resultsView.get('autoResultCandidateStatus').textContent,
  /安全に照合できません/);
 resultsView.setReceiptVerificationOk(true);
 assert.equal(resultsView.storage.get(STORAGE),resultStorage);
 assert.equal(resultsView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // A source that tries to claim JRA verified=true is rejected, even
 // if the candidate combination and amount look attractive.
 resultsView.setJraResultCorrupt(true);
 await resultsView.get('autoResultCandidateCheck').onclick();
 assert.match(resultsView.get('autoResultCandidateStatus').textContent,/安全に照合できません/);
 assert.equal(resultsView.storage.get(STORAGE),resultStorage);
 resultsView.setJraResultCorrupt(false);
 resultsView.get('autoResultSavedRace').value='京都|2'; // not first-locked
 await resultsView.get('autoResultCandidateCheck').onclick();
 assert.match(resultsView.get('autoResultCandidateStatus').textContent,/固定済み記録を検証できません/);
 const afterBad=resultsView.requests.length;
 assert.equal(afterBad,resultCount+7);
 resultsView.get('autoDay').value='2099-01-02';
 resultsView.get('autoDay').onchange();
 assert.equal(resultsView.get('autoResultCandidateUrl').value,'');
 assert.match(resultsView.get('autoResultCandidateStatus').textContent,/未確認/);
 assert.equal(resultsView.requests.length,afterBad);
 assert.equal(resultsView.storage.get(STORAGE),resultStorage);
 assert.equal(resultsView.get('autoResultSavedRace').disabled,true);
 assert.equal(resultsView.get('autoResultSavedRace').children.length,0);
 // Critical: the user can return on Monday and compare the FIRST
 // saved Saturday ticket without ANY new JRDB day request. A previous
 // method required latestDisplayedReport, so this was impossible if the
 // past /tra day snapshot was unavailable.
 const historicalResult=boot({manualWeekday:false,
  initialClock:'2099-01-02T00:30:00Z',
  seedStorage:[[STORAGE,resultStorage]]});
 await new Promise(r=>setImmediate(r));
 const beforeHistorical=historicalResult.requests.length;
 assert.equal(beforeHistorical,0,'loading old fixed records cannot read JRDB');
 historicalResult.get('autoDay').value='2099-01-01';
 historicalResult.get('autoDay').onchange();
 assert.equal(historicalResult.requests.length,0);
 assert.equal(historicalResult.get('autoResultSavedRace').value,'東京|1');
 assert.equal(historicalResult.get('autoResultSavedRace').disabled,false);
 assert.match(historicalResult.get('autoResultSavedRaceStatus').textContent,
  /追加のJRDB通信0回/);
 historicalResult.get('autoResultCandidateUrl').value=
  'https://www.jra.go.jp/JRADB/accessS.html?CNAME=pw01sde0105209901010120990101%2FAB';
 await historicalResult.get('autoResultCandidateCheck').onclick();
 assert.equal(historicalResult.requests.length,2,
  'one signature verification + one public JRA read, no paid JRDB request');
 assert.equal(historicalResult.requests[0].url,
  '/api/owner-100yen-verify-receipts');
 assert.match(historicalResult.requests[1].url,
  /^\/api\/jra\/result-candidate\?/);
 assert.match(historicalResult.get('autoResultCandidateStatus').textContent,
  /最初の固定3連単 40点/);
 assert.match(historicalResult.get('autoResultCandidateStatus').textContent,
  /26,050円/);
 assert.match(historicalResult.get('autoResultCandidateStatus').textContent,
  /参考差額 \+22,050円/);
 assert.match(historicalResult.get('autoResultCandidateStatus').textContent,
  /参考回収率 651\.3%/);
 assert.equal(historicalResult.storage.get(STORAGE),resultStorage);
 assert.equal(historicalResult.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // Wrong forged saved row and a corrupted cross-date ledger fail CLOSED.
 historicalResult.get('autoResultSavedRace').value='京都|2';
 await historicalResult.get('autoResultCandidateCheck').onclick();
 assert.match(historicalResult.get('autoResultCandidateStatus').textContent,
  /固定済み記録を検証できません/);
 assert.equal(historicalResult.requests.length,2);
 // A structurally valid but forged HMAC may appear in the local picker.
 // It MUST be rejected by the owner server before visiting JRA.
 const forgedOnly=JSON.parse(resultStorage);
 forgedOnly[0].signature='0'.repeat(64);
 const forgedView=boot({manualWeekday:false,
  initialClock:'2099-01-02T00:30:00Z',
  seedStorage:[[STORAGE,JSON.stringify(forgedOnly)]]});
 await new Promise(r=>setImmediate(r));
 forgedView.get('autoDay').value='2099-01-01';
 forgedView.get('autoDay').onchange();
 assert.equal(forgedView.get('autoResultSavedRace').disabled,false);
 forgedView.get('autoResultCandidateUrl').value=
  'https://www.jra.go.jp/JRADB/accessS.html?CNAME=pw01sde0105209901010120990101%2FAB';
 await forgedView.get('autoResultCandidateCheck').onclick();
 assert.equal(forgedView.requests.length,1);
 assert.equal(forgedView.requests[0].url,
  '/api/owner-100yen-verify-receipts');
 assert.match(forgedView.get('autoResultCandidateStatus').textContent,
  /安全に照合できません/);
 assert.equal(forgedView.storage.get(STORAGE),JSON.stringify(forgedOnly));
 const badSaved=JSON.parse(resultStorage);
 badSaved[0].signature='0'.repeat(64);
 badSaved[0].snapshot.trifectaTickets=[[1,1,1]];
 const badHistory=boot({manualWeekday:false,
  seedStorage:[[STORAGE,JSON.stringify(badSaved)]]});
 await new Promise(r=>setImmediate(r));
 assert.equal(badHistory.get('autoResultSavedRace').disabled,true);
 assert.match(badHistory.get('autoResultSavedRaceStatus').textContent,
  /安全に読み取れません/);
 assert.equal(badHistory.requests.length,0);
 // Sparse recent research is strictly a *separate* unsigned display.
 // Never promote held candidates to a draft, sign them or fetch a source.
 // The independent 64-point core comparison must be view-only, date-gated
 // and reject forged race candidates without saving receipts or re-fetching.
 const comparable=boundedRecentFixture(),compRace=comparable.races[0];
 compRace.horseCount=compRace.runners.length; // complete declared roster as in live /tra
 const mkFactor=(w,x,reason)=>({weight:w,score:x,points:Number((x*w/100).toFixed(4)),
  grade:x>=85?'S':x>=70?'A':x>=55?'B':'C',reason});
 comparable.automaticFactorScores={
  version:'owner-automatic-factor-scores-3',policyVersion:'research-6',date:day,
  capturedAt:'2099-01-01T09:00:00+09:00',maximumPoints:57,
  factorKeys:['pace','jockey_stable','rotation','course_distance','ground'],
  modelCalibrated:false,officialJraVerified:false,overallPredictionReady:false,
  newProviderRequests:0,
  races:[{track:'東京',race:1,postTime:compRace.postTime,status:'scored',reason:null,
   horses:compRace.runners.map(h=>({number:h.number,factors:{
    course_distance:mkFactor(17,90-h.number*5,'distance_only_match'),
    pace:mkFactor(17,90-h.number*5,'pace_balanced'),
    jockey_stable:mkFactor(10,90-h.number*5,'staff_relative_midrank'),
    rotation:mkFactor(1,80,'rotation_14_56'),
    ground:{weight:12,score:null,points:null,grade:'未評価',reason:'ground_good_not_scored'}
   }}))}]};
 comparable.comparableFactorResearch={
  version:'owner-comparable-factor-formation-3',date:day,raceCount:1,
  reviewedHeldRaces:1,unsignedReferenceCount:1,minimumComparableWeight:64,
  diagnostics:{ineligible:0,time_unavailable:0,roster_mismatch:0,training_missing:0,
   factor_invalid:0,insufficient_shared_weight:0,tie_or_point_limit:0,preview:1},
  researchOnly:true,privateOwnerOnly:true,
  officialJraVerified:false,formalTenFactorReady:false,predictionReady:false,
  bettingReady:false,ticketsIssued:0,newProviderRequests:0,changesExistingDrafts:false,
  changesExistingReceipts:false,changesExistingRoi:false,
  races:[{track:'東京',race:1,postTime:compRace.postTime,
   status:'comparable_research_only',first:[1,2],second:[1,2,3,4,5],
   third:[1,2,3,4,5,6,7],points:40,
   comparedKeys:['training','course_distance','pace','jockey_stable','rotation'],
   comparedWeight:75,excludedKeys:['recent','ground'],
   tiesNeverSplit:true,missingNeverImputed:true,officialJraVerified:false,
   formalScoreReady:false,bettingReady:false,receiptIssued:false,actualPurchase:false}]
 };
 // A race with an EXISTING 2-factor 40-point prestart receipt may
 // now show a SEPARATE 7-factor research alternative. It never replaces
 // the original signed 2-factor 40-point draft or becomes real betting.
 const draftedSeven=resultWith('c'.repeat(64));
 draftedSeven.automaticFactorScores=structuredClone(comparable.automaticFactorScores);
 draftedSeven.provisionalFactorResearch={
  ...structuredClone(comparable.comparableFactorResearch),
  version:'owner-provisional-seven-factor-reference-1',
  reviewedPrestartDraftRaces:1,
  races:comparable.comparableFactorResearch.races.map(row=>({
   ...structuredClone(row),status:'provisional_comparable_research_only',
   comparedKeys:['training','recent','course_distance','pace',
    'jockey_stable','rotation'],comparedWeight:78,
   excludedKeys:['ground']
  }))
 };
 delete draftedSeven.provisionalFactorResearch.reviewedHeldRaces;
 const draftedView=boot();
 await new Promise(r=>setImmediate(r));
 draftedView.setServerRaw(draftedSeven);
 const draftReads=draftedView.requests.length;
 await draftedView.get('autoRun').onclick();
 assert.equal(draftedView.requests.length,draftReads+1);
 assert.equal(draftedView.get('autoProvisionalFactorRaces').children.length,1,
  'current 2-factor draft has a separate 7-factor research reference');
 // Previously all the multi-factor alternatives were buried in a nested
 // panel; owner should see a compact 1/2/3-place comparison immediately.
 assert.equal(draftedView.get('autoMultiQuickRaces').children.length,1);
 assert.match(draftedView.get('autoMultiQuickTitle').textContent,
  /複数項目の参考 1R（署名なし・2項目固定とは別）/);
 const quickMulti=draftedView.get('autoMultiQuickRaces').children[0];
 assert.match(quickMulti.children[0].textContent,/東京 1R/);
 assert.match(quickMulti.children[1].textContent,/1着 1・2番／2着/);
 const beforeMultiClickReads=draftedView.requests.length;
 quickMulti.children.at(-1).onclick();
 assert.equal(draftedView.requests.length,beforeMultiClickReads);
 assert.equal(draftedView.get('autoResearchTools').open,true);
 assert.equal(draftedView.get('autoComparableFactorPanel').open,true);
 assert.equal(draftedView.get('autoProvisionalFactorRaces').children[0].open,true);
 assert.match(draftedView.get('autoProvisionalFactorStatus').textContent,
  /既存下書きRの比較：検査1R／表示できる研究参考1R/);
 assert.match(draftedView.get('autoProvisionalFactorRaces').children[0].children[0].textContent,
  /研究用 40点（共通配点78点分）/);
 assert.equal(draftedView.get('autoComparableFactorRaces').children.length,0,
  'an already drafted race is not a held-race salvage');
 assert.equal(draftedView.get('autoRaces').children.length,1);
 assert.equal(draftedView.get('autoRaces').children[0].children[0].children[0].textContent.includes('見送り'),false);
 const draftedCard=draftedView.get('autoRaces').children[0].children[0];
 const formationIndex=draftedCard.children.findIndex(x=>x.className==='formation');
 const factorIndex=draftedCard.children.findIndex(x=>x.className==='automatic-factors');
 assert.ok(formationIndex>=0&&factorIndex>formationIndex,
  'prestart formation must precede optional factor research on a populated race card');
 const preservedDraft=draftedView.storage.get(STORAGE);
 // A forged formal/official result must fail closed, leaving the
 // previously fixed two-factor receipt exactly as it was.
 const forgedSeven=structuredClone(draftedSeven);
 forgedSeven.provisionalFactorResearch.officialJraVerified=true;
 draftedView.setServerRaw(forgedSeven);
 await draftedView.get('autoRun').onclick();
 assert.equal(draftedView.get('autoProvisionalFactorRaces').children.length,0);
 assert.equal(draftedView.get('autoMultiQuickRaces').children.length,0);
 assert.match(draftedView.get('autoProvisionalFactorStatus').textContent,
  /安全に検証できず/);
 assert.equal(draftedView.storage.get(STORAGE),preservedDraft);
 assert.equal(draftedView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 draftedView.setServerRaw(draftedSeven);
 draftedView.advanceClock('2099-01-01T03:15:00Z'); // 12:15 JST > off
 await draftedView.get('autoRun').onclick();
 assert.equal(draftedView.get('autoProvisionalFactorRaces').children.length,0,
  'after post-time an old 7-factor research must not be reconstructed');
 assert.equal(draftedView.get('autoMultiQuickRaces').children.length,0,
  'post-off 7-factor shortlist must also disappear');
 assert.equal(draftedView.storage.get(STORAGE),preservedDraft);
 const comparableView=boot({manualWeekday:false});
 await new Promise(r=>setImmediate(r));
 comparableView.setServerRaw(comparable);
 const compReads=comparableView.requests.length,compStore=comparableView.storage.get(STORAGE);
 await comparableView.get('autoRun').onclick();
 assert.equal(comparableView.requests.length,compReads+1);
 assert.equal(comparableView.get('autoComparableFactorRaces').children.length,1);
 assert.match(comparableView.get('autoComparableFactorRaces').children[0].children[0].textContent,/研究用 40点/);
 assert.match(comparableView.get('autoReferencePulse').textContent,/共通評価 1件/);
 assert.match(comparableView.get('autoComparableFactorStatus').textContent,/検査1R／表示できる研究参考1R／調教不足0R/);
 // A validated reference is now usable directly from its ordinary R.
 const heldCard=comparableView.get('autoRaces').children[0].children[0];
 assert.match(heldCard.children[0].textContent,/参考候補あり（研究用・未購入）/);
 const inline=heldCard.children.find(node=>
  node.className==='inline-validated-research');
 assert.ok(inline,'validated comparable 3連単 reference appears inline');
 assert.match(inline.children[0].textContent,/共通評価・研究用・購入連携なし/);
 assert.match(inline.children[1].textContent,/1着 1・2番/);
 assert.match(inline.children[1].textContent,/2着 1・2・3・4・5番/);
 assert.match(inline.children[1].textContent,/3着 1・2・3・4・5・6・7番/);
 assert.ok(comparableView.get('autoRacePick').children.some(item=>
  /東京 1R｜見送り・参考候補あり/.test(item.textContent)));
 // Distinct research methods can overlap at the same race. The top
 // iPhone shortlist must include exactly one already-validated card per R.
 assert.equal(comparableView.get('autoReferenceQuickRaces').children.length,1);
 assert.equal(comparableView.get('autoMultiQuickRaces').children.length,0,
  'a HELD unsigned comparable race stays in the held quick index');
 assert.match(comparableView.get('autoReferenceQuickTitle').textContent,
  /参考候補 1R（研究用・未購入）/);
 assert.match(comparableView.get('autoReferencePulse').textContent,
  /参考候補 1R（共通評価 1件／近走不足 1件）/,
  'two distinct methods for the same race are counted as ONE research R');
 assert.match(comparableView.get('autoEasyPulse').textContent,
  /見送り 1R（うち発走前参考 1R・未購入）/,
  'research references must remain part of held races, not signed drafts');
 const homePreview=comparableView.get('autoReferenceQuickRaces').children[0];
 assert.match(homePreview.children[0].textContent,/東京 1R/);
 assert.ok(homePreview.children.some(el=>/1着 1・2番/.test(el.textContent)));
 const openHomePreview=homePreview.children.at(-1);
 await openHomePreview.onclick();
 assert.equal(comparableView.get('autoResearchTools').open,true);
 assert.equal(comparableView.get('autoComparableFactorPanel').open,true);
 assert.equal(comparableView.get('autoComparableFactorRaces').children[0].open,true);
 assert.equal(comparableView.storage.get(STORAGE),compStore);
 assert.equal(comparableView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 // Same 7 runners, but staff and rotation records are absent in the
 // JRDB snapshot: train30 + course17 + pace17 = 64 robust research
 // units. Neither missing factor nor the 3pt recent grade gets imputed.
 const core64=structuredClone(comparable);
 for(const horse of core64.automaticFactorScores.races[0].horses){
  for(const key of ['jockey_stable','rotation']){
   const slot=horse.factors[key];
   slot.score=null;slot.points=null;slot.grade='未評価';
    slot.reason=key==='jockey_stable'?'staff_missing':'previous_date_missing';
  }
 }
 Object.assign(core64.comparableFactorResearch.races[0],{
  comparedKeys:['training','course_distance','pace'],comparedWeight:64,
  excludedKeys:['recent','ground','jockey_stable','rotation']
 });
 comparableView.setServerRaw(core64);
 await comparableView.get('autoRun').onclick();
 assert.equal(comparableView.get('autoComparableFactorRaces').children.length,1);
 assert.match(comparableView.get('autoComparableFactorRaces').children[0].children[0].textContent,
  /研究用 40点（共通配点64点分）/);
 assert.ok(comparableView.get('autoRaces').children[0].children[0].children.some(node=>
  node.className==='inline-validated-research'));
 assert.equal(comparableView.get('autoReferenceQuickRaces').children.length,1);
 assert.equal(comparableView.storage.get(STORAGE),compStore);
 assert.equal(comparableView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 const core64Forged=structuredClone(core64);
 core64Forged.automaticFactorScores.races[0].horses[0].factors.pace.points=null;
 core64Forged.automaticFactorScores.races[0].horses[0].factors.pace.score=null;
 core64Forged.automaticFactorScores.races[0].horses[0].factors.pace.grade='未評価';
 comparableView.setServerRaw(core64Forged);
 await comparableView.get('autoRun').onclick();
 assert.equal(comparableView.get('autoComparableFactorRaces').children.length,0);
 assert.match(comparableView.get('autoComparableFactorStatus').textContent,/安全に検証できず/);
 // Forged comparable research must never appear inline; the independently
 // validated near-missing recent method may still be shown as fallback.
 const safeFallback=comparableView.get('autoRaces').children[0].children[0].
  children.find(node=>node.className==='inline-validated-research');
 assert.ok(safeFallback);
 assert.doesNotMatch(safeFallback.children[0].textContent,/共通評価/);
 assert.match(safeFallback.children[0].textContent,/近走不足/);
 // A forged comparable preview cannot hide a separately validated
 // bounded-recent fallback. Show that method, not the forged one.
 assert.equal(comparableView.get('autoReferenceQuickRaces').children.length,1);
 assert.match(comparableView.get('autoReferenceQuickRaces').children[0].children[0].textContent,/近走不足/);
 // Forged 69pt partial set without course/distance must NOT sneak
 // through the new 64pt exception.
 const nonCore=structuredClone(core64);
 for(const horse of nonCore.automaticFactorScores.races[0].horses){
  const course=horse.factors.course_distance;
  course.points=null;course.score=null;course.grade='未評価';
  const ground=horse.factors.ground;
  ground.score=75;ground.points=9;ground.grade='A';
  const staff=horse.factors.jockey_stable;
  const value=90-horse.number*5;
  staff.score=value;staff.points=Number((10*value/100).toFixed(4));
  staff.grade=value>=85?'S':value>=70?'A':value>=55?'B':'C';
 }
 Object.assign(nonCore.comparableFactorResearch.races[0],{
  comparedKeys:['training','pace','ground','jockey_stable'],comparedWeight:69,
  excludedKeys:['recent','course_distance','rotation']
 });
 comparableView.setServerRaw(nonCore);
 await comparableView.get('autoRun').onclick();
 assert.equal(comparableView.get('autoComparableFactorRaces').children.length,0);
 assert.match(comparableView.get('autoComparableFactorStatus').textContent,/安全に検証できず/);
 // A forged comparable preview cannot hide a separately validated
 // bounded-recent fallback. Show that method, not the forged one.
 assert.equal(comparableView.get('autoReferenceQuickRaces').children.length,1);
 assert.match(comparableView.get('autoReferenceQuickRaces').children[0].children[0].textContent,/近走不足/);
 const forgedComparable=structuredClone(comparable);
 forgedComparable.comparableFactorResearch.races[0].first=[1,3];
 comparableView.setServerRaw(forgedComparable);
 await comparableView.get('autoRun').onclick();
 assert.equal(comparableView.get('autoComparableFactorRaces').children.length,0);
 assert.match(comparableView.get('autoComparableFactorStatus').textContent,/安全に検証できず/);
 // A forged comparable preview cannot hide a separately validated
 // bounded-recent fallback. Show that method, not the forged one.
 assert.equal(comparableView.get('autoReferenceQuickRaces').children.length,1);
 assert.match(comparableView.get('autoReferenceQuickRaces').children[0].children[0].textContent,/近走不足/);
 const forgedCounts=structuredClone(comparable);
 forgedCounts.comparableFactorResearch.diagnostics.training_missing=1;
 comparableView.setServerRaw(forgedCounts);
 await comparableView.get('autoRun').onclick();
 assert.equal(comparableView.get('autoComparableFactorRaces').children.length,0);
 assert.match(comparableView.get('autoComparableFactorStatus').textContent,/安全に検証できず/);
 // A forged comparable preview cannot hide a separately validated
 // bounded-recent fallback. Show that method, not the forged one.
 assert.equal(comparableView.get('autoReferenceQuickRaces').children.length,1);
 assert.match(comparableView.get('autoReferenceQuickRaces').children[0].children[0].textContent,/近走不足/);
 comparableView.get('autoDay').value='2099-01-02';
 comparableView.get('autoDay').onchange();
 assert.equal(comparableView.get('autoReferenceQuickRaces').children.length,0);
 assert.match(comparableView.get('autoReferenceQuickTitle').textContent,/未取得/);
 assert.equal(comparableView.get('autoReferenceQuickPanel').open,false);
 // The old 2099-01-01 shortcut cannot reopen an expired day.
 await openHomePreview.onclick();
 assert.equal(openHomePreview.disabled,true);
 assert.equal(comparableView.get('autoComparableFactorRaces').children.length,0);
 assert.match(comparableView.get('autoComparableFactorStatus').textContent,/未取得/);
 const sparse=boot({manualWeekday:false});
 await new Promise(r=>setImmediate(r));
 const sparseResult=boundedRecentFixture();
 // Already observed /tky references may exceed /tze dated runs. Diagnose
 // a possible feed gap, never synthesize an extra 3pt form grade.
 const missingRecent=sparseResult.races[0].runners.filter(h=>h.recent==='未評価').length;
 const sourceGapNames=['more_prior_references_than_tze_runs',
  'no_prior_reference_visible','only_one_dated_run_visible',
  'multiple_unscored_runs_visible','reference_or_tze_coverage_unknown'];
 const sampleSourceCounts=Object.fromEntries(sourceGapNames.map(k=>[k,0]));
 sampleSourceCounts.more_prior_references_than_tze_runs=2;
 sampleSourceCounts.no_prior_reference_visible=1;
 sampleSourceCounts.reference_or_tze_coverage_unknown=missingRecent-3;
 sparseResult.recentCrossfeedDiagnostic={
  version:'owner-recent-crossfeed-diagnostics-1',date:day,raceCount:1,
  examinedHeldRaces:1,unassessedRecentCount:missingRecent,
  reasonCounts:sampleSourceCounts,
  races:[{track:'東京',race:1,unassessedRecentCount:missingRecent,
   reasonCounts:{...sampleSourceCounts}}],
  researchOnly:true,privateOwnerOnly:true,
  officialJraVerified:false,formalRecentGradesVerified:0,
  newProviderRequests:0,existingTicketsChanged:false,
  existingReceiptsChanged:false
 };
 sparse.setServerRaw(sparseResult);
 const sparseStore=sparse.storage.get(STORAGE),sparseBefore=sparse.requests.length;
 await sparse.get('autoRun').onclick();
 assert.equal(sparse.requests.length,sparseBefore+1);
 assert.match(sparse.get('autoSummary').textContent,/研究用自動案 0R／見送り 1R/);
 assert.match(sparse.get('autoUncertainRecentStatus').textContent,/参考グループ 1R/);
 assert.match(sparse.get('autoUncertainRecentHint').textContent,/追加参考 1R/);
 const boundedCard=sparse.get('autoUncertainRecentRaces').children;
 assert.equal(boundedCard.length,1);
 assert.match(boundedCard[0].children[0].textContent,/参考30通り/);
 assert.match(boundedCard[0].children[1].textContent,/1着候補 1・2/);
 assert.equal(sparse.storage.get(STORAGE),sparseStore);
 assert.equal(sparse.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 assert.match(sparse.get('autoMissingFactorSummary').textContent,
  /過去レース参照と近走観測を追加比較：参照の方が多い要調査 2頭/);
 assert.match(sparse.get('autoMissingFactorRaces').children[0].textContent,
  /JRDB過去参照の不足疑い 2頭/);
 const forgedSource=structuredClone(sparseResult);
 forgedSource.recentCrossfeedDiagnostic.unassessedRecentCount++;
 sparse.setServerRaw(forgedSource);
 await sparse.get('autoRun').onclick();
 assert.doesNotMatch(sparse.get('autoMissingFactorSummary').textContent,
  /参照の方が多い要調査/,
  'forged aggregate must not appear or fill unverified horse grades');
 assert.match(sparse.get('autoSummary').textContent,/研究用自動案 0R／見送り 1R/);
 sparse.setServerRaw(sparseResult);
 await sparse.get('autoRun').onclick();
 // The very same already-validated reference is reachable directly from
 // the race screen, without another paid read or a new bet/receipt.
 const refButton=sparse.get('autoReferenceOpen');
 assert.equal(refButton.disabled,false);
 assert.match(sparse.get('autoReferencePulse').textContent,/参考候補 1R/);
 const beforeRefReads=sparse.requests.length;
 sparse.get('autoReferenceQuickPanel').open=false;
 refButton.onclick();
 assert.equal(sparse.get('autoReferenceQuickPanel').open,true,
  'one tap opens the same validated per-race shortlist without another read');
 assert.equal(sparse.get('autoResearchTools').open,true);
 assert.equal(sparse.get('autoUncertainRecentPanel').open,true);
 assert.equal(sparse.requests.length,beforeRefReads);
 assert.equal(sparse.storage.get(STORAGE),sparseStore);
 assert.equal(sparse.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 sparse.get('autoDay').value='2099-01-02';
 sparse.get('autoDay').onchange();
 assert.equal(sparse.get('autoUncertainRecentRaces').children.length,0);
 assert.equal(sparse.get('autoReferenceOpen').disabled,true);
 assert.match(sparse.get('autoReferencePulse').textContent,/未取得/);
 assert.match(sparse.get('autoEasyPulse').textContent,/予想は未取得/);
 assert.match(sparse.get('autoRaceQuickSummary').textContent,/予想は未取得/);
 assert.match(sparse.get('autoUncertainRecentStatus').textContent,/取得前/);
 assert.match(sparse.get('autoUncertainRecentHint').textContent,/未取得/);
 // A four-runner race with one unique S and three A runners can
 // display SIX bounded research combinations without fabricating a
 // missing 3-point recent grade. These are never signed or purchased.
 const smallSparse=boundedRecentFixture(),smallSparseRace=smallSparse.races[0];
 smallSparseRace.runners=smallSparseRace.runners.slice(0,4).map((h,i)=>({
  ...h,training:i===0?'S':'A',recent:'未評価',
  twoFactorGrade:'未評価',twoFactorPoints:null,
  weightedResearchPoints:null,comparisonRank:null,
  missingReasons:['no_linked_recent_record']
 }));
 smallSparseRace.horseCount=4;
 Object.assign(smallSparse.uncertainRecentResearch.races[0],{
  first:[1],second:[1,2,3,4],third:[1,2,3,4],
  points:6,missingRecentCount:4,assessedTrainingCount:4
 });
 withTenPreview(smallSparse);withSourcePassport(smallSparse);
 const smallView=boot({initialServerRaw:smallSparse});
 await new Promise(r=>setImmediate(r));
 const smallCards=smallView.get('autoUncertainRecentRaces').children;
 assert.equal(smallCards.length,1);
 assert.match(smallCards[0].children[0].textContent,/参考6通り/);
 assert.equal(smallView.storage.has(STORAGE),false);
 assert.equal(smallView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 const forgedSmall=structuredClone(smallSparse);
 forgedSmall.uncertainRecentResearch.races[0].first=[2];
 const forgedSmallView=boot({initialServerRaw:forgedSmall});
 await new Promise(r=>setImmediate(r));
 assert.equal(forgedSmallView.get('autoUncertainRecentRaces').children.length,0,
  'tampered narrow training-first shortlist must not render');
 // Even though the payload claims 6 stable combinations, equal workout
 // grades cannot justify an arbitrary first-place runner.
 const ambiguousSmall=structuredClone(smallSparse);
 ambiguousSmall.races[0].runners[0].training='A';
 withTenPreview(ambiguousSmall);withSourcePassport(ambiguousSmall);
 const ambiguousView=boot({initialServerRaw:ambiguousSmall});
 await new Promise(r=>setImmediate(r));
 assert.equal(ambiguousView.get('autoUncertainRecentRaces').children.length,0,
  'four identical workout grades must remain held');
 // Only a mathematically unique training leader may appear as an
 // UNSIGNED one-horse first tier; it never creates receipts or purchases.
 const solo=boundedRecentFixture();
 solo.races[0].runners[1].training='A'; // unique S, all other bands lower
 Object.assign(solo.uncertainRecentResearch.races[0],{
  first:[1],second:[1,2,3,4],third:[1,2,3,4,5,6,7],points:15
 });
 withTenPreview(solo);withSourcePassport(solo);
 const soloView=boot({initialServerRaw:solo});
 await new Promise(r=>setImmediate(r));
 const soloCards=soloView.get('autoUncertainRecentRaces').children;
 assert.equal(soloCards.length,1);
 assert.match(soloCards[0].children[1].textContent,/1着候補 1／2着候補 1・2・3・4/);
 assert.ok(soloCards[0].children.some(x=>
  /1頭軸の参考例/.test(x.textContent||'')),
  'one-horse reference note stays visible alongside all-runners warning');
 assert.match(soloCards[0].children.at(-1).textContent,/3着候補にはこのレースの全頭/);
 assert.equal(soloView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 assert.equal(soloView.storage.has(STORAGE),false);
 // Widened 2nd/3rd groups from ALREADY held missing-recent races:
 // 2 S + 4 A + 1 B. No possible missing recent grade crosses tiers.
 // The old 2nd<=5 limit would hide this stable 2x6x6=40 example.
 // This remains an unsigned, unpurchased *reference*, not an auto-draft.
 const wider=boundedRecentFixture();
 const widerRace=wider.races[0];
 const bandsWide=['S','S','A','A','A','A','B'];
 widerRace.runners=widerRace.runners.map((h,i)=>({
  ...h,training:bandsWide[i],recent:'未評価',
  twoFactorGrade:'未評価',twoFactorPoints:null,
  weightedResearchPoints:null,comparisonRank:null,
  missingReasons:['no_linked_recent_record']
 }));
 Object.assign(wider.uncertainRecentResearch.races[0],{
  first:[1,2],second:[1,2,3,4,5,6],third:[1,2,3,4,5,6],
  points:40,missingRecentCount:7,assessedTrainingCount:7
 });
 withTenPreview(wider);withSourcePassport(wider);
 const wideView=boot({initialServerRaw:wider});
 await new Promise(r=>setImmediate(r));
 const wideCards=wideView.get('autoUncertainRecentRaces').children;
 assert.equal(wideCards.length,1);
 assert.match(wideCards[0].children[0].textContent,/参考40通り/);
 assert.match(wideCards[0].children.at(-1).textContent,
  /最大48点の署名なし参考/);
 assert.equal(wideView.storage.has(STORAGE),false);
 assert.equal(wideView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 assert.equal(wideView.requests.length,1,
  'widened sparse reference must not read JRDB again');
 // A prior server change prefers a stable 36-point formation over
 // a narrow 24-point reference: 1 S / 3 A / 6 B / 4 C, all recent unknown.
 // iPhone verification MUST use the same full 8x18 search, not reject it
 // just because an older <=10 third-choice option also exists.
 const broad=boundedRecentFixture();
 const broadRace=broad.races[0];
 const broadTemplate=structuredClone(broadRace.runners);
 broadRace.runners=Array.from({length:14},(_,i)=>{
  const h=broadTemplate[i%broadTemplate.length];
  return {...h,number:i+1,
   training:i===0?'S':i<4?'A':i<10?'B':'C',
   recent:'未評価',twoFactorGrade:'未評価',twoFactorPoints:null,
   weightedResearchPoints:null,comparisonRank:null,
   missingReasons:['no_linked_recent_record']};
 });
 broadRace.horseCount=14;
 Object.assign(broad.uncertainRecentResearch.races[0],{
  first:[1],second:[1,2,3,4],
  third:Array.from({length:14},(_,i)=>i+1),
  points:36,missingRecentCount:14,assessedTrainingCount:14
 });
 withTenPreview(broad);withSourcePassport(broad);
 const broadView=boot({initialServerRaw:broad});
 await new Promise(r=>setImmediate(r));
 const broadCards=broadView.get('autoUncertainRecentRaces').children;
 assert.equal(broadCards.length,1,
  'stable 36pt whole-tier reference should not be hidden by old narrow rule');
 assert.match(broadCards[0].children[0].textContent,/参考36通り/);
 assert.equal(broadView.requests.length,1,'reference never triggers paid repeat');
 assert.equal(broadView.storage.has(STORAGE),false);
 assert.equal(broadView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 const splitBroad=structuredClone(broad);
 splitBroad.uncertainRecentResearch.races[0].third.pop();
 splitBroad.uncertainRecentResearch.races[0].points=33;
 const splitBroadView=boot({initialServerRaw:splitBroad});
 await new Promise(r=>setImmediate(r));
 assert.equal(splitBroadView.get('autoUncertainRecentRaces').children.length,0,
  'cannot split the four-horse C tier to fabricate a narrower example');
 const wrongBroad=structuredClone(broad);
 wrongBroad.uncertainRecentResearch.races[0].points=24;
 const wrongBroadView=boot({initialServerRaw:wrongBroad});
 await new Promise(r=>setImmediate(r));
 assert.equal(wrongBroadView.get('autoUncertainRecentRaces').children.length,0,
  'wrong score arithmetic must never render as a bounded reference');
 // Full 18-runner group with one distinct S, three tied A, and
 // fourteen tied B can keep the entire B tier at 3rd within 48.
 // Only the original held research is used; no signed ticket is created.
 const wide18=boundedRecentFixture();
 const wide18Race=wide18.races[0];
 const base18=structuredClone(wide18Race.runners);
 wide18Race.runners=Array.from({length:18},(_,i)=>{
  const h=base18[i%base18.length];
  return {...h,number:i+1,training:i===0?'S':i<4?'A':'B',
   recent:'未評価',twoFactorGrade:'未評価',twoFactorPoints:null,
   weightedResearchPoints:null,comparisonRank:null,
   missingReasons:['no_linked_recent_record']};
 });
 wide18Race.horseCount=18;
 Object.assign(wide18.uncertainRecentResearch.races[0],{
  first:[1],second:[1,2,3,4],
  third:Array.from({length:18},(_,i)=>i+1),
  points:48,missingRecentCount:18,assessedTrainingCount:18
 });
 withTenPreview(wide18);withSourcePassport(wide18);
 const fullTierView=boot({initialServerRaw:wide18});
 await new Promise(r=>setImmediate(r));
 const fullTierCards=fullTierView.get('autoUncertainRecentRaces').children;
 assert.equal(fullTierCards.length,1);
 assert.match(fullTierCards[0].children[0].textContent,/参考48通り/);
 assert.match(fullTierCards[0].children.at(-1).textContent,
  /3着候補にはこのレースの全頭/);
 assert.equal(fullTierView.get('autoReferenceOpen').disabled,false);
 assert.equal(fullTierView.storage.has(STORAGE),false);
 assert.equal(fullTierView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 assert.equal(fullTierView.requests.length,1,'no extra read for all-runner tier');
 const forged18=structuredClone(wide18);
 forged18.uncertainRecentResearch.races[0].third.pop();
 forged18.uncertainRecentResearch.races[0].points=45;
 const forged18View=boot({initialServerRaw:forged18});
 await new Promise(r=>setImmediate(r));
 assert.equal(forged18View.get('autoUncertainRecentRaces').children.length,0,
  'cannot omit one tied B horse from an all-runner tier');
 assert.equal(forged18View.storage.has(STORAGE),false);
 // Only when all old shapes fail: a separated two-horse axis and
 // full lower band yield 32 unsigned possibilities for 18 runners.
 const sharedPair=structuredClone(wide18);
 sharedPair.races[0].runners.forEach((h,i)=>{h.training=i<2?'S':'A';});
 Object.assign(sharedPair.uncertainRecentResearch.races[0],{
  first:[1,2],second:[1,2],third:Array.from({length:18},(_,i)=>i+1),points:32
 });
 withTenPreview(sharedPair);withSourcePassport(sharedPair);
 const sharedView=boot({initialServerRaw:sharedPair});
 await new Promise(r=>setImmediate(r));
 const pairCards=sharedView.get('autoUncertainRecentRaces').children;
 assert.equal(pairCards.length,1);
 assert.match(pairCards[0].children[0].textContent,/参考32通り/);
 assert.match(pairCards[0].children[1].textContent,/1着候補 1・2／2着候補 1・2/);
 assert.equal(sharedView.storage.has(STORAGE),false);
 assert.equal(sharedView.requests.length,1);
 const splitPair=structuredClone(sharedPair);
 splitPair.uncertainRecentResearch.races[0].first=[1,3];
 splitPair.uncertainRecentResearch.races[0].second=[1,3];
 const splitPairView=boot({initialServerRaw:splitPair});
 await new Promise(r=>setImmediate(r));
 assert.equal(splitPairView.get('autoUncertainRecentRaces').children.length,0,
  'the client independently refuses a pair that excludes an observed top horse');
 const splitThird=structuredClone(sharedPair);
 splitThird.uncertainRecentResearch.races[0].third.pop();
 splitThird.uncertainRecentResearch.races[0].points=30;
 const splitThirdView=boot({initialServerRaw:splitThird});
 await new Promise(r=>setImmediate(r));
 assert.equal(splitThirdView.get('autoUncertainRecentRaces').children.length,0,
  'a complete tied lower band may not be split to get 30 points');
 const alteredWide=structuredClone(wider);
 alteredWide.uncertainRecentResearch.races[0].second=[1,2,3,4,5,7];
 alteredWide.uncertainRecentResearch.races[0].third=[1,2,3,4,5,7];
 const forgedWide=boot({initialServerRaw:alteredWide});
 await new Promise(r=>setImmediate(r));
 assert.equal(forgedWide.get('autoUncertainRecentRaces').children.length,0);
 assert.match(forgedWide.get('autoUncertainRecentStatus').textContent,
  /安全に確認できません/);
 const expiredWide=boot({initialServerRaw:wider,
  initialClock:'2099-01-01T03:01:00Z'});
 await new Promise(r=>setImmediate(r));
 assert.equal(expiredWide.get('autoUncertainRecentRaces').children.length,0);
 assert.equal(expiredWide.storage.has(STORAGE),false);
 const corrupt=boot({manualWeekday:false});
 await new Promise(r=>setImmediate(r));
 const invalidSparse=boundedRecentFixture();
 invalidSparse.uncertainRecentResearch.races[0].points=40; // 30 is true.
 corrupt.setServerRaw(invalidSparse);
 await corrupt.get('autoRun').onclick();
 assert.match(corrupt.get('autoUncertainRecentStatus').textContent,/安全に確認できません/);
 assert.match(corrupt.get('autoUncertainRecentHint').textContent,/形式確認ができないため非表示/);
 assert.equal(corrupt.get('autoUncertainRecentRaces').children.length,0);
 assert.equal(corrupt.storage.has(STORAGE),false);
 // All 36R are already validated before UI filtering. Mixed holds should
 // be navigable with one tap and must never generate past-off tickets.
 // A missing JRDB row is an unconfirmed provider gap, NEVER an official
 // cancelled race. The view cannot create, backfill or alter tickets.
 const gap=boot();
 await new Promise(r=>setImmediate(r));
 assert.equal(gap.get('autoNextDraft').disabled,false);
 const beforeGapStore=gap.storage.get(STORAGE),beforeGapReq=gap.requests.length;
 gap.setServerRaw(full35WithGap());
 await gap.get('autoRun').onclick();
 assert.equal(gap.requests.length,beforeGapReq+1);
 assert.match(gap.get('autoProgrammeCoverage').textContent,/JRDB番組：35R／3場/);
 assert.match(gap.get('autoProgrammeCoverage').textContent,
  /福島 11\/12R（1〜12R中未検出候補 6R）/);
 assert.match(gap.get('autoProgrammeCoverage').textContent,
  /JRA公式との全場・全R照合は未完成/);
 assert.equal(gap.storage.get(STORAGE),beforeGapStore);
 const mixed=boot();
 await new Promise(r=>setImmediate(r));
 mixed.setServerRaw(full36MixedHolds());
 await mixed.get('autoRun').onclick();
 const reasonButtons=mixed.get('autoHoldReasons').children;
 assert.equal(reasonButtons.length,3);
 assert.match(mixed.get('autoHoldBreakdown').textContent,
  /見送り 35Rの内訳.*調教・近走不足 1R.*候補同点 1R.*暫定発走時刻経過 33R/);
 assert.match(mixed.get('autoHoldBreakdown').textContent,
  /発走時刻経過は資料不足ではありません/);

 assert.equal(reasonButtons[0].dataset.reason,'after_provisional_off');
 assert.match(mixed.get('autoOperationalNext').textContent,/主な見送り：発走済み 33R／候補同点 1R/);
 assert.equal(mixed.get('autoNextDraft').disabled,false,
  'only eligible study drafts may be navigated, never held races');
 assert.match(reasonButtons[0].textContent,/発走済み 33R/);
 assert.equal(reasonButtons[1].dataset.reason,'missing_factors');
 assert.match(reasonButtons[1].textContent,/調教・近走不足 1R/);
 assert.equal(reasonButtons[2].dataset.reason,'ambiguous_equal_grade_boundary');
 assert.match(reasonButtons[2].textContent,/候補同点 1R/);
 const beforeHoldFilter=mixed.requests.length;
 const beforeHoldStorage=mixed.storage.get(STORAGE);
 reasonButtons[1].onclick();
 assert.equal(reasonButtons[1]['aria-pressed'],'true');
 assert.match(mixed.get('autoViewingStatus').textContent,/見送り理由：調教・近走不足 1R/);
 assert.equal(mixed.get('autoRaces').children[0].children.length,1);
 assert.match(mixed.get('autoRaces').children[0].children[0].children[0].textContent,/京都 1R 見送り/);
 assert.equal(mixed.get('autoRaces').children[0].children[0].children.some(x=>x.className==='formation'),false);
 reasonButtons[2].onclick();
 assert.equal(reasonButtons[1]['aria-pressed'],'false');
 assert.equal(reasonButtons[2]['aria-pressed'],'true');
 assert.equal(mixed.get('autoRaces').children[0].children.length,1);
 assert.match(mixed.get('autoRaces').children[0].children[0].children[0].textContent,/福島 1R 見送り/);
 reasonButtons[0].onclick();
 assert.equal(mixed.get('autoRaces').children[0].children.length,33);
 assert.match(mixed.get('autoViewingStatus').textContent,/見送り理由：発走済み 33R/);
 assert.equal(mixed.requests.length,beforeHoldFilter);
 assert.equal(mixed.storage.get(STORAGE),beforeHoldStorage);
 mixed.get('autoVenues').children[1].onclick();
 assert.equal(mixed.get('autoRaces').children[0].children.length,12);
 assert.equal(reasonButtons[0]['aria-pressed'],'false');
 mixed.get('autoDay').value='2099-01-02';
 mixed.get('autoDay').onchange();
 assert.equal(mixed.get('autoHoldReasons').children.length,0);
 assert.match(mixed.get('autoProgrammeCoverage').textContent,/まだ確認していません/);
 assert.match(mixed.get('autoRecordSafety').textContent,/まだ確認していません/);
 assert.match(mixed.get('autoOperationalNext').textContent,/当日の取得結果を確認中/);
 assert.match(mixed.get('autoHoldStatus').textContent,/開催日を取得すると/);
 assert.equal(mixed.storage.get(STORAGE),beforeHoldStorage);
 // Each 401/403/429 cause is actionable on Saturday without printing
 // untrusted JRDB response text or mutating first-write research tickets.
 const failures=boot();
 await new Promise(r=>setImmediate(r));
 const originalLocked=failures.storage.get(STORAGE);
 for(const [kind,visible] of [
   ['provider_auth','401：APIキー・認証キーを確認'],
   ['provider_entitlement','403：β版の利用権限を確認'],
   ['provider_rate_limit','429：間隔を空けて再試行'],
   ['provider','JRDB API通信・応答'],
 ]){
  failures.setAutoDraftFailure({
   error:'SECRET_UNTRUSTED_PROVIDER_MESSAGE',failureStage:'training',
   failureKind:kind,failureDetail:null
  });
  await failures.get('autoRun').onclick();
  const shown=failures.get('autoStatus').textContent;
  assert.ok(shown.includes(visible),'must show safe diagnostic for '+kind);
  assert.ok(!shown.includes('SECRET_UNTRUSTED'));
  assert.match(shown,/未完成の買い目は表示しません/);
  assert.equal(failures.get('autoRaces').children.length,0);
  assert.equal(failures.get('autoHistory').children.length,1);
  assert.equal(failures.storage.get(STORAGE),originalLocked);
  assert.equal(failures.get('autoRun').disabled,false);
 }
 // Render can return HTML instead of private JSON on 502/503/504.
 // Fail closed, show an actionable infrastructure hint, never retry paid
 // reads in a loop or touch the first-written research receipt.
 const gateway=boot();
 await new Promise(r=>setImmediate(r));
 const lockedGateway=gateway.storage.get(STORAGE);
 for(const status of [502,503,504]){
  gateway.setAutoDraftNonJson(status);
  const before=gateway.requests.length;
  await gateway.get('autoRun').onclick();
  assert.equal(gateway.requests.length,before+1);
  assert.match(gateway.get('autoStatus').textContent,
   /Render応答エラー（502\/503\/504）/);
  assert.match(gateway.get('autoOperationalNext').textContent,
   /追加の有料JRDB照会を連打しない/);
  assert.equal(gateway.get('autoRaces').children.length,0);
  assert.equal(gateway.get('autoHistory').children.length,1);
  assert.equal(gateway.storage.get(STORAGE),lockedGateway);
  assert.equal(gateway.get('autoRun').disabled,false);
 }
 gateway.setAutoDraftNonJson(200);
 const beforeBadJson=gateway.requests.length;
 await gateway.get('autoRun').onclick();
 assert.equal(gateway.requests.length,beforeBadJson+1);
 assert.match(gateway.get('autoStatus').textContent,/応答形式未確認/);
 assert.equal(gateway.get('autoRaces').children.length,0);
 assert.equal(gateway.storage.get(STORAGE),lockedGateway);
 gateway.setAutoDraftNonJson(null);
 // A transport failure is not a JRDB data/protocol error. Keep
 // previous signed tickets and never perform an automatic paid retry.
 const disconnected=boot();
 await new Promise(resolve=>setImmediate(resolve));
 const previousSigned=disconnected.storage.get(STORAGE);
 const paidRequestsBefore=disconnected.requests.length;
 disconnected.setAutoDraftNetworkFailure(true);
 await disconnected.get('autoRun').onclick();
 assert.equal(disconnected.requests.length,paidRequestsBefore+1);
 assert.match(disconnected.get('autoStatus').textContent,/【通信エラー】/);
 assert.match(disconnected.get('autoStatus').textContent,
  /自動で有料JRDB照会をやり直しません/);
 assert.match(disconnected.get('autoOperationalNext').textContent,
  /追加の有料JRDB照会を連打しない/);
 assert.doesNotMatch(disconnected.get('autoStatus').textContent,
  /synthetic untrusted/);
 assert.equal(disconnected.get('autoRaces').children.length,0);
 assert.equal(disconnected.get('autoHistory').children.length,1);
 assert.equal(disconnected.storage.get(STORAGE),previousSigned);
 assert.equal(disconnected.get('autoRun').disabled,false);
 disconnected.setAutoDraftNetworkFailure(false);
 // The 70-point study is only attested before the provisional off and
 // persisted once on the iPhone, never blended with ordinary 3連単.
 const coreView=boot();
 await new Promise(r=>setImmediate(r));
 const study=withThreeCore(historical());
 study.coreCapture={
  version:'owner-three-core-receipt-1',date:day,serverSigned:true,
  researchOnly:true,privateOwnerOnly:true,jraScheduleVerified:false,
  officialResultsVerified:false,calibrationReady:false,bettingReady:false,
  actualPurchase:false,receiptCount:0,postOffOrMissingTimeRaces:0,
  receipts:[]
 };
 coreView.setHistorical(study);
 const beforeStudy=coreView.requests.length;
 await coreView.get('autoHistoryAudit').onclick();
 assert.equal(coreView.requests.length,beforeStudy+2); // history and rebound
 assert.match(coreView.get('autoCoreSaveStatus').textContent,/固定対象がありません/);
 assert.equal(coreView.get('autoCoreSaved').children.length,0);
 assert.equal(coreView.storage.get(CORE_STORAGE),undefined);
 assert.equal(coreView.requests.filter(r=>r.url==='/api/owner-three-core-verify').length,0);
 const snapshot={
  version:'owner-three-core-receipt-1',date:day,track:'東京',race:1,
  sourceKind:'prestart-uncalibrated-70-research',
  capturedAt:'2099-01-01T09:00:00+09:00',
  scheduledOffAt:'2099-01-01T12:00:00+09:00',
  raceRunnerCount:7,observedRunnerCount:1,
  horses:[{number:1,bands:{
   training:'S',course_distance:'A',pace:'B'
  },rawThirdPoints:150}],
  researchOnly:true,officialJraVerified:false,
  sourceHypothesesUncalibrated:true,actualPurchase:false,
  predictionReady:false
 };
 const sealed={snapshot,signature:'c'.repeat(64)};
 coreView.storage.set(CORE_STORAGE,JSON.stringify([sealed]));
 coreView.get('autoDay').value='2099-01-02';
 coreView.get('autoDay').onchange();
 coreView.get('autoDay').value='2099-01-01';
 coreView.get('autoDay').onchange();
 assert.equal(coreView.get('autoCoreSaved').children.length,1);
 assert.match(coreView.get('autoCoreSaved').children[0].children[0].textContent,/研究用70点・1頭分/);
 const lockedCore=coreView.storage.get(CORE_STORAGE),callCount=coreView.requests.length;
 await coreView.get('autoCoreVerify').onclick();
 assert.equal(coreView.requests.length,callCount+1);
 assert.match(coreView.get('autoCoreVerifyStatus').textContent,/サーバー署名確認成功：1R/);
 assert.equal(coreView.storage.get(CORE_STORAGE),lockedCore);
 // Explicit postrace comparison reads at most one provider query and
 // must not store outcome as a forecast, graded score or purchased ticket.
 const ticketBeforeProvider=coreView.storage.get(STORAGE);
 const requestsBeforeCoreCompare=coreView.requests.length;
 await coreView.get('autoCoreProviderCheck').onclick();
 assert.equal(coreView.requests.length,requestsBeforeCoreCompare+1);
 assert.equal(coreView.requests.at(-1).url,'/api/owner-three-core-provider-check');
 assert.match(coreView.get('autoCoreProviderStatus').textContent,/暫定1〜3着を観測 1\/1R/);
 assert.match(coreView.get('autoCoreProviderStatus').textContent,/JRA公式結果・勝率・正式的中・回収率は未照合/);
 const card=coreView.get('autoCoreProviderRaces').children[0];
 assert.match(card.children[1].textContent,/JRDB暫定1〜3着：1→2→3/);
 assert.match(card.children[2].textContent,/発走前研究値：50.00\/70点/);
 assert.equal(coreView.storage.get(CORE_STORAGE),lockedCore);
 assert.equal(coreView.storage.get(STORAGE),ticketBeforeProvider);
 coreView.setCoreProviderCorrupt(true);
 await coreView.get('autoCoreProviderCheck').onclick();
 assert.match(coreView.get('autoCoreProviderStatus').textContent,/安全に比較できませんでした/);
 assert.equal(coreView.get('autoCoreProviderRaces').children.length,0);
 assert.equal(coreView.storage.get(CORE_STORAGE),lockedCore);
 coreView.setCoreProviderCorrupt(false);
 coreView.setCoreVerificationOk(false);
 await coreView.get('autoCoreVerify').onclick();
 assert.match(coreView.get('autoCoreVerifyStatus').textContent,/署名を確認できませんでした/);
 assert.equal(coreView.storage.get(CORE_STORAGE),lockedCore);
 coreView.setCoreVerificationOk(true);
 coreView.get('autoDay').value='2099-01-03';
 coreView.get('autoDay').onchange();
 assert.equal(coreView.get('autoCoreProviderCheck').disabled,true);
 assert.equal(coreView.get('autoCoreProviderRaces').children.length,0);
 assert.equal(coreView.storage.get(CORE_STORAGE),lockedCore);
 // Five-factor 85-weight observations are frozen once and outcome review
 // never changes research, earlier tickets, purchases or 100-yen ROI.
 const fiveSnapshot={
  version:'owner-five-core-receipt-1',date:day,track:'東京',race:1,
  sourceKind:'prestart-uncalibrated-85-research',
  capturedAt:'2099-01-01T09:00:00+09:00',
  scheduledOffAt:'2099-01-01T12:00:00+09:00',
  raceRunnerCount:7,observedRunnerCount:1,
  horses:[{number:1,bands:{
   training:'S',course_distance:'A',pace:'B',ground:'A',recent:'C'
  },rawThirdPoints:174}],
  researchOnly:true,sourceHypothesesUncalibrated:true,
  officialJraVerified:false,predictionReady:false,actualPurchase:false
 };
 const fiveReceipt={snapshot:fiveSnapshot,signature:'d'.repeat(64)};
 coreView.storage.set(FIVE_STORAGE,JSON.stringify([fiveReceipt]));
 coreView.get('autoDay').value='2099-01-02';coreView.get('autoDay').onchange();
 coreView.get('autoDay').value='2099-01-01';coreView.get('autoDay').onchange();
 assert.equal(coreView.get('autoFiveProviderCheck').disabled,false);
 const originalFive=coreView.storage.get(FIVE_STORAGE);
 const beforeFiveCheck=coreView.requests.length;
 await coreView.get('autoFiveProviderCheck').onclick();
 assert.equal(coreView.requests.length,beforeFiveCheck+1);
 assert.equal(coreView.requests.at(-1).url,'/api/owner-five-core-provider-check');
 assert.match(coreView.get('autoFiveProviderStatus').textContent,/暫定着順を観測 1\/1R/);
 assert.match(coreView.get('autoFiveProviderStatus').textContent,/回収率は未確認/);
 assert.match(coreView.get('autoFiveProviderRaces').children[0]
  .children[2].textContent,/58.00\/85/);
 assert.equal(coreView.get('autoFiveProviderRaces').children.length,6);
 const groundDetail=coreView.get('autoFiveProviderRaces').children[5];
 assert.match(groundDetail.children[0].textContent,/馬場適性の配点比較/);
 assert.match(groundDetail.children[2].textContent,/実上位3頭の平均捕捉率.*未集計/);
 assert.match(groundDetail.children[3].textContent,/実1着を上位3頭に含む割合.*未集計/);
 const paceDetail=coreView.get('autoFiveProviderRaces').children[4];
 assert.match(paceDetail.children[0].textContent,/展開・脚質17点の上位3頭比較/);
 assert.match(paceDetail.children[2].textContent,/実上位3頭の平均捕捉率.*未集計/);
 assert.match(paceDetail.children[3].textContent,/実1着を上位3頭に含む割合.*未集計/);
 const courseDetail=coreView.get('autoFiveProviderRaces').children[3];
 assert.match(courseDetail.children[0].textContent,/コース距離17点の上位3頭比較/);
 assert.match(courseDetail.children[2].textContent,/捕捉率は未集計/);
 const bandsDetail=coreView.get('autoFiveProviderRaces').children[1];
 assert.match(bandsDetail.children[0].textContent,/研究母数と暫定勝ち馬/);
 assert.match(bandsDetail.children[1].textContent,/研究帯を持っていた1頭が母数/);
 assert.match(bandsDetail.children[2].textContent,/調教｜S：研究対象1頭／JRDB暫定1着1頭/);
 assert.match(coreView.get('autoFiveProviderStatus').textContent,/研究対象 1頭/);
 assert.equal(coreView.storage.get(FIVE_STORAGE),originalFive);
 assert.equal(coreView.storage.get(STORAGE),ticketBeforeProvider);
 coreView.setFiveExposureCorrupt(true);
 await coreView.get('autoFiveProviderCheck').onclick();
 assert.match(coreView.get('autoFiveProviderStatus').textContent,/安全に比較できませんでした/);
 assert.equal(coreView.get('autoFiveProviderRaces').children.length,0);
 assert.equal(coreView.storage.get(FIVE_STORAGE),originalFive);
 coreView.setFiveExposureCorrupt(false);
 coreView.setCourseStudyCorrupt(true);
 await coreView.get('autoFiveProviderCheck').onclick();
 assert.match(coreView.get('autoFiveProviderStatus').textContent,/安全に比較できませんでした/);
 assert.equal(coreView.get('autoFiveProviderRaces').children.length,0);
 assert.equal(coreView.storage.get(FIVE_STORAGE),originalFive);
 coreView.setCourseStudyCorrupt(false);
 coreView.setCoreProviderCorrupt(true);
 await coreView.get('autoFiveProviderCheck').onclick();
 assert.match(coreView.get('autoFiveProviderStatus').textContent,
              /安全に比較できませんでした/);
 assert.equal(coreView.get('autoFiveProviderRaces').children.length,0);
 assert.equal(coreView.storage.get(FIVE_STORAGE),originalFive);
 coreView.setCoreProviderCorrupt(false);
 coreView.setPaceStudyCorrupt(true);
 await coreView.get('autoFiveProviderCheck').onclick();
 assert.match(coreView.get('autoFiveProviderStatus').textContent,/安全に比較できませんでした/);
 assert.equal(coreView.get('autoFiveProviderRaces').children.length,0);
 assert.equal(coreView.storage.get(FIVE_STORAGE),originalFive);
 coreView.setPaceStudyCorrupt(false);
 // Synthetic full 4-runner signed receipt; actual winner excluded by pace.
 const fullFive=structuredClone(fiveReceipt);
 fullFive.snapshot.raceRunnerCount=4;fullFive.snapshot.observedRunnerCount=4;
 fullFive.snapshot.horses=['C','S','S','S'].map((grade,i)=>({
  number:i+1,bands:{training:'B',course_distance:'B',pace:grade,ground:'B',recent:'B'},
  rawThirdPoints:grade==='C'?65:125
 }));
 coreView.storage.set(FIVE_STORAGE,JSON.stringify([fullFive]));
 coreView.get('autoDay').value='2099-01-02';coreView.get('autoDay').onchange();
 coreView.get('autoDay').value='2099-01-01';coreView.get('autoDay').onchange();
 const storedFull=coreView.storage.get(FIVE_STORAGE);
 await coreView.get('autoFiveProviderCheck').onclick();
 const fullPace=coreView.get('autoFiveProviderRaces').children[4];
 assert.match(fullPace.children[2].textContent,/75.00% → あり 66.67%｜差 -8.33pt/);
 assert.match(fullPace.children[4].textContent,/75.00% → あり 0.00%｜差 -75.00pt/);
 const fullGround=coreView.get('autoFiveProviderRaces').children[5];
 assert.match(fullGround.children[2].textContent,/なし 66.67% → 12点 66.67% → 15点 66.67%/);
 assert.match(fullGround.children[4].textContent,/12点→15点｜差 0.00pt／改善 0R・同じ 1R・悪化 0R/);
 assert.match(fullGround.children[5].textContent,/なし 0.00% → 12点 0.00% → 15点 0.00%/);
 coreView.setGroundStudyCorrupt(true);
 await coreView.get('autoFiveProviderCheck').onclick();
 assert.match(coreView.get('autoFiveProviderStatus').textContent,/安全に比較できませんでした/);
 assert.equal(coreView.get('autoFiveProviderRaces').children.length,0);
 coreView.setGroundStudyCorrupt(false);
 assert.equal(coreView.storage.get(FIVE_STORAGE),storedFull);
 assert.equal(coreView.storage.get(STORAGE),ticketBeforeProvider);
 coreView.storage.set(FIVE_STORAGE,originalFive);
 coreView.get('autoDay').value='2099-01-03';coreView.get('autoDay').onchange();
 assert.equal(coreView.get('autoFiveProviderCheck').disabled,true);
 assert.equal(coreView.get('autoFiveProviderRaces').children.length,0);
 // Signed 79-point prestart tickets are isolated from the older 85 study
 // and remain usable for non-mutating server verification after race off.
 const r6Proof=boot(),r6First=[1,2],r6Second=[1,2,3,4,5],
  r6Third=[1,2,3,4,5,6,7],r6Tickets=[];
 for(const x of r6First)for(const y of r6Second)for(const z of r6Third)
  if(x!==y&&x!==z&&y!==z)r6Tickets.push([x,y,z]);
 const r6Entry={signature:'e'.repeat(64),snapshot:{
  version:'owner-research6-draft-receipt-1',
  date:day,track:'東京',race:1,
  sourceKind:'prestart-unverified-research6-79-draft',
  capturedAt:'2099-01-01T09:00:00+09:00',
  scheduledOffAt:'2099-01-01T12:00:00+09:00',
  policyVersion:'research-6',researchWeight:79,
  remainingUnassessedWeight:21,runnerCount:7,
  first:r6First,second:r6Second,third:r6Third,
  tickets:r6Tickets,points:40,amountYen:4000,
  researchOnly:true,officialJraVerified:false,
  predictionReady:false,actualPurchase:false
 }};
 r6Proof.storage.set(R6_STORAGE,JSON.stringify([r6Entry]));
 r6Proof.get('autoDay').value=date;
 r6Proof.get('autoDay').onchange();
 assert.match(r6Proof.get('autoResearch6DraftSaveStatus').textContent,/初回固定した新79点/);
 assert.equal(r6Proof.get('autoResearch6DraftVerify').disabled,false);
 assert.equal(r6Proof.get('autoResearch6DraftSaved').children.length,1);
 // 79-point first-write signed research is visible on the forecast home,
 // even if the older two-factor automatic main feed is not reloaded.
 const fiveCard=r6Proof.get('autoFiveQuickSaved').children;
 assert.equal(fiveCard.length,1);
 assert.match(fiveCard[0].children[0].textContent,/東京 1R.*40点/);
 assert.match(fiveCard[0].children[1].textContent,/1着 1・2番/);
 assert.match(fiveCard[0].children[4].children[1].textContent,/1→2→3/);
 assert.match(r6Proof.get('autoFiveQuickStatus').textContent,/署名の真正性.*未検証/);
 const r6Original=r6Proof.storage.get(R6_STORAGE);
 await r6Proof.get('autoResearch6DraftVerify').onclick();
 assert.match(r6Proof.get('autoResearch6DraftVerifyStatus').textContent,/署名を確認：1R/);
 assert.equal(r6Proof.storage.get(R6_STORAGE),r6Original);
 assert.equal(r6Proof.requests.filter(x=>
  x.url==='/api/owner-research6-draft-verify').length,1);
 assert.equal(r6Proof.requests.filter(x=>x.url==='/api/jrdb/history').length,0);
 assert.equal(r6Proof.get('autoResearch6PayoffCheck').disabled,false);
 await r6Proof.get('autoResearch6PayoffCheck').onclick();
 assert.match(r6Proof.get('autoResearch6PayoffStatus').textContent,/79点参考収支 1R／保留 0R/);
 assert.match(r6Proof.get('autoResearch6PayoffRows').children[0].textContent,/22,050円.*651.3%/);
 assert.equal(r6Proof.storage.get(R6_STORAGE),r6Original);
 assert.equal(r6Proof.requests.filter(x=>x.url==='/api/owner-research6-payoff-review').length,1);
 r6Proof.get('autoDay').value='2099-01-02';
 r6Proof.get('autoDay').onchange();
 assert.equal(r6Proof.get('autoResearch6PayoffRows').children.length,0);
 assert.equal(r6Proof.get('autoResearch6PayoffCheck').disabled,true);
 const venuesR6=boot();
 const makeVenueR6=(track,race)=>({...r6Entry,snapshot:{...r6Entry.snapshot,track,race}});
 venuesR6.storage.set(R6_STORAGE,JSON.stringify([
  makeVenueR6('東京',10),makeVenueR6('京都',2),makeVenueR6('東京',2)
 ]));
 venuesR6.get('autoDay').value=date;
 venuesR6.get('autoDay').onchange();
 const venueStorage=venuesR6.storage.get(R6_STORAGE);
 assert.equal(venuesR6.get('autoFiveQuickSaved').children.length,3);
 const venueButtons=venuesR6.get('autoFiveQuickTracks').children;
 assert.equal(venueButtons.length,3);
 const beforeVenueCalls=venuesR6.requests.length;
 venueButtons.find(b=>b.textContent==='東京 2R').onclick();
 const filtered=venuesR6.get('autoFiveQuickSaved').children;
 assert.equal(filtered.length,2);
 assert.match(filtered[0].children[0].textContent,/東京 2R/);
 assert.match(filtered[1].children[0].textContent,/東京 10R/);
 assert.equal(filtered[0].children[5].href,'/owner-100yen-review?date=2099-01-01&mode=research79&track='+encodeURIComponent('東京')+'&race=2#jraResultCandidatePanel');
 assert.equal(venuesR6.requests.length,beforeVenueCalls);
 assert.equal(venuesR6.storage.get(R6_STORAGE),venueStorage);
 venuesR6.get('autoFiveReviewJump').onclick();
 assert.equal(venuesR6.get('autoResearch6ReviewPanel').open,true);
 venuesR6.get('autoDay').value='2099-01-02';
 venuesR6.get('autoDay').onchange();
 assert.equal(venuesR6.get('autoFiveQuickTracks').children.length,0);
 venuesR6.get('autoDay').value=date;
 venuesR6.get('autoDay').onchange();
 assert.equal(venuesR6.get('autoFiveQuickSaved').children.length,3);
 const wideR6=boot(),wideSix=[1,2,3,4,5,6],wideTickets=[];
 for(const x of r6First)for(const y of wideSix)for(const z of wideSix)
  if(x!==y&&x!==z&&y!==z)wideTickets.push([x,y,z]);
 assert.equal(wideTickets.length,40);
 wideR6.storage.set(R6_STORAGE,JSON.stringify([{
  ...r6Entry,snapshot:{...r6Entry.snapshot,second:wideSix,third:wideSix,
   tickets:wideTickets}
 }]));
 wideR6.get('autoDay').value=date;
 wideR6.get('autoDay').onchange();
 assert.equal(wideR6.get('autoResearch6DraftVerify').disabled,false);
 assert.equal(wideR6.get('autoFiveQuickSaved').children.length,1);
 await wideR6.get('autoResearch6DraftVerify').onclick();
 assert.match(wideR6.get('autoResearch6DraftVerifyStatus').textContent,/署名を確認：1R/);
 const forgedR6=boot();
 forgedR6.storage.set(R6_STORAGE,JSON.stringify([{
  ...r6Entry,snapshot:{...r6Entry.snapshot,amountYen:9900}
 }]));
 forgedR6.get('autoDay').value=date;
 forgedR6.get('autoDay').onchange();
 assert.equal(forgedR6.get('autoResearch6DraftVerify').disabled,true);
 assert.match(forgedR6.get('autoResearch6DraftSaveStatus').textContent,/確認できません/);
 assert.equal(forgedR6.get('autoFiveQuickSaved').children.length,0,
  'invalid 79-point frozen ticket cannot be promoted in main view');
 assert.match(forgedR6.get('autoFiveQuickStatus').textContent,/不整合/);
 // Historical /dky training index vs /dse finish requires explicit
 // click, is one-date bounded, cannot affect rankings or earlier receipts,
 // and cannot silently repeat a potentially billable date query.
 const retrospective=boot();
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(retrospective.requests.filter(x=>
  x.url.startsWith('/api/jrdb/historical-training-check?')).length,0);
 retrospective.get('autoHistoricalTrainingDay').value='2098-12-30';
 const initialStorage=[...retrospective.storage.entries()];
 await retrospective.get('autoHistoricalTrainingCheck').onclick();
 assert.equal(retrospective.requests.filter(x=>
  x.url==='/api/jrdb/historical-training-check?date=20981230').length,1);
 assert.match(retrospective.get('autoHistoricalTrainingStatus').textContent,
  /過去2Rの資料を確認。比較可能 1R／指数最上位が1着 1R/);
 assert.equal(retrospective.get('autoHistoricalTrainingRaces').children.length,2);
 assert.match(retrospective.get('autoHistoricalTrainingRaces').children[0].textContent,
  /調教指数 4\/4頭／着順 4頭/);
 assert.ok(retrospective.storage.has(
  'keiba-nine-owner-historical-training-day-attempt-v1-20981230'));
 assert.ok([...initialStorage].every(([k,v])=>retrospective.storage.get(k)===v));
 await retrospective.get('autoHistoricalTrainingCheck').onclick();
 assert.equal(retrospective.requests.filter(x=>
  x.url.startsWith('/api/jrdb/historical-training-check?')).length,1,
  'same historical day never auto-bills a second read');
 assert.match(retrospective.get('autoHistoricalTrainingStatus').textContent,
  /既に1回照会/);
 const tamperedHistorical=boot();
 await new Promise(resolve=>setImmediate(resolve));
 tamperedHistorical.get('autoHistoricalTrainingDay').value='2098-12-30';
 const forgedPast=trainingHistorical();
 forgedPast.races[0].topIndexWinnerObserved=false;
 tamperedHistorical.setHistoricalTraining(forgedPast);
 await tamperedHistorical.get('autoHistoricalTrainingCheck').onclick();
 assert.equal(tamperedHistorical.get('autoHistoricalTrainingRaces').children.length,0);
 assert.match(tamperedHistorical.get('autoHistoricalTrainingStatus').textContent,
  /照合に失敗/);
 const lateHistorical=boot();
 lateHistorical.get('autoHistoricalTrainingDay').value='2099-01-01';
 await lateHistorical.get('autoHistoricalTrainingCheck').onclick();
 assert.equal(lateHistorical.requests.filter(x=>
  x.url.startsWith('/api/jrdb/historical-training-check?')).length,0);
 assert.match(lateHistorical.get('autoHistoricalTrainingStatus').textContent,
  /過去180日以内/);
 // /tcy + /tch cross-check must run ONLY when the owner taps the
 // four-source button. Count mismatches do not create formal training grades.
 const pairStudy=boot();
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(pairStudy.get('autoTcyTchCompare').disabled,false);
 assert.equal(pairStudy.requests.filter(x=>
  x.url.startsWith('/api/jrdb/training-source-crosscheck?')).length,0);
 const savedBeforeCrosscheck=[...pairStudy.storage.entries()];
 await pairStudy.get('autoTcyTchCompare').onclick();
 assert.equal(pairStudy.requests.filter(x=>
  x.url==='/api/jrdb/training-source-crosscheck?date='+day).length,1);
 assert.match(pairStudy.get('autoTcyTchStatus').textContent,
  /調教2資料を1Rで照合。両方揃う 2\/7頭/);
 assert.equal(pairStudy.get('autoTcyTchRaces').children.length,1);
 assert.match(pairStudy.get('autoTcyTchRaces').children[0].textContent,
  /東京 1R｜両方の資料が揃う 2\/7頭／調教分析のみ 2頭／本追切のみ 1頭／どちらも不足 2頭/);
 assert.match(pairStudy.get('autoTcyTchRaces').children[0].textContent,/前1〜7日で両資料が揃う 1\/7頭／要確認 6頭/);
 assert.match(pairStudy.get('autoTcyTchStatus').textContent,/資料不足率順に表示/);
 assert.deepEqual([...pairStudy.storage.entries()],savedBeforeCrosscheck);
 const malformedPrior=trainingCrosscheck();
 malformedPrior.races[0].bothWithPriorWeekComplete=3;
 malformedPrior.summary.bothWithPriorWeekComplete=3;
 pairStudy.setTrainingCrosscheck(malformedPrior);
 await pairStudy.get('autoTcyTchCompare').onclick();
 assert.equal(pairStudy.get('autoTcyTchRaces').children.length,0);
 assert.match(pairStudy.get('autoTcyTchStatus').textContent,/比較を保留/);
 const inconsistentSubset=trainingCrosscheck();
 Object.assign(inconsistentSubset.races[0],{tchPriorWeekComplete:3,priorWeekCompleteWithoutTcy:2,neitherWithPriorWeekComplete:1});
 Object.assign(inconsistentSubset.summary,{tchPriorWeekComplete:3,priorWeekCompleteWithoutTcy:2,neitherWithPriorWeekComplete:1});
 pairStudy.setTrainingCrosscheck(inconsistentSubset);
 await pairStudy.get('autoTcyTchCompare').onclick();
 assert.equal(pairStudy.get('autoTcyTchRaces').children.length,0);
 assert.match(pairStudy.get('autoTcyTchStatus').textContent,/比較を保留/);
 const malformedCrosscheck=trainingCrosscheck();
 malformedCrosscheck.races[0].bothComplete=6;
 pairStudy.setTrainingCrosscheck(malformedCrosscheck);
 await pairStudy.get('autoTcyTchCompare').onclick();
 assert.equal(pairStudy.get('autoTcyTchRaces').children.length,0);
 assert.match(pairStudy.get('autoTcyTchStatus').textContent,/比較を保留/);
 assert.deepEqual([...pairStudy.storage.entries()],savedBeforeCrosscheck);
 pairStudy.get('autoDay').value='2099-01-03';
 pairStudy.get('autoDay').onchange();
 assert.equal(pairStudy.get('autoTcyTchCompare').disabled,true);
 assert.equal(pairStudy.get('autoTcyTchRaces').children.length,0);
 // Main-workout /tch research is strictly explicit and does not alter
 // ranking, signed first-written bets, purchases or provider history.
 const tchView=boot();
 await new Promise(r=>setImmediate(r));
 assert.equal(tchView.get('autoMainWorkoutCheck').disabled,false,
  'manual /tch button enabled after basic roster validation');
 assert.equal(tchView.requests.filter(x=>
  x.url.startsWith('/api/jrdb/main-workout-evidence?')).length,0);
 const tchStorageBefore=new Map(tchView.storage);
 await tchView.get('autoMainWorkoutCheck').onclick();
 assert.equal(tchView.requests.filter(x=>
  x.url.startsWith('/api/jrdb/main-workout-evidence?date=')).length,1);
 assert.match(tchView.get('autoMainWorkoutStatus').textContent,
  /本追切を1R照合。記録あり 5頭／追切指数あり 2頭/);
 assert.equal(tchView.get('autoMainWorkoutRaces').children.length,1);
 assert.match(tchView.get('autoMainWorkoutRaces').children[0].textContent,
  /東京 1R｜本追切 5\/7頭／7日以内 3頭／追切指数 2頭/);
 assert.deepEqual([...tchView.storage.entries()],
  [...tchStorageBefore.entries()],'/tch audit cannot modify fixed bets');
 assert.match(tchView.get('autoMainWorkoutRaces').children[0].textContent,/前1〜7日・指数と終いが同一資料に揃う 1頭/);
 const badPrior=mainWorkouts();
 badPrior.races[0].runners[1].priorSevenDaysIndexTimePairRecorded=true;
 tchView.setMainWorkout(badPrior);
 await tchView.get('autoMainWorkoutCheck').onclick();
 assert.equal(tchView.get('autoMainWorkoutRaces').children.length,0);
 assert.match(tchView.get('autoMainWorkoutStatus').textContent,/確認は保留/);
 const forgedWorkout=mainWorkouts();
 forgedWorkout.races[0].runners[0].trainingGrade='S';
 tchView.setMainWorkout(forgedWorkout);
 await tchView.get('autoMainWorkoutCheck').onclick();
 assert.equal(tchView.get('autoMainWorkoutRaces').children.length,0);
 assert.match(tchView.get('autoMainWorkoutStatus').textContent,/確認は保留/);
 tchView.get('autoDay').value='2099-01-03';
 tchView.get('autoDay').onchange();
 assert.equal(tchView.get('autoMainWorkoutCheck').disabled,true,
  'selected date switch invalidates any /tch paid-read eligibility');
 assert.equal(tchView.get('autoMainWorkoutRaces').children.length,0);
 // An explicit 5-factor button reuses the existing history pipeline
 // and never bills for historic reads merely on initial app opening.
 const quick79=boot();
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(quick79.requests.filter(x=>x.url==='/api/jrdb/history').length,0);
 // The harness completes its default authenticated base-day read before
 // this assertion; no extra manual base fetch is needed or wanted.
 assert.equal(quick79.get('autoFiveQuick').disabled,false,
  'history action unlocks after validated basic programme');
 assert.equal(quick79.requests.filter(x=>x.url==='/api/jrdb/history').length,0);
 const prevQuickStorage=quick79.storage.get(STORAGE);
 await quick79.get('autoFiveQuick').onclick();
 assert.equal(quick79.requests.filter(x=>x.url==='/api/jrdb/history').length,1);
 assert.deepEqual(JSON.parse(quick79.requests.find(x=>x.url==='/api/jrdb/history')
  .options.body),{date:day,limit:8});
 assert.match(quick79.get('autoFiveQuickStatus').textContent,/5項目の過去照合完了/);
 assert.equal(quick79.get('autoFiveQuickSaved').children.length,0,
  'no signed 79-point draft in synthetic hold-only history');
 await quick79.get('autoFiveQuick').onclick();
 assert.equal(quick79.requests.filter(x=>x.url==='/api/jrdb/history').length,1,
  'second same-day quick click never triggers another 16-read historical query');
 assert.match(quick79.get('autoFiveQuickStatus').textContent,/追加JRDB照会0回/);
 assert.equal(quick79.storage.get(STORAGE),prevQuickStorage);
 const quickStaff=boot();
 await new Promise(resolve=>setImmediate(resolve));
 await quickStaff.get('autoRun').onclick();
 quickStaff.get('autoHistoryStaffSample').checked=true;
 await quickStaff.get('autoFiveQuick').onclick();
 assert.equal(quickStaff.requests.filter(x=>x.url==='/api/jrdb/history').length,0);
 assert.match(quickStaff.get('autoFiveQuickStatus').textContent,
  /最大16回に収めるにはチェックを外して/);
 // The prestart 79-point sparse observation is a DISTINCT signature
 // archive: no purchase, no ROI, and no backdated new candidate.
 const sparseTickets=[];
 for(const a of [1,2])for(const b of [1,2,3,4,5])
  for(const c of [1,2,3,4,5,6,7])
   if(a!==b&&a!==c&&b!==c)sparseTickets.push([a,b,c]);
 const sparseEntry={signature:'f'.repeat(64),snapshot:{
  version:'owner-sparse-five-reference-receipt-1',
  date:day,track:'東京',race:1,
  sourceKind:'prestart-sparse-recent-79-research-record',
  capturedAt:'2099-01-01T09:00:00+09:00',
  scheduledOffAt:'2099-01-01T12:00:00+09:00',
  policyVersion:'research-6',
  runnerCount:7,missingRecentCount:7,
  first:[1,2],second:[1,2,3,4,5],
  third:[1,2,3,4,5,6,7],
  tickets:sparseTickets,points:40,amountYen:4000,
  researchOnly:true,scoreCalibrated:false,
  officialJraVerified:false,predictionReady:false,
  bettingReady:false,actualPurchase:false
 }};
 const sparseStored=new Map([[SPARSE_STORAGE,JSON.stringify([sparseEntry])]]);
 const sparseView=boot({manualWeekday:false,seedStorage:sparseStored});
 sparseView.get('autoDay').value=date;
 sparseView.get('autoDay').onchange();
 assert.equal(sparseView.get('autoFiveSparseSaved').children.length,1,
  'frozen sparse research must be visible in daily owner app after reopen');
 assert.match(sparseView.get('autoFiveSparseSavedStatus').textContent,
  /初回固定|発走前固定/);
 assert.match(sparseView.get('autoFiveSparseSaved').children[0]
  .children[0].textContent,/東京 1R.*40組/);
 assert.match(sparseView.get('autoFiveSparseSaved').children[0]
  .children[1].textContent,/1着 1・2番/);
 assert.match(sparseView.get('autoFiveSparseSaved').children[0]
  .children[4].children[1].textContent,/1→2→3/);
 assert.equal(sparseView.requests.filter(x=>x.url==='/api/jrdb/history').length,0);
 assert.equal(sparseView.storage.get(SPARSE_STORAGE),sparseStored.get(SPARSE_STORAGE));
 assert.equal(sparseView.storage.has('keiba-nine-owner-real-purchases-v1'),false);
 sparseView.get('autoDay').value='2099-01-03';
 sparseView.get('autoDay').onchange();
 assert.equal(sparseView.get('autoFiveSparseSaved').children.length,0,
  "a different day cannot show old reference as today's pick");
 sparseView.get('autoDay').value=date;sparseView.get('autoDay').onchange();
 assert.equal(sparseView.get('autoFiveSparseSaved').children.length,1);
 const corruptSparse=structuredClone(sparseEntry);
 corruptSparse.snapshot.tickets[0]=[1,1,2];
 const forgedStorage=new Map([[SPARSE_STORAGE,JSON.stringify([corruptSparse])]]);
 const badSparse=boot({manualWeekday:false,seedStorage:forgedStorage});
 badSparse.get('autoDay').value=date;badSparse.get('autoDay').onchange();
 assert.equal(badSparse.get('autoFiveSparseSaved').children.length,0);
 assert.match(badSparse.get('autoFiveSparseSavedStatus').textContent,/不整合/);
 assert.equal(badSparse.storage.get(SPARSE_STORAGE),forgedStorage.get(SPARSE_STORAGE));
 assert.equal(badSparse.requests.filter(x=>x.url==='/api/jrdb/history').length,0);
 // A legitimate server-signed response can arrive AFTER a race has begun.
 // Never newly save or display that formation; keep other pre-off races.
 const delayed=boot();
 await new Promise(resolve=>setImmediate(resolve));
 delayed.storage.delete(STORAGE); // No prior lock for the test day.
 const straddled=full36EligibleDrafts();
 straddled.races[0].postTime='11:00';
 straddled.researchReceipts[0].snapshot.scheduledOffAt=
  '2099-01-01T11:00:00+09:00';
 delayed.setServerRaw(straddled);
 let allowDelayedReply;
 const paused=new Promise(resolve=>{allowDelayedReply=resolve;});
 delayed.waitNextFetch(paused);
 const pending=delayed.get('autoRun').onclick();
 delayed.advanceClock('2099-01-01T02:30:00Z'); // 11:30 JST
 allowDelayedReply();
 await pending;
 assert.equal(JSON.parse(delayed.storage.get(STORAGE)).length,35,
  'only the other 35 races remain eligible for local first-write');
 assert.match(delayed.get('autoSavedStatus').textContent,/新規 35R/);
 assert.match(delayed.get('autoSavedStatus').textContent,/保存しなかった1R/);
 assert.match(delayed.get('autoSummary').textContent,
  /36R中、研究用自動案 35R／見送り 0R/);
 assert.match(delayed.get('autoMorningStatus').textContent,
  /発走前の研究用3連単下書き 35R／見送り 0R/);
 assert.match(delayed.get('autoMorningStatus').textContent,
  /新案非表示 1R/);
 assert.match(delayed.get('autoOperationalNext').textContent,
  /研究用3連単 35R／見送り 0R/);
 const afterOffRace=delayed.get('autoRaces').children[0].children[0];
 assert.match(afterOffRace.children[0].textContent,/発走時刻経過・新案非表示/);
 assert.equal(afterOffRace.children.filter(x=>x.className==='formation').length,0);
 assert.notEqual(afterOffRace.children[2].className,'formation');
 const nextFuture=delayed.get('autoRaces').children[0].children[1];
 assert.equal(nextFuture.children.filter(x=>x.className==='formation').length,1);
 const storedBeforeResume=delayed.storage.get(STORAGE);
 const readsBeforeResume=delayed.requests.length;
 delayed.advanceClock('2099-01-01T03:01:00Z'); // Past ALL noon off-times
 delayed.resume();
 assert.equal(delayed.requests.length,readsBeforeResume,
  'foreground expiry does not re-fetch paid JRDB data');
 assert.equal(delayed.storage.get(STORAGE),storedBeforeResume);
 assert.match(delayed.get('autoSummary').textContent,/研究用自動案 0R/);
 assert.match(delayed.get('autoMorningStatus').textContent,
  /発走前の研究用3連単下書き 0R／見送り 0R/);
 assert.match(delayed.get('autoMorningStatus').textContent,
  /新案非表示 36R/);
 assert.match(delayed.get('autoOperationalNext').textContent,
  /発走時刻経過・新案0R/);
 assert.equal(delayed.get('autoRaces').children[0].children
  .flatMap(card=>card.children.filter(x=>x.className==='formation')).length,0);
 // A fully late single-race response must not be newly stored at all.
 const allLate=boot();
 await new Promise(resolve=>setImmediate(resolve));
 allLate.storage.delete(STORAGE);
 allLate.advanceClock('2099-01-01T03:01:00Z');
 await allLate.get('autoRun').onclick();
 assert.equal(allLate.storage.get(STORAGE),undefined);
 assert.match(allLate.get('autoSummary').textContent,/研究用自動案 0R/);
 assert.match(allLate.get('autoStatus').textContent,
  /発走時刻経過・新案非表示/);
 assert.match(allLate.get('autoMorningStatus').textContent,
  /発走前の研究用3連単下書き 0R/);
 assert.match(allLate.get('autoOperationalNext').textContent,
  /発走時刻経過・新案0R/);
 assert.doesNotMatch(allLate.get('autoStatus').textContent,
  /発走前の研究用暫定案 [1-9]/);
 assert.equal(allLate.get('autoRaces').children[0].children[0].children
  .filter(x=>x.className==='formation').length,0);
 // Optional Saturday configuration check uses NO paid provider request.
 const configView=boot();
 await new Promise(r=>setImmediate(r));
 const savedBeforeConfig=configView.storage.get(STORAGE);
 const paidBeforeConfig=configView.requests.filter(x=>
  x.url.startsWith('/api/jrdb/')).length;
 const totalBeforeConfig=configView.requests.length;
 await configView.get('autoPreflight').onclick();
 assert.equal(configView.requests.length,totalBeforeConfig+1);
 assert.equal(configView.requests.at(-1).url,
  '/api/owner-saturday-preflight?date=20990101');
 assert.match(configView.get('autoPreflightStatus').textContent,
  /設定項目は揃っています/);
 assert.match(configView.get('autoPreflightStatus').textContent,/有料照会0回/);
 assert.match(configView.get('autoPreflightStatus').textContent,
  /JRDB実データ接続.*未確認/);
 assert.equal(configView.requests.filter(x=>
  x.url.startsWith('/api/jrdb/')).length,paidBeforeConfig);
 assert.equal(configView.storage.get(STORAGE),savedBeforeConfig);
 configView.setPreflightBadKey(true);
 await configView.get('autoPreflight').onclick();
 assert.match(configView.get('autoPreflightStatus').textContent,/通信可能な文字形式/);
 assert.equal(configView.storage.get(STORAGE),savedBeforeConfig);
 configView.setPreflightBadKey(false);
 configView.setPreflightServerDate('20261111');
 configView.get('autoDay').value='2026-11-14';
 configView.get('autoDay').onchange();
 await configView.get('autoPreflight').onclick();
 assert.match(configView.get('autoPreflightStatus').textContent,/まだ木曜前/);
 assert.match(configView.get('autoPreflightStatus').textContent,/未配信の可能性/);
 configView.setPreflightServerDate('20261112');
 await configView.get('autoPreflight').onclick();
 assert.doesNotMatch(configView.get('autoPreflightStatus').textContent,/まだ木曜前/);
 assert.match(configView.get('autoPreflightStatus').textContent,/配信開始はまだ確認していません/);
 assert.equal(configView.requests.filter(x=>x.url.startsWith('/api/jrdb/')).length,
  paidBeforeConfig);
 configView.setPreflightServerDate('20990101');
 configView.get('autoDay').value='2099-01-01';
 configView.get('autoDay').onchange();
 configView.setPreflightCorrupt(true);
 await configView.get('autoPreflight').onclick();
 assert.match(configView.get('autoPreflightStatus').textContent,/完了できませんでした/);
 assert.equal(configView.storage.get(STORAGE),savedBeforeConfig);
 configView.get('autoDay').value='2099-01-03';
 configView.get('autoDay').onchange();
 assert.match(configView.get('autoPreflightStatus').textContent,/未実行/);
 configView.setPreflightCorrupt(false);
 await configView.get('autoPreflight').onclick();
 assert.match(configView.get('autoPreflightStatus').textContent,/選択日は土日/);
 assert.equal(configView.storage.get(STORAGE),savedBeforeConfig);
 assert.ok(!js.includes('innerHTML'),'no DOM HTML injection');
 assert.ok(!js.includes('owner-real-purchases-v1'),'do not write actual purchases');
 console.log('Owner auto forecast: 40-point signed save, idempotency, tamper block, no purchased writes PASS');
})().catch(e=>{console.error(e);process.exitCode=1});
