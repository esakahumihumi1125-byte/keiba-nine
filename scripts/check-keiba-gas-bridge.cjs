'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const source=fs.readFileSync('integrations/google_apps_script/Code.gs','utf8');
let now='2026-11-08T00:30:00Z',triggerCount=0;
class TestDate extends Date {
 constructor(...args){super(...(args.length?args:[now]));}
 static now(){return Date.parse(now);}
}
const db=new Map(),books=new Map(),calendarCache=new Map();
let calendarMessages=[],calendarSearches=0,sokakuMessages=[],sokakuSearches=0,wakuMessages=[],resultMessages=[],resultSearches=0;
const props={
 getProperty:k=>db.get(k)||null,
 setProperty:(k,v)=>db.set(k,v),
 deleteProperty:k=>db.delete(k)
};
const msg=(name,id,subject,body)=>({
 getSubject:()=>subject,getPlainBody:()=>body,
 getDate:()=>new Date('2026-11-08T00:27:00Z'),
 getId:()=>id,getFrom:()=>name+' <'+name+'@mailman.jrdb.com>'
});
const hot=msg('jrdb-hotg3','mail-hot','[Jrdb-hotg3 8422] 3回福島2日1R',
 '2026年11月08日 3回福島2日 09:45発走\n１Ｒ\n天候:曇　馬場:稍重');
const mini=msg('jrdb-minig2','mail-mini','[Jrdb-minig2 8401] 福島2日1R',
 '福島 1R\n09:45発走\n総合 パドック点\n◎ 3　◎ 3(3.3)\n○ 4　○ 4(2.3)\n▲ 5　▲ 5(2.2)\nパドック☆\n15');
let stageMiniMessages=[mini],stageHotMessages=[hot];
let lockHeld=false,sheetsAuthorized=true,scopeRequests=0,afterFlush=null;
const sheetsScopes=['https://www.googleapis.com/auth/spreadsheets'];
const ctx={
 Date:TestDate,JSON,Number,Array,String,Set,Map,Object,Error,
 Utilities:{
  formatDate:(d,_tz,pattern)=>{
   const utc=new Date(d.getTime()+9*3600000);
   const y=utc.getUTCFullYear(),m=String(utc.getUTCMonth()+1).padStart(2,'0'),
     day=String(utc.getUTCDate()).padStart(2,'0'),
     hh=String(utc.getUTCHours()).padStart(2,'0'),
     mm=String(utc.getUTCMinutes()).padStart(2,'0');
   return pattern==='HH:mm'?hh+':'+mm:y+'-'+m+'-'+day;
  },
  getUuid:()=> 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee',
  newBlob:text=>({getBytes:()=>Buffer.from(text,'utf8')}),
  DigestAlgorithm:{SHA_256:'sha256'},Charset:{UTF_8:'utf8'},
  computeDigest:(_algorithm,text)=>Array.from(require('node:crypto').createHash('sha256').update(text).digest()),
  computeHmacSha256Signature:(text,key)=>Array.from(require('node:crypto').createHmac('sha256',key).update(text).digest())
 },
 PropertiesService:{getScriptProperties:()=>props},
 CacheService:{getScriptCache:()=>({get:k=>calendarCache.get(k)||null,
  put:(k,v,ttl)=>{assert.ok([60,300,900].includes(ttl));calendarCache.set(k,v);}})},
 GmailApp:{search:(q,start,count)=>{
  if(q.includes('subject:成績')){assert.equal(start,0);assert.equal(count,30);resultSearches++;return [{getMessages:()=>resultMessages}];}
  if(q.includes('subject:枠速')){assert.equal(start,0);assert.equal(count,24);return [{getMessages:()=>wakuMessages}];}
  if(q.includes('subject:想確')){assert.equal(start,0);assert.equal(count,24);sokakuSearches++;return [{getMessages:()=>sokakuMessages}];}
  if(q.includes('subject:前情')){
   assert.equal(start,0);assert.equal(count,24);calendarSearches++;
   return [{getMessages:()=>calendarMessages}];
  }
  return [{getMessages:()=>q.includes('jrdb-minig2')?stageMiniMessages:stageHotMessages}];
 }},
 ScriptApp:{
  AuthMode:{FULL:'full'},AuthorizationStatus:{NOT_REQUIRED:'granted',REQUIRED:'required'},
  getAuthorizationInfo:(mode,scopes)=>{
   assert.equal(mode,'full');assert.deepEqual([...scopes],sheetsScopes);
   return {getAuthorizationStatus:()=>sheetsAuthorized?'granted':'required'};
  },
  requireScopes:(mode,scopes)=>{
   assert.equal(mode,'full');assert.deepEqual([...scopes],sheetsScopes);scopeRequests++;
  },
  getProjectTriggers:()=>triggerCount?[{getHandlerFunction:()=> 'syncKeibaMail'}]:[],
  newTrigger:fn=>({timeBased:()=>({everyMinutes:n=>({create:()=>{assert.equal(fn,'syncKeibaMail');assert.equal(n,1);triggerCount++;}})})})
 },
 LockService:{getScriptLock:()=>({
  tryLock:()=>{if(lockHeld)return false;lockHeld=true;return true},
  releaseLock:()=>{assert.equal(lockHeld,true);lockHeld=false},
 })},
 SpreadsheetApp:{
  flush:()=>{if(afterFlush){const hook=afterFlush;afterFlush=null;hook();}},
  create:name=>{assert.equal(lockHeld,true);const id='sheet-'+(books.size+1),sheets=new Map();let nextSheetId=0;const book={
   getId:()=>id,getSheetByName:n=>sheets.get(n)||null,
   getSpreadsheetTimeZone:()=> 'Asia/Tokyo',
   archiveMoveTab:(from,to)=>{sheets.set(to,sheets.get(from));sheets.delete(from);},
   insertSheet:n=>{const rows=[];const sheetId=nextSheetId++;const sheet={
    getSheetId:()=>sheetId,
    getLastRow:()=>rows.length,
    getParent:()=>book,
    setFrozenRows:()=>{},
    getRange:(r,c,n,m)=>({
     setNumberFormat:format=>assert.equal(format,'@'),
     setValues:values=>{for(let i=0;i<n;i++){while(rows.length<r+i)rows.push([]);for(let j=0;j<m;j++)rows[r+i-1][c+j-1]=values[i][j];}return sheet;},
     getValues:()=>Array.from({length:n},(_,i)=>Array.from({length:m},(_,j)=>rows[r+i-1]?.[c+j-1]??''))
    })};sheets.set(n,sheet);return sheet;}
   };books.set(id,book);return book;},
  openById:id=>{if(!books.has(id))throw Error('missing sheet');return books.get(id);}
 },
 ContentService:{
  MimeType:{JSON:'application/json'},
  createTextOutput:body=>({body,setMimeType(){return this;}})
 }
};
vm.createContext(ctx);
vm.runInContext(source,ctx,{filename:'Code.gs'});
// Every official JRA venue is recognized without changing the mail schema.
const allTen=['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉'];
for(const venue of allTen){
 const example=msg('jrdb-minig2','test-'+venue,
   '[Jrdb-minig2 8401] 3回'+venue+'2日1R',
   venue+' 1R\n09:45発走\n総合 パドック点\n◎ 3　◎ 3(3.3)\nパドック☆\n');
 const parsed=ctx.keibaMatchEmail_(example);
 assert.equal(parsed?.track,venue,'Gmail bridge should recognize '+venue);
 assert.deepEqual([parsed.race,parsed.time],[1,'09:45']);
}
assert.equal(ctx.keibaMatchEmail_(msg('jrdb-minig2','unknown',
  '[Jrdb-minig2 8401] 3回海外2日1R','09:45発走')),null,
  'unknown track must be rejected');
