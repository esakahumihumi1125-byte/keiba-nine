'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const js=fs.readFileSync('/tmp/keiba-owner-preday-forecast.js','utf8');
// Year-start calendar exception uses JST dates and does not affect other years.
{
 const dateHelpers=js.slice(js.indexOf('function isNewYearClosed('),js.indexOf('function readOnlySelection('));
 const archiveHelper=js.slice(js.indexOf('function archiveCandidateDay('),js.indexOf('async function loadArchivedResearch79('));
 const fixture={today:'2027-01-01',current:null,requestedDay:null};
 const context=vm.createContext(fixture);
 vm.runInContext('function todayJst(){return today;}\n'+dateHelpers+'\n'+archiveHelper,context);
 for(const [day,expected] of [['2027-01-01','2027-01-04'],['2027-01-02','2027-01-04'],['2027-01-03','2027-01-04'],['2027-01-04','2027-01-04'],['2027-01-05','2027-01-05'],['2027-01-06','2027-01-09'],['2028-01-01','2028-01-01']]){
  fixture.today=day;
  assert.equal(vm.runInContext('archiveCandidateDay()',context),expected);
 }
 fixture.today='2027-01-01';fixture.current={date:'2027-01-02'};
 assert.equal(vm.runInContext('hasDisplayForecast()',context),false);
 fixture.current={date:'2027-01-04'};
 assert.equal(vm.runInContext('hasDisplayForecast()',context),true);
}
const frameForHorse=vm.runInNewContext(js.slice(js.indexOf('function frameForHorse('),js.indexOf('function numberChip('))+';frameForHorse');
// Explicit independent expected values, including the outer triple frames.
const framesByField={
  3:'123',4:'1234',5:'12345',6:'123456',7:'1234567',8:'12345678',
  9:'123456788',10:'1234567788',11:'12345667788',12:'123455667788',
  13:'1234455667788',14:'12334455667788',15:'122334455667788',
  16:'1122334455667788',17:'11223344556677888',18:'112233445566777888'
};
for(const [field,want] of Object.entries(framesByField)){
 const n=Number(field);
 assert.equal(Array.from({length:n},(_,i)=>frameForHorse(i+1,n)).join(''),want);
}
for(const [n,f] of [[0,9],[10,9],[1,null],[1,19],[1,2],[1.5,8],['1',8],[1,'8']])assert.equal(frameForHorse(n,f),null);
function checkFrameChips(table,formation,field){
 const want=Object.fromEntries([...framesByField[field]].map((frame,i)=>[i+1,'arc-horse-number arc-frame-'+frame]));
 for(const row of table.children[1].children){
  const chip=row.children[1].children[0];
  assert.equal(chip.className,want[chip.textContent]);
  assert.match(chip['aria-label'],/番 [1-8]枠/);
 }
 for(const row of formation.children.filter(x=>x.className==='line')){
  for(const chip of row.children[1].children)assert.equal(chip.className,want[chip.textContent]);
 }
}
// Independent offline checks of the actual owner UI's pure adaptive calculation.
const adaptive=vm.runInNewContext(
  js.slice(js.indexOf('function alphaTickets('),js.indexOf('function alphaBasisEqual('))+
  js.slice(js.indexOf('function adaptiveMailFormation('),js.indexOf('function appendAdaptiveMailFormation('))+
  ';adaptiveMailFormation');
const six={first:[1,2],second:[1,2,3,4,5,6],third:[1,2,3,4,5,6],points:40};
const trialInfo=(values,extra={})=>({kind:'preday-mail-index',horses:values.map((index,i)=>({number:i+1,index})),hasFinal:false,...extra});
const before=JSON.stringify(six);
for(const [scores,axes,points] of [
 [[100,75,70,65,60,55],1,20],
 [[97,97,83,83,73,67],2,32],
 [[100,90,90,80,73,63],3,48],
 [[90,89,79,69,59,49],2,24]
]){
 const f=adaptive(six,trialInfo(scores));
 assert.equal(f.first.length,axes);
 assert.equal(f.points,points);
 const tickets=new Set();
 for(const a of f.first)for(const b of f.second)for(const c of f.third)
  if(a!==b&&a!==c&&b!==c)tickets.add([a,b,c].join('-'));
 assert.equal(tickets.size,points);
 assert.ok(f.third.every(n=>six.third.includes(n)));
 assert.equal(f.third.length,6);
}
assert.equal(JSON.stringify(six),before,'adaptive never mutates original');
for(const bad of [null,trialInfo([100,90,90,90,70,60]),trialInfo([95,95,95,95,95,95]),
  trialInfo([100,90,80,70,60,101]),trialInfo([100,90,80,70,60])])assert.equal(adaptive(six,bad),null);
const finalScores=[100,75,70,65,60,55].map((index,i)=>({number:i+1,index}));
assert.equal(adaptive(six,trialInfo([100,75,70,65,60,55],{hasFinal:true,finalHorses:finalScores,paddock:[1,2,3]})).first.length,1);
assert.equal(adaptive(six,trialInfo([75,100,70,65,60,55],{hasFinal:true,finalHorses:finalScores,paddock:[2,3,4]})).first.length,2);
const KEY='keiba-nine-owner-preday-analysis-v1';
class TestDate extends Date {constructor(...args){super(...(args.length?args:['2026-11-07T01:00:00Z']));}static now(){return Date.parse('2026-11-07T01:00:00Z');}}
const data=()=>({schema:'keiba-nine-private-preday-review-v1',date:'2026-11-07',
 races:['東京','京都','福島'].flatMap(track=>Array.from({length:12},(_,i)=>({
  track,race:i+1,time:'12:00',course:'芝1400',field:9,
  rank:[1,2,3,4,5,6,7],first:[1,2],second:[1,2,3,4],
  third:[1,2,3,4,5,6,7],points:30,
  confidence:3,status:'買い候補',headNames:['架空A','架空B'],note:'仮',
  provisional:true,jraOfficialConfirmed:false,fullFactorVerified:false
 })))}); 
