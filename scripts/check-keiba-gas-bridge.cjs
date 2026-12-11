'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync('integrations/google_apps_script/Code.gs','utf8');
let now='2026-11-08T00:30:00Z',triggerCount=0;
class TestDate extends Date {
 constructor(...args){super(...(args.length?args:[now]));}
 static now(){return Date.parse(now);}
}
const db=new Map(),books=new Map(),props={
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
let lockHeld=false;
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
  DigestAlgorithm:{SHA_256:'sha256'},Charset:{UTF_8:'utf8'},
  computeDigest:(_algorithm,text)=>Array.from(require('node:crypto').createHash('sha256').update(text).digest())
 },
 PropertiesService:{getScriptProperties:()=>props},
 GmailApp:{search:q=>
  [{getMessages:()=>q.includes('jrdb-minig2')?[mini]:[hot]}]},
 ScriptApp:{
  getProjectTriggers:()=>triggerCount?[{getHandlerFunction:()=> 'syncKeibaMail'}]:[],
  newTrigger:fn=>({timeBased:()=>({everyMinutes:n=>({create:()=>{assert.equal(fn,'syncKeibaMail');assert.equal(n,1);triggerCount++;}})})})
 },
 LockService:{getScriptLock:()=>({
  tryLock:()=>{if(lockHeld)return false;lockHeld=true;return true},
  releaseLock:()=>{assert.equal(lockHeld,true);lockHeld=false},
 })},
 SpreadsheetApp:{
  flush:()=>{},
  create:name=>{assert.equal(lockHeld,true);const id='sheet-'+(books.size+1),sheets=new Map();const book={
   getId:()=>id,getSheetByName:n=>sheets.get(n)||null,
   getSpreadsheetTimeZone:()=> 'Asia/Tokyo',
   insertSheet:n=>{const rows=[];const sheet={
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
const receipt={snapshot:{date:'2026-11-08',track:'福島',race:1,
 capturedAt:'2026-11-08T00:29:00.000Z',scheduledOffAt:'2026-11-08T00:45:00.000Z'},
 signature:'a'.repeat(64)};
for(const [kind,date] of [['prestart','2026-11-08'],['research79','20261108']]){
 assert.deepEqual(post({action:'archive_read',kind,date,token}).receipts,[]);
 assert.equal(books.size,0,'reading an uninitialized archive never creates it');
}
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
const next={snapshot:{...receipt.snapshot,race:2,
 scheduledOffAt:'2026-11-08T01:15:00.000Z'},signature:'d'.repeat(64)};
const lateNew={...receipt,snapshot:{...receipt.snapshot,race:3}};
now='2026-11-08T00:46:00Z';
assert.equal(post({action:'archive_write',kind:'prestart',date:'2026-11-08',
 token,receipts:[next,lateNew]}).ok,false,'a started unrecorded race rejects the batch');
assert.deepEqual(post({action:'archive_read',kind:'prestart',date:'2026-11-08',token})
 .receipts,[receipt],'failed batch leaves the original intact');
assert.deepEqual(post({action:'archive_write',kind:'prestart',date:'2026-11-08',
 token,receipts:[changed,next]}).receipts,[receipt,next],
 'a previously saved race cannot block a later race');
now='2026-11-08T00:30:00Z';
const researchReceipt={snapshot:{date:'20261108',track:'福島',race:1,
 capturedAt:'2026-11-08T00:29:00.000Z',scheduledOffAt:'2026-11-08T00:45:00.000Z'},
 signature:'c'.repeat(64)};
assert.equal(post({action:'archive_write',kind:'research79',date:'20261108',
 token,receipts:[researchReceipt]}).receipts.length,1,
 'research79 compact day must use its separate archive sheet');
assert.equal(post({action:'archive_read',kind:'research79',date:'20261108',token})
 .receipts.length,1);
const research=books.get(db.get('ARC_RACE_ARCHIVE_SPREADSHEET_ID')).getSheetByName('79点研究固定');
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
research.getRange(2,4,1,1).setValues([['2026-11-08T00:45:00.000Z']]);
assert.equal(post({action:'archive_read',kind:'research79',date:'20261108',token}).ok,false,
 'a timestamp at the start cannot pass as a prestart write');
assert.equal(post({action:'archive_read',kind:'research79',date:'2026-11-08',token}).ok,
 false,'research79 must not accept the prestart date representation');
assert.equal(post({action:'archive_read',kind:'prestart',date:'20261108',token}).ok,
 false,'prestart must not accept the research date representation');
assert.equal(post({action:'archive_read',kind:'prestart',date:'2026-02-30',token}).ok,
 false,'invalid calendar days must fail closed');
db.delete('KEIBA_MAIL_DAY_20261108');
now='2026-11-08T00:44:00Z';
ctx.syncKeibaMail();
const late=JSON.parse(db.get('KEIBA_MAIL_DAY_20261108'));
assert.equal(Object.keys(late.records).length,0,'never newly publish after cutoff');
console.log('Gmail bridge synthetic mail parser, secret gate and cutoff PASS');