ctx.createKeibaBridgeToken();
const token=db.get('KEIBA_BRIDGE_TOKEN');
assert.equal(token.length,64);
ctx.installKeibaMailTrigger();
ctx.installKeibaMailTrigger();
assert.equal(triggerCount,1,'idempotent timer');
ctx.syncKeibaMail();
const stored=JSON.parse(db.get('KEIBA_MAIL_DAY_20261108'));
assert.equal(Object.keys(stored.records).length,1);
assert.equal(stored.records['福島:1'].ground,'稍重');
assert.equal(JSON.stringify(stored.records['福島:1'].paddock),'[3,4,5]');
assert.equal(JSON.stringify(stored).includes('パドック点'),false,'no paid body');
function post(payload){return JSON.parse(ctx.doPost({postData:{contents:JSON.stringify(payload)}}).body);}
assert.equal(post({action:'read',date:'2026-11-08',token:'wrong'}).ok,false);
const reply=post({action:'read',date:'2026-11-08',token});
assert.equal(reply.schema,'keiba-nine-mail-bridge-v1');
assert.equal(reply.races.length,1);
assert.equal(JSON.stringify(reply.races[0].paddock),'[3,4,5]');
assert.equal(JSON.stringify(reply).includes(token),false);
assert.equal(JSON.stringify(reply).includes('3.3'),false,'no proprietary score');
// Entirely synthetic preday mail, not the licensed source rows.
function preday(venue, received='2026-11-07T06:00:00Z', count=12){
 const subject='[jrdb-news.1] 【前情】 2026年 11月 8日（日）　 2回'+venue+' 4日目';
 const body=['■前日情報',...Array.from({length:count},(_,i)=>{
  const minutes=9*60+30+i*30;
  const time=String(Math.floor(minutes/60)).padStart(2,'0')+':'+String(minutes%60).padStart(2,'0');
  return '2026年11月8日（日）　2回'+venue+'4日目　'+time+'発走\n'+(i+1)+'Ｒ\n架空の条件　芝1800M　14頭立\n架空の秘匿馬名 99.9 ◎';
 })].join('\n\n');
 return {getSubject:()=>subject,getPlainBody:()=>body,
  getFrom:()=>'"JRDB" <jrdb@jrdb.com>',getDate:()=>new Date(received)};
}
// Synthetic 想確 edition, not actual licensed records. Three-day lead allowed.
function sokaku(venue,count=12){
 const subject='[jrdb-news.123] 【想確】 2026年 11月 8日（日）　 2回'+venue+' 4日目';
 const body=['■想定確定',...Array.from({length:count},(_,i)=>{
  const mins=9*60+30+i*30,time=String(Math.floor(mins/60)).padStart(2,'0')+':'+String(mins%60).padStart(2,'0');
  return '2026年11月8日（日）　2回'+venue+'4日目　'+time+'発走\n'+(i+1)+'Ｒ\n架空条件　'+(i===4?'障直ダ2970M':'芝・右外1600M')+'　14頭\n前評 B 馬名 性 齢 騎手 斤量 IDM 厩舎\n架空馬 牡 2 架空騎手 56';
 })].join('\n\n');
 return {getSubject:()=>subject,getPlainBody:()=>body,getFrom:()=>'JRDB <jrdb@jrdb.com>',getDate:()=>new Date('2026-11-05T10:00:00Z')};
}
sokakuMessages=[sokaku('京都'),sokaku('東京'),sokaku('福島',11)];
const sokakuRequest={action:'sokaku_calendar',date:'2026-11-08',token};
const planned=post(sokakuRequest);
assert.equal(planned.schema,'arc-owner-sokaku-calendar-v1');
assert.equal(planned.races.length,24);
assert.equal(planned.races.find(r=>r.race===5).surface,'障害');
assert.equal(planned.races.find(r=>r.race===5).distance,2970);
assert.deepEqual(Object.keys(planned.races[0]).sort(),['distance','field','race','receivedAt','surface','time','track']);
assert.equal(JSON.stringify(planned).includes('架空馬'),false);
assert.equal(post({...sokakuRequest,token:'bad'}).ok,false);
assert.equal(sokakuSearches,1);
assert.deepEqual(post(sokakuRequest),planned);
assert.equal(sokakuSearches,1);

const markedSokaku=sokaku('京都');
const baseBody=markedSokaku.getPlainBody();
const names=Array.from({length:14},(_,i)=>'テスト'+String.fromCharCode(0x30a2+i));
const rows=names.map((n,i)=>' '+(['◎','○','▲','注','△','△'][i]||'　')+'       '+n+'  牡  2  架空騎手 56').join('\n');
const withMarks={...markedSokaku,getPlainBody:()=>baseBody.replaceAll('架空馬 牡 2 架空騎手 56',rows)};
sokakuMessages=[withMarks];
const stages=post({action:'stage_forecasts',date:'2026-11-08',token});
assert.equal(stages.schema,'arc-owner-stage-forecast-v1');
assert.equal(stages.early.length,12);
assert.equal(stages.final.length,1);
assert.equal(stages.final[0].lead,3);
assert.equal(stages.final[0].paddock.join(','),'3,4,5');
assert.equal(stages.early[0].lead,names[0]);
assert.equal(post({action:'stage_forecasts',date:'2026-11-08',token:'wrong'}).ok,false);
// Actual layout can have an empty paddock cell after the total marks.
// All ratings here are synthetic, with a deliberately tied relative rank.
const miniShort={...mini,getPlainBody:()=>mini.getPlainBody().replace('パドック☆','注 2　\n△ 1　\n△ 6　\nパドック☆')};
const hotMarks=['△','注','◎','○','▲','△'],ratings=[10,20,60,50,50,30];
const hotRows=hotMarks.map((m,i)=>'　　　'+m+' '+(i+1)+'  架空馬 牡2 架空騎手 '+ratings[i]+': 20       :　　: + 1: 2.0(1.0)');
const hotFull={...hot,getPlainBody:()=>[
 '2026年11月08日 3回福島2日 09:45発走','１Ｒ','天候:曇　馬場:稍重','',
 '騎情ID総 　　　　 　　　　 　　　　   　　総:IDM オ パ :オパ: 重k:   単 (複)',...hotRows,'','単勝'].join('\n')};
