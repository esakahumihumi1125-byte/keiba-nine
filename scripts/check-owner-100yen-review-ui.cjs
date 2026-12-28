/* Synthetic browser test: date-aware read-only 100-yen review. */
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const js=fs.readFileSync('/tmp/keiba-owner-100yen-review.js','utf8');
// Exercise the production metric helpers independently of network/browser state.
{
 const start=js.indexOf('const methodPlans=['),end=js.indexOf('function renderMethodFailures(');
 assert.ok(start>=0&&end>start);
 const code=js.slice(start,end);
 // The declarations for UI functions are inert in this VM; metric has no side effects.
 const run=vm.runInNewContext(code+'\n;({methodPlans,methodFailureMetric})',{
  mailCoverageKeys:['candidate_missing','winner_missing','order_missing','multiple_results']
 });
 const compared=(hit,reason)=>({status:'candidate_compared',candidateHit:hit,coverageReason:reason});
 const hit=compared(true,'hit'),miss=compared(false,'winner_missing'),legacy=compared(false,undefined);
 const pending={status:'result_pending',candidateHit:null};
 const rows=[{preday:{...miss,adaptive:hit},final:null},
  {preday:legacy,final:pending},{preday:null,final:compared(false,'order_missing')}];
 const m=run.methodFailureMetric(rows,run.methodPlans[0]);
 assert.equal(m.saved,2);assert.equal(m.compared,2);assert.equal(m.missed,2);
 assert.equal(m.reasons.winner_missing,1);assert.equal(m.unclassified,1);
 const a=run.methodFailureMetric(rows,run.methodPlans[1]);
 assert.equal(a.hits,1);assert.equal(a.unclassified,1);
 const f=run.methodFailureMetric(rows,run.methodPlans[2]);
 assert.equal(f.saved,2);assert.equal(f.pending,1);assert.equal(f.reasons.order_missing,1);
 assert.equal(run.methodFailureMetric([],run.methodPlans[0]).compared,0);
}

{
 const start=js.indexOf('function changeDiagnostic('),end=js.indexOf('function renderMethodDiagnostics(');
 assert.ok(start>=0&&end>start);
 const run=vm.runInNewContext(js.slice(start,end)+'\n;({changeDiagnostic,failureDetailRows})',{
  mailCoverageKeys:['candidate_missing','winner_missing','order_missing','multiple_results'],
  mailCoverageLabels:{hit:'的中',candidate_missing:'候補馬漏れ',winner_missing:'1着候補漏れ',order_missing:'2・3着候補漏れ',multiple_results:'複数結果'}
 });
 const plan=(hit,coverageReason)=>({status:'candidate_compared',candidateHit:hit,coverageReason});
 const hit=plan(true,'hit'),missing=plan(false,'candidate_missing'),winner=plan(false,'winner_missing');
 const legacy=plan(false,undefined),pending={status:'result_pending',candidateHit:null};
 const r=(day,race,final)=>({reviewDay:day,track:'阪神',race,final,preday:null});
 const rows=[r('2026-12-20',1,{...missing,adaptive:hit}),r('2026-12-27',1,{...hit,adaptive:missing}),
  r('2026-12-27',2,{...missing,adaptive:winner}),r('2026-12-27',3,{...legacy,adaptive:missing}),
  r('2026-12-27',4,hit),r('2026-12-27',5,{...pending,adaptive:pending}),r('2026-12-27',6,legacy)];
 const m=run.changeDiagnostic(rows,'final');
 assert.equal(m.saved,5);assert.equal(m.paired,4);assert.equal(m.originalOnly,1);assert.equal(m.adaptiveOnly,1);
 assert.equal(m.neither,2);assert.equal(m.coverageResolved,2);assert.equal(m.coverageLost,1);
 assert.equal(run.changeDiagnostic(rows,'preday').paired,0);
 const all=run.failureDetailRows(rows,'final','all');
 assert.equal(all.length,6);assert.equal(all[0].day,'2026-12-27');assert.equal(all.at(-1).day,'2026-12-20');
 assert.equal(all.find(r=>r.race===4).changed,false);
 assert.equal(run.failureDetailRows(rows,'final','candidate_missing').length,2);
 assert.equal(run.failureDetailRows(rows,'final','adaptive_only')[0].day,'2026-12-20');
 assert.equal(run.failureDetailRows(rows,'final','original_only')[0].day,'2026-12-27');
 assert.equal(run.failureDetailRows(rows,'final','unclassified').length,1);
}

// 前情→直前: same cohort, separate JRDB/ARC, legacy reasons and ineligible rows.
{
 const start=js.indexOf('const methodPlans=['),end=js.indexOf('function resetMethodAnalysis(');
 const helpers=js.slice(js.indexOf('function methodPairedRows('),js.indexOf('function renderStageTransitionDetails('));
 const label=js.slice(js.indexOf('function failureLabel('),js.indexOf('function failureDetailRows('));
 const run=vm.runInNewContext(js.slice(start,end)+label+helpers+'\n;({methodPairedRows,stageTransitionMetric,stageTransitionFilter,stageSigned})',{
  mailCoverageLabels:{candidate_missing:'候補馬漏れ',winner_missing:'1着候補漏れ',order_missing:'2・3着候補漏れ'}
 });
 const plan=(hit,reason,points=4)=>({status:'candidate_compared',candidateHit:hit,coverageReason:reason,points,candidateReturnedYen:hit?2500:0});
 const miss=plan(false,'candidate_missing'),win=plan(true,'hit'),wh=plan(false,'winner_missing'),legacy=plan(false,undefined);
 const r=(day,race,preday,final)=>({reviewDay:day,track:'阪神',race,preday,final});
 const rows=[r('2026-12-20',1,miss,win),r('2026-12-27',1,{...win,adaptive:miss},{...miss,adaptive:plan(true,'hit',2)}),
  r('2026-12-27',2,win,win),r('2026-12-27',3,miss,wh),r('2026-12-27',4,legacy,miss),
  r('2026-12-27',5,miss,null),r('2026-12-27',6,miss,{status:'result_pending'})];
 const pair=run.methodPairedRows({rows},false);
 assert.equal(pair.rows.length,5);
 const jrdb=run.stageTransitionMetric(pair.rows,false);
 assert.deepEqual([jrdb.gained,jrdb.lost,jrdb.both_hit,jrdb.both_miss,jrdb.n],[1,1,1,2,5]);
 assert.deepEqual([jrdb.coverageKnown,jrdb.coverageResolved,jrdb.coverageLost],[4,2,1]);
 assert.equal(jrdb.netDelta,0);
 const arc=run.stageTransitionMetric(pair.rows,true);
 assert.deepEqual([arc.gained,arc.lost,arc.both_hit,arc.both_miss,arc.n],[2,0,1,2,5]);
 assert.deepEqual([arc.coverageKnown,arc.coverageResolved,arc.coverageLost],[4,3,0]);
 assert.equal(arc.netDelta,5200);assert.equal(arc.pointDelta,-2);
 assert.deepEqual([arc.preAdaptive,arc.finalAdaptive],[1,1]);
 assert.equal(run.stageTransitionFilter(pair.rows,true,'gained').length,2);
 assert.equal(run.stageTransitionFilter(pair.rows,false,'coverage_lost')[0].day,'2026-12-27');
 assert.equal(run.stageTransitionFilter(pair.rows,false,'coverage_resolved').length,2);
 const strict=run.methodPairedRows({rows},true).rows;
 assert.equal(strict.length,1);
 assert.equal(run.stageTransitionMetric(strict,true).gained,1);
 assert.equal(run.stageTransitionMetric([],true).n,0);
 assert.equal(run.stageSigned(-0.001,1),'0.0');
}

