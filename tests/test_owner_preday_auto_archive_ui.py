"""Offline synthetic checks, never real storage or provider requests."""
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_preday_forecast_ui import HTML, JS
from owner_preday_auto_archive_ui import JS_BLOCK, WATCH_JS


class AutoArchiveUITests(unittest.TestCase):
    def test_attachment_and_only_archive_required_request(self):
        self.assertEqual(HTML.count('id="fpAutoArchiveStatus"'),1)
        self.assertIn("await maybeAutoArchivePreday(day,data,seen);",JS)
        self.assertIn("autoArchiveEnabled=result?.autoArchiveEnabled===true",JS)
        self.assertIn("if(!autoArchiveEnabled&&hasDisplayForecast()&&current.races.length>=36)",JS)
        self.assertEqual(JS_BLOCK.count("fetch("),1)
        self.assertNotIn("/api/jrdb/",JS_BLOCK)
        self.assertNotIn("localStorage",JS_BLOCK)

    @unittest.skipUnless(shutil.which("node"),"Node.js optional")
    def test_auto_archive_eligibility_throttle_and_server_confirmation(self):
        prefix=r"""
const assert=require('node:assert/strict');
const day='2027-01-04',TRACKS=['東京','京都'];
let now=globalThis.Date.parse(day+'T10:00:00+09:00');
class FakeDate extends globalThis.Date{static now(){return now;}}
const Date=FakeDate;
const todayJst=()=>day;
const validDate=d=>typeof d==='string'&&/^20\d\d-\d\d-\d\d$/.test(d)&&Number.isFinite(Date.parse(d));
const node={hidden:true,textContent:''};
const $=()=>node;
let current,serverForecast,readOnly=false,shown=true,document={visibilityState:'visible'};
let knownConflicts=[];
const knownPredayConflicts=(day,forecast)=>knownConflicts;
const hasDisplayForecast=()=>shown;
const isNewYearClosed=()=>false;
const readOnlySelection=()=>readOnly;
let calls=[],failure=false,gate=null,result=null;
async function fetch(url,options){
 calls.push({url,options});if(gate)await gate;
 return {ok:!failure,json:async()=>result};
}
"""
        assertions=r"""
const archived={archiveEnabled:true,persistentStorageReady:true};
const make=(track,race,time,status='買い候補')=>({track,race,time,status});
const past=make('東京',1,'09:59'),future=make('東京',2,'12:00'),
 saved=make('東京',3,'13:00'),hold=make('京都',1,'13:00','見送り');
serverForecast=current={date:day,races:[past,future,saved,hold]};
const covered=new Set(['東京|3']);
const signed=(race)=>({signature:'a'.repeat(64),snapshot:{
 date:day,track:'東京',race,sourceKind:'prestart-locked',actualPurchase:false,
 scheduleVerified:false,predictionVerified:false,
 lockedAt:day+'T09:00:00+09:00',scheduledOffAt:day+'T12:00:00+09:00',
 trifectaTickets:[[1,2,3]],trioTickets:[]}});
result={schema:'keiba-nine-owner-server-receipt-v1',archiveEnabled:true,actualPurchase:false,
 officialScheduleVerified:false,available:true,archiveRecordCount:2,receipts:[signed(2),signed(3)]};
(async()=>{
 assert.deepEqual(autoArchivePlan(day,serverForecast,covered,now,day),['東京|2']);
 assert.deepEqual(autoArchivePlan('2026-12-31',serverForecast,covered,now,day),[]);
 await maybeAutoArchivePreday(day,archived,covered);assert.equal(calls.length,0);
 autoArchiveEnabled=true;
 await maybeAutoArchivePreday(day,{archiveEnabled:false,persistentStorageReady:false},covered);
 assert.equal(calls.length,0);assert.match(node.textContent,/保留/);
 document.visibilityState='hidden';await maybeAutoArchivePreday(day,archived,covered);
 assert.equal(calls.length,0);document.visibilityState='visible';
 readOnly=true;await maybeAutoArchivePreday(day,archived,covered);assert.equal(calls.length,0);readOnly=false;
 current={...serverForecast};await maybeAutoArchivePreday(day,archived,covered);assert.equal(calls.length,0);current=serverForecast;
 knownConflicts=[{key:'東京|2',label:'東京2R'}];
 await maybeAutoArchivePreday(day,archived,covered);assert.equal(calls.length,0);
 assert.match(node.textContent,/相違.*保留/);
 knownConflicts=[];
 let release;gate=new Promise(r=>release=r);
 const first=maybeAutoArchivePreday(day,archived,covered);
 await maybeAutoArchivePreday(day,archived,covered);assert.equal(calls.length,1);
 release();await first;gate=null;
 assert.deepEqual(JSON.parse(calls[0].options.body),{date:day,archiveRequired:true});
 assert.equal(calls[0].url,'/api/owner-freeze-preday');
 assert.match(node.textContent,/自動固定を確認 1\/1R/);
 await maybeAutoArchivePreday(day,archived,covered);assert.equal(calls.length,1);
 now+=300000;
 await maybeAutoArchivePreday(day,archived,new Set(['東京|2','東京|3']));
 assert.equal(calls.length,1);assert.match(node.textContent,/未固定買い候補はありません/);
 result={...result,archiveEnabled:false};
 await maybeAutoArchivePreday(day,archived,covered);
 assert.match(node.textContent,/未確認/);assert.equal(calls.length,2);
 failure=true;now+=300000;await maybeAutoArchivePreday(day,archived,covered);
 assert.match(node.textContent,/未確認/);assert.equal(calls.length,3);
 assert.throws(()=>autoArchiveResult({...result,archiveEnabled:true,receipts:[signed(2),signed(2)]},day));
 assert.equal(covered.size,1);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        subprocess.run(["node","-e",prefix+WATCH_JS+JS_BLOCK+assertions],check=True)