const miniPaddockOnly={...miniShort,getPlainBody:()=>miniShort.getPlainBody().replace('パドック☆','　　　 6(1.7)\nパドック☆')};
const parsedExtra=ctx.keibaFinalMini_(miniPaddockOnly,'2026-11-08',new Date(now));
assert.ok(parsedExtra,'valid trailing unmarked paddock score must not invalidate the total marks');
assert.deepEqual(parsedExtra,ctx.keibaFinalMini_(miniShort,'2026-11-08',new Date(now)));
assert.ok(!JSON.stringify(parsedExtra).includes('1.7'));
for(const extra of ['　　　 3(1.7)','　　　 6(不明)','　　　 19(1.7)','　　　 6(1.7)\n△ 7']){
 const bad={...miniShort,getPlainBody:()=>miniShort.getPlainBody().replace('パドック☆',extra+'\nパドック☆')};
 assert.equal(ctx.keibaFinalMini_(bad,'2026-11-08',new Date(now)),null,'invalid or duplicate trailing row is rejected');
}
stageMiniMessages=[miniPaddockOnly];stageHotMessages=[hotFull];
const finalWithIndex=post({action:'stage_forecasts',date:'2026-11-08',token});
const finalRow=finalWithIndex.final[0];
assert.deepEqual([...finalRow.support],[1,2,6]);
assert.deepEqual([...finalRow.paddock],[3,4,5]);
assert.equal(finalRow.finalIndex.field,6);
assert.equal(finalRow.finalIndex.method,'final-total-midrank-percentile-v1');
assert.deepEqual(Array.from(finalRow.finalIndex.horses,h=>[h.number,h.index]),[[1,0],[2,20],[3,100],[4,70],[5,70],[6,40]]);
assert.ok(!JSON.stringify(finalWithIndex).includes('架空騎手')&&!JSON.stringify(finalWithIndex).includes('rating'));
const mismatchedHot={...hotFull,getPlainBody:()=>hotFull.getPlainBody().replace('　　　◎ 3','　　　○ 3')};
stageHotMessages=[mismatchedHot];
assert.equal(post({action:'stage_forecasts',date:'2026-11-08',token}).final[0].finalIndex,undefined);
stageHotMessages=[{...hotFull,getPlainBody:()=>hotFull.getPlainBody().replace('60: 20','欠測')}];
assert.equal(post({action:'stage_forecasts',date:'2026-11-08',token}).final[0].finalIndex,undefined);
stageHotMessages=[{...hotFull,getDate:()=>new Date('2026-11-08T00:24:00Z')}];
assert.equal(post({action:'stage_forecasts',date:'2026-11-08',token}).final[0].finalIndex,undefined);
assert.equal(ctx.keibaFinalHotIndex_(hotFull,'2026-11-08',new Date('2026-11-08T00:45:00Z')),null);
stageMiniMessages=[mini];stageHotMessages=[hot];

// Synthetic 枠速 has an optional race name, a B flag, and one 前評 mark.
const wakuBody='■枠確定速報\n2026年11月08日（日） 2回京都4日目 15:40発走\n11Ｒ 架空記念\n芝・右2500M 6頭\n前評    B 馬名                性 齢  騎手       斤量 IDM　 厩舎\n'+
  ['◎','○','▲','注','△','　'].map((m,i)=>' '+m+'   '+(i+1)+(i===1?' B ':'   ')+'架空馬  牡  2  架空騎手 56 30 架空厩舎').join('\n');
const wakuMessage={getFrom:()=> 'JRDB <jrdb@jrdb.com>',getSubject:()=> '[jrdb-news.123] 【枠速】 2026年 11月 08日（日） 2回京都 4日目',
 getDate:()=>new Date('2026-11-07T06:00:00Z'),getPlainBody:()=>wakuBody};
wakuMessages=[wakuMessage];calendarCache.clear();
const wakuReq={action:'wakusoku_reference',date:'2026-11-08',token};
const wakuReport=post(wakuReq);
assert.equal(wakuReport.schema,'arc-owner-wakusoku-mark-reference-v1');
assert.equal(wakuReport.races.length,1);
assert.equal(wakuReport.referenceCount,1);
assert.equal(wakuReport.races[0].reference.lead,1);
assert.equal(wakuReport.races[0].reference.next,2);
assert.equal(wakuReport.races[0].reference.support.join(','),'4,5');
assert.equal(JSON.stringify(wakuReport).includes('架空馬'),false);
assert.equal(ctx.keibaPredayCalendar_(wakuMessage,'2026-11-08',new Date(now),true),null);
const brokenWaku={...wakuMessage,getPlainBody:()=>wakuBody.replace('   6','   5')};
assert.equal(ctx.keibaPredayCalendar_(brokenWaku,'2026-11-08',new Date(now),true,true).races[0].reference,null);
assert.equal(post({...wakuReq,token:'wrong'}).ok,false);
calendarCache.clear();
const a=preday('京都'),b=preday('東京'),c=preday('福島',undefined,10);
calendarMessages=[a,b,c];
const predayRequest={action:'preday_calendar',date:'2026-11-08',token};
const checked=post(predayRequest);
assert.equal(checked.ok,true);
assert.equal(checked.schema,'arc-owner-preday-mail-calendar-v1');
assert.equal(checked.races.length,34,'partial delivery remains 34, not invented 36');
assert.deepEqual(Object.keys(checked.races[0]).sort(),['field','race','receivedAt','time','track']);
assert.equal(checked.races[0].field,14);
assert.equal(calendarSearches,1);
assert.deepEqual(post(predayRequest),checked);
assert.equal(calendarSearches,1,'15-minute private cache prevents repeat Gmail searches');
for(const secret of ['架空の秘匿馬名','99.9','◎',token,'前日情報'])
 assert.equal(JSON.stringify(checked).includes(secret),false);
assert.equal(post({...predayRequest,token:'bad'}).ok,false);
assert.equal(post({...predayRequest,date:'2026-11-07'}).ok,false);
assert.equal(post({...predayRequest,date:'2026-11-11'}).ok,false);
assert.equal(post({...predayRequest,extra:'anything'}).ok,false);
assert.equal(calendarSearches,1,'invalid requests make zero Gmail searches');
const parse=(message,day='2026-11-08')=>ctx.keibaPredayCalendar_(message,day,new Date(now));
assert.equal(parse({...a,getFrom:()=> 'jrdb@jrdb.com <spoof@example.test>'}),null);
assert.equal(parse({...a,getPlainBody:()=>a.getPlainBody().replace('2回京都4日目','2回阪神4日目')}),null);
assert.equal(parse({...a,getPlainBody:()=>a.getPlainBody().replace('2Ｒ','1Ｒ')}),null);
assert.equal(parse({...a,getPlainBody:()=>a.getPlainBody().replace('14頭立','19頭立')}),null);
assert.equal(parse(preday('京都','2026-11-08T00:25:00Z')),null,'same-day mail is not preday evidence');
assert.equal(parse(a,'2026-11-09'),null);
assert.equal(db.has('ARC_PREDAY_CALENDAR_20261108'),false,'no persistent storage of paid rows');
calendarCache.clear();
calendarMessages=[a,{...a,getPlainBody:()=>a.getPlainBody().replace('14頭立','13頭立')}];
assert.equal(post(predayRequest).races.length,0,'same-time conflicting venue rejected');
calendarCache.clear();
calendarMessages=[a,preday('京都','2026-11-07T07:00:00Z',11)];
assert.equal(post(predayRequest).races.length,11,'newest same-venue calendar replaces older, not guesses');
calendarCache.clear();
calendarMessages=[];
assert.equal(post(predayRequest).races.length,0,'no mail is not a no-racing claim');
// Synthetic rows have independent leading marks; only fourth column matters.
function markedPreday(venue, received='2026-11-07T06:00:00Z', count=12){
 const base=preday(venue,received,count);
 const body=base.getPlainBody().replace(/(\d+Ｒ)\n/g,(_m,race)=>
  race+(Number(race.slice(0,-1))>=9?' 架空特別':'')+'\n')
  .replace(/14頭立\n架空の秘匿馬名 99\.9 ◎/g,'6頭立\n騎情ID前    B馬名 性齢 騎手 斤量 脚 前評IDM 情 騎 基オ(人)\n'+
   ['◎○▲△  1  合成一 牡 3  架空99.9',
    '○▲△◎  2  合成二 牝 3  架空99.9',
    '▲△◎注  3  合成三 牡 3  架空99.9',
    '△◎○○  4  合成四 セ 3  架空99.9',
    '注　　▲  5  合成五 牡 3  架空99.9',
    '　　　△  6  合成六 牝 3  架空99.9'].join('\n')+
    '\n≪推奨買い目≫ ()内は馬連基準オッズ\n◎ 1 (91.7)');
 return {...base,getPlainBody:()=>body};
}
const markA=markedPreday('京都'),markB=markedPreday('東京');
calendarCache.clear();calendarMessages=[markA,markB];
const beforeMarkSearch=calendarSearches;
const markRequest={action:'preday_mark_reference',date:'2026-11-08',token};
assert.equal(post({...markRequest,token:'bad'}).ok,false);
assert.equal(post({...markRequest,extra:'bad'}).ok,false);
assert.equal(calendarSearches,beforeMarkSearch);
const marks=post(markRequest);
assert.equal(marks.schema,'arc-owner-preday-mark-reference-v1');
assert.equal(marks.races.length,24,'named race headings must not hide a venue');
assert.equal(marks.referenceCount,24);
assert.deepEqual(marks.races[0].reference,{sourceKind:'jrdb-preday-mark-derived-candidates',
 lead:2,next:4,third:5,support:[1,3,6]});