function boot(query,reviewFixture=null,provisionalFixture=null,archiveFixture=null,
 jraResultFixture=null,receiptVerifyFixture=null,thjFixture=null,clockISO=null,r79VerifyFixture=null,dayLinksFixture=null,initialStorage=[],archiveReview=null,resultReportFixture=null,autoReference=false){
 const elements=new Map(),requests=[],storage=new Map(initialStorage);
 let pending=null;
 function node(tag){
  return {tag,children:[],value:'',textContent:'',disabled:false,
    append(...items){this.children.push(...items)},
    replaceChildren(...items){this.children=items},
    setAttribute(key,value){this[key]=value},getAttribute(key){return this[key]??null},
  };
 }
 function get(id){
  if(!elements.has(id))elements.set(id,node('div'));
  return elements.get(id);
 }
 get('arcReferencePanel').setAttribute('data-auto-reference',autoReference?'1':'0');
 const document={visibilityState:'visible',getElementById:get,createElement:node};
 const localStorage={getItem:key=>storage.get(key)||null,
   setItem(){throw Error('Read-only dashboard wrote storage')},
   removeItem(){throw Error('Read-only dashboard deleted storage')}};
 const fetch=async(url,opts)=>{
  requests.push({url,opts});
  const wait=pending;pending=null;
  if(wait)await wait;
  if(url.startsWith('/api/owner-research79-archive-review?'))return archiveReview(url,opts);
  if(url.startsWith('/api/jra/result-report-links?'))return {
   ok:!!resultReportFixture,json:async()=>resultReportFixture||{}
  };
  if(url.startsWith('/api/owner-prestart-storage-status?')){
   const research=url.endsWith('&kind=research79');
   return {ok:true,json:async()=>({
    version:research?'owner-research79-storage-status-1':'owner-prestart-storage-status-2',
    date:'2026-11-08',providerRequests:0,officialJraVerified:false,actualPurchase:false,
    archiveEnabled:true,verifiedServerSignedRaceCount:research?2:0
   })};
  }
  if(url==='/api/jra/day-result-links')return {ok:!!dayLinksFixture,json:async()=>dayLinksFixture};
  if(url.startsWith('/api/jra/result-candidate?')||url.startsWith('/api/jra/result-auto-candidate?'))return {
    ok:!!jraResultFixture&&!jraResultFixture.code,
    status:jraResultFixture?.code?409:200,
    json:async()=>jraResultFixture||{error:'not found'}
   };
  if(url.startsWith('/api/owner-100yen-archived'))return {
    ok:true,json:async()=>({archiveEnabled:false,available:false})
  };
  if(url==='/api/owner-research6-draft-verify')return {
    ok:!!r79VerifyFixture,json:async()=>r79VerifyFixture||{error:'unverified'}
  };
  if(url==='/api/owner-100yen-verify-receipts')return {
    ok:!!receiptVerifyFixture,
    json:async()=>receiptVerifyFixture||{error:'unverified'}
  };
  if(url.startsWith('/api/owner-100yen-review'))return {
    ok:true,json:async()=>({available:!!reviewFixture,review:reviewFixture})
  };
  if(url.startsWith('/api/owner-archive-read'))return {
    ok:true,json:async()=>archiveFixture||{
     archiveEnabled:false,persistentStorageReady:false,available:false,receipts:[]
    }
  };
  if(url==='/api/owner-prestart-tse-review')return {
    ok:true,json:async()=>provisionalFixture
  };
  if(url==='/api/owner-prestart-thj-review')return {
    ok:!!thjFixture,json:async()=>thjFixture||{error:'not ready'}
  };
  throw Error('Unexpected backend request');
 };
 const TestDate=clockISO?class extends Date {
  constructor(...args){super(...(args.length?args:[clockISO]));}
  static now(){return Date.parse(clockISO);}
 }:Date;
 const context={document,localStorage,location:{search:query},fetch,
   Date:TestDate,TextEncoder,Intl,JSON,Number,Object,Array,String,RegExp,Set,Map,Error,Promise};
 vm.runInNewContext(js,context);
 return {get,requests,storage,delay:p=>{pending=p}};
}
(async()=>{
 const reportDate='2026-12-06';
 const correctLink='https://www.jra.go.jp/datafile/seiseki/report/2026/2026-5nakayama2.pdf';
 for(const [url,expected] of [[correctLink,true],[correctLink+'?fake=1',false]]){
  const pdf=boot('?date='+reportDate,null,null,null,null,null,null,null,null,null,[],null,{
   date:reportDate,pdfContentsRead:false,settlementReady:false,links:[{track:'中山',url}]
  });
  await new Promise(r=>setImmediate(r));
  const reads=()=>pdf.requests.filter(x=>x.url.startsWith('/api/jra/result-report-links?'));
  assert.equal(reads().length,0);
  await pdf.get('jraResultReports').onclick();
  assert.equal(reads().length,1);
  const list=pdf.get('jraResultReportLinks');
  assert.equal(list.children.length,Number(expected));
  if(expected)assert.equal(list.children[0].children[0].href,correctLink);
  pdf.get('day').value='2026-12-12';pdf.get('day').onchange();
  assert.equal(list.children.length,0);
  assert.equal(pdf.storage.size,0);
 }
 const archiveDay=boot('?date=2026-11-08',null,null,null,null,null,null,
  '2026-11-09T11:00:00+09:00',null,null,[],(url,opts)=>{
   assert.equal(opts.headers['X-Keiba-Request'],'private');
   const params=new URL(url,'https://example.test').searchParams;
   const offset=Number(params.get('offset'));
   assert.equal(params.get('revision'),offset===0?null:'a'.repeat(64));
   const size=offset===0?4:1;
   return {ok:true,json:async()=>({version:'owner-research79-archive-reference-batch-1',
    date:'20261108',offset,archiveRevision:'a'.repeat(64),
    archiveRaceCount:5,batchRaceCount:size,comparedRaces:size-1,
    candidateHitRaces:offset===0?1:0,comparedStakeYen:(size-1)*100,batchFixedStakeYen:size*100,
    pendingRaces:1,pendingStakeYen:100,displayedRefundYen:100,candidateReturnedYen:offset===0?700:null,
    refundRaceCandidatePayoutYen:offset===0?250:0,
    officialSourceAccess:'available_or_unchecked',
    nextOffset:offset===0?4:null,settlementReady:false,officialJraVerified:false,officialRoiPercent:null})};
  });
 await archiveDay.get('archiveConnectionCheck').onclick();
 assert.match(archiveDay.get('archiveConnectionResult').textContent,/2項目：保存0R.*79点：署名確認 2R/);
 await archiveDay.get('archive79Review').onclick();
 assert.match(archiveDay.get('archive79Status').textContent,/5R中 5R確認.*参考照合 3R.*700円.*2R.*200円.*参考返還 200円.*参考払戻 250円/);
 assert.match(archiveDay.get('archive79Status').textContent,/一致 1\/3R.*仮想投資 300円.*参考収支 400円.*参考回収率 233.3%/);
 archiveDay.get('day').onchange();
 assert.equal(archiveDay.get('archiveConnectionResult').textContent,'');
 assert.equal(archiveDay.get('archive79Status').textContent,'');
 let deniedReads=0;
 const deniedArchive=boot('?date=2026-11-08',null,null,null,null,null,null,
  '2026-11-09T11:00:00+09:00',null,null,[],()=>{
   deniedReads++;
   return {ok:true,json:async()=>({version:'owner-research79-archive-reference-batch-1',
    date:'20261108',offset:0,archiveRevision:'b'.repeat(64),
    archiveRaceCount:12,batchRaceCount:4,comparedRaces:0,
    candidateHitRaces:0,comparedStakeYen:0,batchFixedStakeYen:12000,
    pendingRaces:4,pendingStakeYen:12000,displayedRefundYen:0,candidateReturnedYen:null,
    officialSourceAccess:'denied',nextOffset:4,settlementReady:false,
    officialJraVerified:false,officialRoiPercent:null})};
  });
 await deniedArchive.get('archive79Review').onclick();
 assert.equal(deniedReads,1,'source denial stops the remaining day batches');
 assert.match(deniedArchive.get('archive79Status').textContent,
  /4R確認.*結果待ち 4R.*サーバー取得を拒否.*残り 8R未照合/);
 let automaticReads=0;
 const autoArchive=boot('?date=2026-11-08',null,null,null,null,null,null,
  '2026-11-09T11:00:00+09:00',null,null,[],()=>{
   automaticReads++;
   return {ok:true,json:async()=>({version:'owner-research79-archive-reference-batch-1',
    date:'20261108',offset:0,archiveRevision:'c'.repeat(64),
    archiveRaceCount:1,batchRaceCount:1,comparedRaces:0,
    candidateHitRaces:0,comparedStakeYen:0,batchFixedStakeYen:100,
    pendingRaces:1,pendingStakeYen:100,displayedRefundYen:0,candidateReturnedYen:null,
    officialSourceAccess:'denied',nextOffset:null,settlementReady:false,
    officialJraVerified:false,officialRoiPercent:null})};
  },null,true);
 await new Promise(r=>setImmediate(r));
 assert.equal(automaticReads,1,'configured past date compared on opening');
 assert.match(autoArchive.get('archive79Status').textContent,/サーバー取得を拒否/);
 await autoArchive.get('load').onclick();
 await new Promise(r=>setImmediate(r));
 assert.equal(automaticReads,1,'automatic read is not repeated');
 autoArchive.get('day').value='2026-11-07';
 await autoArchive.get('day').onchange({type:'change'});
 await new Promise(r=>setImmediate(r));
 assert.equal(automaticReads,1,'denial stops automatic reads for other dates');
 assert.equal(autoArchive.storage.size,0);
 const currentAuto=boot('?date=2026-11-09',null,null,null,null,null,null,
  '2026-11-09T11:00:00+09:00',null,null,[],()=>{throw Error('Do not auto review today');},null,true);
 await new Promise(r=>setImmediate(r));
 assert.equal(currentAuto.requests.filter(x=>x.url.startsWith('/api/owner-research79-archive-review?')).length,0);
 const earlyArchive=boot('?date=2026-11-08',null,null,null,null,null,null,
  '2026-11-08T11:00:00+09:00',null,null,[],()=>({
   ok:false,status:409,json:async()=>({code:'archive_races_not_started'})
  }));
 await earlyArchive.get('archive79Review').onclick();
 assert.equal(earlyArchive.requests.filter(x=>
  x.url.startsWith('/api/owner-research79-archive-review?')).length,1);
 assert.match(earlyArchive.get('archive79Status').textContent,/発走予定時刻を過ぎてから/);
 assert.equal(earlyArchive.storage.size,0);
 const direct=boot('?date=2026-11-08&mode=research79&track='+encodeURIComponent('京都')+'&race=8');
 await new Promise(r=>setImmediate(r));
 assert.equal(direct.get('day').value,'2026-11-08');
 assert.equal(direct.get('arcResultForecastLink').href,'/owner-preday-forecast?date=2026-11-08&track='+encodeURIComponent('京都'));
 assert.equal(direct.get('arcResultCurrentLink').href,'/owner-100yen-review?date=2026-11-08&track='+encodeURIComponent('京都'));
 assert.equal(direct.get('jraResultMode').value,'research79');
 assert.equal(direct.get('jraResultTrack').value,'京都');
 assert.equal(direct.get('jraResultRace').value,'8');
 assert.equal(direct.get('jraResultCandidatePanel').open,true);
 assert.equal(direct.get('jraResultUrl').value,'');
 assert.equal(direct.requests.length,2,'navigation alone does not read JRA or JRDB');
 assert.equal(direct.storage.size,0);
 const indexKey='keiba-nine-owner-research6-draft-receipts-v1';
 const savedIndex=JSON.stringify([
  {snapshot:{date:'20261108',track:'京都',race:8}},
  {snapshot:{date:'20261107',track:'京都',race:1}}]);
 direct.storage.set(indexKey,savedIndex);
 await direct.get('load').onclick();
 const section=direct.get('research79Index').children[0];
 assert.match(section.children[0].textContent,/1R/);
 assert.equal(section.children[2].children[1].href,
  '?date=2026-11-08&mode=research79&track='+encodeURIComponent('京都')+'&race=8');
 assert.equal(direct.storage.get(indexKey),savedIndex);
 assert.equal(direct.requests.length,4);
 direct.get('day').value='2026-11-09';direct.get('day').onchange();
 assert.equal(direct.get('research79Index').children.length,0);
 const invalid=boot('?date=2026-11-08&mode=research79&track=%ZZ&race=8');
 await new Promise(r=>setImmediate(r));
 assert.notEqual(invalid.get('jraResultMode').value,'research79');
 assert.equal(invalid.requests.length,2);
 const a=boot('?date=2099-01-02');
 await new Promise(r=>setImmediate(r));
 assert.equal(a.get('day').value,'2099-01-02');
 assert.equal(a.requests.length,2);
 assert.match(a.requests[0].url,/date=2099-01-02$/);
 assert.match(a.requests[1].url,/date=2099-01-02$/);
 assert.match(a.get('status').textContent,/未登録/);
 assert.match(a.get('accuracyCoverage').textContent,/精度検証は未集計/);
 assert.equal(a.get('load').disabled,false);
 assert.equal(a.storage.size,0);
 // Monday JST: default to Sunday and select either weekend day in one tap.
 // No JRDB/JRA paid lookup, ticket mutation or new purchase is allowed.
 const monday=boot('',null,null,null,null,null,null,'2026-11-15T23:10:00Z');
 await new Promise(r=>setImmediate(r));
 assert.equal(monday.get('day').value,'2026-11-15');
 const mondayReads=monday.requests.length;
 monday.get('recentSaturday').onclick();
 await new Promise(r=>setImmediate(r));
 assert.equal(monday.get('day').value,'2026-11-14');
 assert.equal(monday.get('arcResultForecastLink').href,'/owner-preday-forecast?date=2026-11-14');
 assert.equal(monday.requests.length,mondayReads+2);
 assert.ok(monday.requests.slice(mondayReads).every(x=>
  x.url.startsWith('/api/owner-100yen-')));
 monday.get('recentSunday').onclick();
 await new Promise(r=>setImmediate(r));
 assert.equal(monday.get('day').value,'2026-11-15');
 assert.equal(monday.requests.length,mondayReads+4);
 assert.equal(monday.get('arcResultForecastLink').href,'/owner-preday-forecast?date=2026-11-15');
 assert.equal(monday.storage.size,0);
 monday.get('day').value='2026-11-07';
 await monday.get('day').onchange({type:'change'});
 assert.equal(monday.requests.length,mondayReads+6,'calendar selection loads once');
 assert.equal(monday.get('arcResultForecastLink').href,'/owner-preday-forecast?date=2026-11-07');
 assert.equal(monday.get('arcResultCurrentLink').href,'/owner-100yen-review?date=2026-11-07');
 assert.ok(monday.requests.slice(-2).every(x=>x.url.endsWith('date=2026-11-07')));
 assert.match(monday.get('status').textContent,/未登録/);
 monday.get('day').value='';
 await monday.get('day').onchange({type:'change'});
 assert.equal(monday.requests.length,mondayReads+6,'invalid date does not fetch');
 assert.equal(monday.get('arcResultForecastLink').href,'/owner-preday-forecast');
 assert.equal(monday.get('arcResultCurrentLink').href,'/owner-100yen-review');
 assert.equal(monday.storage.size,0);
 // Saturday JST defaults to Saturday, never a future Sunday.
 const saturday=boot('',null,null,null,null,null,null,'2026-11-20T23:10:00Z');
 await new Promise(r=>setImmediate(r));
 assert.equal(saturday.get('day').value,'2026-11-21');
 // JRA official result candidates are an explicit read-only ONE-race
 // observation: never run automatically or certify a payout/ROI.
 const officialURL='https://www.jra.go.jp/JRADB/accessS.html?'+
  'CNAME=pw01sde0108202605020820261108%2FA0';
 const urlSelection=boot('?date=2026-11-08');
 await new Promise(r=>setImmediate(r));
 urlSelection.get('jraResultUrl').value=officialURL;
 urlSelection.get('jraResultUseUrl').onclick();
 assert.equal(urlSelection.get('jraResultTrack').value,'京都');
 assert.equal(urlSelection.get('jraResultRace').value,'8');
 assert.match(urlSelection.get('jraResultStatus').textContent,/京都8Rを設定/);
 assert.equal(urlSelection.requests.length,2);
 urlSelection.get('jraResultRace').value='9';
 await urlSelection.get('jraResultCheck').onclick();
 assert.match(urlSelection.get('jraResultStatus').textContent,/一致しません/);
 assert.equal(urlSelection.requests.length,2);
 for(const invalidUrl of [
  officialURL.replace('20261108','20261109'),
  officialURL+'&other=1',
  officialURL.replace('www.jra.go.jp','evil.test'),
  officialURL.replace('20261108','20260231')
 ]){
  urlSelection.get('jraResultUrl').value=invalidUrl;
  urlSelection.get('jraResultUseUrl').onclick();
  assert.match(urlSelection.get('jraResultStatus').textContent,/確認してください/);
  assert.equal(urlSelection.get('day').value,'2026-11-08');
  assert.equal(urlSelection.get('jraResultRace').value,'9');
  assert.equal(urlSelection.requests.length,2);
 }
 assert.equal(urlSelection.storage.size,0);
 const candidate={
  version:'owner-jra-public-result-probe-1',
  date:'2026-11-08',track:'京都',race:8,displayedPostTime:'13:25',
  trifectaCandidates:[{ticket:[7,8,2],payoutYen:26050}],
  trioCandidates:[{ticket:[2,7,8],payoutYen:2320}],
  payoutMatchesDisplayedPodium:true,podiumShape:'single_third_place',
  matchingTrifectaCount:1,matchingTrioCount:1,
  sourceHostAllowlisted:true,visibleRaceIdentityMatched:true,
  payoutLayoutParsed:true,podiumChecked:true,
  officialJraVerified:false,sourceAuthenticityAttested:false,
  finalityVerified:false,refundsVerified:false,settlementReady:false,
  officialRoiPercent:null,actualPurchase:false,researchOnly:true,
  sourceReadCount:1,changesExistingReceipts:false,
  changesExistingRoi:false,
 };
 // The server can read a published same-day result. Do not block it
 // until midnight, and never issue a request for a future race date.
 const autoLookup=boot('?date=2026-11-08',null,null,null,candidate);
 await new Promise(r=>setImmediate(r));
 autoLookup.get('jraResultTrack').value='京都';
 autoLookup.get('jraResultRace').value='8';
 assert.equal(autoLookup.get('jraResultUrl').value,'');
 await autoLookup.get('jraResultCheck').onclick();
 assert.match(autoLookup.requests[2].url,/^\/api\/jra\/result-auto-candidate\?date=2026-11-08&track=/);
 assert.ok(!autoLookup.requests[2].url.includes('&url='));
 assert.match(autoLookup.get('jraResultStatus').textContent,/正式的中・実購入・仮想収支には反映していません/);
 assert.equal(autoLookup.storage.size,0);
 const deferred=boot('?date=2026-11-08',null,null,null,{
  code:'refund_review_required',officialJraVerified:false,settlementReady:false
 });
 await new Promise(r=>setImmediate(r));
 deferred.get('jraResultTrack').value='京都';
 deferred.get('jraResultRace').value='8';
 deferred.get('jraResultUrl').value=officialURL;
 await deferred.get('jraResultCheck').onclick();
 assert.match(deferred.get('jraResultStatus').textContent,/取消・除外・返還等の表示があるため結果照合は保留/);
 assert.equal(deferred.get('jraResultCandidates').children.length,0);
 assert.equal(deferred.requests.length,3);
 assert.equal(deferred.get('jraResultCheck').disabled,false);
 assert.equal(deferred.storage.size,0);
 const denied=boot('?date=2026-11-08',null,null,null,{
  code:'official_source_access_denied',officialJraVerified:false,settlementReady:false
 });
 await new Promise(r=>setImmediate(r));
 denied.get('jraResultTrack').value='京都';
 denied.get('jraResultRace').value='8';
 denied.get('jraResultUrl').value=officialURL;
 await denied.get('jraResultCheck').onclick();
 assert.match(denied.get('jraResultStatus').textContent,/サーバーからの取得を拒否.*結果待ち/);
 assert.equal(denied.storage.size,0);
 const sameDay=boot('?date=2026-11-08',null,null,null,candidate,null,null,
  '2026-11-08T08:00:00Z');
 await new Promise(r=>setImmediate(r));
 sameDay.get('jraResultTrack').value='京都';
 sameDay.get('jraResultRace').value='8';
 sameDay.get('jraResultUrl').value=officialURL;
 await sameDay.get('jraResultCheck').onclick();
 assert.equal(sameDay.requests.filter(x=>x.url.startsWith('/api/jra/result-candidate?')).length,1);
 assert.match(sameDay.get('jraResultStatus').textContent,/正式的中・実購入・仮想収支には反映していません/);
 assert.equal(sameDay.storage.size,0);
 const future=boot('?date=2026-11-08',null,null,null,candidate,null,null,
  '2026-11-07T08:00:00Z');
 await new Promise(r=>setImmediate(r));
 future.get('jraResultTrack').value='京都';
 future.get('jraResultRace').value='8';
 future.get('jraResultUrl').value=officialURL;
 await future.get('jraResultCheck').onclick();
 assert.equal(future.requests.length,2);
 const staleRace=boot('?date=2026-11-08',null,null,null,candidate,null,null,
  '2026-11-08T08:00:00Z');
 await new Promise(r=>setImmediate(r));
 staleRace.get('jraResultTrack').value='京都';
 staleRace.get('jraResultRace').value='8';
 staleRace.get('jraResultUrl').value=officialURL;
 let releaseRace;
 staleRace.delay(new Promise(resolve=>{releaseRace=resolve}));
 const racePending=staleRace.get('jraResultCheck').onclick();
 await staleRace.get('jraResultCheck').onclick(); // double tap, no extra request
 assert.equal(staleRace.requests.length,3);
 staleRace.get('jraResultRace').value='9';
 staleRace.get('jraResultRace').oninput();
 releaseRace();await racePending;
 assert.equal(staleRace.requests.length,3);
 assert.equal(staleRace.get('jraResultCandidates').children.length,0);
 assert.equal(staleRace.get('jraResultCheck').disabled,false);
 assert.match(staleRace.get('jraResultStatus').textContent,/未実行/);
 const r79verify={version:'owner-research6-draft-verify-1',serverSigned:true,
  recordCount:1,researchOnly:true,privateOwnerOnly:true,officialJraVerified:false,
  independentJraScheduleVerified:false,formalPredictionReady:false,
  resultComparisonReady:false,bettingReady:false,actualPurchase:false,autoPurchase:false};
 const r79key='keiba-nine-owner-research6-draft-receipts-v1';
 const r79receipt={signature:'e'.repeat(64),snapshot:{
  version:'owner-research6-draft-receipt-1',sourceKind:'prestart-unverified-research6-79-draft',
  policyVersion:'research-6',researchWeight:79,remainingUnassessedWeight:21,
  date:'20261108',track:'京都',race:8,researchOnly:true,officialJraVerified:false,
  predictionReady:false,actualPurchase:false,capturedAt:'2026-11-08T09:00:00+09:00',
  scheduledOffAt:'2026-11-08T13:30:00+09:00',points:1,amountYen:100,
  tickets:[candidate.trifectaCandidates[0].ticket]
 }};
 for(const verified of [true,false]){
  const b=boot('?date=2026-11-08',null,null,null,candidate,null,null,
   '2026-11-08T04:45:00Z',verified?r79verify:null);
  await new Promise(r=>setImmediate(r));
  const saved=JSON.stringify([r79receipt]);
  b.storage.set(r79key,saved);
  b.get('jraResultMode').value='research79';
  b.get('jraResultTrack').value='京都';
  b.get('jraResultRace').value='8';
  b.get('jraResultUrl').value=officialURL;
  const before=b.requests.length;
  await b.get('jraResultCheck').onclick();
  assert.equal(b.requests.length,before+2);
  assert.equal(b.requests[before+1].url,'/api/owner-research6-draft-verify');
  assert.deepEqual(JSON.parse(b.requests[before+1].opts.body),{date:'20261108',receipts:[r79receipt]});
  assert.equal(b.storage.get(r79key),saved);
  assert.equal(b.requests.filter(x=>x.url.includes('/api/owner-100yen-verify-receipts')).length,0);
  if(verified)assert.match(b.get('jraResultStatus').textContent,/固定79点研究予想.*予想内 1組/);
  else assert.match(b.get('jraResultStatus').textContent,/比較は保留/);
 }
 for(const [verification,expected] of [[r79verify,/1R・1点.*100円/],
  [{...r79verify,recordCount:2},/署名は未確認/],[null,/署名は未確認/]]){
  const b=boot('?date=2026-11-08',null,null,null,null,null,null,'2026-11-08T04:45:00Z',verification);
  await new Promise(r=>setImmediate(r));
  b.storage.set(r79key,JSON.stringify([r79receipt]));
  await b.get('load').onclick();
  await new Promise(r=>setImmediate(r));
  assert.match(b.get('research79Index').children[0].children[1].textContent,expected);
  assert.equal(b.requests.filter(x=>x.url==='/api/owner-research6-draft-verify').length,1);
  assert.deepEqual(b.get('summary').children.map(cell=>[cell.children[0].textContent,cell.children[1].textContent]),[['仮想収支','未確定'],['仮想投資（結果確認済みのみ）','未集計'],['仮想払戻（確認済みのみ）','未集計'],['仮想回収率','未確定'],['3連単的中率（確認済みのみ）','未集計']]);
 }
 const dayLinks={version:'owner-jra-day-result-links-1',date:'2026-11-08',
  raceCount:1,linksFound:1,pendingRaces:0,indexReadCount:3,
  races:[{track:'京都',race:8,status:'link_found',officialResultUrl:officialURL}],
  officialJraVerified:false,settlementReady:false,officialRoiPercent:null,
  researchOnly:true,newJrdbRequests:0,changesExistingReceipts:false};
 for(const [links,expected] of [[dayLinks,/候補一致 1R/],
  [{...dayLinks,officialSourceAccess:'denied'},/保留 1R/],
  [{...dayLinks,linksFound:0,pendingRaces:1,races:[{track:'京都',race:8,status:'pending',officialResultUrl:null}]},/保留 1R/],
  [{...dayLinks,races:[{...dayLinks.races[0],race:9}]},/安全に実行できませんでした/]]){
  const b=boot('?date=2026-11-08',null,null,null,candidate,null,null,
   '2026-11-08T04:45:00Z',r79verify,links);
  await new Promise(r=>setImmediate(r));
  const saved=JSON.stringify([r79receipt]);
  b.storage.set(r79key,saved);
  await b.get('load').onclick();
  await new Promise(r=>setImmediate(r));
  const section=b.get('research79Index').children[0];
  const button=section.children[3],holder=section.children[4];
  assert.match(button.textContent,/保存済み全R/);
  const before=b.requests.length;
  await button.onclick();
  assert.match(holder.children[0].textContent,expected);
  if(links===dayLinks)assert.match(holder.children[4].textContent,/仮想投資 100円／照合保留分 0円/);
  else if(links.pendingRaces===1||links.officialSourceAccess==='denied')
   assert.match(holder.children[4].textContent,/仮想投資 100円／照合保留分 100円/);
  assert.equal(b.requests[before].url,'/api/owner-research6-draft-verify');
  assert.equal(b.requests[before+1].url,'/api/jra/day-result-links');
  assert.deepEqual(JSON.parse(b.requests[before+1].opts.body),
   {date:'2026-11-08',races:[{track:'京都',race:8}]});
  assert.equal(b.requests.length,before+(links===dayLinks?3:2));
  assert.equal(b.storage.get(r79key),saved);
  assert.equal(button.disabled,false);
 }
 for(const [race,detail] of [[8,true],[9,false]]){
  const refund={code:'refund_review_required',date:'2026-11-08',track:'京都',race,displayedPostTime:'13:25',
   officialJraVerified:false,settlementReady:false,nonstarterNumberCandidates:[7,8]};
  const b=boot('?date=2026-11-08',null,null,null,refund,null,null,
   '2026-11-08T04:45:00Z',r79verify,dayLinks);
  await new Promise(r=>setImmediate(r));
  b.storage.set(r79key,JSON.stringify([r79receipt]));
  await b.get('load').onclick();
  await new Promise(r=>setImmediate(r));
  const section=b.get('research79Index').children[0];
  await section.children[3].onclick();
  const holder=section.children[4];
  assert.match(holder.children[0].textContent,/保留 1R/);
  const resultRow=holder.children[3].children[0].children[1].children[0];
  assert.equal(resultRow.children[1].textContent.includes('1点／100円相当'),detail);
  assert.equal(resultRow.children[3].textContent,'—');
 }
 for(const [refundNumbers,expected] of [[[7,8],true],[[8,9],false]]){
  const refund={code:'refund_review_required',date:'2026-11-08',track:'京都',race:8,
   displayedPostTime:'13:25',officialJraVerified:false,settlementReady:false,nonstarterNumberCandidates:[7,8],
   displayedRefundHorseNumbers:refundNumbers};
  const b=boot('?date=2026-11-08&mode=research79&track='+encodeURIComponent('京都')+'&race=8',
   null,null,null,refund,null,null,'2026-11-08T04:45:00Z',r79verify,dayLinks);
  await new Promise(r=>setImmediate(r));
  b.storage.set(r79key,JSON.stringify([r79receipt]));
  await b.get('jraResultCheck').onclick();
  const rows=b.get('jraResultCandidates').children;
  assert.equal(rows.length,expected?2:0);
  if(expected)assert.match(rows[1].textContent,/署名付き3連単 1点／参考返還 100円/);
 }
 const lateDay=boot('?date=2026-11-08',null,null,null,{...candidate,displayedPostTime:'09:00'},
  null,null,'2026-11-08T04:45:00Z',r79verify,dayLinks);
 await new Promise(r=>setImmediate(r));
 lateDay.storage.set(r79key,JSON.stringify([r79receipt]));
 await lateDay.get('load').onclick();
 await new Promise(r=>setImmediate(r));
 const lateSection=lateDay.get('research79Index').children[0];
 await lateSection.children[3].onclick();
 const lateSummary=lateSection.children[4];
 assert.match(lateSummary.children[0].textContent,/照合：0\/1R.*保留 1R/);
 assert.match(lateSummary.children[4].textContent,/照合保留分 100円/);
 // Opening the review with verified, elapsed saved records triggers
 // one bounded read-only comparison, without pressing a button.
 const savedAuto=JSON.stringify([r79receipt]);
 const automatic=boot('?date=2026-11-08',null,null,null,candidate,null,null,
  '2026-11-08T08:00:00Z',r79verify,dayLinks,[[r79key,savedAuto]]);
 await new Promise(r=>setImmediate(r));
 const automaticSection=automatic.get('research79Index').children[0];
 assert.match(automaticSection.children[4].children[0].textContent,/候補一致 1R/);
 assert.equal(automatic.requests.filter(x=>x.url==='/api/jra/day-result-links').length,1);
 assert.equal(automatic.storage.get(r79key),savedAuto);
 await automatic.get('load').onclick();
 await new Promise(r=>setImmediate(r));
 assert.equal(automatic.requests.filter(x=>x.url==='/api/jra/day-result-links').length,1);
 const restoredSection=automatic.get('research79Index').children[0];
 assert.match(restoredSection.children[4].children[0].textContent,/候補一致 1R/);
 assert.match(restoredSection.children[1].textContent,/再表示しました/);
 assert.match(restoredSection.children[4].children[4].textContent,/仮想投資 100円／照合保留分 0円/);
 assert.equal(automatic.storage.get(r79key),savedAuto);
 for(const [clock,verification] of [
  ['2026-11-08T04:45:00Z',r79verify],
  ['2026-11-16T08:00:00Z',r79verify],
  ['2026-11-08T08:00:00Z',null]
 ]){
  const pendingAuto=boot('?date=2026-11-08',null,null,null,candidate,null,null,
   clock,verification,dayLinks,[[r79key,savedAuto]]);
  await new Promise(r=>setImmediate(r));
  assert.equal(pendingAuto.requests.filter(x=>x.url==='/api/jra/day-result-links').length,0);
  assert.equal(pendingAuto.storage.get(r79key),savedAuto);
 }
 const observed=boot('?date=2026-11-08',null,null,null,candidate);
 await new Promise(r=>setImmediate(r));
 assert.equal(observed.requests.length,2,
  'result page never auto-queries JRA on opening');
 observed.get('jraResultTrack').value='京都';
 observed.get('jraResultRace').value='8';
 observed.get('jraResultUrl').value=officialURL;
 const before=observed.requests.length;
 await observed.get('jraResultCheck').onclick();
 assert.equal(observed.requests.length,before+2,
  'one explicit JRA public request and one local archive check, no JRDB query');
 assert.equal(observed.requests.filter(x=>
  x.url.startsWith('/api/jra/result-candidate?')).length,1);
 assert.match(observed.requests[3].url,/^\/api\/owner-archive-read\?/);
 assert.match(observed.requests[2].url,/^\/api\/jra\/result-candidate\?/);
 assert.match(observed.requests[2].url,/track=%E4%BA%AC%E9%83%BD/);
 assert.match(observed.requests[2].url,/race=8/);
 assert.equal(observed.requests[2].opts.headers['X-Keiba-Request'],'private');
 assert.equal(observed.get('jraResultCandidates').children.length,4);
 assert.match(observed.get('jraResultCandidates').children.at(-1).textContent,
  /判定保留/);
 assert.match(observed.get('jraResultCandidates').children[1].textContent,
  /3連単 7－8－2：100円あたり 26,050円（候補）/);
 assert.match(observed.get('jraResultStatus').textContent,
  /正式的中・実購入・仮想収支には反映していません/);
 assert.ok(!observed.get('jraResultCandidates').children.some(x=>
  /【未確定・参考計算】/.test(x.textContent)),
  'no verified prestart receipt means no investment/return scenario');
 assert.equal(observed.storage.size,0,'official candidate never writes storage');
 // For a real record, compare only after the existing server endpoint
 // has verified the original prestart HMAC receipt (no paid JRDB calls).
 const chosenReceipt={
  snapshot:{date:'2026-11-08',track:'京都',race:8,
   sourceKind:'prestart-locked',actualPurchase:false,
   scheduleVerified:false,predictionVerified:false,
   lockedAt:'2026-11-08T09:00:00+09:00',
   scheduledOffAt:'2026-11-08T13:50:00+09:00',
   trifectaTickets:[[7,8,2],[7,8,5]],trioTickets:[]},
  signature:'a'.repeat(64)
 };
 const stored={
  archiveEnabled:true,persistentStorageReady:true,available:true,
  raceCount:1,receipts:[chosenReceipt]
 };
 const verified={
  available:true,serverSigned:true,captureAuditVerified:false,
  officialScheduleVerified:false,officialFeedConnected:false,
  review:{actualPurchase:false,unitYen:100,reviewedRaces:0,
   pendingRaces:1,roiPercent:null,totalInvestedYen:0,totalReturnedYen:0,
   races:[{date:'2026-11-08',track:'京都',race:8,status:'pending',
    trifectaPoints:2,trioPoints:0}]}
 };
 const matched=boot('?date=2026-11-08',null,null,stored,candidate,verified);
 await new Promise(r=>setImmediate(r));
 matched.get('jraResultTrack').value='京都';
 matched.get('jraResultRace').value='8';
 matched.get('jraResultUrl').value=officialURL;
 await matched.get('jraResultCheck').onclick();
 assert.equal(matched.requests.length,5,
  'one JRA page + one receipt archive read + one HMAC verify');
 assert.equal(matched.requests.filter(x=>
  x.url.startsWith('/api/jra/result-candidate?')).length,1);
 assert.equal(matched.requests[4].url,'/api/owner-100yen-verify-receipts');
 assert.equal(matched.requests[4].opts.method,'POST');
 assert.equal(matched.requests[4].opts.headers['X-Keiba-Request'],'private');
 assert.equal(JSON.parse(matched.requests[4].opts.body).receipts.length,1);
 assert.match(matched.get('jraResultStatus').textContent,
  /予想内 1組（未確定）/);
 assert.ok(matched.get('jraResultCandidates').children.some(x=>
  /候補一致：7－8－2／100円あたり候補払戻 26,050円/.test(x.textContent)));
 const singleScenario=matched.get('jraResultCandidates').children.at(-1).textContent;
 assert.match(singleScenario,/【未確定・参考計算】/);
 assert.match(singleScenario,/2点×100円＝200円/);
 assert.match(singleScenario,/参考払戻 26,050円／参考差額 \+25,850円/);
 assert.match(singleScenario,/公式回収率と記録には一切算入しません/);
 assert.equal(matched.storage.size,0);
 const fixedRefund={code:'refund_review_required',date:'2026-11-08',track:'京都',race:8,
  displayedPostTime:'13:25',officialJraVerified:false,settlementReady:false,nonstarterNumberCandidates:[2],
  displayedRefundHorseNumbers:[2]};
 for(const proof of [verified,null]){
  const b=boot('?date=2026-11-08',null,null,stored,fixedRefund,proof);
  await new Promise(r=>setImmediate(r));
  b.get('jraResultTrack').value='京都';
  b.get('jraResultRace').value='8';
  b.get('jraResultUrl').value=officialURL;
  await b.get('jraResultCheck').onclick();
  assert.equal(b.requests.at(-1).url,'/api/owner-100yen-verify-receipts');
  assert.match(b.get('jraResultStatus').textContent,/結果照合は保留/);
  const rows=b.get('jraResultCandidates').children;
  assert.equal(rows.some(x=>/署名付き3連単 1点／参考返還 100円/.test(x.textContent)),!!proof);
  assert.equal(b.storage.size,0);
 }
 const otherRace={...chosenReceipt,snapshot:{...chosenReceipt.snapshot,race:9}};
 const deviceReceipt={...chosenReceipt,signature:'b'.repeat(64)};
 const deviceKey='keiba-nine-owner-server-receipts-v1';
 const deviceJson=JSON.stringify([deviceReceipt]);
 for(const [archiveReceipt,expectedReceipt] of [
  [otherRace,deviceReceipt],[chosenReceipt,chosenReceipt]
 ]){
  const b=boot('?date=2026-11-08',null,null,
   {...stored,receipts:[archiveReceipt]},fixedRefund,verified);
  await new Promise(r=>setImmediate(r));
  b.storage.set(deviceKey,deviceJson);
  b.get('jraResultTrack').value='京都';
  b.get('jraResultRace').value='8';
  b.get('jraResultUrl').value=officialURL;
  await b.get('jraResultCheck').onclick();
  assert.deepEqual(JSON.parse(b.requests.at(-1).opts.body).receipts,[expectedReceipt]);
  assert.match(b.get('jraResultCandidates').children.at(-1).textContent,/参考返還 100円/);
  assert.equal(b.storage.get(deviceKey),deviceJson);
 }
 // Dead heat: multiple JRA candidate winners may both be in frozen tickets.
 const deadHeat={...candidate,podiumShape:'third_place_dead_heat',
  matchingTrifectaCount:2,matchingTrioCount:2,
  trifectaCandidates:[
   {ticket:[7,8,2],payoutYen:26050},
   {ticket:[7,8,5],payoutYen:48920}
  ],
  trioCandidates:[
   {ticket:[2,7,8],payoutYen:2320},
   {ticket:[5,7,8],payoutYen:5510}
  ]};
 const multi=boot('?date=2026-11-08',null,null,stored,deadHeat,verified);
 await new Promise(r=>setImmediate(r));
 multi.get('jraResultTrack').value='京都';
 multi.get('jraResultRace').value='8';
 multi.get('jraResultUrl').value=officialURL;
 await multi.get('jraResultCheck').onclick();
 assert.match(multi.get('jraResultStatus').textContent,
  /結果候補 2組中、予想内 2組（未確定）/);
 assert.match(multi.get('jraResultCandidates').children.at(-1).textContent,
  /参考払戻 74,970円／参考差額 \+74,770円/);
 assert.equal(multi.storage.size,0);
 // JRA first place A/B dead heat: both ordered winning tickets, but
 // only the first one was sealed in the owner's immutable archive.
 const firstTie={...candidate,podiumShape:'first_place_dead_heat',
  matchingTrifectaCount:2,matchingTrioCount:1,
  trifectaCandidates:[
   {ticket:[7,8,2],payoutYen:29050},
   {ticket:[8,7,2],payoutYen:32920}
  ]};
 const firstTied=boot('?date=2026-11-08',null,null,stored,firstTie,verified);
 await new Promise(r=>setImmediate(r));
 firstTied.get('jraResultTrack').value='京都';
 firstTied.get('jraResultRace').value='8';
 firstTied.get('jraResultUrl').value=officialURL;
 await firstTied.get('jraResultCheck').onclick();
 assert.match(firstTied.get('jraResultStatus').textContent,
  /結果候補 2組中、予想内 1組（未確定）/);
 assert.match(firstTied.get('jraResultCandidates').children.at(-1).textContent,
  /参考払戻 29,050円／参考差額 \+28,850円/);
 assert.equal(firstTied.storage.size,0);
 // Second-place dead heat is also two ordered tickets but never
 // requires the subsequent fourth-place horse.
 const secondTie={...firstTie,podiumShape:'second_place_dead_heat',
  trifectaCandidates:[
   {ticket:[7,8,2],payoutYen:29050},
   {ticket:[7,2,8],payoutYen:32920}
  ]};
 const secondTied=boot('?date=2026-11-08',null,null,null,secondTie);
 await new Promise(r=>setImmediate(r));
 secondTied.get('jraResultTrack').value='京都';
 secondTied.get('jraResultRace').value='8';
 secondTied.get('jraResultUrl').value=officialURL;
 await secondTied.get('jraResultCheck').onclick();
 assert.match(secondTied.get('jraResultStatus').textContent,/固定済み予想との比較は保留/);
 assert.equal(secondTied.storage.size,0);
 assert.ok(!secondTied.get('jraResultCandidates').children.some(x=>
  /【未確定・参考計算】/.test(x.textContent)));
 // A spoofed server envelope claiming a podium match cannot create a
 // contradictory 3連単/3連複 result, payout or apparent hit.
 const forgedTrio={...firstTie,
  trioCandidates:[{ticket:[2,5,8],payoutYen:2320}]};
 const badFirst=boot('?date=2026-11-08',null,null,null,forgedTrio);
 await new Promise(r=>setImmediate(r));
 badFirst.get('jraResultTrack').value='京都';
 badFirst.get('jraResultRace').value='8';
 badFirst.get('jraResultUrl').value=officialURL;
 await badFirst.get('jraResultCheck').onclick();
 assert.equal(badFirst.get('jraResultCandidates').children.length,0);
 assert.match(badFirst.get('jraResultStatus').textContent,
  /安全に確認できませんでした/);
 assert.equal(badFirst.storage.size,0);
 assert.equal(badFirst.get('jraResultCandidates').children.length,0);
 const forgedCount={...firstTie,matchingTrifectaCount:1};
 const badCount=boot('?date=2026-11-08',null,null,null,forgedCount);
 await new Promise(r=>setImmediate(r));
 badCount.get('jraResultTrack').value='京都';
 badCount.get('jraResultRace').value='8';
 badCount.get('jraResultUrl').value=officialURL;
 await badCount.get('jraResultCheck').onclick();
 assert.equal(badCount.get('jraResultCandidates').children.length,0);
 assert.equal(badCount.storage.size,0);
 // Even when the already signed formation missed the observed
 // single-page candidate, a scenario is *negative*, never an official loss.
 const missCandidate={...candidate,
  trifectaCandidates:[{ticket:[2,7,8],payoutYen:2320}]};
 const missed=boot('?date=2026-11-08',null,null,stored,missCandidate,verified);
 await new Promise(r=>setImmediate(r));
 missed.get('jraResultTrack').value='京都';
 missed.get('jraResultRace').value='8';
 missed.get('jraResultUrl').value=officialURL;
 await missed.get('jraResultCheck').onclick();
 assert.match(missed.get('jraResultStatus').textContent,
  /結果候補 1組中、予想内 0組（未確定）/);
 assert.ok(missed.get('jraResultCandidates').children.some(x=>
  /参考払戻 0円／参考差額 −200円/.test(x.textContent)));
 assert.equal(missed.storage.size,0);
 // Forged / contradictory server verification MUST NOT be a claimed hit.
 const forgedVerify={...verified,
  officialFeedConnected:true};
 const withheld=boot('?date=2026-11-08',null,null,
  stored,candidate,forgedVerify);
 await new Promise(r=>setImmediate(r));
 withheld.get('jraResultTrack').value='京都';
 withheld.get('jraResultRace').value='8';
 withheld.get('jraResultUrl').value=officialURL;
 await withheld.get('jraResultCheck').onclick();
 assert.doesNotMatch(withheld.get('jraResultStatus').textContent,
  /予想内 1組/);
 assert.match(withheld.get('jraResultCandidates').children.at(-1).textContent,
  /判定保留/);
 assert.ok(!withheld.get('jraResultCandidates').children.some(x=>
  /【未確定・参考計算】/.test(x.textContent)));
 assert.equal(withheld.storage.size,0);
 // A signed receipt from a different race is never used for comparison.
 const unrelated=structuredClone(chosenReceipt);
 unrelated.snapshot.race=7;
 const otherArchive={...stored,receipts:[unrelated]};
 const noRace=boot('?date=2026-11-08',null,null,
  otherArchive,candidate,verified);
 await new Promise(r=>setImmediate(r));
 noRace.get('jraResultTrack').value='京都';
 noRace.get('jraResultRace').value='8';
 noRace.get('jraResultUrl').value=officialURL;
 await noRace.get('jraResultCheck').onclick();
 assert.equal(noRace.requests.length,4,'no matching receipt: never verify a fabricated R');
 assert.match(noRace.get('jraResultStatus').textContent,/未登録/);
 assert.equal(noRace.storage.size,0);
 observed.get('day').value='2026-11-07';
 observed.get('day').onchange();
 assert.equal(observed.get('jraResultCandidates').children.length,0);
 assert.match(observed.get('jraResultStatus').textContent,/未実行/);
 const invalidOfficial=boot('?date=2026-11-08',null,null,null,
  {...candidate,officialJraVerified:true});
 await new Promise(r=>setImmediate(r));
 invalidOfficial.get('jraResultTrack').value='京都';
 invalidOfficial.get('jraResultRace').value='8';
 invalidOfficial.get('jraResultUrl').value=officialURL;
 await invalidOfficial.get('jraResultCheck').onclick();
 assert.equal(invalidOfficial.get('jraResultCandidates').children.length,0);
 assert.match(invalidOfficial.get('jraResultStatus').textContent,
  /安全に確認できませんでした/);
 const wrongUrl=boot('?date=2026-11-08',null,null,null,candidate);
 await new Promise(r=>setImmediate(r));
 wrongUrl.get('jraResultTrack').value='京都';
 wrongUrl.get('jraResultRace').value='8';
 wrongUrl.get('jraResultUrl').value='https://evil.test/a';
 await wrongUrl.get('jraResultCheck').onclick();
 assert.equal(wrongUrl.requests.length,2,'malformed URL makes no network call');
 const todayOrFuture=boot('?date=2099-01-02',null,null,null,candidate);
 await new Promise(r=>setImmediate(r));
 todayOrFuture.get('jraResultTrack').value='京都';
 todayOrFuture.get('jraResultRace').value='8';
 todayOrFuture.get('jraResultUrl').value=officialURL;
 await todayOrFuture.get('jraResultCheck').onclick();
 assert.equal(todayOrFuture.requests.length,2,
  'future result is never fetched');
 assert.equal(todayOrFuture.storage.size,0);
 const b=boot('?date=2099-02-31');
 await new Promise(r=>setImmediate(r));
 assert.notEqual(b.get('day').value,'2099-02-31');
 assert.equal(b.requests.length,2);
 const c=boot('?date=2099-03-01');
 await new Promise(r=>setImmediate(r));
 let release;
 const pause=new Promise(resolve=>{release=resolve});
 c.delay(pause);
 const stale=c.get('load').onclick();
 assert.equal(c.get('load').disabled,true);
 c.get('day').value='2099-03-02';
 c.get('day').onchange();
 assert.equal(c.get('load').disabled,false);
 release();
 await stale;
 assert.match(c.get('status').textContent,/選んで確認/);
 assert.deepEqual(c.get('summary').children.map(cell=>[cell.children[0].textContent,cell.children[1].textContent]),[['仮想収支','未確定'],['仮想投資（結果確認済みのみ）','未集計'],['仮想払戻（確認済みのみ）','未集計'],['仮想回収率','未確定'],['3連単的中率（確認済みのみ）','未集計']]);
 assert.equal(c.storage.size,0);
 // Read-only official-result fixture tests the newly added slot-miss
 // column without connecting a real results feed or altering local tickets.
 const fake={
  version:'keiba-100yen-review-1',unitYen:100,actualPurchase:false,
  races:[
   {date:'2099-01-02',track:'東京',race:1,status:'verified_result',
    trifectaPoints:40,trioPoints:0,investedYen:4000,returnedYen:0,
    hitTrifecta:false,hitTrio:false,firstCandidateHit:false,
    trifectaMissReason:'winner_wrong_slot',finish:[4,8,2]},
   {date:'2099-01-02',track:'東京',race:2,status:'pending',
    trifectaPoints:30,trioPoints:0,investedYen:null,returnedYen:null,
    hitTrifecta:null,hitTrio:null,firstCandidateHit:null,
    trifectaMissReason:null,finish:null}
  ],venueBreakdown:[{track:'東京',reviewedRaces:1,pendingRaces:1,
    investedYen:4000,returnedYen:0,profitYen:-4000,pendingStakeYen:3000,
    trifectaHits:0,trioHits:0,firstCandidateHits:0,firstCandidateEligibleRaces:1,
    roiPercent:0}],reviewedRaces:1,pendingRaces:1,
  totalInvestedYen:4000,totalReturnedYen:0,totalProfitYen:-4000,
  roiPercent:0,firstCandidateHits:0,firstCandidateEligibleRaces:1,trifectaHits:0,trioHits:0,
  pendingStakeYen:3000,note:'架空の検証'
 };
 for(const mode of ['legacy','research79']){
  for(const fixture of [candidate,fixedRefund]){
   for(const displayedPostTime of [null,'8:59','08:59','09:00','14:00']){
    const b=boot('?date=2026-11-08',null,null,stored,{...fixture,displayedPostTime},
     verified,null,'2026-11-08T04:55:00Z',r79verify);
    await new Promise(r=>setImmediate(r));
    b.storage.set(r79key,JSON.stringify([r79receipt]));
    b.get('jraResultMode').value=mode;
    b.get('jraResultTrack').value='京都';
    b.get('jraResultRace').value='8';
    b.get('jraResultUrl').value=officialURL;
    await b.get('jraResultCheck').onclick();
    const rows=b.get('jraResultCandidates').children.map(x=>x.textContent);
    assert.ok(rows.some(x=>x.includes('発走時刻表示より前の署名を確認できず')));
    assert.ok(rows.every(x=>!x.includes('参考払戻')&&!x.includes('参考返還')));
   }
  }
 }
 const selectedVenue=boot('?date=2099-01-02&track='+encodeURIComponent('東京')+'&race=2',fake);
 await new Promise(r=>setImmediate(r));
 assert.equal(selectedVenue.get('arcResultTracks').children[1]['aria-pressed'],'true');
 assert.equal(selectedVenue.get('arcResultForecastLink').href,'/owner-preday-forecast?date=2099-01-02&track='+encodeURIComponent('東京')+'&race=2');
 assert.equal(selectedVenue.get('arcResultRace').value,'2');
 assert.equal(selectedVenue.get('races').children[0].children[2].children[1]['aria-current'],'true');
 selectedVenue.get('arcResultRace').value='8';selectedVenue.get('arcResultRace').onchange();
 assert.equal(selectedVenue.get('arcResultForecastLink').href,'/owner-preday-forecast?date=2099-01-02&track='+encodeURIComponent('東京')+'&race=8');
 assert.equal(selectedVenue.get('races').children[0].children[2].children[7]['aria-current'],'true');
 assert.equal(selectedVenue.get('races').children[0].children[2].children[7].children[2].textContent,'記録未確認');
 assert.notEqual(selectedVenue.get('jraResultCandidatePanel').open,true);
 assert.equal(selectedVenue.requests.length,2);
 const absentVenue=boot('?date=2099-01-02&track='+encodeURIComponent('京都'),fake);
 await new Promise(r=>setImmediate(r));
 assert.match(absentVenue.get('races').children[0].textContent,/京都の固定記録は未確認/);
 assert.equal(absentVenue.get('arcResultForecastLink').href,'/owner-preday-forecast?date=2099-01-02&track='+encodeURIComponent('京都'));
 const invalidVenue=boot('?date=2099-01-02&track=%ZZ',fake);
 await new Promise(r=>setImmediate(r));
 assert.equal(invalidVenue.get('day').value,'2099-01-02');
 assert.equal(invalidVenue.get('arcResultTracks').children[1]['aria-pressed'],'true');
 const d=boot('?date=2099-01-02',fake);
 await new Promise(r=>setImmediate(r));
 assert.equal(d.get('races').children.length,1);
 const venueCard=d.get('venue').children[0];
 assert.equal(venueCard.children[0].textContent,'東京');
 assert.deepEqual(venueCard.children[2].children.map(cell=>cell.children[1].textContent),
  ['4,000円','0円','-4,000円','0.0%']);
 assert.match(venueCard.children[4].textContent,/3,000円/);
 assert.match(d.get('accuracyCoverage').textContent,/署名付き記録が未確認/);
 const pendingOnly={
  ...fake,races:[fake.races[1]],reviewedRaces:0,totalInvestedYen:0,totalProfitYen:0,
  roiPercent:null,firstCandidateEligibleRaces:0,
  venueBreakdown:[{...fake.venueBreakdown[0],reviewedRaces:0,investedYen:0,
   profitYen:0,firstCandidateEligibleRaces:0,roiPercent:null}]
 };
 const pendingSigned=boot('?date=2099-01-02',null,null,null,null,{
  available:true,serverSigned:true,captureAuditVerified:false,officialScheduleVerified:false,
  officialFeedConnected:false,review:pendingOnly
 });
 await new Promise(r=>setImmediate(r));
 pendingSigned.storage.set('keiba-nine-owner-server-receipts-v1',JSON.stringify([
  {snapshot:{date:'2099-01-02'}}
 ]));
 await pendingSigned.get('load').onclick();
 assert.match(pendingSigned.get('accuracyCoverage').textContent,/署名付き研究記録 1R。.*精度検証は未集計/);
 const statByLabel=(view,label)=>{
  const cell=[...view.get('summary').children,...view.get('summaryDetail').children].find(x=>x.children[0].textContent===label);
  assert.ok(cell,'missing summary metric: '+label);
  return cell.children[1].textContent;
 };
 assert.equal(statByLabel(pendingSigned,'仮想投資（結果確認済みのみ）'),'未集計');
 assert.equal(statByLabel(pendingSigned,'仮想払戻（確認済みのみ）'),'未集計');
 assert.equal(statByLabel(pendingSigned,'仮想収支'),'未確定');
 assert.equal(d.get('summary').children[0].children[0].textContent,'仮想収支');
 assert.equal(statByLabel(d,'固定済み100円仮想投資（結果待ち含む）'),'7,000円');
 assert.equal(statByLabel(d,'仮想投資（結果確認済みのみ）'),'4,000円');
 assert.equal(statByLabel(d,'仮想回収率'),'0.0%');
 assert.equal(statByLabel(pendingSigned,'3連単的中率（確認済みのみ）'),'未集計');
 assert.equal(statByLabel(d,'3連単的中率（確認済みのみ）'),'0.0%（0/1R）');
 // Results awaiting verification must not count as realized loss or ROI.
 const badStake=boot('?date=2099-01-02',{...fake,pendingStakeYen:-100});
 await new Promise(r=>setImmediate(r));
 assert.deepEqual(badStake.get('summary').children.map(cell=>[cell.children[0].textContent,cell.children[1].textContent]),[['仮想収支','未確定'],['仮想投資（結果確認済みのみ）','未集計'],['仮想払戻（確認済みのみ）','未集計'],['仮想回収率','未確定'],['3連単的中率（確認済みのみ）','未集計']]);
 assert.match(badStake.get('status').textContent,/安全な集計ができません/);
 for(const mutate of [
  x=>x.races[0].date='2099-01-03',
  x=>x.races[0].finish=[1,1,3],
  x=>x.races[1].finish=[1,2,3],
  x=>x.races[1].race=1,
  x=>x.races[1].investedYen=3000,
  x=>x.pendingStakeYen=0,
  x=>x.totalReturnedYen=1000,
  x=>x.totalProfitYen=2000,
  x=>x.roiPercent=123,
  x=>x.venueBreakdown[0].pendingStakeYen=0,
  x=>x.venueBreakdown[0].track='阪神',
  x=>x.firstCandidateHits=1,
  x=>x.firstCandidateEligibleRaces=2,
  x=>x.trifectaHits=1,
  x=>x.venueBreakdown[0].trioHits=1,
  x=>x.venueBreakdown[0].firstCandidateHits=1,
  x=>x.races[1].firstCandidateHit=true,
  x=>x.races[0].hitTrifecta=true,
  x=>x.races[0].hitTrio=true,
 ]){
  const invalid=JSON.parse(JSON.stringify(fake));mutate(invalid);
  const rejected=boot('?date=2099-01-02',invalid);
  await new Promise(r=>setImmediate(r));
  assert.deepEqual(rejected.get('summary').children.map(cell=>[cell.children[0].textContent,cell.children[1].textContent]),[['仮想収支','未確定'],['仮想投資（結果確認済みのみ）','未集計'],['仮想払戻（確認済みのみ）','未集計'],['仮想回収率','未確定'],['3連単的中率（確認済みのみ）','未集計']]);
  assert.equal(rejected.get('races').children.length,0);
  assert.match(rejected.get('status').textContent,/安全な集計ができません/);
  assert.equal(rejected.storage.size,0);
 }
 const tabs=d.get('arcResultTracks').children;
 assert.equal(tabs[0].textContent,'全場');
 assert.equal(tabs[1]['aria-pressed'],'true');
 assert.ok(tabs.length>1);
 const readsBefore=d.requests?.length;
 tabs[1].onclick();
 assert.equal(tabs[1]['aria-pressed'],'true');
 const venueTable=d.get('races').children[0];
 assert.match(venueTable.children[0].textContent,/開催有無は未確認/);
 const venueRows=venueTable.children[2].children;
 assert.equal(venueRows.length,12);
 assert.deepEqual(venueRows[2].children.map(x=>x.textContent),['3R','—','記録未確認','—']);
 assert.deepEqual(venueRows[11].children.map(x=>x.textContent),['12R','—','記録未確認','—']);
 assert.equal(statByLabel(d,'固定済み100円仮想投資（結果待ち含む）'),'7,000円');
 tabs[0].onclick();
 assert.equal(tabs[0]['aria-pressed'],'true');
 assert.equal(d.get('arcResultForecastLink').href,'/owner-preday-forecast?date=2099-01-02');
 if(readsBefore!==undefined)assert.equal(d.requests.length,readsBefore);
 const compact=d.get('races').children[0];
 assert.match(compact.children[0].textContent,/全場の固定記録 2Rのみ/);
 assert.deepEqual(compact.children[1].children[0].children.map(x=>x.textContent),['R','確定着順','結果','収支']);
 assert.match(compact['aria-label'],/全場の固定記録のみ/);
 assert.deepEqual(compact.children[2].children[0].children.map(x=>x.textContent),['東京 1R','4 - 8 - 2','不的中','−¥4,000']);
 assert.equal(compact.children[2].children[0].children[2].className,'arc-result-miss');
 assert.deepEqual(compact.children[2].children[1].children.map(x=>x.textContent),['東京 2R','—','結果待ち','未確定']);
 const t=d.get('raceDetail').children[0].children[0];
 const head=t.children[0].children[0];
 assert.ok(head.children.some(x=>x.textContent==='3連単の検証'));
 const body=t.children[1];
 assert.match(body.children[0].children[4].textContent,/1着馬を2・3着に評価/);
 assert.equal(body.children[1].children[4].textContent,'結果待ち');
 assert.equal(d.storage.size,0);

 // The optional postrace comparison must NOT run on page open.
 const sample={
  version:'owner-prestart-tse-comparison-1',date:'2099-01-02',
  researchOnly:true,privateOwnerOnly:true,officialJraVerified:false,
  independentJraVerified:false,payoutVerified:false,roiPercent:null,
  officialHitCount:null,realPredictionReady:false,actualPurchase:false,
  bettingReady:false,changesExistingReceipts:false,providerReadCount:1,
  raceCount:2,observedRaceCount:1,pendingRaceCount:1,
  provisionalExactCombinationCount:0,provisionalFirstCandidateCount:0,
  provisionalSecondCandidateCount:1,provisionalThirdCandidateCount:1,
  provisionalAllThreeSlotsCount:0,provisionalCombinationGapCount:0,
  races:[
   {track:'東京',race:1,providerStatus:'provider_podium_observed',
    trifectaPoints:40,firstCandidateObserved:false,secondCandidateObserved:true,
    thirdCandidateObserved:true,exactCombinationObserved:false,
    firstMissType:'wrong_slot',officialVerified:false},
   {track:'京都',race:2,providerStatus:'pending',trifectaPoints:30,
    firstCandidateObserved:null,secondCandidateObserved:null,
    thirdCandidateObserved:null,exactCombinationObserved:null,
    firstMissType:null,officialVerified:false}
  ]
 };
 const e=boot('?date=2099-01-02',fake,sample);
 await new Promise(r=>setImmediate(r));
 assert.equal(e.requests.length,2);
 const tickets=n=>{
  const all=[];
  for(let x=1;x<=18&&all.length<n;x++)
   for(let y=1;y<=18&&all.length<n;y++)
    for(let z=1;z<=18&&all.length<n;z++)
     if(x!==y&&x!==z&&y!==z)all.push([x,y,z]);
  return all;
 };
 const createSigned=(track,race,n)=>({
  snapshot:{date:'2099-01-02',track,race,
   sourceKind:'prestart-locked',actualPurchase:false,
   scheduleVerified:false,predictionVerified:false,
   lockedAt:'2099-01-01T12:00:00+09:00',
   scheduledOffAt:'2099-01-02T10:00:00+09:00',
   trifectaTickets:tickets(n),trioTickets:[]},
  signature:'a'.repeat(64)
 });
 const signed=[createSigned('東京',1,40),createSigned('京都',2,30)];
 e.storage.set('keiba-nine-owner-server-receipts-v1',JSON.stringify(signed));
 await e.get('provisionalCheck').onclick();
 assert.equal(e.requests.length,4);
 assert.match(e.requests[2].url,/owner-archive-read/);
 assert.equal(e.requests[3].url,'/api/owner-prestart-tse-review');
 assert.equal(e.requests[3].opts.method,'POST');
 assert.equal(e.requests[3].opts.headers['X-Keiba-Request'],'private');
 assert.equal(JSON.parse(e.requests[3].opts.body).receipts.length,2);
 assert.match(e.get('provisionalStatus').textContent,/この端末の固定記録 2Rをすべて対象/);
 assert.match(e.get('provisionalStatus').textContent,/公式の結果・的中・払戻・回収率に加算していません/);
 assert.equal(e.get('provisionalRaces').children.length,3);
 assert.match(e.get('provisionalRaces').children[0].textContent,/1着候補 0R／2着候補 1R／3着候補 1R/);
 assert.match(e.get('provisionalRaces').children[0].textContent,/組合せ漏れ 0R/);
 assert.match(e.get('provisionalRaces').children[1].textContent,/1着× 2着○ 3着○/);
 assert.match(e.get('provisionalRaces').children[1].textContent,/勝ち馬を2・3着候補に配置/);
 assert.match(e.get('provisionalRaces').children[2].textContent,/保留/);
 assert.equal(e.storage.size,1);
 e.get('day').value='2099-01-03';e.get('day').onchange();
 assert.equal(e.get('provisionalRaces').children.length,0);

 const forged=boot('?date=2099-01-02',fake,
  {...sample,officialJraVerified:true});
 await new Promise(r=>setImmediate(r));
 forged.storage.set('keiba-nine-owner-server-receipts-v1',JSON.stringify(signed));
 await forged.get('provisionalCheck').onclick();
 assert.equal(forged.get('provisionalRaces').children.length,0);
 assert.match(forged.get('provisionalStatus').textContent,/暫定照合ができませんでした/);

 // A response may not silently omit or fabricate a signed race, nor report
 // different point counts from the signed original.
 for(const mutate of [
  obj=>obj.races.pop(),
  obj=>obj.races[1].track='阪神',
  obj=>obj.races[0].trifectaPoints=39,
  obj=>obj.races[1].race=1,
  obj=>obj.races[0].track='京都',
  obj=>obj.provisionalSecondCandidateCount=2,
  obj=>obj.provisionalAllThreeSlotsCount=1,
  obj=>obj.provisionalCombinationGapCount=1,
 ]){
  const altered=JSON.parse(JSON.stringify(sample));mutate(altered);
  const bad=boot('?date=2099-01-02',fake,altered);
  await new Promise(r=>setImmediate(r));
  bad.storage.set('keiba-nine-owner-server-receipts-v1',JSON.stringify(signed));
  await bad.get('provisionalCheck').onclick();
  assert.equal(bad.get('provisionalRaces').children.length,0);
  assert.match(bad.get('provisionalStatus').textContent,/暫定照合ができませんでした/);
  assert.equal(bad.storage.size,1);
 }
 // The archive can be configured but empty; legacy local receipts still count.
 const emptyArchive=boot('?date=2099-01-02',fake,sample,{
  archiveEnabled:true,persistentStorageReady:true,available:false,
  raceCount:0,receipts:[]
 });
 await new Promise(r=>setImmediate(r));
 emptyArchive.storage.set('keiba-nine-owner-server-receipts-v1',JSON.stringify(signed));
 await emptyArchive.get('provisionalCheck').onclick();
 assert.match(emptyArchive.get('provisionalStatus').textContent,/この端末の固定記録 2Rをすべて対象/);
 const archive=boot('?date=2099-01-02',fake,sample,{
  archiveEnabled:true,persistentStorageReady:true,available:true,
  raceCount:2,receipts:signed
 });
 await new Promise(r=>setImmediate(r));
 await archive.get('provisionalCheck').onclick();
 assert.equal(archive.requests.length,4);
 assert.match(archive.get('provisionalStatus').textContent,/サーバー固定記録 2Rをすべて対象/);
 assert.equal(archive.storage.size,0);
 // Distinct local records are disclosed, but not silently combined
 // with the authoritative server archive or sent to the provider.
 const divergent=JSON.parse(JSON.stringify(signed));
 divergent[0].signature='b'.repeat(64);
 if(divergent[0].signature===signed[0].signature)divergent[0].signature='c'.repeat(64);
 divergent[1].snapshot.race=12;
 archive.storage.set('keiba-nine-owner-server-receipts-v1',JSON.stringify(divergent));
 await archive.get('provisionalCheck').onclick();
 assert.match(archive.get('provisionalStatus').textContent,/端末側に別の記録候補 1R、署名が異なる同一R 1R/);
 assert.deepEqual(JSON.parse(archive.requests.at(-1).opts.body).receipts,signed);
 assert.equal(archive.storage.size,1);
 archive.storage.set('keiba-nine-owner-server-receipts-v1','broken');
 await archive.get('provisionalCheck').onclick();
 assert.match(archive.get('provisionalStatus').textContent,/端末側の記録形式を確認できません/);
 assert.deepEqual(JSON.parse(archive.requests.at(-1).opts.body).receipts,signed);

 // Malformed local records are rejected before another provider read.
 const corrupt=boot('?date=2099-01-02',fake,sample);
 await new Promise(r=>setImmediate(r));
 const tampered=JSON.parse(JSON.stringify(signed));
 tampered[0].snapshot.trifectaTickets.push([1,2,3]);
 corrupt.storage.set('keiba-nine-owner-server-receipts-v1',JSON.stringify(tampered));
 await corrupt.get('provisionalCheck').onclick();
 assert.equal(corrupt.requests.length,3);
 assert.match(corrupt.get('provisionalStatus').textContent,/暫定照合ができませんでした/);
 const missing=boot('?date=2099-01-02',fake,sample);
 await new Promise(r=>setImmediate(r));
 await missing.get('provisionalCheck').onclick();
 assert.equal(missing.requests.length,3);
 assert.equal(missing.storage.size,0);
 const staleProvisional=boot('?date=2099-01-02',fake,sample);
 await new Promise(r=>setImmediate(r));
 staleProvisional.storage.set('keiba-nine-owner-server-receipts-v1',JSON.stringify(signed));
 let releaseProvisional;
 const holdProvisional=new Promise(resolve=>{releaseProvisional=resolve});
 staleProvisional.delay(holdProvisional);
 const waiting=staleProvisional.get('provisionalCheck').onclick();
 staleProvisional.get('day').value='2099-01-03';
 staleProvisional.get('day').onchange();
 releaseProvisional();await waiting;
 assert.equal(staleProvisional.get('provisionalRaces').children.length,0);
 assert.equal(staleProvisional.storage.size,1);
 // /thj is an explicit JRDB source comparison, never a JRA-certified
 // official payout or a mutation of the signed prestart ledger.
 const thj={
  version:'owner-prestart-thj-100yen-reference-1',date:'2099-01-02',
  source:'jrdb_thj_provider_reference',unitYen:100,providerReadCount:1,
  raceCount:2,observedRaces:1,pendingRaces:1,pendingStakeYen:3000,
  reviewedInvestedYen:4000,reviewedReturnedYen:26050,
  reviewedProfitYen:22050,reviewedRoiPercent:651.25,
  providerMatchedRaces:1,
  races:[
   {track:'東京',race:1,status:'provider_observed',
    trifectaPoints:40,investedYen:4000,returnedYen:26050,
    providerMatchedTickets:1,officialJraVerified:false},
   {track:'京都',race:2,status:'refund_review',
    trifectaPoints:30,investedYen:null,returnedYen:null,
    providerMatchedTickets:null,officialJraVerified:false}
  ],
  researchOnly:true,privateOwnerOnly:true,officialJraVerified:false,
  payoutOfficiallyVerified:false,actualPurchase:false,predictionReady:false,
  changesExistingReceipts:false,writesPersistentResults:false
 };
 const thjView=boot('?date=2099-01-02',fake,sample,
  {archiveEnabled:true,persistentStorageReady:true,available:true,
   raceCount:2,receipts:signed},null,null,thj);
 await new Promise(r=>setImmediate(r));
 assert.equal(thjView.requests.length,2,
  'payoff check cannot run merely because the review page loaded');
 const beforeThj=thjView.requests.length;
 await thjView.get('thjCheck').onclick();
 assert.equal(thjView.requests.length,beforeThj+2);
 assert.equal(thjView.requests[3].url,'/api/owner-prestart-thj-review');
 assert.equal(thjView.requests[3].opts.method,'POST');
 assert.equal(thjView.requests[3].opts.headers['X-Keiba-Request'],'private');
 assert.equal(JSON.parse(thjView.requests[3].opts.body).receipts.length,2);
 assert.match(thjView.get('thjStatus').textContent,/JRDB払戻1R.*未確定1R/);
 assert.equal(thjView.get('thjSummary').children.length,6);
 assert.match(thjView.get('thjCoverage').textContent,/固定済み合計 7,000円／収支計算対象外 3,000円/);
 const venues=thjView.get('thjVenues').children;
 assert.equal(venues.length,2);
 assert.equal(venues[0].children[0].textContent,'東京');
 assert.match(venues[0].children[3].textContent,/22,050円.*651.3%/);
 assert.equal(venues[1].children[0].textContent,'京都');
 assert.match(venues[1].children[3].textContent,/参考収支 未確定/);
 assert.match(venues[1].children[4].textContent,/3,000円/);
 assert.match(thjView.get('thjSummary').children.at(-1).children[1].textContent,
  /651.3%/);
 assert.equal(thjView.get('thjRaces').children.length,2);
 assert.match(thjView.get('thjRaces').children.find(x=>x.textContent.includes('京都')).textContent,/返還確認が必要/);
 assert.equal(thjView.storage.size,0);
 thjView.get('day').value='2099-01-03';
 thjView.get('day').onchange();
 assert.equal(thjView.get('thjRaces').children.length,0);
 assert.equal(thjView.get('thjSummary').children.length,0);
 assert.equal(thjView.get('thjVenues').children.length,0);
 assert.equal(thjView.get('thjCoverage').textContent,'');
 for(const mutate of [
  x=>x.officialJraVerified=true,
  x=>x.races[0].returnedYen=9999,
  x=>x.races[1].returnedYen=0,
  x=>x.races[0].track='福島',
  x=>x.races[0].trifectaPoints=39,
  x=>x.races[0].providerMatchedTickets=0
 ]){
  const invalid=JSON.parse(JSON.stringify(thj));mutate(invalid);
  const noFraud=boot('?date=2099-01-02',fake,sample,
   {archiveEnabled:true,persistentStorageReady:true,available:true,
    raceCount:2,receipts:signed},null,null,invalid);
  await new Promise(r=>setImmediate(r));
  await noFraud.get('thjCheck').onclick();
  assert.equal(noFraud.get('thjSummary').children.length,0);
  assert.match(noFraud.get('thjStatus').textContent,/安全に照合できません/);
  assert.equal(noFraud.storage.size,0);
 }
 console.log('Owner 100-yen review: provisional comparison opt-in/read-only PASS');
})().catch(e=>{console.error(e);process.exitCode=1});