function boot(serverReady=false,cache=null,serverData=data(),archive=null,archiveLive=null,research79=null,selectedDate=null,autoRouteDay=null,attemptedDay=null,predayCalendar=null,advanceProgramme=null,markReference=null,sokakuCalendar=null,chatAlpha=null,stage=null,scoreReference=null,scoreMemoCache=null,scoreRestore=null,initialClock=null,autoArchive=false,archiveSave=null){
 const nodes=new Map(),store=new Map([['other','preserved']]),writes=[],calls=[],navigations=[];
 let clock=initialClock?Date.parse(initialClock):TestDate.now(),interval=null;
 const doc={getElementById:id=>$(id),createElement:()=>node(),visibilityState:'visible'};
 if(cache!==null)store.set(KEY,cache);
 if(scoreMemoCache!==null)store.set('arc-owner-score-memo-v1',scoreMemoCache);
 if(attemptedDay)store.set('arc-owner-preday-auto-route-day-v1',attemptedDay);
 const node=()=>({textContent:'',value:'',files:[],children:[],checked:false,
  onclick:null,onchange:null,setAttribute(k,v){this[k]=v},append(...a){this.children.push(...a)},
  replaceChildren(...a){this.children=[...a]}});
 const $=id=>{if(!nodes.has(id))nodes.set(id,node());return nodes.get(id)};
 vm.runInNewContext(js,{location:{search:selectedDate?'?date='+selectedDate:'',assign:path=>navigations.push(path),replace:path=>navigations.push(path)},document:doc,setInterval:(fn,ms)=>{assert.equal(ms,60000);interval=fn;},
  Date:class extends TestDate{constructor(...args){super(...(args.length?args:[clock]));} static now(){return clock;}},JSON,Set,Map,Number,String,Error,URLSearchParams,console,
  navigator:{clipboard:{writeText:async()=>{}}},
  fetch:async(url,options)=>{
   calls.push({url,options});
   if(url==='/api/owner-score-reference-restore')return {ok:!!scoreRestore,status:scoreRestore?200:400,json:async()=>scoreRestore};
   if(url.startsWith('/api/owner-score-reference?'))return {ok:!!scoreReference,json:async()=>scoreReference};
   if(url.startsWith('/api/owner-stage-forecast?'))return {ok:!!stage,json:async()=>stage};
   if(url.startsWith('/api/owner-chat-alpha?'))return {ok:!!chatAlpha,json:async()=>chatAlpha};
   if(url.startsWith('/api/owner-sokaku-calendar?'))return {ok:!!sokakuCalendar,json:async()=>sokakuCalendar};
   if(url.startsWith('/api/owner-preday-mail-calendar?'))return {ok:!!predayCalendar,json:async()=>predayCalendar};
   if(url.startsWith('/api/owner-preday-mark-reference?')){
    if(markReference?.testReadGate)await markReference.testReadGate;
    if(markReference?.testNetworkError)throw Error('synthetic network error');
    return {ok:!!markReference&&!markReference.testHttpError,status:markReference?.testStatus,json:async()=>markReference};
   }
   if(url.startsWith('/api/owner-research79-archive-read?'))return {ok:true,json:async()=>research79||{version:'owner-research79-archive-read-1',date:url.slice(-8),archiveEnabled:false,persistentStorageReady:false,available:false,raceCount:0,receipts:[],researchOnly:true,officialJraVerified:false,settlementReady:false,actualPurchase:false}};
   if(url==='/api/owner-live-notes'&&archiveLive)return {ok:archiveLive.testHttpError!==true,json:async()=>archiveLive};
   if(url==='/api/owner-freeze-preday'&&archiveSave)return {ok:archiveSave.testHttpError!==true,json:async()=>archiveSave.response};
   if(url.startsWith('/api/owner-archive-read?'))return {ok:archive?.testHttpError!==true,json:async()=>archive||{archiveEnabled:false,persistentStorageReady:false,available:false,raceCount:0,receipts:[],actualPurchase:false,officialScheduleVerified:false,captureAuditVerified:false,officialFeedConnected:false}};
   const signed=(track,race,decision,signature)=>({
    snapshot:{date:'2026-11-07',track,race,decision,
     lockedAt:'2026-11-07T09:00:00+09:00',
     scheduledOffAt:'2026-11-07T12:00:00+09:00',
     first:[1,2],second:[1,2,3,4],third:[1,2,3,4,5,6,7],
     points:30,sourceKind:'owner-private-prestart-reference',
     actualPurchase:false,officialScheduleVerified:false,
     formalPredictionVerified:false},
    signature:signature.repeat(64)});
   if(url.startsWith('/api/jra/advance-programme?')){
    if(advanceProgramme===false)return {ok:false,json:async()=>({})};
    if(advanceProgramme)return {ok:true,json:async()=>advanceProgramme};
    const races=['東京','京都','福島'].flatMap(track=>
     Array.from({length:12},(_,i)=>({
      track,race:i+1,postTime:'12:00',distanceM:1400,surface:'芝'})));
    return {ok:true,json:async()=>({
     version:'owner-jra-advance-programme-reference-1',
     date:'2026-11-07',
     referenceKind:'advance_schedule_not_final_racecard',
     raceCount:36,venueCount:3,races,
     officialFinalCardVerified:false,officialStartersVerified:false,
     officialScratchesVerified:false,officialGoingVerified:false,
     officialPostTimeVerified:false,predictionReady:false,bettingReady:false,
     newJrdbRequests:0,existingTicketsChanged:false,
     existingReceiptsChanged:false
    })};
   }
   if(url==='/api/owner-decision-freeze'){
    return {ok:true,json:async()=>({
     schema:'keiba-nine-owner-decision-receipt-v1',date:'2026-11-07',
     captures:[signed('東京',1,'買い候補','a'),
               signed('京都',2,'見送り','b')],
     capturedRaces:2,skippedStartedRaces:34,
     actualPurchase:false,officialScheduleVerified:false,
     resultsVerified:false
    })};
   }
   if(url==='/api/owner-decision-verify'){
    const captured=JSON.parse(options.body).captures;
    if(captured.some(x=>!['a'.repeat(64),'b'.repeat(64)].includes(x.signature)))
     return {ok:false,json:async()=>({error:'tampered'})};
    return {ok:true,json:async()=>({
     schema:'keiba-nine-owner-decision-receipt-v1',
     date:'2026-11-07',captures:captured,captureCount:captured.length,
     verified:true,actualPurchase:false,officialScheduleVerified:false,
     officialResultsVerified:false
    })};
   }
   return {ok:true,json:async()=>url==='/api/owner-race-evidence'?(serverReady?{
    available:true,evidence:{schema:'keiba-nine-private-evidence-v1',date:'2026-11-07',
     sourceKind:'owner-editorial-limited-evidence',finalVerified:false,predictionRevised:false,
     races:['東京','京都','福島'].flatMap(track=>Array.from({length:12},(_,i)=>({track,race:i+1,
      lead:[{number:1,name:'架空A',reason:'事前の参考候補。'}],
      pace:'先行の仮説。',secondThird:'相手候補を比較。',singles:'削減の検証。',
      risk:'当日確認が必要。',verifiedFacts:[],coverage:{officialPastRuns:false,
       publicTrainingChecked:false,officialPedigreeChecked:false,officialEntryCompared:false,
       allHorseTrainingChecked:false,dayOfScratchesAndTrackChecked:false}})))}
   }:{available:false,evidence:null}):url==='/api/owner-live-notes'?(serverReady?{
    available:true,notes:{date:'2026-11-07',sourceKind:'owner-edited-live-brief',
     officialJraVerified:false,predictionReady:false,races:[{track:'東京',race:1,
      time:'12:00',observedAt:'11:45',ground:'稍重',paddock:[5,6],note:'試験用の短い観察メモ'}]}
   }:{available:false,notes:null}):(serverReady?{
    available:true,forecast:{...serverData,sourceKind:'owner-private-authored-preday',
      predictionReady:false,officialJraVerified:false,purchased:false,raceCount:serverData.races.length},existingAutoRouteDay:autoRouteDay,autoArchiveEnabled:autoArchive===true,predayMailCalendarEnabled:!!predayCalendar,predayMarkReferenceEnabled:!!markReference,sokakuCalendarEnabled:!!sokakuCalendar,chatAlphaEnabled:!!chatAlpha,stageForecastEnabled:!!stage,scoreReferenceEnabled:!!scoreReference
   }:{available:false,forecast:null,existingAutoRouteDay:autoRouteDay,predayMailCalendarEnabled:!!predayCalendar,predayMarkReferenceEnabled:!!markReference,sokakuCalendarEnabled:!!sokakuCalendar,chatAlphaEnabled:!!chatAlpha,stageForecastEnabled:!!stage,scoreReferenceEnabled:!!scoreReference})};
  },
  localStorage:{getItem:k=>store.get(k)||null,
   setItem(k,v){writes.push(k);store.set(k,v)},
   removeItem(k){writes.push('remove:'+k);store.delete(k)}},
  confirm:()=>true});
 return {$,store,writes,calls,doc,navigations,poll:(elapsed=60000)=>{clock+=elapsed;interval();}};
}
async function tick(){await new Promise(resolve=>setImmediate(resolve));}
(async()=>{
 const stale=data();stale.date='2026-11-06';
 const auto=boot(true,null,stale);await tick();
 assert.match(auto.$('fpCloudStatus').textContent,/最新開催日の予想は未配信/);
 assert.equal(auto.$('fpRaces').children.length,0);
 stale.date='2026-11-07';auto.poll();await tick();
 assert.equal(auto.$('fpRaces').children.length,1,'new delivery appears without button');
 assert.equal(auto.calls.length,8);
 auto.doc.visibilityState='hidden';auto.poll();await tick();
 assert.equal(auto.calls.length,8,'hidden page does not fetch');
 assert.equal(auto.$('arcArchiveFallback').hidden,true);
 assert.equal(auto.writes.length,0);
 // Read-only mail projections follow the actual selected/displayed date.
 // A stale/non-meeting server delivery must not redirect these reads.
 const projectionRoutes=['/api/owner-chat-alpha?','/api/owner-preday-mark-reference?',
  '/api/owner-preday-mail-calendar?','/api/owner-sokaku-calendar?',
  '/api/owner-stage-forecast?','/api/owner-score-reference?'];
 const onDate=(view,day)=>{
  assert.equal(view.$('fpDay').value,day);
  for(const route of projectionRoutes){
   const calls=view.calls.filter(x=>x.url.startsWith(route));
   assert.equal(calls.length,1,route);
   assert.equal(calls[0].url,route+'date='+day,route);
  }
  assert.ok(view.calls.some(x=>x.url==='/api/owner-archive-read?date='+day));
  assert.ok(!view.calls.some(x=>x.url.startsWith('/api/jrdb/')||x.options?.method==='POST'));
  assert.equal(view.writes.length,0);
 };
 const dateFeed=day=>({available:true,configured:true,calendar:{
  schema:'arc-owner-preday-mail-calendar-v1',date:day,sourceKind:'owner-private-preday-mail-calendar',
  officialJraVerified:false,predictionReady:false,newJrdbApiRequests:0,
  available:true,raceCount:1,venueCount:1,races:[{track:'中山',race:1,field:12,time:'10:00',
    receivedAt:'2027-01-02T09:00:00+09:00'}]}});
 const openClock='2027-01-02T01:00:00Z';
 const closedServer={...data(),date:'2027-01-02'};
 const closedView=boot(true,null,closedServer,null,null,null,null,null,null,dateFeed('2027-01-04'),
  null,{}, {}, {}, {}, {}, null,null,openClock);
 await tick();onDate(closedView,'2027-01-04');
 assert.match(closedView.$('fpCloudStatus').textContent,/開催なし/);
 assert.match(closedView.$('fpPredayMailCoverage').textContent,/2027-01-04.*1場・1R確認/);
 assert.equal(closedView.$('fpRaces').children.length,0);
 const localLater={...data(),date:'2027-01-05',races:data().races.filter(r=>r.track!=='福島')},serverEarlier={...data(),date:'2027-01-04'};
 // Jan 3 is within the existing 2-day mail horizon for Jan 5.
 const later=boot(true,JSON.stringify(localLater),serverEarlier,null,null,null,null,null,null,
  dateFeed('2027-01-05'),null,{}, {}, {}, {}, {}, null,null,'2027-01-03T01:00:00Z');
 await tick();onDate(later,'2027-01-05');
 assert.match(later.$('fpCloudStatus').textContent,/端末内の2027-01-05/);
 assert.match(later.$('fpPredayMailCoverage').textContent,/2027-01-05.*1場・1R確認/);
 assert.equal(later.store.get(KEY),JSON.stringify(localLater));
 const explicitDate=boot(true,null,serverEarlier,null,null,null,'2027-01-05',null,null,
  dateFeed('2027-01-05'),null,{}, {}, {}, {}, {}, null,null,'2027-01-03T01:00:00Z');
 await tick();onDate(explicitDate,'2027-01-05');
 assert.match(explicitDate.$('fpPredayMailCoverage').textContent,/2027-01-05.*1場・1R確認/);
 const older=data();older.date='2026-11-04';
 const newerCache=data();newerCache.date='2026-11-06';
 const preservePast=boot(true,JSON.stringify(newerCache),older);await tick();
 assert.match(preservePast.$('fpCloudStatus').textContent,/端末内の2026-11-06/);
 assert.match(preservePast.$('fpSummary').textContent,/2026-11-06/);
 assert.equal(preservePast.$('fpRaces').children.length,0);
 assert.equal(preservePast.store.get(KEY),JSON.stringify(newerCache));
 assert.equal(preservePast.writes.length,0);
 const sameDatePartial=data();sameDatePartial.date='2026-11-06';
 sameDatePartial.races=sameDatePartial.races.filter(r=>r.track==='東京');
 const preservePastPartial=boot(true,JSON.stringify(newerCache),sameDatePartial);await tick();
 assert.match(preservePastPartial.$('fpCloudStatus').textContent,/未配信のR/);
 assert.equal(preservePastPartial.store.get(KEY),JSON.stringify(newerCache));
 assert.equal(preservePastPartial.writes.length,0);
 const archive={archiveEnabled:true,persistentStorageReady:true,available:true,raceCount:1,
  actualPurchase:false,officialScheduleVerified:false,captureAuditVerified:false,officialFeedConnected:false,
  receipts:[{signature:'a'.repeat(64),snapshot:{date:'2026-11-07',track:'東京',race:1,
   sourceKind:'prestart-locked',actualPurchase:false,scheduleVerified:false,predictionVerified:false,
   lockedAt:'2026-11-07T09:00:00+09:00',scheduledOffAt:'2026-11-07T12:00:00+09:00',
   trifectaTickets:[[1,2,3]],trioTickets:[]}}]};
 // Same-day default entry shows the missing-data notice but stays on the normal screen.
 // No direct JRDB requests or prediction/receipt writes on this page.
 const today='2026-11-07',marker='arc-owner-preday-auto-route-day-v1';
 const missing=boot(false,null,data(),null,null,null,null,today);await tick();
 assert.deepEqual(missing.navigations,[]);
 assert.deepEqual(missing.writes,[marker]);
 assert.match(missing.$('fpCloudStatus').textContent,/この画面で配信・固定記録を表示/);
 assert.equal(missing.store.get(marker),today);
 assert.equal(missing.store.get('other'),'preserved');
 assert.ok(!missing.calls.some(x=>x.url.startsWith('/api/jrdb/')));
 for(let i=0;i<7;i++){missing.poll();await tick();}
 assert.deepEqual(missing.navigations,[],'never repeat automatically');
 const reopenedMissing=boot(false,null,data(),null,null,null,null,today,today);await tick();
 assert.deepEqual(reopenedMissing.navigations,[]);
 assert.equal(reopenedMissing.writes.length,0);
 const explicit=boot(false,null,data(),null,null,null,today,today);await tick();
 assert.deepEqual(explicit.navigations,[],'explicit date selection is read-only');
 const noConfig=boot(false);await tick();
 assert.deepEqual(noConfig.navigations,[]);
 const wrongDay=boot(false,null,data(),null,null,null,null,'2026-11-08');await tick();
 assert.deepEqual(wrongDay.navigations,[]);
 const goodForecast=boot(true,null,data(),null,null,null,null,today);await tick();
 assert.deepEqual(goodForecast.navigations,[]);
 const preserved=boot(false,JSON.stringify(data()),data(),null,null,null,null,today);await tick();
 assert.deepEqual(preserved.navigations,[],'preserve same-day editorial even when local only');
 const archiveOnly=boot(false,null,data(),archive,null,null,null,today);await tick();
 assert.deepEqual(archiveOnly.navigations,[],'partial fixed archive plus verified public schedule shows a notice without navigation');
 assert.equal(archiveOnly.calls.filter(x=>x.url.startsWith('/api/jra/advance-programme?')).length,1);
 assert.equal(archiveOnly.$('arcArchiveRaces').children.length,1,'fixed record is not removed');
 const malformed=boot(false,null,data(),{...archive,raceCount:2},null,null,null,today);await tick();
 assert.deepEqual(malformed.navigations,[],'unverified archive is not empty');
 const malformed79=boot(false,null,data(),null,null,{version:'broken'},null,today);await tick();
 assert.deepEqual(malformed79.navigations,[],'unverified 79-point store is not empty');
 const staleForRoute=data();staleForRoute.date='2026-11-06';
 const staleRoute=boot(true,null,staleForRoute,null,null,null,null,today);await tick();
 assert.deepEqual(staleRoute.navigations,[]);
 const mailCalendar={available:true,configured:true,calendar:{
  schema:'arc-owner-preday-mail-calendar-v1',date:'2026-11-07',
  sourceKind:'owner-private-preday-mail-calendar',officialJraVerified:false,
  predictionReady:false,newJrdbApiRequests:0,raceCount:1,venueCount:1,available:true,
  races:[{track:'京都',race:1,time:'12:00',field:12,receivedAt:'2026-11-06T06:30:00.000Z'}]}};
 // Programme-coordinate agreement is not headcount/time agreement.
 const conflictFeed={...mailCalendar,calendar:{...mailCalendar.calendar,races:[
  {...mailCalendar.calendar.races[0],time:'12:05'}]}};
 const conflict=boot(true,null,data(),null,null,null,null,null,null,conflictFeed);
 await tick();
 assert.match(conflict.$('fpPredayIntegrity').textContent,/一致 0R／相違 1R／照合待ち 0R/);
 assert.match(conflict.$('fpPredayIntegrity').textContent,/京都1R.*頭数 予想9／受信12.*予定時刻 予想12:00／受信12:05/);
 assert.match(conflict.$('fpPredayRecordCoverage').textContent,/表示記録と一致 1\/1R/);
 await conflict.$('fpFreezeAll').onclick();await conflict.$('fpFreeze').onclick();
 assert.match(conflict.$('fpFreezeAllStatus').textContent,/相違.*保留/);
 assert.match(conflict.$('fpFreezeStatus').textContent,/相違.*保留/);
 assert.ok(!conflict.calls.some(x=>x.options?.method==='POST'));
 assert.equal(conflict.writes.length,0);
 // Actual attached automatic archive UI must also block its POST.
 const archiveReady={archiveEnabled:true,persistentStorageReady:true,available:false,raceCount:0,receipts:[],
  actualPurchase:false,officialScheduleVerified:false,captureAuditVerified:false,officialFeedConnected:false};
 const autoHold=boot(true,null,data(),archiveReady,null,null,null,null,null,conflictFeed,
  null,null,null,null,null,null,null,null,null,true);
 await tick();
 assert.match(autoHold.$('fpAutoArchiveStatus').textContent,/相違.*自動固定は保留/);
 assert.ok(!autoHold.calls.some(x=>x.options?.method==='POST'));
 assert.equal(autoHold.writes.length,0);
 // Urgent archive retry requires an authoritative read before any new POST.
 // The server's full date read-back is proof immediately, but not a claim
 // that the saved tickets equal the currently displayed forecast.
 const nearForecast=data();nearForecast.races=nearForecast.races.slice(0,2);
 nearForecast.races[0].time='10:04';nearForecast.races[1].time='10:05';
 const nearArchive={...archiveReady};
 const savedRow=(race,time,locked)=>({signature:'b'.repeat(64),snapshot:{
  ...archive.receipts[0].snapshot,track:'東京',race,scheduledOffAt:today+'T'+time+':00+09:00',
  lockedAt:today+'T'+locked+':00+09:00'}});
 const savedOne=savedRow(1,'10:04','10:01'),savedTwo=savedRow(2,'10:05','10:03');
 const saveResponse=receipts=>({schema:'keiba-nine-owner-server-receipt-v1',archiveEnabled:true,
  actualPurchase:false,officialScheduleVerified:false,available:!!receipts.length,archiveRecordCount:receipts.length,receipts});
 const saveFeed={testHttpError:true,response:saveResponse([])};
 const near=boot(true,null,nearForecast,nearArchive,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,true,saveFeed);
 await tick();
 const postCount=view=>view.calls.filter(x=>x.url==='/api/owner-freeze-preday'&&x.options.method==='POST').length;
 const readCount=view=>view.calls.filter(x=>x.url.startsWith('/api/owner-archive-read?')).length;
 const savedStatus=view=>view.$('fpAutoArchiveStatus').textContent;
 const nearCardProgress=()=>near.$('fpRaces').children[0].children[0].children.find(n=>n.className==='arc-race-progress').children.map(n=>n.textContent);
 assert.equal(postCount(near),1);assert.equal(readCount(near),1);
 assert.match(savedStatus(near),/固定確認：0\/2R.*発走前の記録未確認 2R：東京 1R・2R.*自動固定は未確認/);
 saveFeed.testHttpError=false;saveFeed.response=saveResponse([savedOne]);
 near.poll();await tick();
 assert.equal(postCount(near),2);assert.equal(readCount(near),2);
 assert.match(savedStatus(near),/固定確認：1\/2R.*発走前の記録未確認 1R：東京 2R.*自動固定を確認 1\/2R/);
 assert.ok(nearCardProgress().includes('固定記録：R単位で確認'),'valid write read-back appears immediately');
 // A malformed success response must not create a positive confirmation.
 Object.assign(nearArchive,{available:true,raceCount:1,receipts:[savedOne]});
 saveFeed.response=saveResponse([savedOne,{...savedTwo,snapshot:{...savedTwo.snapshot,trifectaTickets:[[1,1,2]]}}]);
 near.poll();await tick();
 assert.equal(postCount(near),3);
 assert.match(savedStatus(near),/固定確認：1\/2R.*自動固定は未確認/);
 saveFeed.response=saveResponse([savedOne,savedTwo]);
 near.poll();await tick();
 assert.equal(postCount(near),4);
 assert.match(savedStatus(near),/固定確認：2\/2R/);
 assert.doesNotMatch(savedStatus(near),/発走前の記録未確認/);
 near.poll();await tick();
 assert.equal(postCount(near),4,'confirmed records do not trigger new writes');
 assert.equal(readCount(near),4,'confirmed records keep normal read cadence');
 assert.equal(near.writes.length,0);
 assert.ok(near.calls.filter(c=>c.url==='/api/owner-freeze-preday').every(c=>c.options.body===JSON.stringify({date:today,archiveRequired:true})));
 // Failed archive read blocks the write; an imminent race can re-read after
 // one minute but no expired candidate is described as saved.
 const expiredForecast=data();expiredForecast.races=expiredForecast.races.slice(0,2);
 expiredForecast.races[0].time='10:01';expiredForecast.races[1].time='10:05';
 const interrupted={...archiveReady,testHttpError:true};
 const expiredFeed={response:saveResponse([savedRow(2,'10:05','10:01')])};
 const expired=boot(true,null,expiredForecast,interrupted,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,true,expiredFeed);
 await tick();
 assert.equal(postCount(expired),0);assert.match(savedStatus(expired),/固定確認：未確認.*保存照合に失敗/);
 interrupted.testHttpError=false;
 expired.poll();await tick();
 assert.equal(postCount(expired),1);assert.equal(readCount(expired),2);
 assert.match(savedStatus(expired),/固定確認：1\/2R.*予定時刻経過・記録未確認 1R：東京 1R/);
 const farForecast=data();farForecast.races=farForecast.races.slice(0,2);
 const farFeed={testHttpError:true,response:saveResponse([])};
 const far=boot(true,null,farForecast,{...archiveReady},null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,true,farFeed);
 await tick();far.poll();await tick();
 assert.equal(postCount(far),1);assert.equal(readCount(far),1,'ordinary retry waits five minutes');
 far.poll(4*60000);await tick();
 assert.equal(postCount(far),2);assert.equal(readCount(far),2);

 // A verified zero-row refresh is not evidence that the conflict resolved.
 conflictFeed.available=false;
 conflictFeed.calendar={...conflictFeed.calendar,available:false,raceCount:0,venueCount:0,races:[]};
 conflict.poll(15*60*1000);await tick();
 assert.match(conflict.$('fpPredayIntegrity').textContent,/相違 1R.*新規固定を保留/);
 await conflict.$('fpFreezeAll').onclick();
 assert.ok(!conflict.calls.some(x=>x.options?.method==='POST'));
 // Newer, matching mail resolves the guard. Existing signed-save workflow
 // is available unchanged when there is no explicit discrepancy.
 conflictFeed.available=true;conflictFeed.calendar={...mailCalendar.calendar,races:[
  {...mailCalendar.calendar.races[0],field:9,receivedAt:'2026-11-06T07:00:00.000Z'}]};
 conflict.poll(15*60*1000);await tick();
 assert.match(conflict.$('fpPredayIntegrity').textContent,/一致 1R／相違 0R／照合待ち 0R/);
 assert.doesNotMatch(conflict.$('fpPredayIntegrity').textContent,/固定を保留/);
 await conflict.$('fpFreezeAll').onclick();
 assert.ok(conflict.calls.some(x=>x.url==='/api/owner-decision-freeze'&&x.options.method==='POST'));
 // Older observations cannot undo newer validated field/time evidence.
 conflictFeed.calendar={...mailCalendar.calendar,races:[{...mailCalendar.calendar.races[0]}]};
 conflict.poll(15*60*1000);await tick();
 assert.match(conflict.$('fpPredayIntegrity').textContent,/一致 1R／相違 0R／照合待ち 0R/);
 assert.doesNotMatch(conflict.$('fpPredayIntegrity').textContent,/固定を保留/);
 // Invalid future timestamps never establish a discrepancy or agreement.
 const futureMail=boot(true,null,data(),null,null,null,null,null,null,{...mailCalendar,calendar:{
  ...mailCalendar.calendar,races:[{...mailCalendar.calendar.races[0],receivedAt:'2026-11-08T00:00:00.000Z'}]}});
 await tick();assert.match(futureMail.$('fpPredayIntegrity').textContent,/照合待ち/);
 assert.doesNotMatch(futureMail.$('fpPredayIntegrity').textContent,/固定を保留/);
 // Unknown field size in older local projections is not a matching field.
 const legacyForecast=data();legacyForecast.races=legacyForecast.races.map(({field,provisional,jraOfficialConfirmed,fullFactorVerified,...r})=>r);
 const legacyIntegrity=boot(false,JSON.stringify(legacyForecast),data(),null,null,null,null,null,null,mailCalendar);
 await tick();assert.match(legacyIntegrity.$('fpPredayIntegrity').textContent,/一致 0R／相違 0R／照合待ち 1R/);
 const mailView=boot(false,null,data(),null,null,null,null,null,null,mailCalendar);await tick();
 assert.match(mailView.$('fpPredayMailCoverage').textContent,/1場・1R確認/);
 assert.match(mailView.$('fpPredayMailCoverage').textContent,/予想完成ではありません/);
 assert.equal(mailView.writes.length,0);
 assert.equal(mailView.$('fpRaces').children.length,0,'mail calendar alone cannot create a forecast');
 assert.match(mailView.$('fpPredayRecordCoverage').textContent,/一致 0\/1R。配信・固定記録で未確認 1R（京都 1R）/);
 assert.match(mailView.$('fpPredayRecordCoverage').textContent,/開催全体の網羅・正式採点は未確認/);
 for(let i=0;i<14;i++){mailView.poll();await tick();}
 assert.equal(mailView.calls.filter(x=>x.url.startsWith('/api/owner-preday-mail-calendar?')).length,1);
 mailView.poll();await tick();
 assert.equal(mailView.calls.filter(x=>x.url.startsWith('/api/owner-preday-mail-calendar?')).length,2);
 const badMail=boot(false,null,data(),null,null,null,null,null,null,{
  ...mailCalendar,calendar:{...mailCalendar.calendar,predictionReady:true}});await tick();
 assert.match(badMail.$('fpPredayMailCoverage').textContent,/未確認/);
 assert.match(badMail.$('fpPredayRecordCoverage').textContent,/前日メール未確認/);
 assert.doesNotMatch(badMail.$('fpPredayRecordCoverage').textContent,/一致 \d+\//);
 const emptyMail=boot(false,null,data(),null,null,null,null,null,null,{
  ...mailCalendar,available:false,calendar:{...mailCalendar.calendar,raceCount:0,venueCount:0,available:false,races:[]}});
 await tick();assert.match(emptyMail.$('fpPredayRecordCoverage').textContent,/受信確認0R。開催全体の受信・出走状況は未確認/);
 assert.equal(badMail.$('fpRaces').children.length,0);
 // A verified partial schedule can surface a missing-data notice once.
 // The forecast and both signed archive projections remain immutable.
 const partialToday=data();partialToday.races=partialToday.races.filter(r=>r.track==='東京');
 const partialCache=JSON.stringify(partialToday);
 const partialWithMail=boot(true,partialCache,partialToday,null,null,null,null,today,null,mailCalendar);
 await tick();
 assert.deepEqual(partialWithMail.navigations,[],
  'a positively identified missing upcoming race shows the missing-data notice without navigation');
 assert.equal(partialWithMail.store.get(KEY),partialCache);
 assert.deepEqual(partialWithMail.writes,[marker]);
 assert.ok(!partialWithMail.calls.some(x=>x.url.startsWith('/api/jrdb/')||x.options?.method==='POST'));
 partialWithMail.poll();await tick();
 assert.deepEqual(partialWithMail.navigations,[],'no automatic handoff');
 const partialArchiveWithMail=boot(false,null,data(),archive,null,null,null,today,null,mailCalendar);
 await tick();
 assert.deepEqual(partialArchiveWithMail.navigations,[],
  'a partial signed archive no longer masks a known missing upcoming race');
 assert.equal(partialArchiveWithMail.$('arcArchiveRaces').children.length,1,
  'existing fixed record stays intact');
 const completedMail={...mailCalendar,calendar:{...mailCalendar.calendar,
  races:[{...mailCalendar.calendar.races[0],track:'東京'}]}};
 const coveredPartial=boot(true,null,partialToday,null,null,null,null,today,null,completedMail,false);
 await tick();
 assert.deepEqual(coveredPartial.navigations,[],'covered mail without a verified public schedule cannot prove more races');
 const kyotoOnly=data();kyotoOnly.races=kyotoOnly.races.filter(r=>r.track==='京都'&&r.race===1);
 const bothMail={...mailCalendar,calendar:{...mailCalendar.calendar,raceCount:2,venueCount:2,
  races:[mailCalendar.calendar.races[0],completedMail.calendar.races[0]]}};
 const acrossSources=boot(true,null,kyotoOnly,archive,null,null,null,today,null,bothMail,false);await tick();
 assert.deepEqual(acrossSources.navigations,[],'union of authored and signed records covers mail');
 assert.equal(acrossSources.$('arcArchiveFallback').hidden,false,'missing authored race has a visible fixed record');
 assert.match(acrossSources.$('arcArchiveSupplement').textContent,/固定済み 1R/);
 assert.match(acrossSources.$('fpPredayRecordCoverage').textContent,/一致 2\/2R。受信分の開催場・Rはすべて一致/);
 assert.equal(acrossSources.$('arcArchiveRaces').children[0].hidden,false);
 assert.equal(acrossSources.$('fpVenueTabs').children[0].textContent,'京都');
 assert.equal(acrossSources.$('arcArchiveVenueTabs').children[0].textContent,'東京');
 assert.match(acrossSources.$('arcArchiveRaces').children[0].children[3].children[1].textContent,/1 → 2 → 3/);
 // A whole venue can arrive as fixed records after partial authored delivery.
 // One overlapping coordinate must not duplicate the displayed coverage.
 const mixedArchive=JSON.parse(JSON.stringify(archive));
 mixedArchive.receipts.push(...Array.from({length:12},(_,i)=>{
  const e=JSON.parse(JSON.stringify(archive.receipts[0]));
  e.snapshot.track='京都';e.snapshot.race=i+1;return e;
 }));
 mixedArchive.raceCount=mixedArchive.receipts.length;
 const immutable=JSON.stringify(mixedArchive);
 const mixedReopen=boot(true,partialCache,partialToday,mixedArchive,null,null,null,today,today);await tick();
 assert.deepEqual(mixedReopen.navigations,[],'reopening after auto route does not make a paid request');
 assert.match(mixedReopen.$('arcArchiveSupplement').textContent,/固定済み 12R/);
 assert.equal(mixedReopen.$('arcArchiveVenueTabs').children.length,1);
 // Existing fixed records are reported by race, never inferred from display coverage.
 const progressText=card=>card.children[0].children.find(n=>n.className==='arc-race-progress').children.map(n=>n.textContent);
 assert.ok(progressText(mixedReopen.$('fpRaces').children[0]).includes('固定記録：R単位で確認'));
 mixedReopen.$('fpRaceTabs').children[1].onclick();
 assert.ok(progressText(mixedReopen.$('fpRaces').children[0]).includes('固定記録：未確認'));
 mixedReopen.$('fpRaceTabs').children[0].onclick();
 assert.equal(mixedReopen.$('arcArchiveVenueTabs').children[0].textContent,'京都');
 assert.equal(mixedReopen.$('arcArchiveRaceTabs').children.length,12);
 assert.equal(mixedReopen.$('arcArchiveRaces').children[0].hidden,true,'overlapping Tokyo fixed race stays out of supplemental display');
 mixedReopen.$('arcArchiveRaceTabs').children[11].onclick();
 assert.match(mixedReopen.$('arcArchiveRaces').children.filter(c=>!c.hidden)[0].children[0].textContent,/京都 12R/);
 assert.equal(mixedReopen.store.get(KEY),partialCache);
 assert.equal(JSON.stringify(mixedArchive),immutable);
 const fullMail={...mailCalendar,calendar:{...mailCalendar.calendar,raceCount:24,venueCount:2,
  races:['東京','京都'].flatMap(track=>Array.from({length:12},(_,i)=>({...mailCalendar.calendar.races[0],track,race:i+1})))}};
 const fullCoverage=boot(true,partialCache,partialToday,mixedArchive,null,null,null,today,today,fullMail);await tick();
 assert.match(fullCoverage.$('fpPredayRecordCoverage').textContent,/一致 24\/24R。受信分の開催場・Rはすべて一致/);
 assert.equal(fullCoverage.writes.length,0);
 assert.ok(!fullCoverage.calls.some(x=>x.url.startsWith('/api/jrdb/')||x.options?.method==='POST'));
 const twelveMissing=boot(true,partialCache,partialToday,null,null,null,null,today,today,fullMail);await tick();
 assert.match(twelveMissing.$('fpPredayRecordCoverage').textContent,/一致 12\/24R。配信・固定記録で未確認 12R（京都 1R・2R/);
 assert.match(twelveMissing.$('fpPredayRecordCoverage').textContent,/11R・12R）/);
 assert.equal(twelveMissing.writes.length,0);
 const staleMail=boot(true,null,partialToday,null,null,null,'2026-11-08',null,null,fullMail);await tick();
 assert.match(staleMail.$('fpPredayRecordCoverage').textContent,/2026-11-08｜受信分と表示記録の照合：前日メール未確認/);
 assert.equal(mixedReopen.writes.length,0);
 assert.ok(!mixedReopen.calls.some(x=>x.url.startsWith('/api/jrdb/')||x.options?.method==='POST'));
 const overlapOnly=boot(true,null,partialToday,archive,null,null,null,today,today);await tick();
 assert.equal(overlapOnly.$('arcArchiveFallback').hidden,true,'overlapping receipts do not create an extra race');
 const selectedMixed=boot(true,null,kyotoOnly,archive,null,null,today,null,today);await tick();
 assert.equal(selectedMixed.$('arcArchiveFallback').hidden,false,'explicit date also displays saved missing race');
 assert.deepEqual(selectedMixed.navigations,[]);
 const invalidMissing=boot(true,null,partialToday,{...archive,raceCount:2},null,null,null,today,null,mailCalendar);
 await tick();
 assert.deepEqual(invalidMissing.navigations,[],'unverified archive blocks handoff');
 assert.match(invalidMissing.$('fpPredayRecordCoverage').textContent,/一致 0\/1R。固定記録の確認未完了・前日表示なし 1R/);
 assert.doesNotMatch(invalidMissing.$('fpPredayRecordCoverage').textContent,/配信・固定記録で未確認/);
 const oldMail={...mailCalendar,calendar:{...mailCalendar.calendar,races:[
  {...mailCalendar.calendar.races[0],time:'09:59'}]}};
 const startedMissing=boot(true,null,partialToday,null,null,null,null,today,null,oldMail);await tick();
 assert.deepEqual(startedMissing.navigations,[],'started missing race never triggers handoff');
 const unknownMissing=boot(true,null,partialToday,null,null,null,null,today,null,{
  ...mailCalendar,calendar:{...mailCalendar.calendar,predictionReady:true}});await tick();
 assert.deepEqual(unknownMissing.navigations,[],'invalid mail falls back to validated JRA schedule only');
 const selectedPartial=boot(true,null,partialToday,null,null,null,today,today,null,mailCalendar);await tick();
 assert.deepEqual(selectedPartial.navigations,[],'explicit historical or date selection remains read-only');
 const reopenedPartial=boot(true,null,partialToday,null,null,null,null,today,today,mailCalendar);await tick();
 assert.deepEqual(reopenedPartial.navigations,[],'once per device/date includes partial delivery');
 // No usable Gmail calendar: validate a single free public scheduled day,
 // never use the calendar as a final card or generate a ticket on this page.
 const publicRaces=['東京','京都'].flatMap(track=>Array.from({length:12},(_,i)=>({
  track,race:i+1,postTime:'12:00',distanceM:1400,surface:'芝'})));
 const publicSchedule={version:'owner-jra-advance-programme-reference-1',date:today,
  referenceKind:'advance_schedule_not_final_racecard',raceCount:24,venueCount:2,races:publicRaces,
  officialFinalCardVerified:false,officialStartersVerified:false,officialScratchesVerified:false,
  officialGoingVerified:false,officialPostTimeVerified:false,predictionReady:false,bettingReady:false,
  newJrdbRequests:0,existingTicketsChanged:false,existingReceiptsChanged:false};
 const publicReads=v=>v.calls.filter(x=>x.url.startsWith('/api/jra/advance-programme?')).length;
 const publicFallback=boot(true,partialCache,partialToday,null,null,null,null,today,null,null,publicSchedule);
 await tick();
 assert.deepEqual(publicFallback.navigations,[]);
 assert.match(publicFallback.$('fpCloudStatus').textContent,/JRA事前番組/);
 assert.equal(publicFallback.store.get(KEY),partialCache);
 assert.deepEqual(publicFallback.writes,[marker]);
 for(let i=0;i<6;i++){publicFallback.poll();await tick();}
 assert.equal(publicReads(publicFallback),1,'only one public lookup per page/day');
 assert.equal(publicFallback.navigations.length,0);
 assert.ok(!publicFallback.calls.some(x=>x.url.startsWith('/api/jrdb/')||x.options?.method==='POST'));
 assert.equal(publicReads(partialWithMail),0,'validated mail has precedence');
 assert.equal(publicReads(goodForecast),0,'36 covered races do not need a lookup');
 assert.equal(publicReads(reopenedPartial),0,'already attempted date does not look up again');
 assert.equal(publicReads(selectedPartial),0,'explicit date does not trigger lookup');
 const fullTwoVenues=data();fullTwoVenues.races=fullTwoVenues.races.filter(r=>r.track!=='福島');
 const completePublic=boot(true,null,fullTwoVenues,null,null,null,null,today,null,null,publicSchedule);
 await tick();assert.deepEqual(completePublic.navigations,[]);
 for(let i=0;i<6;i++){completePublic.poll();await tick();}
 assert.equal(publicReads(completePublic),1,'complete programme uses cached public read');
 // All 12 received races can be covered while the second venue is absent.
 const oneVenueMail={...fullMail,calendar:{...fullMail.calendar,raceCount:12,venueCount:1,
  races:fullMail.calendar.races.filter(r=>r.track==='東京')}};
 const coveredOneVenue=boot(true,partialCache,partialToday,null,null,null,null,today,null,oneVenueMail,publicSchedule);
 await tick();
 assert.deepEqual(coveredOneVenue.navigations,[],'covered partial mail must not hide a missing venue');
 assert.match(coveredOneVenue.$('fpCloudStatus').textContent,/JRA事前番組/);
 assert.deepEqual(coveredOneVenue.writes,[marker]);
 assert.equal(coveredOneVenue.store.get(KEY),partialCache);
 assert.ok(!coveredOneVenue.calls.some(x=>x.url.startsWith('/api/jrdb/')||x.options?.method==='POST'));
 for(let i=0;i<6;i++){coveredOneVenue.poll();await tick();}
 assert.equal(publicReads(coveredOneVenue),1);
 assert.equal(coveredOneVenue.navigations.length,0);
 const mailAndPublicComplete=boot(true,null,fullTwoVenues,null,null,null,null,today,null,fullMail,publicSchedule);
 await tick();assert.deepEqual(mailAndPublicComplete.navigations,[]);
 assert.equal(mailAndPublicComplete.writes.length,0);
 for(let i=0;i<6;i++){mailAndPublicComplete.poll();await tick();}
 assert.equal(publicReads(mailAndPublicComplete),1);
 const conflictMail={...oneVenueMail,calendar:{...oneVenueMail.calendar,
  races:oneVenueMail.calendar.races.map((r,i)=>i===0?{...r,time:'12:01'}:r)}};
 const conflictTime=boot(true,null,partialToday,null,null,null,null,today,null,conflictMail,publicSchedule);
 await tick();assert.deepEqual(conflictTime.navigations,[]);
 assert.equal(conflictTime.writes.length,0);
 const conflictVenue=boot(true,null,partialToday,null,null,null,null,today,null,oneVenueMail,
  {...publicSchedule,races:publicRaces.map(r=>r.track==='東京'?{...r,track:'阪神'}:r)});
 await tick();assert.deepEqual(conflictVenue.navigations,[]);
 assert.equal(conflictVenue.writes.length,0);
 assert.equal(publicReads(startedMissing),0,'known missing race already off remains fail-closed');
 const dropped=boot(true,null,partialToday,null,null,null,null,today,null,null,false);
 await tick();assert.deepEqual(dropped.navigations,[]);
 for(let i=0;i<6;i++){dropped.poll();await tick();}
 assert.equal(publicReads(dropped),1,'failed public read is not automatically retried');
 for(const invalid of [
  {...publicSchedule,date:'2026-11-08'},
  {...publicSchedule,officialFinalCardVerified:true},
  {...publicSchedule,races:publicRaces.slice(1),raceCount:23},
  {...publicSchedule,races:publicRaces.map((r,i)=>i===1?publicRaces[0]:r)},
  {...publicSchedule,races:publicRaces.map(r=>({...r,postTime:'09:59'}))},
  {...publicSchedule,races:publicRaces.map(r=>r.track==='東京'?{...r,track:'福島'}:r)}
 ]){
  const unsafe=boot(true,null,partialToday,null,null,null,null,today,null,null,invalid);
  await tick();assert.deepEqual(unsafe.navigations,[],'malformed, conflicting or started reference cannot trigger auto route');
  assert.equal(unsafe.writes.length,0);
 }
 const malformedSaved=boot(true,null,partialToday,{...archive,raceCount:2},null,null,null,today,null,null,publicSchedule);
 await tick();assert.equal(publicReads(malformedSaved),0);
 assert.deepEqual(malformedSaved.navigations,[]);
 // Derived front-day mark fallback only supplements missing races, read-only.
 const markRows=['東京','京都'].flatMap(track=>Array.from({length:12},(_,i)=>({
  track,race:i+1,field:9,time:'12:00',receivedAt:'2026-11-06T06:30:00.000Z',
  referenceAvailable:true,status:'prestart_reference',preview:{
   first:[2,4],second:[2,4,5,1,3,6],third:[2,4,5,1,3,6],points:40,
   referenceOnly:true,formalScoreReady:false,actualPurchase:false}})));
 const markData={configured:true,available:true,reference:{
  schema:'arc-owner-preday-mark-reference-v1',date:today,
  sourceKind:'owner-private-preday-mark-reference',available:true,raceCount:24,venueCount:2,
  races:markRows,referenceCount:24,previewCount:24,referenceOnly:true,formalScoreReady:false,
  actualPurchase:false,existingReceiptsChanged:false,officialJraVerified:false,predictionReady:false,newJrdbApiRequests:0}};

 // 枠速 switches the same card from candidate IDs to real numbered frame chips.
 const wakuReport={...markData,reference:{...markData.reference,sourceKind:'owner-private-numbered-mark-reference',
  races:markRows.map(r=>({...r,sourceStage:'wakusoku'}))}};
 const frameView=boot(false,null,data(),null,null,null,null,null,null,null,null,wakuReport);
 await tick();
 const frameCard=()=>frameView.$('fpMarkCard').children[0];
 assert.ok(frameCard().children.some(x=>x.textContent?.includes('JRDB枠速 受信済み')));
 assert.ok(progressText(frameCard()).includes('枠速：確認済'));
 assert.ok(!progressText(frameCard()).some(x=>x.startsWith('前情：確認済')));
 const frameRank=frameCard().children.find(n=>n.className==='arc-rank-table arc-mark-rank');
 const frameBet=frameCard().children.find(n=>n.className==='bet arc-mark-bet');
 checkFrameChips(frameRank,frameBet,9);
 assert.match(frameView.$('fpMarkStatus').textContent,/枠速 24R馬番確認/);
 assert.match(frameView.$('fpMarkStatus').textContent,/前情待ち/);
 assert.ok(!frameView.$('fpMarkStatus').textContent.includes('前日印確認 24R'));
 assert.equal(frameView.writes.length,0);
 wakuReport.reference=markData.reference;
 frameView.poll();await tick();
 assert.ok(frameCard().children.some(x=>x.textContent?.includes('JRDB前日印確認済み')));
 // A real calendar exists before 前情. One set of venue/R selectors,
 // no scores/tickets/snapshot writes, then the same card switches to 前日印.
 const plannedData={configured:true,available:true,calendar:{
   schema:'arc-owner-sokaku-calendar-v1',date:today,sourceKind:'owner-private-sokaku-calendar',
   available:true,raceCount:24,venueCount:2,preparationOnly:true,actualPurchase:false,
   predictionReady:false,officialJraVerified:false,existingReceiptsChanged:false,newJrdbApiRequests:0,
   races:markRows.map(r=>({track:r.track,race:r.race,field:r.field,
     time:String(9+Math.floor((r.race-1)/2)).padStart(2,'0')+':'+((r.race-1)%2?'30':'00'),
     receivedAt:r.receivedAt,surface:'芝',distance:1600}))}};
 // Watch actual programme coverage, not a fixed 36R assumption. A front
 // report may miss a race or disagree on its coordinates; do not call that a lost email.
 const watchRows=markRows.filter(r=>!(r.track==='東京'&&r.race===4)).map(r=>({
  ...r,time:r.track==='京都'&&r.race===4?'10:31':plannedData.calendar.races.find(p=>p.track===r.track&&p.race===r.race).time
 }));
 const watchMark={...markData,reference:{...markData.reference,races:watchRows,raceCount:23,referenceCount:23,previewCount:23}};
 const watchLive={available:false};
 const watchView=boot(false,null,data(),null,watchLive,null,null,null,null,null,null,watchMark,plannedData,null,null,null,null,null,
  '2026-11-07T01:24:00Z');
 await tick();
 const watchText=()=>watchView.$('fpDeliveryWatch').children.map(n=>n.textContent).join('\n');
 assert.match(watchText(),/前情印（想確の発走前 18R）：確認 16R／未確認 1R：東京 4R／時刻・頭数相違 1R：京都 4R/);
 assert.doesNotMatch(watchText(),/発走予定5分以内/,'six minutes is not the alert window');
 const originalWatchWrites=watchView.writes.length;
 watchView.poll();await tick();
 assert.match(watchText(),/発走予定5分以内（受信番組） 2R｜直前参考あり 0R／直前参考未確認 1R：東京 4R／時刻・頭数相違で保留 1R：京都 4R/);
 assert.match(watchText(),/画面内の確認 10:25/);
 // A manual validated paddock memo can satisfy reference readiness, but says
 // nothing about whether a JRDB mail was received.
 watchLive.available=true;watchLive.notes={date:today,sourceKind:'owner-edited-live-brief',officialJraVerified:false,predictionReady:false,
  races:[{track:'東京',race:4,time:'10:30',observedAt:'10:27',ground:'良',paddock:[2,4,5],note:'テスト'}]};
 watchView.poll();await tick();
 assert.match(watchText(),/直前参考未確認 1R：東京 4R/,'future observation does not clear watch');
 watchView.poll();await tick();
 assert.match(watchText(),/直前参考あり 1R／時刻・頭数相違で保留 1R：京都 4R/);
 assert.doesNotMatch(watchText(),/直前参考未確認 1R：東京 4R/);
 watchView.poll(3*60000);await tick();
 assert.doesNotMatch(watchText(),/直前参考未確認 1R：東京 4R/,'exclude passed scheduled time');
 assert.equal(watchView.writes.length,originalWatchWrites);
 assert.equal(watchView.calls.filter(c=>c.options?.method==='POST').length,0);
 watchMark.testHttpError=true;watchMark.testStatus=503;
 watchView.poll();await tick();
 assert.match(watchText(),/前情印：想確の発走前 .*現在の照合は未確認/,'failed refresh is not a confirmed missing delivery');
 const watchOtherDay=boot(false,null,data(),null,null,null,'2026-11-08',null,null,null,null,watchMark,plannedData);
 await tick();
 assert.equal(watchOtherDay.$('fpDeliveryWatch').hidden,true,'no borrowing a different date');
 const stagedMark={...markData,testHttpError:true};
 const plannedView=boot(false,null,data(),null,null,null,null,null,null,null,null,stagedMark,plannedData);
 await tick();
 assert.equal(plannedView.$('fpMarkPanel').hidden,false);
 assert.equal(plannedView.$('fpMarkVenues').children.length,2);
 assert.equal(plannedView.$('fpMarkRaces').children.length,12);
 assert.match(plannedView.$('fpMarkCard').children[0].children[2].textContent,/想確/);
 assert.ok(progressText(plannedView.$('fpMarkCard').children[0]).includes('想確：番組確認'));
 assert.ok(progressText(plannedView.$('fpMarkCard').children[0]).includes('前情：未確認'));
 assert.match(plannedView.$('fpMarkCard').children[0].children[1].textContent,/芝 1600m/);
 assert.ok(!plannedView.$('fpMarkCard').children[0].children.some(x=>x.className==='bet arc-mark-bet'));
 assert.equal(plannedView.$('arcSaveArea').hidden,true);
 assert.equal(plannedView.writes.length,0);
 plannedView.$('fpMarkRaces').children[10].onclick();
 assert.match(plannedView.$('fpMarkCard').children[0].children[0].textContent,/11R/);
 stagedMark.testHttpError=false;
 plannedView.poll(901000);await tick();
 assert.ok(plannedView.$('fpMarkCard').children[0].children.some(x=>x.className==='arc-rank-table arc-mark-rank'));
 assert.match(plannedView.$('fpMarkCard').children[0].children[0].textContent,/11R/);
 assert.equal(plannedView.writes.length,0);

 // Stage data with synthetic names and final marks. Never write records.
 const initial={available:true,stage:{schema:'arc-owner-stage-forecast-v1',date:today,
   early:[{track:'東京',race:1,time:'12:00',field:9,receivedAt:'2026-11-06T06:30:00.000Z',
    formation:{first:['テスト・ナガイウマノナマエ','テストイ'],second:['テスト・ナガイウマノナマエ','テストイ','テストウ'],
      third:['テスト・ナガイウマノナマエ','テストイ','テストウ'],points:4}}],
    final:[],earlyCount:1,finalCount:0,referenceOnly:true,formalScoreReady:false,
    officialJraVerified:false,actualPurchase:false,existingReceiptsChanged:false,newJrdbApiRequests:0}};
 const stageCalendar={...plannedData,calendar:{...plannedData.calendar,
   races:plannedData.calendar.races.map(r=>r.track==='東京'&&r.race===1?{...r,time:'12:00'}:r)}};
 // Use the whole genuine-format synthetic planned calendar to avoid invalid order.
 const earlyData={...initial,stage:{...initial.stage,early:[{...initial.stage.early[0],race:5,time:'11:00'}]}};
 const earlyView=boot(false,null,data(),null,null,null,null,null,null,null,null,
   {...markData,testHttpError:true},plannedData,null,earlyData);
 await tick();
 earlyView.$('fpMarkRaces').children[4].onclick();
 const earlyCard=earlyView.$('fpMarkCard').children[0];
 const earlyFormation=earlyCard.children.find(x=>x.className==='bet arc-stage-forecast');
 assert.ok(earlyFormation);
 assert.ok(!JSON.stringify(earlyCard).includes('arc-frame-'),'候補ID must not masquerade as a frame');
 assert.equal(earlyFormation.children[0].textContent,'3連単 フォーメーション');
 const expected=earlyData.stage.early[0].formation;
 const candidateNames=[...new Set([...expected.first,...expected.second,...expected.third])];
 const candidates=earlyCard.children.find(x=>x.className==='arc-rank-table arc-stage-rank arc-stage-rank-names');
 assert.ok(candidates,'candidate table appears before the formation');
 assert.ok(earlyCard.children.indexOf(candidates)<earlyCard.children.indexOf(earlyFormation));
 assert.deepEqual(candidates.children[0].children[0].children.map(x=>x.textContent),['候補ID','馬名','評価','前日点','直前点','変動']);
 assert.deepEqual(candidates.children[1].children.map(x=>x.children[1].textContent),candidateNames);
 for(const [i,tr] of candidates.children[1].children.entries()){
  assert.equal(tr.children[0].children[0].textContent,'候'+(i+1));
  assert.equal(tr.children[2].textContent,['本命','対抗','単穴'][i]||'相手');
  assert.ok(tr.children.slice(3).every(x=>x.textContent==='—'),'no invented score');
 }
 const nameRows=earlyFormation.children.filter(x=>x.className==='line arc-stage-name-row');
 assert.equal(nameRows.length,3,'each rank has a separate candidate ID row');
 for(const [index,key] of ['first','second','third'].entries()){
  const [label,names]=nameRows[index].children;
  assert.equal(label.textContent,(index+1)+'着');
  assert.equal(names.className,'arc-stage-horse-names');
  assert.deepEqual(names.children.map(x=>x.title),expected[key],'candidate IDs map to the original complete names');
  assert.deepEqual(names.children.map(x=>x.textContent),expected[key].map(n=>'候'+(candidateNames.indexOf(n)+1)));
  assert.ok(names.children.every(x=>x.className==='arc-stage-candidate-chip'));
 }
 assert.match(earlyFormation.children[earlyFormation.children.length-1].textContent,/馬番ではありません/);
 assert.deepEqual(earlyFormation.children.find(x=>x.className==='arc-formation-total arc-stage-name-total').children.map(x=>x.textContent),['4点','仮想 400円']);
 assert.match(earlyView.$('fpSummary').textContent,/先行予想 1R/);
 assert.equal(earlyView.writes.length,0);
 // A malformed/unavailable preday mark for one race must preserve the
 // still-matching early reference, but never colour the candidate IDs.
 const partialMark={...markData,reference:{...markData.reference,referenceCount:23,previewCount:23,
  races:markRows.map(r=>r.track==='東京'&&r.race===5?
   {...r,time:'11:00',referenceAvailable:false,preview:null,status:'mark_reference_unavailable'}:r)}};
 const partialView=boot(false,null,data(),null,null,null,null,null,null,null,null,partialMark,plannedData,null,earlyData);
 await tick();
 partialView.$('fpMarkRaces').children[4].onclick();
 const getPartialCard=()=>partialView.$('fpMarkCard').children[0];
 assert.ok(getPartialCard().children.some(x=>x.textContent.includes('前情受信・前日印未確認｜想確参考')));
 assert.ok(getPartialCard().children.some(x=>x.className==='arc-rank-table arc-stage-rank arc-stage-rank-names'));
 assert.ok(!JSON.stringify(getPartialCard()).includes('arc-frame-'));
 assert.match(partialView.$('fpMarkStatus').textContent,/想確参考 1R/);
 assert.equal(partialView.$('fpMarkVenues').children.length,2);
 assert.equal(partialView.$('fpMarkRaces').children.length,12);
 const target=partialMark.reference.races.find(r=>r.track==='東京'&&r.race===5);
 // A field mismatch cannot inherit names from the older forecast.
 target.field=8;partialView.poll();await tick();
 assert.ok(!getPartialCard().children.some(x=>x.className==='arc-rank-table arc-stage-rank arc-stage-rank-names'));
 assert.ok(getPartialCard().children.some(x=>x.textContent.includes('前日印または全頭照合が未確認')));
 // On the next validated delivery, switch the same selected race to real numbers.
 target.field=9;target.referenceAvailable=true;target.status='prestart_reference';
 target.preview=markRows.find(r=>r.track==='東京'&&r.race===5).preview;
 partialMark.reference.referenceCount=24;partialMark.reference.previewCount=24;
 partialView.poll();await tick();
 assert.match(getPartialCard().children[0].textContent,/5R/);
 const switched=getPartialCard().children.find(x=>x.className==='arc-rank-table arc-mark-rank');
 assert.ok(switched);checkFrameChips(switched,getPartialCard().children.find(x=>x.className==='bet arc-mark-bet'),9);
 assert.ok(!getPartialCard().children.some(x=>x.className==='arc-rank-table arc-stage-rank arc-stage-rank-names'));
 assert.equal(partialView.writes.length,0);

 const finalData={available:true,stage:{...initial.stage,early:[],earlyCount:0,final:[{
   track:'東京',race:1,time:'12:00',receivedAt:'2026-11-07T02:45:00.000Z',observedAt:'11:45',
   paddock:[5,4,2],formation:{first:[5,4],second:[5,4,2,1,3,6],third:[5,4,2,1,3,6],points:40}}],finalCount:1}};
 const finalView=boot(false,null,data(),null,null,null,null,null,null,null,null,markData,null,null,finalData);
 await tick();finalView.poll(110*60000);await tick();
 const finalCard=finalView.$('fpMarkCard').children[0];
 assert.ok(progressText(finalCard).includes('前情：確認済'));
 assert.ok(progressText(finalCard).includes('直前：最終参考'));
 assert.ok(finalCard.children.some(x=>x.textContent.includes('JRDB総合・パドック反映')));
 const finalRanking=finalCard.children.find(x=>x.className==='arc-rank-table arc-stage-rank arc-mark-rank');
 assert.ok(finalRanking);
 assert.deepEqual(finalRanking.children[1].children.map(x=>x.children[1].children[0].textContent),['5','4','2','1','3','6']);
 checkFrameChips(finalRanking,finalCard.children.find(x=>x.className==='bet arc-stage-forecast'),9);
 assert.deepEqual(finalRanking.children[1].children.map(r=>r.children[2].textContent),['本命','対抗','単穴','相手','相手','相手']);
 assert.ok(finalCard.children.some(x=>x.className==='bet arc-stage-forecast'&&x.children[0].textContent==='3連単 フォーメーション'));
 assert.ok(finalCard.children.some(x=>x.children[0]?.textContent.includes('前日予想との比較')));
 assert.equal(finalView.writes.length,0);
 finalView.poll(5*60000);await tick();
 const finalWatch=finalView.$('fpDeliveryWatch').children.map(n=>n.textContent).join('\n');
 assert.match(finalWatch,/発走予定5分以内（受信番組） 24R｜直前参考あり 1R／直前参考未確認 23R：東京 2R・3R/);
 finalView.poll(5*60000);await tick();
 assert.equal(finalView.$('fpDeliveryWatch').hidden,true,'no warnings once all scheduled times pass');
 // The paired HOT percentile is distinct from formal scores. Sort final
 // candidate display by the actual final indicator, keep formation intact.
 const directData={...finalData,stage:{...finalData.stage,final:finalData.stage.final.map(r=>({...r,
  finalIndex:{method:'final-total-midrank-percentile-v1',field:9,receivedAt:'2026-11-07T02:45:02.000Z',horses:[
   {number:1,index:50},{number:2,index:75},{number:3,index:25},
   {number:4,index:100},{number:5,index:90},{number:6,index:50}]}}))}};
 const directMarkData={...markData,reference:{...markData.reference,races:markRows.map((r,i)=>i===0?
   {...r,predayIndex:{method:'preday-rating-midrank-percentile-v1',horses:[
    {number:1,index:25},{number:2,index:100},{number:3,index:0},
    {number:4,index:88},{number:5,index:88},{number:6,index:50}]}}:r)}};
 const directView=boot(false,null,data(),null,null,null,null,null,null,null,null,directMarkData,null,null,directData);
 await tick();directView.poll(110*60000);await tick();
 const directCard=()=>directView.$('fpMarkCard').children[0];
 const directRank=()=>directCard().children.find(x=>x.className==='arc-rank-table arc-stage-rank arc-mark-rank');
 assert.deepEqual(directRank().children[0].children[0].children.map(x=>x.textContent),
  ['候補','馬番','参考評価','前情指数','直前指数','変動']);
 const directRows=()=>directRank().children[1].children;
 assert.deepEqual(directRows().map(r=>r.children[1].children[0].textContent),['4','5','2','1','6','3']);
 assert.deepEqual(directRows().map(r=>r.children[2].children[0].textContent),['S','S','B','D','D','E']);
 assert.deepEqual(directRows().map(r=>r.children.slice(3).map(x=>x.textContent)),[
  ['88','100','+12'],['88','90','+2'],['100','75','-25'],['25','50','+25'],['50','50','0'],['0','25','+25']]);
 assert.equal(directRows()[1].children[5].children[0].textContent,'昇格');
 assert.equal(directRows()[2].children[5].children[0].textContent,'降格');
 const directOriginal=directCard().children.find(x=>x.className==='arc-original-mail-formation');
 assert.ok(directOriginal);
 assert.equal(directOriginal.children[1].children[1].children[1].children.map(n=>n.textContent).join(' '),'5 4');
 const directAdaptive=directCard().children.find(x=>x.className==='bet arc-adaptive-formation');
 assert.ok(directAdaptive);
 assert.match(directAdaptive.children[1].textContent,/2頭軸/);
 assert.match(directAdaptive.children[5].children[0].textContent,/32点/);
 assert.match(directAdaptive.children[6].textContent,/収支集計対象外/);
 assert.ok(directCard().children.some(x=>x.textContent?.includes('能力点の増減ではありません')));
 assert.equal(directView.writes.length,0);
 // A headcount mismatch preserves the final marks, but not the index.
 directData.stage.final[0].finalIndex.field=8;
 directView.poll();await tick();
 assert.deepEqual(directRank().children[0].children[0].children.slice(3).map(x=>x.textContent),['前情指数','直前点','パドック']);
 assert.ok(directCard().children.some(x=>x.textContent.includes('JRDB総合・パドック反映')));
 assert.equal(directView.writes.length,0);
 directView.poll(9*60000);await tick();
 assert.match(directCard().children[1].textContent,/発走予定経過/);

 const markView=boot(false,null,data(),null,null,null,null,null,null,null,null,markData);
 await tick();
 assert.equal(markView.$('fpMarkPanel').hidden,false);
 assert.match(markView.$('fpMarkStatus').textContent,/未配信の発走前暫定予想 24R/);
 assert.equal(markView.$('fpMarkVenues').children.length,2);
 assert.equal(markView.$('fpMarkRaces').children.length,12);
 assert.match(markView.$('fpMarkCard').children[0].children[3].children[4].children[0].textContent,/40点/);
 const markCard=markView.$('fpMarkCard').children[0];
 const markTable=markCard.children[2];
 assert.equal(markTable.className,'arc-rank-table arc-mark-rank');
 assert.deepEqual(markTable.children[0].children[0].children.map(n=>n.textContent),['候補','馬番','評価','前日点','直前点','変動']);
 assert.equal(markTable.children[1].children.length,6);
 assert.deepEqual(markTable.children[1].children.map(r=>r.children[2].textContent),['本命','対抗','単穴','相手','相手','相手']);
 checkFrameChips(markTable,markCard.children[3],9);
 for(const row of markTable.children[1].children){
  assert.ok(['本命','対抗','単穴','相手'].includes(row.children[2].textContent));
  assert.deepEqual(row.children.slice(3).map(n=>n.textContent),['—','—','—']);
 }
 assert.equal(markCard.children[3].children[0].textContent,'3連単 フォーメーション');
 assert.match(markCard.children[3].children[5].textContent,/固定保存対象外/);
 assert.equal(markView.writes.length,0);
 // Existing already-computed research points appear only when date, time and
 // numbered roster match the preday source. Do not imply a full 100 score.
 const scoreRace={track:'東京',race:1,time:'12:00',field:9,
  factors:['training','pace'],maximum:44.76,horses:Array.from({length:9},(_,i)=>({number:i+1,points:10+i}))};
 scoreRace.horses[7].points=18; // tied with horse 9
 const scoreDoc={version:'owner-score-reference-1',policyVersion:'owner-100-normalized-20261224-v1',
  date:today,researchOnly:true,formalScoreReady:false,officialJraVerified:false,
  actualPurchase:false,newProviderRequests:0,available:true,
  preday:{capturedAt:'2026-11-06T06:30:00.000Z',races:[scoreRace]},
  daytime:{capturedAt:'2026-11-07T00:40:00.000Z',races:[
   {...scoreRace,horses:scoreRace.horses.map(h=>({...h,points:h.points+2}))}]}};
 const scored=boot(false,null,data(),null,null,null,null,null,null,null,null,markData,null,null,null,scoreDoc);
 await tick();
 const scoredCard=()=>scored.$('fpMarkCard').children[0];
 const scoredTable=()=>scoredCard().children.find(n=>n.className==='arc-rank-table arc-mark-rank');
 assert.deepEqual(scoredTable().children[0].children[0].children.map(x=>x.textContent),
  ['候補','馬番','評価','前日参考','当日参考','点差']);
 assert.deepEqual(scoredTable().children[1].children[0].children.slice(2).map(x=>x.textContent),['本命','11.0','13.0','+2.0']);
 assert.ok(scoredCard().children.some(x=>x.className==='arc-score-reference-note'&&x.textContent.includes('44.8点分')));
 const audit=()=>scoredCard().children.find(x=>x.className==='arc-score-audit');
 const auditRows=t=>t.children[1].children.map(r=>r.children.map(c=>c.textContent));
 assert.equal(audit().open,false);
 assert.match(audit().children[0].textContent,/9頭／2／10項目/);
 const factors=auditRows(audit().children[2]);
 assert.equal(factors.length,10);
 assert.deepEqual(factors[0],['調教','28.57','対象','対象']);
 assert.deepEqual(factors.find(r=>r[0]==='血統'),['血統','5.71','未評価','未評価']);
 const full=audit().children[4].children[1].children;
 assert.equal(full.length,9);
 assert.equal(full[0].children[0].children[0].textContent,'8');
 assert.deepEqual(full[0].children.slice(1).map(x=>x.textContent),['18.00（1〜2位）','20.00（1〜2位）','+2.00']);
 assert.equal(full[1].children[0].children[0].textContent,'9');
 audit().open=true;audit().ontoggle();
 assert.ok(!scored.calls.some(x=>x.url.startsWith('/api/jrdb/')||x.options?.method==='POST'));
 assert.equal(scored.writes.length,0);
 const memoKey='arc-owner-score-memo-v1';
 const withMemo={...scoreDoc,memo:{payload:'synthetic signed reference',signature:'a'.repeat(64)}};
 const savedMemo=boot(false,null,data(),null,null,null,null,null,null,null,null,markData,null,null,null,withMemo);
 await tick();
 const localMemo=savedMemo.store.get(memoKey);
 assert.deepEqual(JSON.parse(localMemo),[{date:today,memo:withMemo.memo}]);
 const restarted=boot(false,null,data(),null,null,null,null,null,null,null,null,markData,null,null,null,null,localMemo,withMemo);
 await tick();
 const restoreCall=restarted.calls.find(x=>x.url==='/api/owner-score-reference-restore');
 assert.equal(restoreCall.options.method,'POST');
 assert.deepEqual(JSON.parse(restoreCall.options.body),{date:today,memo:withMemo.memo});
 const restoredTable=restarted.$('fpMarkCard').children[0].children.find(n=>n.className==='arc-rank-table arc-mark-rank');
 assert.deepEqual(restoredTable.children[1].children[0].children.slice(2).map(x=>x.textContent),['本命','11.0','13.0','+2.0']);
 const rejected=boot(false,null,data(),null,null,null,null,null,null,null,null,markData,null,null,null,null,localMemo);
 await tick();
 assert.equal(rejected.store.has(memoKey),false);
 assert.ok(!rejected.$('fpMarkCard').children[0].children.some(x=>x.className==='arc-score-reference-note'));
 // Different observed factors must not be subtracted, even when the same horse matches.
 scoreDoc.daytime.races[0].factors=['training','ground'];scoreDoc.daytime.races[0].maximum=42.86;
 scored.poll();await tick();
 assert.equal(scoredTable().children[1].children[0].children[5].textContent,'—');
 assert.equal(audit().open,true,'open panel survives the score refresh');
 assert.match(audit().children[3].textContent,/採点対象が異なる/);
 assert.deepEqual(auditRows(audit().children[4]).map(r=>r[3]),Array(9).fill('—'));
 // A mismatched race field cannot paint scores onto actual horse-number candidates.
 scoreDoc.daytime=null;scoreDoc.preday.races[0].field=8;scoreDoc.preday.races[0].horses.pop();
 scored.poll();await tick();
 assert.deepEqual(scoredTable().children[1].children[0].children.slice(3).map(x=>x.textContent),['—','—','—']);
 assert.ok(!scoredCard().children.some(x=>x.className==='arc-score-reference-note'));
 assert.equal(audit(),undefined,'mismatched field must not display all-horse research scores');

 assert.ok(!markView.calls.some(x=>x.url.startsWith('/api/jrdb/')||x.options?.method==='POST'));
 // GAS uses a shared lock; keep candidate, calendar, archive and live
 // reads serialized even without a same-day automatic route.
 let releaseMark;
 const markGate=new Promise(resolve=>{releaseMark=resolve;});
 const serialized=boot(false,null,data(),null,null,null,null,null,null,fullMail,null,
   {...markData,testReadGate:markGate});
 await tick();
 const mailRoute='/api/owner-preday-mail-calendar?',markRoute='/api/owner-preday-mark-reference?';
 const reads=()=>serialized.calls.map(x=>x.url);
 assert.equal(reads().filter(x=>x.startsWith(markRoute)).length,1);
 assert.ok(!reads().some(x=>x.startsWith(mailRoute)||x.startsWith('/api/owner-archive-read?')||
   x==='/api/owner-live-notes'),'no competing bridge calls while mark read awaits');
 serialized.$('fpRefresh').onclick();serialized.poll();await tick();
 assert.equal(reads().filter(x=>x.startsWith(markRoute)).length,1,'manual refresh or timer cannot overlap a bridge read');
 releaseMark();await tick();
 const markIndex=reads().findIndex(x=>x.startsWith(markRoute));
 const calendarIndex=reads().findIndex(x=>x.startsWith(mailRoute));
 const archiveIndex=reads().findIndex(x=>x.startsWith('/api/owner-archive-read?'));
 const liveIndex=reads().indexOf('/api/owner-live-notes');
 assert.ok(markIndex>=0&&calendarIndex>markIndex&&archiveIndex>calendarIndex&&liveIndex>archiveIndex);
 assert.match(serialized.$('fpMarkStatus').textContent,/未配信の発走前暫定予想 24R/);
 assert.equal(serialized.writes.length,0);
 // A transient failed refresh preserves only the previous verified,
 // same-date preview for up to 30 minutes in this session. It is clearly
 // marked as not current, never a new prediction or a fixed receipt.
 const retryFeed={...markData};
 const retryView=boot(false,null,data(),null,null,null,null,today,null,fullMail,null,retryFeed);
 await tick();
 retryFeed.testHttpError=true;retryFeed.testStatus=503;
 retryView.poll(15*60*1000);await tick();
 assert.match(retryView.$('fpMarkStatus').textContent,/通信不調.*前回確認.*最新未確認/);
 assert.match(retryView.$('fpMarkStatus').textContent,/未配信の発走前暫定予想 24R/);
 assert.match(retryView.$('fpMarkCard').children[0].children[3].children[4].children[0].textContent,/40点/);
 assert.match(retryView.$('fpCloudStatus').textContent,/最新未確認/);
 assert.doesNotMatch(retryView.$('fpPredayRecordCoverage').textContent,/別枠の前日印参考表示 24R/);
 assert.deepEqual(retryView.navigations,[],'stale display should not auto-redirect while within bound');
 assert.equal(retryView.writes.length,0);
 retryView.poll(14*60*1000);await tick();
 assert.match(retryView.$('fpMarkStatus').textContent,/最新未確認/);
 retryView.poll(60*1000);await tick();
 assert.equal(retryView.$('fpMarkCard').children.length,0,'30-minute bound is exclusive');
 const cutoffFeed={...markData};
 const cutoffView=boot(false,null,data(),null,null,null,null,null,null,null,null,cutoffFeed);
 await tick();
 cutoffView.poll(105*60*1000);await tick();
 cutoffFeed.testHttpError=true;cutoffFeed.testStatus=503;
 cutoffView.poll(15*60*1000);await tick();
 assert.match(cutoffView.$('fpMarkStatus').textContent,/最新未確認/);
 assert.match(cutoffView.$('fpMarkCard').children[0].children[1].textContent,/発走予定経過/);
 assert.equal(cutoffView.$('fpMarkCard').children[0].children.length,2,'never display formation after off');
 assert.ok(progressText(cutoffView.$('fpMarkCard').children[0]).includes('直前：予定時刻経過'));
 assert.ok(progressText(cutoffView.$('fpMarkCard').children[0]).includes('前情：再確認'));
 const recoveryFeed={...markData};
 const recoveryView=boot(false,null,data(),null,null,null,null,null,null,null,null,recoveryFeed);
 await tick();
 recoveryFeed.testNetworkError=true;
 recoveryView.poll(15*60*1000);await tick();
 assert.match(recoveryView.$('fpMarkStatus').textContent,/通信不調.*最新未確認/);
 recoveryFeed.testNetworkError=false;
 recoveryView.poll(15*60*1000);await tick();
 assert.doesNotMatch(recoveryView.$('fpMarkStatus').textContent,/最新未確認/);
 assert.match(recoveryView.$('fpMarkStatus').textContent,/未配信の発走前暫定予想 24R/);
 for(const failure of ['unauthorized','malformed','empty']){
  const feed={...markData};
  const view=boot(false,null,data(),null,null,null,null,null,null,null,null,feed);
  await tick();
  if(failure==='unauthorized'){feed.testHttpError=true;feed.testStatus=401;}
  if(failure==='malformed')feed.reference={...markData.reference,previewCount:99};
  if(failure==='empty'){feed.available=false;feed.reference={...markData.reference,available:false,races:[],raceCount:0,
    venueCount:0,referenceCount:0,previewCount:0};}
  view.poll(15*60*1000);await tick();
  assert.equal(view.$('fpMarkCard').children.length,0,failure+' must clear last reference');
  assert.equal(view.writes.length,0);
 }
 // ChatGPT is a separate same-budget preview, never a change to the source.
 const basis={first:[2,4],second:[2,4,5,1,3,6],third:[2,4,5,1,3,6],points:40};
 const note={track:'東京',race:1,time:'12:00',field:9,stage:'preday',observedAt:null,
   authoredAt:'2026-11-06T17:00:00+09:00',basis,promote:5,demote:4,factor:'pace',
   reason:'試験用根拠',reviewThrough:'2026-11-01',lesson:'試験用反省',
   alternative:{...basis,first:[2,5]},changedTickets:20};
 const alphaData={available:true,comparison:{schema:'arc-owner-chat-alpha-v1',date:today,
   referenceOnly:true,pastLessonVerified:false,predictionReady:false,formalScoreReady:false,
   resultComparisonReady:false,actualPurchase:false,existingReceiptsChanged:false,raceCount:1,races:[note]}};
 const alphaView=boot(false,null,data(),null,null,null,null,null,null,null,null,markData,null,alphaData);
 await tick();
 const alpha=()=>alphaView.$('fpMarkCard').children[0].children.find(x=>x.className==='paddock-formation-preview arc-chat-alpha');
 assert.match(alpha().children[2].textContent,/4 → 5/);
 assert.match(alpha().children[6].textContent,/40点/);
 assert.equal(alphaView.writes.length,0);
 assert.deepEqual(markRows[0].preview.first,[2,4]);
 // Mismatched date/race/basis/observation must not use a stale adjustment.
 const badNote={...note,basis:{...basis,first:[2,5]}};
 const badAlpha={...alphaData,comparison:{...alphaData.comparison,races:[badNote]}};
 const mismatch=boot(false,null,data(),null,null,null,null,null,null,null,null,markData,null,badAlpha);
 await tick();
 const box=mismatch.$('fpMarkCard').children[0].children.find(x=>x.className.includes('arc-chat-alpha'));
 assert.match(box.children[1].textContent,/分析待ち/);
 assert.equal(mismatch.writes.length,0);
 const liveMarkNotes={available:true,notes:{date:today,sourceKind:'owner-edited-live-brief',
   officialJraVerified:false,predictionReady:false,races:[{track:'東京',race:1,time:'12:00',
    observedAt:'11:45',ground:'良',paddock:[2,5,9],note:'synthetic'}]}};
 const liveMark=boot(false,null,data(),null,liveMarkNotes,null,null,null,null,null,null,markData);
 await tick();
 assert.ok(!liveMark.$('fpMarkCard').children[0].children.some(x=>x.className==='paddock-formation-preview'),'future mail hidden');
 liveMark.poll(110*60*1000);await tick();
 const liveCard=liveMark.$('fpMarkCard').children[0];
 assert.match(liveCard.children[4].children[0].textContent,/JRDB当日パドック参考/);
 assert.match(liveCard.children[1].textContent,/パドック参考を反映/);
 assert.equal(liveCard.children[3].children[1].children[1].children.map(n=>n.textContent).join(' '),'2 5');
 assert.match(liveCard.children[4].children[3].children[0].textContent,/前情の元の予想（40点）/);
 assert.equal(liveCard.children[4].children[3].children[1].children[1].children.map(n=>n.textContent).join(' '),'2 4');
 assert.match(liveCard.children[4].children[4].textContent,/同点数の参考変更/);
 assert.equal(liveMark.writes.length,0);
 liveMark.poll(10*60*1000);await tick();
 assert.match(liveMark.$('fpMarkCard').children[0].children[1].textContent,/発走予定経過/);
 // A private mail percentile displays independently of formal points.
 const indexData={...markData,reference:{...markData.reference,races:markRows.map((r,i)=>i===0?
   {...r,predayIndex:{method:'preday-rating-midrank-percentile-v1',horses:[
    {number:1,index:25},{number:2,index:100},{number:3,index:0},
    {number:4,index:88},{number:5,index:88},{number:6,index:50}]}}:r)}};
 const indexView=boot(false,null,data(),null,liveMarkNotes,null,null,null,null,null,null,indexData);
 await tick();
 const indexCard=()=>indexView.$('fpMarkCard').children[0];
 const indexRank=()=>indexCard().children.find(n=>n.className==='arc-rank-table arc-mark-rank');
 assert.deepEqual(indexRank().children[0].children[0].children.slice(3).map(n=>n.textContent),
  ['前情指数','直前点','パドック']);
 assert.equal(indexRank().children[0].children[0].children[2].textContent,'参考評価');
 const rankedRows=()=>indexRank().children[1].children;
 const rowNumbers=()=>rankedRows().map(r=>r.children[1].children[0].textContent);
 const rowGrades=()=>rankedRows().map(r=>r.children[2].children[0].textContent);
 assert.deepEqual(rowNumbers(),['2','4','5','6','1','3']);
 assert.deepEqual(rowGrades(),['S','A','A','D','E','E']);
 assert.equal(rankedRows()[0].children[2].children[0].className,'arc-mail-grade arc-mail-grade-s');
 assert.equal(rankedRows()[1].children[2].children[0].className,'arc-mail-grade arc-mail-grade-a');
 assert.equal(rankedRows()[3].children[2].children[0].className,'arc-mail-grade arc-mail-grade-d');
 assert.deepEqual(rankedRows().map(r=>r.children[2].children[1].textContent),['本命','対抗','単穴','相手','相手','相手']);
 const indexBet=()=>indexCard().children.find(n=>n.className==='bet arc-mark-bet')||
  indexCard().children.find(n=>n.className==='arc-original-mail-formation')?.children[1];
 const predayAdaptive=indexCard().children.find(n=>n.className==='bet arc-adaptive-formation');
 assert.ok(predayAdaptive);
 assert.match(predayAdaptive.children[1].textContent,/3頭軸/);
 assert.equal(predayAdaptive.children[5].children[0].textContent,'36点');
 assert.match(predayAdaptive.children[6].textContent,/発走前に固定された変更案のみ結果の参考比較対象/);
 assert.equal(indexBet().children[1].children[1].children.map(n=>n.textContent).join(' '),'2 4');
 assert.equal(indexRank().children[1].children[0].children[3].textContent,'100');
 assert.equal(indexRank().children[1].children[0].children[4].textContent,'—');
 assert.equal(indexRank().children[1].children[0].children[5].textContent,'—');
 assert.ok(indexCard().children.some(n=>n.textContent?.includes('正式100点・確率ではありません')));
 indexView.poll(110*60*1000);await tick();
 assert.equal(indexRank().children[1].children[0].children[5].textContent,'注目');
 assert.deepEqual(rowNumbers(),['2','4','5','6','1','3']);
 assert.equal(rankedRows()[1].children[5].textContent,'降格');
 assert.equal(rankedRows()[2].children[5].textContent,'昇格');
 assert.equal(rankedRows()[2].children[4].textContent,'—');
 assert.equal(indexBet().children[1].children[1].children.map(n=>n.textContent).join(' '),'2 5');
 assert.equal(indexRank().children[1].children[0].children[4].textContent,'—');
 assert.equal(indexView.writes.length,0);
 indexView.poll(10*60*1000);await tick();
 assert.match(indexCard().children[1].textContent,/発走予定経過/);
 const invalidIndex={...indexData,reference:{...indexData.reference,races:indexData.reference.races.map((r,i)=>
   i===0?{...r,predayIndex:{...r.predayIndex,horses:r.predayIndex.horses.map((h,j)=>j===0?{...h,index:101}:h)}}:r)}};
 const badIndexView=boot(false,null,data(),null,null,null,null,null,null,null,null,invalidIndex);
 await tick();
 assert.ok(!badIndexView.$('fpMarkCard').children[0].children.some(n=>n.className==='arc-score-reference-note'));
 // The same prestart gate applies when only the numbered frame bulletin exists.
 const wakuLiveReport={...markData,reference:{...markData.reference,sourceKind:'owner-private-numbered-mark-reference',
   races:markRows.map(r=>({...r,sourceStage:'wakusoku'}))}};
 const wakuLive=boot(false,null,data(),null,liveMarkNotes,null,null,null,null,null,null,wakuLiveReport);
 await tick();
 assert.match(wakuLive.$('fpMarkCard').children[0].children[1].textContent,/枠速 受信済み/);
 wakuLive.poll(110*60*1000);await tick();
 const wakuLiveCard=wakuLive.$('fpMarkCard').children[0];
 assert.match(wakuLiveCard.children[1].textContent,/パドック参考を反映.*枠速基準/);
 assert.equal(wakuLiveCard.children[3].children[1].children[1].children.map(n=>n.textContent).join(' '),'2 5');
 assert.match(wakuLiveCard.children[4].children[3].children[0].textContent,/枠速の元の予想（40点）/);
 assert.equal(wakuLiveCard.children[4].children[3].children[1].children[1].children.map(n=>n.textContent).join(' '),'2 4');
 assert.equal(wakuLive.writes.length,0);
 wakuLive.poll(10*60*1000);await tick();
 assert.match(wakuLive.$('fpMarkCard').children[0].children[1].textContent,/発走予定経過/);
 // A default Saturday open must not auto-redirect away from available marks.
 const markDefault=boot(false,null,data(),null,null,null,null,today,null,fullMail,null,markData);
 await tick();
 assert.deepEqual(markDefault.navigations,[]);
 assert.equal(markDefault.writes.length,0);
 assert.match(markDefault.$('fpCloudStatus').textContent,/前日印の参考予想 24R/);
 assert.match(markDefault.$('fpPredayRecordCoverage').textContent,/別枠の前日印参考表示 24R/);
 const markPartDefault=boot(true,partialCache,partialToday,null,null,null,null,today,null,fullMail,null,markData);
 await tick();
 assert.deepEqual(markPartDefault.navigations,[]);
 assert.equal(markPartDefault.writes.length,0);
 assert.match(markPartDefault.$('fpCloudStatus').textContent,/前日印の参考予想 12R/);
 assert.match(markPartDefault.$('fpPredayRecordCoverage').textContent,/別枠の前日印参考表示 12R/);
 // If the mark endpoint fails the old route still runs, without changing records.
 const markOldRoute=boot(false,null,data(),null,null,null,null,today,null,fullMail,null,{testHttpError:true});
 await tick();assert.deepEqual(markOldRoute.navigations,[]);
 assert.deepEqual(markOldRoute.writes,[marker]);
 const markPartial=boot(true,partialCache,partialToday,null,null,null,null,null,null,fullMail,null,markData);
 await tick();
 assert.match(markPartial.$('fpMarkStatus').textContent,/未配信の発走前暫定予想 12R/);
 assert.equal(markPartial.$('fpMarkVenues').children.length,1);
 assert.equal(markPartial.$('fpMarkVenues').children[0].textContent,'京都');
 const markCovered=boot(true,partialCache,partialToday,mixedArchive,null,null,null,null,null,fullMail,null,markData);
 await tick();assert.equal(markCovered.$('fpMarkPanel').hidden,true);
 assert.equal(markCovered.writes.length,0);
 const markForged=boot(false,null,data(),null,null,null,null,null,null,null,null,
   {...markData,reference:{...markData.reference,races:markRows.map((r,i)=>i? r:{...r,preview:{...r.preview,points:49}})}});
 await tick();assert.match(markForged.$('fpMarkStatus').textContent,/確認できません/);
 assert.equal(markForged.$('fpMarkCard').children.length,0);
 const markFailed=boot(false,null,data(),null,null,null,null,null,null,null,null,{testHttpError:true});
 await tick();assert.match(markFailed.$('fpMarkStatus').textContent,/Gmail連携の更新/);
 assert.equal(markFailed.writes.length,0);
 for(let i=0;i<14;i++){markView.poll();await tick();}
 assert.equal(markView.calls.filter(x=>x.url.startsWith('/api/owner-preday-mark-reference?')).length,15);
 markView.poll();await tick();
 assert.equal(markView.calls.filter(x=>x.url.startsWith('/api/owner-preday-mark-reference?')).length,16);
 markView.poll(7200000);await tick();
 assert.match(markView.$('fpMarkCard').children[0].children[1].textContent,/発走予定経過/);
 const archived=boot(false,null,data(),archive);await tick();
 assert.equal(archived.$('arcArchiveFallback').hidden,false);
 assert.match(archived.$('arcArchiveStatus').textContent,/固定済み1R/);
 assert.equal(archived.$('arcArchiveRaces').children.length,1);
 assert.equal(archived.$('fpRaces').children.length,0);
 assert.equal(archived.$('arcSaveArea').hidden,true);
 archived.poll();await tick();
 assert.equal(archived.calls.filter(x=>x.url.startsWith('/api/owner-archive-read?')).length,1);
 assert.equal(archived.writes.length,0);
 // Date selection is an immediate read-only navigation, not a re-analysis.
 archived.$('fpDay').value='2026-11-06';archived.$('fpDay').onchange();
 assert.deepEqual(archived.navigations,['/owner-preday-forecast?date=2026-11-06']);
 assert.equal(archived.writes.length,0);
 const pastArchive=JSON.parse(JSON.stringify(archive));
 pastArchive.receipts[0].snapshot.date='2026-11-06';
 const second=JSON.parse(JSON.stringify(pastArchive.receipts[0]));
 second.snapshot.race=2;pastArchive.receipts.push(second);
 const third=JSON.parse(JSON.stringify(pastArchive.receipts[0]));
 third.snapshot.track='京都';pastArchive.receipts.push(third);pastArchive.raceCount=3;
 const dateView=boot(true,null,data(),pastArchive,null,null,'2026-11-06');await tick();
 assert.equal(dateView.$('fpDay').value,'2026-11-06');
 assert.equal(dateView.$('fpBottomResults').href,'/owner-100yen-review?date=2026-11-06&track='+encodeURIComponent('東京')+'&race=1');
 assert.equal(dateView.$('fpRaces').children.length,0,'never display different-date current forecast');
 assert.equal(dateView.$('arcArchiveFallback').hidden,false);
 assert.equal(dateView.$('arcArchiveVenueTabs').children.length,2);
 assert.equal(dateView.$('arcArchiveRaceTabs').children.length,12);
 assert.equal(dateView.$('arcArchiveRaceTabs').children[2].disabled,true);
 assert.equal(dateView.$('arcArchiveRaceTabs').children[2].onclick,null);
 assert.match(dateView.$('arcArchiveRaceTabs').children[2]['aria-label'],/3R 記録なし/);
 assert.equal(dateView.$('arcArchiveRaces').children[0].hidden,false);
 assert.equal(dateView.$('arcArchiveRaces').children[1].hidden,true);
 dateView.$('arcArchiveRaceTabs').children[1].onclick();
 assert.equal(dateView.$('arcArchiveRaces').children[0].hidden,true);
 assert.equal(dateView.$('arcArchiveRaces').children[1].hidden,false);
 dateView.$('arcArchiveVenueTabs').children[1].onclick();
 assert.equal(dateView.$('arcArchiveRaces').children[2].hidden,false);
 assert.equal(dateView.$('fpBottomResults').href,'/owner-100yen-review?date=2026-11-06&track='+encodeURIComponent('京都')+'&race=1');
 const linkedArchive=boot(true,null,data(),pastArchive,null,null,'2026-11-06&track='+encodeURIComponent('京都'));await tick();
 assert.equal(linkedArchive.$('arcArchiveRaces').children[2].hidden,false);
 assert.equal(linkedArchive.$('fpReviewYen').href,'/owner-100yen-review?date=2026-11-06&track='+encodeURIComponent('京都')+'&race=1');
 assert.equal(linkedArchive.writes.length,0);
 const archivedRace=boot(true,null,data(),pastArchive,null,null,'2026-11-06&track='+encodeURIComponent('東京')+'&race=2');await tick();
 assert.equal(archivedRace.$('arcArchiveRaces').children[1].hidden,false);
 assert.equal(archivedRace.$('fpBottomResults').href,'/owner-100yen-review?date=2026-11-06&track='+encodeURIComponent('東京')+'&race=2');
 assert.equal(dateView.$('arcSaveArea').hidden,true);
 await dateView.$('fpFreeze').onclick();
 await dateView.$('fpFreezeAll').onclick();
 assert.equal(dateView.calls.filter(c=>c.options?.method==='POST').length,0);
 assert.equal(dateView.writes.length,0);
 assert(dateView.calls.some(c=>c.url==='/api/owner-archive-read?date=2026-11-06'));
 const emptyDay=boot(true,null,data(),null,null,null,'2026-11-05');await tick();
 assert.equal(emptyDay.$('fpRaces').children.length,0);
 assert.equal(emptyDay.$('arcArchiveRaces').children.length,0);
 assert.match(emptyDay.$('arcArchiveStatus').textContent,/2026-11-05/);
 const pastAuthored=data();pastAuthored.date='2026-11-06';
 const historical=boot(true,null,pastAuthored,null,null,null,'2026-11-06');await tick();
 assert.match(historical.$('fpSummary').textContent,/閲覧のみ/);
 assert.equal(historical.$('fpRaces').children.length,1);
 assert.equal(historical.$('arcSaveArea').hidden,true);
 await historical.$('fpFreeze').onclick();
 assert.equal(historical.calls.filter(c=>c.options?.method==='POST').length,0);
 assert.equal(historical.writes.length,0);

 const archiveLive={available:true,notes:{date:'2026-11-07',
  sourceKind:'owner-edited-live-brief',officialJraVerified:false,predictionReady:false,
  races:[{track:'東京',race:1,time:'12:00',observedAt:'09:45',
   ground:'良',paddock:[5,6],note:'合成テスト'}]}};
 const liveArchive=boot(false,null,data(),archive,archiveLive);await tick();
 const archiveCard=liveArchive.$('arcArchiveRaces').children[0];
 assert.match(archiveCard.children[4].textContent,/パドック参考：5・6/);
 assert.match(archiveCard.children[3].children[1].textContent,/1 → 2 → 3/);
 assert.match(archiveCard.children[2].children[0].textContent,/1着：1/);
 assert.match(archiveCard.children[2].children[3].textContent,/1点 ／ 仮想 100円/);
 archiveLive.notes.races[0].time='12:05';
 liveArchive.poll();await tick();
 assert.match(archiveCard.children[4].textContent,/未確認/);
 assert.equal(liveArchive.writes.length,0);
 archiveLive.notes.races[0].time='12:00';
 archiveLive.notes.races[0].observedAt='12:00';
 liveArchive.poll();await tick();
 assert.match(archiveCard.children[4].textContent,/未確認/);
 assert.equal(liveArchive.writes.length,0);
 const research79={version:'owner-research79-archive-read-1',date:'20261107',
  archiveEnabled:true,persistentStorageReady:true,available:true,raceCount:1, researchOnly:true,
  officialJraVerified:false,settlementReady:false,actualPurchase:false,
  receipts:[{signature:'a'.repeat(64),snapshot:{version:'owner-research6-draft-receipt-1',date:'20261107',
   track:'東京',race:1,sourceKind:'prestart-unverified-research6-79-draft',policyVersion:'research-6',
   capturedAt:'2026-11-07T09:00:00+09:00',scheduledOffAt:'2026-11-07T12:00:00+09:00',
   researchWeight:79,remainingUnassessedWeight:21,runnerCount:4,
   first:[1,2],second:[1,2,3],third:[1,2,3,4],
   tickets:[],points:0,amountYen:0,researchOnly:true,officialJraVerified:false,predictionReady:false,actualPurchase:false}}]};
 const snap=research79.receipts[0].snapshot;
 for(const a of snap.first)for(const b of snap.second)for(const c of snap.third)if(new Set([a,b,c]).size===3)snap.tickets.push([a,b,c]);
 snap.points=snap.tickets.length;snap.amountYen=snap.points*100;
 const researchView=boot(false,null,data(),null,null,research79);await tick();
 assert.match(researchView.$('arcResearch79Status').textContent,/固定済み 1R/);
 assert.equal(researchView.$('arcResearch79Races').children.length,1);
 assert.equal(researchView.$('fpRaces').children.length,0);
 assert.equal(researchView.writes.length,0);
 const mixedResearch=boot(true,null,kyotoOnly,archive,null,research79,null,today,today);await tick();
 assert.match(mixedResearch.$('arcArchiveSupplement').textContent,/固定済み 1R/,'two different research receipts count as one supplemental race');
 assert.equal(mixedResearch.$('arcResearch79Races').children[0].hidden,false);
 assert.equal(mixedResearch.$('arcArchiveRaces').children[0].hidden,false);
 assert.equal(mixedResearch.writes.length,0);
 researchView.poll();await tick();
 assert.equal(researchView.calls.filter(x=>x.url.startsWith('/api/owner-research79-archive-read?')).length,1);
 archiveLive.sync={configured:true,status:'接続済み',calendarRaceCount:2,matchedMailRaceCount:1};
 const researchLive=boot(false,null,data(),null,archiveLive,research79);await tick();
 assert.match(researchLive.$('fpMailCoverage').textContent,/照合 1R／確認可能 2R/);
 const researchNote=researchLive.$('arcResearch79Races').children[0].children.at(-1);
 // Same-day research79 records show the validated note without changing the signed formation.
 archiveLive.notes.races[0].time='12:00';
 archiveLive.notes.races[0].observedAt='11:45';
 researchLive.poll();await tick();
 assert.match(researchNote.textContent,/パドック参考：5・6/);
 assert.match(researchNote.textContent,/報告馬場/);
 assert.equal(researchLive.writes.length,0);
 archiveLive.notes.races[0].time='12:05';
 researchLive.poll();await tick();
 assert.match(researchNote.textContent,/未確認/);
 const tampered=JSON.parse(JSON.stringify(research79));tampered.receipts[0].snapshot.points++;
 const rejected79=boot(false,null,data(),null,null,tampered);await tick();
 assert.equal(rejected79.$('arcResearch79Races').children.length,0);
 assert.match(rejected79.$('arcResearch79Status').textContent,/未確認/);
 const badArchive=JSON.parse(JSON.stringify(archive));
 badArchive.receipts[0].snapshot.trifectaTickets=[[1,1,3]];
 const rejectedArchive=boot(false,null,data(),badArchive);await tick();
 assert.equal(rejectedArchive.$('arcArchiveRaces').children.length,0);
 assert.match(rejectedArchive.$('arcArchiveStatus').textContent,/未確認/);
 const partial=data();partial.races=partial.races.filter(r=>r.track==='東京');
 const protectedView=boot(true,JSON.stringify(data()),partial),pv=protectedView.$;
 await tick();
 assert.equal(pv('fpVenueTabs').children.length,3,'partial same-day server must not hide cached venues');
 assert.match(pv('fpCloudStatus').textContent,/未配信のR/);
 assert.match(pv('fpSummary').textContent,/全36R/);
 for(const id of ['fpFreezeAll','fpFreeze','fpJraAdvance'])await pv(id).onclick();
 assert.equal(protectedView.calls.length,3,'mismatched display cannot trigger server freeze or programme lookup');
 assert.equal(protectedView.writes.length,0,'cache and previous decisions remain unchanged');
 assert.match(pv('fpFreezeAllStatus').textContent,/一致していません/);
 const partialOnly=boot(true,null,partial);
 await tick();
 assert.equal(partialOnly.$('fpVenueTabs').children.length,1,'partial server is still visible without a fuller cache');
 assert.match(partialOnly.$('fpSummary').textContent,/全12R/);
 const sparse=data();sparse.races=sparse.races.filter(r=>r.track==='東京'&&[2,7,12].includes(r.race));
 const sparseView=boot(true,null,sparse);await tick();
 const sparseTabs=sparseView.$('fpRaceTabs').children;
 assert.equal(sparseTabs.length,12,'missing races keep their numeric positions');
 assert.equal(sparseTabs[0].disabled,true);
 assert.equal(sparseTabs[0].onclick,null);
 assert.equal(sparseTabs[0].children[0].textContent,'未配信');
 assert.equal(sparseTabs[1]['aria-pressed'],'true','first available R is selected');
 assert.equal(sparseTabs[6]['aria-pressed'],'false');
 sparseTabs[6].onclick();
 assert.equal(sparseView.$('fpRacePosition').textContent,'東京 7R');
 assert.equal(sparseView.$('fpNextRace').textContent,'次のR 12R');
 assert.equal(sparseView.calls.filter(c=>c.options?.method==='POST').length,0);
 assert.equal(sparseView.writes.length,0);
 const server=boot(true),se=server.$;
 await tick();
 assert.equal(se('fpRaces').children.length,1,'open directly on one race');
 assert.equal(se('arcSaveArea').hidden,false);
 assert.match(se('fpSummary').textContent,/全36R/,'show date-wide coverage');
 assert.equal(se('fpAutoLink').href,'/owner-auto-forecast?date=2026-11-07');
 assert.equal(se('fpReviewDecision').href,'/owner-decision-audit?date=2026-11-07');
 assert.equal(se('fpReviewYen').href,'/owner-100yen-review?date=2026-11-07&track='+encodeURIComponent('東京')+'&race=1');
 const linked=boot(true,null,data(),null,null,null,'2026-11-07&track='+encodeURIComponent('京都')+'&race=8');await tick();
 assert.equal(linked.$('fpRacePosition').textContent,'京都 8R');
 assert.equal(linked.$('fpBottomResults').href,'/owner-100yen-review?date=2026-11-07&track='+encodeURIComponent('京都')+'&race=8');
 linked.$('fpRaceTabs').children[9].onclick();
 assert.equal(linked.$('fpBottomResults').href,'/owner-100yen-review?date=2026-11-07&track='+encodeURIComponent('京都')+'&race=10');
 linked.$('fpShowAll').onclick();
 assert.equal(linked.$('fpBottomResults').href,'/owner-100yen-review?date=2026-11-07&track='+encodeURIComponent('京都'));
 linked.$('fpVenueTabs').children[2].onclick();
 assert.equal(linked.$('fpReviewYen').href,'/owner-100yen-review?date=2026-11-07&track='+encodeURIComponent('福島')+'&race=1');
 assert.equal(linked.writes.length,0);
 for(const invalid of ['%ZZ','not-a-track',encodeURIComponent('京都')+'&track='+encodeURIComponent('福島')]){
  const safe=boot(true,null,data(),null,null,null,'2026-11-07&track='+invalid);await tick();
  assert.equal(safe.$('fpRacePosition').textContent,'東京 1R');
 }
 assert.match(se('arcForecastDate').textContent,/11月7日.*土/);
 const firstCard=se('fpRaces').children[0];
 const ranking=firstCard.children.find(x=>x.className==='arc-rank-table');
 assert.ok(ranking,'reference-style ranking table appears');
 assert.equal(ranking.children[1].children.length,7);
 const firstRank=ranking.children[1].children[0].children;
 assert.equal(firstRank[0].textContent,'1');
 assert.equal(firstRank[1].children[0].textContent,'1');
 assert.equal(firstRank[2].textContent,'未評価');
 assert.equal(firstRank[3].textContent,'—');
 assert.equal(firstRank[5].textContent,'—','future observation cannot affect comparison');
 const upcoming=data();
 upcoming.races[0].time='10:15';
 const live={available:true,notes:{date:'2026-11-07',
  sourceKind:'owner-edited-live-brief',officialJraVerified:false,predictionReady:false,
  races:[{track:'東京',race:1,time:'10:15',observedAt:'09:55',
   ground:'良',paddock:[2,4,9],note:'合成テスト'}]}};
 const comp=boot(true,null,upcoming,null,live);await tick();
 const getTable=()=>comp.$('fpRaces').children[0].children.find(x=>x.className==='arc-rank-table');
 const moves=()=>getTable().children[1].children.map(row=>row.children[5].textContent);
 assert.equal(JSON.stringify(moves()),JSON.stringify(['↓1','↑1','↓1','↑1','±0','±0','±0']));
 assert.equal(getTable().children[1].children[0].children[1].children[0].textContent,'1','original rank unchanged');
 assert.equal(comp.writes.length,0);
 live.notes.races[0].observedAt='09:40';
 comp.poll();await tick();
 assert.ok(moves().every(n=>n==='—'),'stale observation ignored');
 live.notes.races[0].observedAt='10:05';
 comp.poll();await tick();
 assert.ok(moves().every(n=>n==='—'),'future observation ignored');
 live.notes.races[0].observedAt='09:55';
 live.notes.races[0].paddock=[2,2];
 comp.poll();await tick();
 assert.ok(moves().every(n=>n==='—'),'duplicate numbers rejected');
 assert.equal(comp.writes.length,0);
 // The existing preview is now projected into a separate equal-size,
 // no-write formation using the same already-evaluated candidate pool.
 const formingData=data();formingData.races[0].time='10:15';
 const formingLive={available:true,notes:{date:'2026-11-07',
  sourceKind:'owner-edited-live-brief',officialJraVerified:false,predictionReady:false,races:[]}};
 const forming=boot(true,null,formingData,null,formingLive);await tick();
 const original=JSON.stringify(formingData);
 const liveBox=()=>forming.$('fpRaces').children[0].children.find(x=>x.className==='live-brief');
 const formation=()=>liveBox()?.children.find(x=>x.className==='paddock-formation-preview');
 assert.equal(formation(),undefined,'no invented preview without a mail record');
 formingLive.notes.races.push({track:'東京',race:1,time:'10:15',observedAt:'09:55',
  ground:'良',paddock:[3,5],note:'合成テスト'});
 forming.poll();await tick();
 assert.ok(formation(),'fresh matched observation auto-generates research preview');
 assert.match(formation().children[0].textContent,/研究用・未確定/);
 const lineNumbers=line=>line.children[1].children.map(x=>Number(x.textContent));
 assert.deepEqual(lineNumbers(formation().children[1]),[1,3]);
 assert.deepEqual(lineNumbers(formation().children[2]),[1,3,2,5]);
 assert.deepEqual(lineNumbers(formation().children[3]),[1,3,2,5,4,6,7]);
 assert.match(formation().children[4].textContent,/30点／仮想 3,000円・前日案との差分 [1-9][0-9]*点入替/);
 const normal=forming.$('fpRaces').children[0].children.find(x=>x.className==='bet');
 assert.deepEqual(lineNumbers(normal.children[1]),[1,2]);
 assert.deepEqual(lineNumbers(normal.children[2]),[1,2,3,4]);
 assert.equal(JSON.stringify(formingData),original,'base data untouched');
 assert.equal(forming.writes.length,0);
 formingLive.notes.races[0].paddock=[2,4];
 forming.poll();await tick();
 assert.match(formation().children[1].textContent,/組合せの変更なし/);
 formingLive.notes.races[0].paddock=[3,5];
 formingLive.notes.races.push({...formingLive.notes.races[0]});
 forming.poll();await tick();
 assert.equal(formation(),undefined,'duplicate race records cannot create a new formation');
 formingLive.notes.races.pop();
 forming.poll();await tick();
 assert.ok(formation());
 formingLive.testHttpError=true;
 forming.poll();await tick();
 assert.equal(formation(),undefined,'failed read clears stale preview');
 formingLive.testHttpError=false;
 forming.poll();await tick();
 assert.ok(formation());
 formingData.races[0].status='見送り';
 forming.poll();await tick();
 assert.equal(formation(),undefined,'no automatic upgrade of a passed race');
 assert.ok(liveBox().children.some(x=>x.textContent.includes('見送りを維持')));
 formingData.races[0].status='買い候補';
 forming.poll();await tick();
 assert.ok(formation());
 forming.poll(15*60000);await tick();
 assert.equal(formation(),undefined,'no reference formation after scheduled off');
 assert.equal(forming.writes.length,0);
 const alternative=firstCard.children.find(x=>x.className==='selective');
 assert.ok(alternative,'an alternative selective individual-ticket view appears');
 assert.match(alternative.children[0].textContent,/10点/);
 assert.equal(alternative.children[2].children.length,10,'10 distinct single tickets');
 const tickets=alternative.children[2].children.map(x=>x.textContent);
 assert.equal(new Set(tickets).size,10,'alternative ticket list has no duplicates');
 for(const ticket of tickets){
  const numbers=ticket.split(' → ').map(Number);
  assert.ok([1,2].includes(numbers[0])&&[1,2,3,4].includes(numbers[1])
    &&[1,2,3,4,5,6,7].includes(numbers[2]),'singles are part of formation');
  assert.equal(new Set(numbers).size,3,'three horses are distinct');
 }
 assert.equal(server.writes.length,0,'alternative is read-only');
 assert.equal(se('fpVenueTabs').children.length,3,'three venue tabs appear');
 assert.equal(se('fpRaceTabs').children.length,12,'12 race buttons appear');
 assert.equal(server.writes.length,0,'server auto-read does not overwrite local storage');
 assert.equal(server.calls.length,3,'forecast, private live brief and evidence requests on startup');
 assert.equal(server.calls.some(x=>x.url.startsWith('/api/jra/advance-programme?')),false,
  'never fetch JRA advance programme automatically');
 await se('fpJraAdvance').onclick();await tick();
 assert.match(se('fpJraAdvanceStatus').textContent,/事前番組の候補一致36／36R/);
 assert.match(se('fpJraAdvanceStatus').textContent,/最終出走・取消・馬場は未確認/);
 assert.equal(se('fpJraAdvanceDetails').children.length,36);
 assert.ok(server.calls.some(x=>x.url==='/api/jra/advance-programme?date=2026-11-07'));
 assert.equal(server.writes.length,0,'one public reference read never mutates tickets or frozen records');

 assert.equal(server.calls[1].url,'/api/owner-race-evidence');
 assert.equal(server.calls[1].options.headers['X-Keiba-Request'],'private');
 assert.ok(se('fpRaces').children[0].children.some(x=>x.className==='race-evidence'));
 assert.equal(server.writes.length,0,'evidence is not written to purchase storage');
 assert.equal(server.calls[2].url,'/api/owner-live-notes');
 assert.equal(server.calls[2].options.headers['X-Keiba-Request'],'private');
 assert.equal(se('fpRaces').children[0].children.some(x=>x.className==='live-brief'),true,
  'only matching private prestart note shown on selected race');
 assert.equal(server.calls[0].url,'/api/owner-preday-forecast');
 assert.equal(server.calls[0].options.headers['X-Keiba-Request'],'private');
 assert.match(se('fpCloudStatus').textContent,/自動表示/);
 se('fpVenueTabs').children[2].onclick();
 assert.match(se('fpSummary').textContent,/福島/);
 assert.equal(se('fpRaces').children.length,1,'switching venue opens one race');
 se('fpRaceTabs').children[5].onclick();
 assert.match(se('fpSummary').textContent,/6R/);
 assert.equal(se('fpRaces').children.length,1,'single 6R selected');
 assert.equal(se('fpRaceStep').hidden,false);
 assert.equal(se('fpRacePosition').textContent,'福島 6R');
 se('fpNextRace').onclick();
 assert.match(se('fpSummary').textContent,/7R/);
 se('fpPrevRace').onclick();
 assert.match(se('fpSummary').textContent,/6R/);
 se('fpRaceTabs').children[0].onclick();
 assert.equal(se('fpPrevRace').disabled,true);
 se('fpRaceTabs').children[11].onclick();
 assert.equal(se('fpNextRace').disabled,true);
 se('fpShowAll').onclick();
 assert.equal(se('fpRaces').children.length,12,'show full venue on demand');
 assert.equal(se('fpRaceStep').hidden,true);
 const mixed=data();mixed.races[1].status='見送り';
 const mixedView=boot(true,null,mixed);await tick();const mx=mixedView.$;
 mx('fpOnlyBuy').checked=true;mx('fpOnlyBuy').onchange();
 mx('fpRaceTabs').children[0].onclick();
 assert.match(mx('fpNextRace').textContent,/3R/);
 mx('fpNextRace').onclick();assert.match(mx('fpSummary').textContent,/3R/);
 mx('fpRaceTabs').children[1].onclick();
 assert.equal(mx('fpOnlyBuy').checked,false,'explicitly selected held race remains visible');
 assert.equal(mx('fpRaces').children.length,1);
 assert.equal(mixedView.writes.length,0,'navigation does not change records');
 se('fpDelete').onclick();await tick();
 assert.equal(se('fpRaces').children.length,12,'deleting local upload leaves server forecast visible');
 const b=boot(),el=b.$;
 assert.equal(b.writes.length,0);
 const source=JSON.stringify(data());
 el('fpFile').files=[{size:source.length,text:async()=>source}];
 await el('fpImport').onclick();
 assert.equal(el('fpRaces').children.length,1,'local forecast opens directly on one race');
 assert.equal(el('fpVenueTabs').children.length,3);
 assert.equal(b.writes.length,1);
 assert.equal(b.writes[0],KEY);
 assert.equal(JSON.parse(b.store.get(KEY)).races.length,36);
 assert.equal(b.store.get('other'),'preserved');
 const cached=JSON.parse(b.store.get(KEY));
 assert.equal(cached.races[0].field,9);
 for(const legacy of [false,true]){
  if(legacy)for(const race of cached.races){
   for(const key of ['field','provisional','jraOfficialConfirmed','fullFactorVerified'])delete race[key];
  }
  const reopened=boot(false,JSON.stringify(cached));
  await tick();
  assert.equal(reopened.$('fpVenueTabs').children.length,3);
  assert.equal(reopened.writes.length,0);
 }
 cached.races[0].points++;
 const corrupt=boot(false,JSON.stringify(cached));
 await tick();
 assert.equal(corrupt.$('fpVenueTabs').children.length,0);
 const bad=data();bad.races[0].points=31;
 const reject=boot(),re=reject.$,raw=JSON.stringify(bad);
 re('fpFile').files=[{size:raw.length,text:async()=>raw}];
 await re('fpImport').onclick();
 assert.equal(reject.writes.length,0);
 assert.match(re('fpStatus').textContent,/取り込めません/);
 const fake=data();fake.races[0].jraOfficialConfirmed=true;
 const unsafe=boot(),un=unsafe.$,wrong=JSON.stringify(fake);
 un('fpFile').files=[{size:wrong.length,text:async()=>wrong}];
 await un('fpImport').onclick();
 assert.equal(unsafe.writes.length,0);
 el('fpVenueTabs').children[1].onclick();
 assert.match(el('fpSummary').textContent,/京都/);
 assert.equal(el('fpRaces').children.length,1);
 el('fpShowAll').onclick();
 assert.equal(el('fpRaces').children.length,12,'all-R mode remains available');
 el('fpDelete').onclick();
 assert.equal(b.store.has(KEY),false);
 assert.equal(b.store.get('other'),'preserved');
 const freeze=boot(true),fz=freeze.$;
 await tick();
 assert.equal(freeze.writes.length,0,'no implicit prestart decision storage');
 assert.equal(freeze.calls.filter(x=>x.url.includes('decision-')).length,0,
  'no automatic signature request on load');
 await fz('fpFreezeAll').onclick();await tick();
 const prefix='arc-race-owner-decision-capture-v1:2026-11-07';
 const sealed=JSON.parse(freeze.store.get(prefix));
 assert.equal(sealed.length,2,'only server-signed eligible 2 races are retained');
 assert.equal(sealed[0].snapshot.decision,'買い候補');
 assert.equal(sealed[1].snapshot.decision,'見送り');
 assert.equal(sealed[1].snapshot.race,2);
 assert.match(fz('fpFreezeAllStatus').textContent,/買い候補1R・見送り1R/);
 assert.equal(freeze.store.get('other'),'preserved');
 assert.equal(freeze.writes.length,1,'single date-scoped local write');
 assert.ok(freeze.calls.some(x=>x.url==='/api/owner-decision-freeze'&&
  x.options.method==='POST'&&
  x.options.headers['X-Keiba-Request']==='private'));
 assert.ok(freeze.calls.some(x=>x.url==='/api/owner-decision-verify'));
 await fz('fpFreezeAll').onclick();await tick();
 assert.equal(freeze.writes.length,2,'repeat does not add or overwrite decisions');
 assert.equal(freeze.store.get(prefix),JSON.stringify(sealed),
  'original signed records must be byte-for-byte unchanged');
 const corrupted=JSON.parse(JSON.stringify(sealed));
 corrupted[0].signature='c'.repeat(64);
 freeze.store.set(prefix,JSON.stringify(corrupted));
 const before=freeze.writes.length;
 await fz('fpFreezeAll').onclick();await tick();
 assert.equal(freeze.writes.length,before,
  'unverified existing record cannot be overwritten');
 assert.equal(freeze.store.get(prefix),JSON.stringify(corrupted),
  'bad existing data preserved for recovery, not overwritten');
 assert.match(fz('fpFreezeAllStatus').textContent,/失敗/);
 assert.equal(fz('fpFreezeAll').disabled,false);
 console.log('Owner provisional 36R private forecast file import and safety PASS');
})().catch(e=>{console.error(e);process.exitCode=1});