assert.equal(marks.races[11].race,12);
assert.deepEqual(post(markRequest),marks);
assert.equal(calendarSearches,beforeMarkSearch+1,'reference read is bounded by its own cache');
for(const secret of ['架空特別','合成一','合成六','架空99.9','91.7','◎','△',token,'前日情報'])
 assert.equal(JSON.stringify(marks).includes(secret),false);
const plainNamed=post(predayRequest);
assert.equal(plainNamed.races.length,24);
assert.ok(plainNamed.races.every(r=>!Object.hasOwn(r,'reference')),'calendar contract unchanged');
assert.equal(calendarSearches,beforeMarkSearch+2);
assert.equal(db.has('ARC_PREDAY_MARK_REFERENCE_20261108'),false,'derived references never persist in script properties');
assert.ok(marks.races.every(r=>!r.predayIndex),'missing numeric data never invents an index');
const indexedMail={...markA,getPlainBody:()=>markA.getPlainBody().replace(
 /架空99\.9/g,(_m,offset,body)=>{
  const n=Number(body.slice(body.lastIndexOf('\n',offset)+1,offset).match(/\s([1-6])\s/)[1]);
  return '架空騎手 '+[10,60,20,50,50,30][n-1]+': 20  3  2: 99.9';
 })};
const autoIndex=ctx.keibaPredayCalendar_(indexedMail,'2026-11-08',new Date(now),true);
assert.equal(autoIndex.races.length,12);
for(const race of autoIndex.races){
 assert.equal(race.predayIndex.method,'preday-rating-midrank-percentile-v1');
 assert.deepEqual(Array.from(race.predayIndex.horses,h=>[h.number,h.index]),
   [[1,0],[2,100],[3,20],[4,70],[5,70],[6,40]]);
}
assert.ok(!JSON.stringify(autoIndex).includes('架空騎手')&&!JSON.stringify(autoIndex).includes('99.9'));
assert.ok(ctx.keibaPredayCalendar_(indexedMail,'2026-11-08',new Date(now)).races.every(r=>!r.predayIndex));
const missingIndex={...indexedMail,getPlainBody:()=>indexedMail.getPlainBody().replace('60: 20','欠測')};
const incomplete=ctx.keibaPredayCalendar_(missingIndex,'2026-11-08',new Date(now),true);
assert.equal(incomplete.races[0].reference.lead,2);
assert.equal(incomplete.races[0].predayIndex,undefined);
assert.equal(incomplete.races[1].predayIndex.horses.length,6);

calendarCache.clear();
calendarMessages=[{...markA,getPlainBody:()=>markA.getPlainBody().replace('○▲△◎  2','○▲△◎  1')}];
let broken=post(markRequest);
assert.equal(broken.races.length,12);assert.equal(broken.referenceCount,11);
assert.equal(broken.races[0].reference,null,'duplicate horse number rejects only the affected race');
calendarCache.clear();
calendarMessages=[{...markA,getPlainBody:()=>markA.getPlainBody().replace('△◎○○  4','△◎○◎  4')}];
broken=post(markRequest);assert.equal(broken.referenceCount,11);
assert.equal(broken.races[0].reference,null,'conflicting lead marks are not resolved by horse number');
calendarCache.clear();
calendarMessages=[{...markA,getPlainBody:()=>markA.getPlainBody().replace('騎情ID前','前騎情ID')}];
broken=post(markRequest);assert.equal(broken.referenceCount,11,'unexpected mark header never guessed');
calendarCache.clear();
calendarMessages=[markA,{...markA,getPlainBody:()=>markA.getPlainBody().replace('○▲△◎  2','○▲△▲  2')}];
assert.equal(post(markRequest).races.length,0,'same-time conflicting reference fails closed');
calendarCache.clear();
calendarMessages=[markA,markedPreday('京都','2026-11-07T07:00:00Z',11)];
assert.equal(post(markRequest).referenceCount,11,'newest mail never backfills missing R from an older source');
calendarCache.clear();calendarMessages=[];
assert.equal(post(markRequest).referenceCount,0);
function issuedPrestart(day, venues, racesPerVenue){
 const script=`
import json, sys
from datetime import datetime
sys.path.insert(0, 'scripts')
from owner_prestart_receipt import issue_preview_receipts

day, venues, races_per_venue = sys.argv[1:]
races = [
    {'track': track, 'race': race, 'time': '09:45',
     'status': '買い候補', 'first': [1], 'second': [2], 'third': [3], 'points': 1}
    for track in venues.split(',')
    for race in range(1, int(races_per_venue) + 1)
]
forecast = {'date': day, 'races': races, 'sourceKind': 'owner-private-authored-preday',
            'predictionReady': False, 'officialJraVerified': False, 'purchased': False}
issued = issue_preview_receipts(forecast,
    'synthetic_archive_signing_key_0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ',
    day, now=datetime.fromisoformat(day + 'T00:29:00+00:00'))
print(json.dumps(issued['receipts']))
`;
 return JSON.parse(execFileSync('python',['-c',script,day,venues,String(racesPerVenue)],{encoding:'utf8'}));
}
const [receipt]=issuedPrestart('2026-11-08','福島',1);
assert.ok(receipt.snapshot.lockedAt);
sheetsAuthorized=false;
const noSheetsScope={ok:false,schema:'arc-race-google-archive-v1',kind:'prestart',
 date:'2026-11-08',code:'archive_sheets_authorization_required'};
assert.deepEqual(post({action:'archive_read',kind:'prestart',date:'2026-11-08',token}),noSheetsScope,
 'an empty, unauthorized archive does not look ready');
assert.deepEqual(post({action:'archive_write',kind:'prestart',date:'2026-11-08',token,
 receipts:[receipt]}),noSheetsScope,'an unauthorized write does not touch Sheets');
assert.deepEqual(post({action:'archive_read',kind:'prestart',date:'2026-11-08',
 token:'incorrect'}),{ok:false});
assert.equal(books.size,0);
assert.equal(post({action:'read',date:'2026-11-08',token}).races.length,1,
 'missing Sheets permission does not disable the mail reader');
ctx.authorizeArcRaceSheets();
assert.equal(scopeRequests,1);
assert.equal(books.size,0,'the editor authorization helper does not initialize Sheets');
sheetsAuthorized=true;
for(const [kind,date] of [['prestart','2026-11-08'],['research79','20261108']]){
 assert.deepEqual(post({action:'archive_read',kind,date,token}).receipts,[]);
 assert.equal(books.size,0,'reading an uninitialized archive never creates it');
}
const firstWrite={action:'archive_write',kind:'prestart',date:'2026-11-08',token};
for (const invalid of [
 [receipt,{...receipt,snapshot:{...receipt.snapshot,race:2,actualPurchase:true}}],
 [receipt,receipt],
 [{...receipt,padding:'日'.repeat(49000)}],
]) {
 assert.equal(post({...firstWrite,receipts:invalid}).ok,false);
 assert.equal(books.size,0,'a rejected first write never creates a workbook');
 assert.equal(db.has('ARC_RACE_ARCHIVE_SPREADSHEET_ID'),false);
}
now='2026-11-08T00:45:00Z';
assert.equal(post({...firstWrite,receipts:[receipt]}).code,'archive_deadline_passed');
assert.equal(books.size,0,'a first write at the scheduled start never creates a workbook');
now='2026-11-08T00:30:00Z';
const archived=post({action:'archive_write',kind:'prestart',date:'2026-11-08',
 token,receipts:[receipt]});
assert.equal(archived.schema,'arc-race-google-archive-v1');
assert.equal(archived.receipts.length,1);
assert.deepEqual(archived.receipts[0],receipt);
assert.equal(post({action:'archive_write',kind:'prestart',date:'2026-11-08',
 token,receipts:[receipt]}).receipts.length,1,'retry must not duplicate');
const changed=JSON.parse(JSON.stringify(receipt));changed.signature='b'.repeat(64);
assert.deepEqual(post({action:'archive_write',kind:'prestart',date:'2026-11-08',
 token,receipts:[changed]}).receipts,[receipt],'regeneration returns the original');
assert.equal(post({action:'archive_read',kind:'prestart',date:'2026-11-08',token})
 .receipts.length,1);
for(const change of [
 {date:'20261108'}, {actualPurchase:true},
 {sourceKind:'prestart-unverified-research6-79-draft'},
]){
 const wrong={...receipt,snapshot:{...receipt.snapshot,race:3,...change}};
 assert.equal(post({action:'archive_write',kind:'prestart',date:'2026-11-08',token,
  receipts:[wrong]}).ok,false,'a different receipt kind or date shape cannot be appended');
}
assert.deepEqual(post({action:'archive_read',kind:'prestart',date:'2026-11-08',token})
 .receipts,[receipt]);
const next={snapshot:{...receipt.snapshot,race:2,
 scheduledOffAt:'2026-11-08T01:15:00.000Z'},signature:'d'.repeat(64)};
const lateNew={...receipt,snapshot:{...receipt.snapshot,race:3}};
now='2026-11-08T00:46:00Z';
for (const invalid of [
 {...next, snapshot:{...next.snapshot, scheduledOffAt:'2026-11-08T15:00:00Z'}},
 {...next, snapshot:{...next.snapshot, scheduledOffAt:'2026-11-08T01:15:00'}},
]) {
 assert.equal(post({action:'archive_write',kind:'prestart',date:'2026-11-08',
  token,receipts:[invalid]}).ok,false,'ambiguous or cross-day starts cannot append');
}
const expiredBatch=post({action:'archive_write',kind:'prestart',date:'2026-11-08',
 token,receipts:[next,lateNew]});
assert.equal(expiredBatch.ok,false,'a started unrecorded race rejects the batch');
assert.equal(expiredBatch.code,'archive_deadline_passed');
assert.deepEqual(post({action:'archive_read',kind:'prestart',date:'2026-11-08',token})
 .receipts,[receipt],'failed batch leaves the original intact');
assert.deepEqual(post({action:'archive_write',kind:'prestart',date:'2026-11-08',
 token,receipts:[changed,next]}).receipts,[receipt,next],
 'a previously saved race cannot block a later race');
now='2026-11-09T00:30:00Z';
const fullDay=issuedPrestart('2026-11-09','東京,京都,福島',12);
assert.equal(fullDay.length,36);
const writeFull=post({action:'archive_write',kind:'prestart',date:'2026-11-09',
 token,receipts:fullDay});
assert.equal(writeFull.receipts.length,36,'the complete issued day can be saved in one batch');
const readFull=post({action:'archive_read',kind:'prestart',date:'2026-11-09',token});
const signatureOrder=(a,b)=>a.signature.localeCompare(b.signature);
assert.deepEqual(readFull.receipts.sort(signatureOrder),fullDay.sort(signatureOrder),
 'the issued snapshots and signatures survive the day archive round trip');
const prestart=books.get(db.get('ARC_RACE_ARCHIVE_SPREADSHEET_ID')).getSheetByName('発走前固定');
const header = prestart.getRange(1, 1, 1, 7).getValues()[0];
prestart.getRange(1, 1, 1, 2).setValues([[header[1], header[0]]]);
const originalLength = prestart.getLastRow();
assert.equal(post({action:'archive_read',kind:'prestart',date:'2026-11-09',token}).ok,
 false,'a shifted header does not look like a valid archive');
assert.equal(post({action:'archive_write',kind:'prestart',date:'2026-11-09',
 token,receipts:fullDay}).ok,false,'a shifted header blocks retry writes');
assert.equal(prestart.getLastRow(),originalLength);
prestart.getRange(1, 1, 1, 7).setValues([header]);
assert.deepEqual(post({action:'archive_read',kind:'prestart',date:'2026-11-09',token})
 .receipts.sort(signatureOrder),fullDay,'correcting the header recovers identical records');
prestart.getRange(4,4,1,1).setValues([['2026-11-09T00:28:00Z']]);
assert.equal(post({action:'archive_read',kind:'prestart',date:'2026-11-09',token}).ok,false,
 'a storage timestamp earlier than lockedAt cannot validate');
const archiveBook=books.get(db.get('ARC_RACE_ARCHIVE_SPREADSHEET_ID'));
archiveBook.archiveMoveTab('発走前固定','退避');
assert.equal(post({action:'archive_read',kind:'prestart',date:'2026-11-08',token}).ok,false,
 'a previously used archive tab must not disappear as an empty day');
assert.equal(post({action:'archive_write',kind:'prestart',date:'2026-11-08',
 token,receipts:[receipt]}).ok,false,'a missing tab must not be recreated on retry');
assert.equal(archiveBook.getSheetByName('発走前固定'),null);
const replacement=archiveBook.insertSheet('発走前固定');
replacement.getRange(1,1,1,7).setValues([header]);
assert.equal(post({action:'archive_read',kind:'prestart',date:'2026-11-08',token}).ok,false,
 'a replacement tab with the original name and header must not be accepted');
assert.equal(post({action:'archive_write',kind:'prestart',date:'2026-11-08',
 token,receipts:[receipt]}).ok,false,'the replacement must not receive receipts');
assert.equal(replacement.getLastRow(),1);
archiveBook.archiveMoveTab('退避','発走前固定');
assert.deepEqual(post({action:'archive_read',kind:'prestart',date:'2026-11-08',token})
 .receipts,[receipt,next],'restoring the original tab retains its first writes');
const savedAt=prestart.getRange(2,4,1,1).getValues()[0][0];
prestart.getRange(2,4,1,1).setValues([['2026-11-08T00:29:30.000Z']]);
assert.equal(post({action:'archive_read',kind:'prestart',date:'2026-11-08',token}).ok,
 false,'changing the storage timestamp within the allowed window is still a conflict');
prestart.getRange(2,4,1,1).setValues([[savedAt]]);
assert.deepEqual(post({action:'archive_read',kind:'prestart',date:'2026-11-08',token})
 .receipts,[receipt,next],'restoring the original storage timestamp restores the record');
const legacy=JSON.parse(JSON.stringify(receipt));
legacy.snapshot.capturedAt=legacy.snapshot.lockedAt;
delete legacy.snapshot.lockedAt;
assert.equal(post({action:'archive_write',kind:'prestart',date:'2026-11-08',
 token,receipts:[legacy]}).ok,false,'new writes require lockedAt even on an existing race');
const legacyJson=JSON.stringify(legacy);
prestart.getRange(2,6,1,2).setValues([[ctx.arcArchiveDigest_(legacyJson),legacyJson]]);
assert.deepEqual(post({action:'archive_write',kind:'prestart',date:'2026-11-08',
 token,receipts:[receipt]}).receipts,[legacy,next],
 'an older stored row still prevents overwriting the first receipt');
now='2026-11-08T00:30:00Z';
const researchReceipt={snapshot:{date:'20261108',track:'福島',race:1,
 version:'owner-research6-draft-receipt-1',actualPurchase:false,
 sourceKind:'prestart-unverified-research6-79-draft',
 capturedAt:'2026-11-08T00:29:00.000Z',scheduledOffAt:'2026-11-08T00:45:00.000Z'},
 signature:'c'.repeat(64)};
const invalidResearch={...researchReceipt,snapshot:{...researchReceipt.snapshot,version:'old'}};
assert.equal(post({action:'archive_write',kind:'research79',date:'20261108',
 token,receipts:[invalidResearch]}).ok,false);
assert.equal(archiveBook.getSheetByName('79点研究固定'),null,'a failed write does not add a tab');
assert.equal(db.has('ARC_RACE_ARCHIVE_TAB_research79'),false);
assert.equal(post({action:'archive_write',kind:'research79',date:'20261108',
 token,receipts:[researchReceipt]}).receipts.length,1,
 'research79 compact day must use its separate archive sheet');
assert.equal(post({action:'archive_read',kind:'research79',date:'20261108',token})
 .receipts.length,1);
for(const change of [{version:'old'}, {sourceKind:'prestart-locked'}]){
 const wrong={...researchReceipt,snapshot:{...researchReceipt.snapshot,race:3,...change}};
 assert.equal(post({action:'archive_write',kind:'research79',date:'20261108',token,
  receipts:[wrong]}).ok,false,'research79 must use the matching signed format');
}
const research=books.get(db.get('ARC_RACE_ARCHIVE_SPREADSHEET_ID')).getSheetByName('79点研究固定');
// Simulate a row created before the stored-time checksum was introduced.
const oldResearchJson=research.getRange(2,7,1,1).getValues()[0][0];
research.getRange(2,6,1,1).setValues([[ctx.arcArchiveDigest_(oldResearchJson)]]);
for(const previousCell of [20261108,new TestDate('2026-11-07T15:00:00Z')]){
 research.getRange(2,1,1,1).setValues([[previousCell]]);
 assert.deepEqual(post({action:'archive_write',kind:'research79',date:'20261108',
  token,receipts:[researchReceipt]}).receipts,[researchReceipt]);
 assert.equal(research.getLastRow(),2,'legacy cell type cannot hide the first receipt');
}
for(const wrongDay of ['20261109','']){
 research.getRange(2,1,1,1).setValues([[wrongDay]]);
 assert.equal(post({action:'archive_read',kind:'research79',date:'20261108',token}).ok,false,
  'a changed day cell is reported as a conflict');
 assert.equal(post({action:'archive_write',kind:'research79',date:'20261108',
  token,receipts:[researchReceipt]}).ok,false,'a hidden receipt cannot be replaced');
 assert.equal(research.getLastRow(),2,'a changed day does not allow a duplicate');
}
research.getRange(2,1,1,1).setValues([['20261108']]);
assert.deepEqual(post({action:'archive_read',kind:'research79',date:'20261108',token})
 .receipts,[researchReceipt],'restoring the day recovers the original receipt');
assert.deepEqual(post({action:'archive_read',kind:'research79',date:'20261109',token})
 .receipts,[],'another day does not read this receipt');
research.getRange(2,3,1,1).setValues([[2]]);
assert.equal(post({action:'archive_read',kind:'research79',date:'20261108',token}).ok,false,
 'race column must agree with the original receipt');
research.getRange(2,3,1,1).setValues([[1]]);
const originalStoredAt=research.getRange(2,4,1,1).getValues()[0][0];
research.getRange(2,4,1,1).setValues([['2026-11-08T00:30:00.001Z']]);
assert.equal(post({action:'archive_read',kind:'research79',date:'20261108',token}).ok,false,
 'a future storedAt must not validate even if it precedes the scheduled start');
assert.equal(post({action:'archive_write',kind:'research79',date:'20261108',
 token,receipts:[researchReceipt]}).ok,false,'the future row cannot be replaced');
assert.equal(research.getLastRow(),2);
research.getRange(2,4,1,1).setValues([[originalStoredAt]]);
assert.deepEqual(post({action:'archive_read',kind:'research79',date:'20261108',token})
 .receipts,[researchReceipt],'restoring the timestamp recovers the first receipt');
research.getRange(2,4,1,1).setValues([['2026-11-08T00:45:00.000Z']]);
assert.equal(post({action:'archive_read',kind:'research79',date:'20261108',token}).ok,false,
 'a timestamp at the start cannot pass as a prestart write');
assert.equal(post({action:'archive_read',kind:'research79',date:'2026-11-08',token}).ok,
 false,'research79 must not accept the prestart date representation');
assert.equal(post({action:'archive_read',kind:'prestart',date:'20261108',token}).ok,
 false,'prestart must not accept the research date representation');
assert.equal(post({action:'archive_read',kind:'prestart',date:'2026-02-30',token}).ok,
 false,'invalid calendar days must fail closed');
now='2026-11-10T00:30:00Z';
const largeReceipts=[1,2,3].map(race=>({
 snapshot:{...researchReceipt.snapshot,date:'20261110',race,capturedAt:'2026-11-10T00:29:00Z',
  scheduledOffAt:'2026-11-10T00:45:00Z',padding:'日'.repeat(40000)},
 signature:'c'.repeat(64)
}));
for(const entry of largeReceipts.slice(0,2)){
 assert.equal(post({action:'archive_write',kind:'research79',date:'20261110',
  token,receipts:[entry]}).ok,true);
}
const savedRows=research.getLastRow();
assert.equal(post({action:'archive_write',kind:'research79',date:'20261110',
 token,receipts:[largeReceipts[2]]}).ok,false,'an append must keep the day readable by Render');
assert.equal(research.getLastRow(),savedRows,'an oversized reply must fail before adding rows');
assert.deepEqual(post({action:'archive_read',kind:'research79',date:'20261110',token})
 .receipts,largeReceipts.slice(0,2));
now='2026-11-11T00:44:59Z';
const delayedBatch=[1,2].map(race=>({
 snapshot:{...receipt.snapshot,date:'2026-11-11',race,lockedAt:'2026-11-11T00:40:00Z',
  scheduledOffAt:race===1?'2026-11-11T00:45:00Z':'2026-11-11T00:50:00Z'},
 signature:'d'.repeat(64)
}));
const delayedWrite={...firstWrite,date:'2026-11-11'};
afterFlush=()=>{now='2026-11-11T00:45:00Z';};
assert.equal(post({...delayedWrite,receipts:delayedBatch}).code,'archive_deadline_passed');
const delayedRead={...delayedWrite,action:'archive_read'};
assert.deepEqual(post(delayedRead).receipts,[delayedBatch[1]],
 'a first flush crossing one cutoff keeps that race unconfirmed and retains later races');
const delayedRows=prestart.getLastRow();
assert.equal(post({...delayedWrite,receipts:[delayedBatch[0]]}).code,'archive_deadline_passed');
assert.equal(prestart.getLastRow(),delayedRows,'the unconfirmed coordinate still prevents duplicates');
assert.equal(prestart.getRange(delayedRows,4,1,1).getValues()[0][0],
 '2026-11-11T00:45:00.000Z','confirmed time must follow the first flush');
assert.deepEqual(post({...delayedWrite,receipts:[delayedBatch[1]]}).receipts,[delayedBatch[1]]);

db.delete('KEIBA_MAIL_DAY_20261108');
now='2026-11-08T00:44:00Z';
ctx.syncKeibaMail();
const late=JSON.parse(db.get('KEIBA_MAIL_DAY_20261108'));
assert.equal(Object.keys(late.records).length,0,'never newly publish after cutoff');

 // Trigger-only mail-reference receipts: separate stages, no change to old archive.
now='2026-11-08T00:29:00Z';
calendarCache.clear();
calendarMessages=[indexedMail];stageMiniMessages=[miniPaddockOnly];stageHotMessages=[hotFull];
assert.equal(db.has('ARC_REFERENCE_ARCHIVE_ENABLED'),false);
assert.equal(post({action:'archive_read',kind:'referencePreday',date:'2026-11-08',token}).receipts.length,0);
const priorPrestart=prestart.getLastRow(),priorResearch=research.getLastRow();
ctx.enableArcReferenceArchive();
const localSigningKey=db.get('ARC_REFERENCE_ARCHIVE_KEY');
ctx.enableArcReferenceArchive();
assert.equal(db.get('ARC_REFERENCE_ARCHIVE_KEY'),localSigningKey);
assert.equal(db.get('KEIBA_BRIDGE_TOKEN'),token);
assert.equal(triggerCount,1,'reuse exactly the existing polling trigger');
ctx.syncKeibaMail();
const refRead={action:'archive_read',date:'2026-11-08',token};
const initialPreday=post({...refRead,kind:'referencePreday'});
const initialFinal=post({...refRead,kind:'referenceFinal'});
assert.equal(initialPreday.receipts.length,12);
assert.equal(initialFinal.receipts.length,1);
const firstReference=initialPreday.receipts.find(r=>r.snapshot.race===1);
assert.deepEqual(firstReference.snapshot.formation,
 {first:[2,4],second:[2,4,5,1,3,6],third:[2,4,5,1,3,6],points:40});
assert.equal(firstReference.snapshot.index.horses.length,6);
assert.deepEqual(firstReference.snapshot.adaptive,
 {version:'arc-mail-adaptive-v1',formation:{first:[2],second:[2,4,5,6,3,1],third:[2,4,5,6,3,1],points:20}});
assert.equal(initialFinal.receipts[0].snapshot.adaptive.formation.first.length,3);
assert.equal(initialFinal.receipts[0].snapshot.adaptive.formation.points,36);
assert.equal(firstReference.snapshot.sourceKind,'jrdb-preday-reference-locked');
assert.equal(initialFinal.receipts[0].snapshot.formation.points,40);
assert.equal(initialFinal.receipts[0].snapshot.index.horses.length,6);
assert.deepEqual(initialFinal.receipts[0].snapshot.paddock,[3,4,5]);
assert.equal(initialFinal.receipts[0].snapshot.sourceKind,'jrdb-final-reference-locked');
for(const forbidden of ['架空騎手','99.9','繰り返し','パドック点','1.7',token,localSigningKey])
 assert.ok(!JSON.stringify([initialPreday,initialFinal]).includes(forbidden));
assert.equal(prestart.getLastRow(),priorPrestart);
assert.equal(research.getLastRow(),priorResearch);
assert.equal(post({...refRead,kind:'referencePreday',action:'archive_write',receipts:[firstReference]}).ok,false);
assert.equal(post({...refRead,kind:'referenceFinal',token:'wrong'}).ok,false);
// A valid retry with changed reference content must retain the first snapshot.
const firstFinalTab=archiveBook.getSheetByName('直前参考固定');
const firstPreTab=archiveBook.getSheetByName('前情参考固定');
calendarCache.clear();
now='2026-11-08T00:29:30Z';
ctx.syncKeibaMail();
assert.equal(firstFinalTab.getLastRow(),2);
assert.equal(firstPreTab.getLastRow(),13);
assert.deepEqual(post({...refRead,kind:'referencePreday'}),initialPreday);
assert.deepEqual(post({...refRead,kind:'referenceFinal'}),initialFinal);
// Tampering with payload AND spreadsheet digest still cannot forge HMAC.
const orig=firstPreTab.getRange(2,1,1,7).getValues()[0];
const tampered=JSON.parse(orig[6]);tampered.snapshot.formation.points+=1;
const forged=JSON.stringify(tampered);
firstPreTab.getRange(2,6,1,2).setValues([[ctx.arcArchiveStoredDigest_(orig[3],ctx.arcArchiveDigest_(forged)),forged]]);
assert.equal(post({...refRead,kind:'referencePreday'}).ok,false);
firstPreTab.getRange(2,1,1,7).setValues([orig]);
assert.deepEqual(post({...refRead,kind:'referencePreday'}),initialPreday);
// No fabricated HOT index; mini-only captures near off and only prestart.
const justMini={mini:[miniShort],hot:[]};
assert.equal(ctx.keibaReferenceFinalRows_('2026-11-08',new Date('2026-11-08T00:30:00Z'),justMini).length,0);
const close=ctx.keibaReferenceFinalRows_('2026-11-08',new Date('2026-11-08T00:42:00Z'),justMini);
assert.equal(close.length,1);
const miniReceipt=ctx.keibaReferenceReceipt_('referenceFinal','2026-11-08',close[0],new Date('2026-11-08T00:42:00Z'));
assert.equal(miniReceipt.snapshot.index,undefined);
assert.equal(miniReceipt.snapshot.adaptive,undefined);
assert.equal(miniReceipt.snapshot.field,null);
now='2026-11-08T00:45:00Z';
assert.equal(ctx.keibaReferenceReceipt_('referenceFinal','2026-11-08',close[0],new Date(now)),null);
assert.equal(ctx.keibaReferenceFinalRows_('2026-11-08',new Date(now),justMini).length,0);
assert.equal(firstFinalTab.getLastRow(),2);
console.log('Independent preday/final reference capture and immutable archive PASS');
console.log('Gmail bridge synthetic mail parser, secret gate and cutoff PASS');

 // Synthetic result data only. No actual JRDB email in this repository.
 const testTrack=firstReference.snapshot.track,testClock=ctx.keibaClock_(new Date(firstReference.snapshot.scheduledOffAt));
 const resultSubject='[jrdb-news.999] 【成績】 2026年 11月 8日（日） 3回'+testTrack+' 2日目';
 const resultBody=['2026年11月8日（日） 3回'+testTrack+'2日目 '+testClock+'発走','１Ｒ テスト',
 'IDM本 着 枠 馬 馬名 性齢 斤量 騎手 タイム 着差 IDM 人',
 ' ◎◎  1 |1| 2 架空一',' ○○  2 |2| 4 架空二',' △△  3 |3| 5 架空三',
 '*****≪ 払戻情報 ≫*****','３連単: 2-4-5  12,340円'].join('\n');
 const resultDate=new Date('2026-11-08T07:50:00Z');
 const meta=ctx.arcResultSubject_(resultSubject);
 assert.equal(meta.track,testTrack);
 assert.equal(ctx.arcResultMailRows_(resultBody,meta,resultDate.valueOf()).length,1);
 for(const invalid of [resultBody.replace('2-4-5','2-5-4'),
   resultBody.replace('12,340円','invalid'),
   resultBody.replace('*****≪ 払戻情報 ≫*****','取消\n*****≪ 払戻情報 ≫*****'),
   resultBody+'\n３連単: 2-5-4  1,200円',
   resultBody+'\n'+resultBody])
  assert.equal(ctx.arcResultMailRows_(invalid,meta,resultDate.valueOf()).length,0);
 now='2026-11-08T08:00:00Z';
 const resultRequest={action:'mail_result_review',date:'2026-11-08',token};
 assert.equal(post(resultRequest).code,'disabled');assert.equal(resultSearches,0);
 const readinessRequest={action:'allocation_readiness',token};
 const propsBefore=JSON.stringify([...db]),searchBefore=resultSearches,booksBefore=books.size;
 const disabledReady=post(readinessRequest);
 const checkStamp=db.get('KEIBA_MAIL_LAST_CHECK');
 assert.match(checkStamp,/^2026-11-08 (?:09|1[0-6]):[0-5]\d$/);
 assert.deepEqual(disabledReady,{ok:true,schema:'arc-allocation-readiness-v1',
  allocationVersion:'arc-same-budget-allocation-1',resultMailEnabled:false,mailLastCheck:checkStamp,gmailReads:0,archiveReads:0,writes:0});
 db.set('KEIBA_MAIL_LAST_CHECK','');assert.equal(post(readinessRequest).mailLastCheck,null);
 db.set('KEIBA_MAIL_LAST_CHECK','unexpected private value');assert.equal(post(readinessRequest).mailLastCheck,null);
 db.set('KEIBA_MAIL_LAST_CHECK',checkStamp);
 assert.equal(post({...readinessRequest,token:'wrong'}).ok,false);
 assert.equal(post({...readinessRequest,date:'2026-11-08'}).ok,false);
 assert.equal(resultSearches,searchBefore);
 assert.equal(JSON.stringify([...db]),propsBefore);
 assert.equal(books.size,booksBefore);
 ctx.enableArcResultMailReview();
 assert.deepEqual(post(readinessRequest),{...disabledReady,resultMailEnabled:true});
 assert.equal(resultSearches,searchBefore);
 resultMessages=[{getFrom:()=> 'JRDB <jrdb@jrdb.com>',getSubject:()=>resultSubject,
  getPlainBody:()=>resultBody,getDate:()=>resultDate}];
 const resultProjection=post(resultRequest);
 assert.equal(resultProjection.ok,true);
 assert.equal(resultProjection.source,'jrdb_result_mail');
 const projectedRace=resultProjection.races.find(r=>r.track===testTrack&&r.race===1);
 assert.equal(projectedRace.preday.candidateHit,true);
 assert.equal(projectedRace.preday.candidateReturnedYen,12340);
 assert.equal(projectedRace.preday.coverageReason,'hit');
 // The classification is a finite derived label; no finish order is exported.
 const plan={first:[1],second:[2],third:[2,3],points:1};
 const off=1000,locked=999;
 for(const [order,reason] of [[[1,2,3],'hit'],[[1,2,4],'candidate_missing'],
   [[2,1,3],'winner_missing'],[[1,3,2],'order_missing']]){
   const projection=ctx.arcResultPlan_(plan,{order,off,received:2000,amount:12340},off,locked);
   assert.equal(projection.coverageReason,reason);
   assert.equal('order' in projection,false);
 }
 assert.equal(ctx.arcResultPlan_(plan,{order:[1,2,3],off,received:2000,amount:12340},off,off).coverageReason,null);
 // The horse in the second slot cannot appear in any valid ticket.
 const impossible={first:[1],second:[1,2],third:[3],points:1};
 assert.equal(ctx.arcResultPlan_(impossible,{order:[1,2,3],off,received:2000,amount:12340},off,locked).coverageReason,'hit');

 assert.deepEqual(Object.keys(projectedRace.preday).sort(),['adaptive','allocationStudy','candidateHit','candidateReturnedYen','coverageReason','points','status']);
 const allocationTickets=[[1,2,3],[1,3,2],[2,1,3],[2,3,1]],rank=new Map([[1,100],[2,80],[3,60]]);
 for(const cap of [2,3]){
  for(const subset of [allocationTickets,allocationTickets.slice(0,3)]){
   const allocations=ctx.arcAllocationUnits_(subset,rank,cap);
   assert.equal(allocations.reduce((n,v)=>n+v.units,0),subset.length);
   assert.ok(allocations.every(v=>v.units>=0&&v.units<=cap));
  }
 }
 const rankIndex={method:'preday-rating-midrank-percentile-v1',horses:[{number:1,index:100},{number:2,index:80},{number:3,index:60}]};
 for(const [order,expected] of [[[1,2,3],[24680,37020]],[[1,3,2],[24680,12340]],[[2,1,3],[0,0]],[[4,5,6],[0,0]]]){
  const study=ctx.arcAllocationStudy_(allocationTickets,rankIndex,{order,amount:12340});
  assert.equal(study.status,'compared');
  assert.deepEqual([study.cap200.candidateReturnedYen,study.cap300.candidateReturnedYen],expected);
  assert.ok(!JSON.stringify(study).includes('ticket'));
 }
 const tied={...rankIndex,horses:rankIndex.horses.map(h=>({...h,index:100}))};
 assert.equal(ctx.arcAllocationStudy_(allocationTickets,tied,{order:[1,2,3],amount:12340}).status,'rank_tie');
 assert.equal(ctx.arcAllocationStudy_(allocationTickets,null,{order:[1,2,3],amount:12340}).status,'missing_index');
 assert.equal(firstPreTab.getLastRow(),13);assert.equal(firstFinalTab.getLastRow(),2);
 const raw=JSON.stringify(resultProjection);
 for(const forbidden of ['架空一','3連単','2-4-5','formation','signature',token])
  assert.ok(!raw.includes(forbidden));
 // Updated or conflicting whole-venue result mail is held, not silently trusted.
 resultMessages.push({...resultMessages[0],getPlainBody:()=>resultBody.replace('12,340円','12,350円')});
 const conflicting=post(resultRequest).races.find(r=>r.race===1&&r.track===testTrack);
 assert.equal(conflicting.preday.candidateHit,null);
 ctx.disableArcResultMailReview();assert.equal(post(resultRequest).code,'disabled');
 console.log('Owner-local opt-in result mail comparison, privacy and conservative holds PASS');
