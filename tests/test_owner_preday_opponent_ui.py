"""Synthetic tests for opt-in local data on the normal owner forecast."""
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_preday_opponent_ui import JS_BLOCK
from owner_preday_forecast_ui import HTML, JS, CSS


class PredayOpponentUITests(unittest.TestCase):
    def test_real_route_attached(self):
        self.assertEqual(HTML.count('id="fpOpponentLocalPanel"'), 1)
        self.assertIn('20270101-opponent-folder', HTML)
        self.assertIn('syncOpponentLocal(day);', JS)
        self.assertIn('appendOpponentRaceReference(card,current.date,r,frameField,', JS)
        self.assertIn('appendOpponentRaceReference(body,day,row,frameField,', JS)
        self.assertIn('.arc-opponent-local', CSS)
        self.assertIn('fpOpponentFolderConnect', HTML)
        self.assertIn('fpOpponentFolderForget', HTML)
        for forbidden in ('fetch(', 'localStorage', 'sessionStorage', 'XMLHttpRequest', 'sendBeacon'):
            self.assertNotIn(forbidden, JS_BLOCK)

    @unittest.skipUnless(shutil.which("node"), "Node.js optional")
    def test_compare_validation_and_lifecycle(self):
        prefix = r"""
const assert=require('node:assert/strict');
const validDate=d=>typeof d==='string'&&/^20\d{2}-\d{2}-\d{2}$/.test(d);
const ids={};
function element(tag,text=''){return {tag,textContent:String(text),children:[],append(...v){this.children.push(...v)},replaceChildren(){this.children=[]}}}
const $=id=>ids[id]||(ids[id]=element(id));
const numberChip=n=>element('span',n);
const auditTable=(headers,rows)=>({headers,rows});
let day='2024-12-28';
function render(){syncOpponentLocal(day);}
"""
        code = r"""
const vals=[1,.75,.5,.25];
const runners=vals.map((v,i)=>({horse_number:i+1,baseline_research_value:v,candidate_research_value:[.25,.25,1,.75][i],
 baseline_rank_range:[i+1,i+1],candidate_rank_range:[[3,4],[3,4],[1,1],[2,2]][i]}));
const report={schema:'arc-owner-opponent-shadow-v1',target_date:day,coefficient:.5,lookback_days:365,minimum_history:2,minimum_corrected_history:2,
 prior_only:true,research_only:true,prestart_snapshot_verified:false,jra_official_verified:false,
 official_factor_weights_changed:false,official_forecast_saved:false,purchase_or_return_calculated:false,
 program_races:1,full_field_races:1,orphan_entry_races:0,races:[{race_key:'05240101',status:'research_full_field',
 declared_horses:4,full_field:true,evaluated_horses:4,score_changed_horses:4,runners}]};
const valid=()=>validateOpponentLocalReport(report,day);
const row={track:'東京',race:1};
(async()=>{
const old=JSON.stringify(report), projected=valid();
assert.equal(JSON.stringify(report),old);
assert.equal(projected.full,1);
assert(!JSON.stringify(projected).includes('research_value'));
let comp=opponentRaceComparison(projected,day,row,4,[1]);
assert.deepEqual(comp.definiteOutside,[3,4]);
assert.deepEqual(comp.possibleOutside,[2]);
assert.equal(opponentRaceComparison(projected,'2024-12-29',row,4,[1]),null);
assert.equal(opponentRaceComparison(projected,day,row,5,[1]),null);
assert.equal(opponentRaceComparison(projected,day,{track:'中山',race:1},4,[1]),null);
assert.equal(opponentRaceComparison(projected,day,row,4,[1,1]),null);
runners[1].horse_number=5;assert.equal(opponentRaceComparison(valid(),day,row,4,[1]),null);
runners[1].horse_number=1;assert.throws(valid);runners[1].horse_number=2;
runners[0].candidate_rank_range=[3,3];assert.throws(valid);runners[0].candidate_rank_range=[3,4];
assert.throws(()=>validateOpponentLocalReport(report,'2024-12-29'));
report.prestart_snapshot_verified=true;assert.throws(valid);report.prestart_snapshot_verified=false;
report.orphan_entry_races=1;assert.throws(valid);report.orphan_entry_races=0;
const file=$('fpOpponentLocalFile');
render();
const upload=()=>({size:old.length,text:async()=>old});
file.files=[upload()];await file.onchange();
assert.equal(opponentLocalReport.full,1);
const host=element('section');appendOpponentRaceReference(host,day,row,4,[1]);
assert.equal(host.children.length,1);
assert.equal(host.children[0].children[2].textContent.includes('3・4番'),true);
assert.equal(host.children[0].children[3].textContent.includes('2番'),true);
$('fpOpponentLocalClear').onclick();
assert.equal(opponentLocalReport,null);
file.files=[{size:600000,text:async()=>old}];await file.onchange();
assert.equal(opponentLocalReport,null);
let finish;
file.files=[{size:old.length,text:()=>new Promise(resolve=>{finish=resolve})}];
const pending=file.onchange();
day='2024-12-29';render();finish(old);await pending;
assert.equal(opponentLocalReport,null);
assert.equal(file.value,'');
// Automatically load only the exact name for the requested date.
let requests=[],folderDay='2024-12-28',permission='granted',exists=true,mtime=1,delayed=null;
const folder={kind:'directory',queryPermission:async o=>{assert.equal(o.mode,'read');return permission;},
 requestPermission:async o=>{assert.equal(o.mode,'read');return permission;},
 getFileHandle:async(name,options)=>{
  requests.push(name);assert.equal(options.create,false);
  if(!exists||name!=='ARC_RACE_OPPONENT_'+folderDay+'.json')throw Object.assign(Error('missing'),{name:'NotFoundError'});
  return {getFile:async()=>({size:old.length,lastModified:mtime,text:()=>delayed?delayed:Promise.resolve(old)})};
 }};
opponentFolder=folder;
day='2024-12-28';render();await new Promise(r=>setImmediate(r));
assert.equal(opponentLocalSource,'auto');assert.equal(opponentLocalReport.date,day);
assert.deepEqual(requests,['ARC_RACE_OPPONENT_2024-12-28.json']);
const cached=opponentLocalReport;await checkOpponentFolder(day);assert.equal(cached,opponentLocalReport);
exists=false;await checkOpponentFolder(day);assert.equal(opponentLocalReport,null);
assert.match(opponentFolderMessage,/JSON待ち/);
exists=true;await checkOpponentFolder(day);assert.equal(opponentLocalReport.full,1);
permission='prompt';await checkOpponentFolder(day);assert.equal(opponentLocalReport,null);
assert.match(opponentFolderMessage,/再許可/);
permission='granted';await checkOpponentFolder(day);
file.files=[upload()];await file.onchange();assert.equal(opponentLocalSource,'manual');
const count=requests.length;await checkOpponentFolder(day);assert.equal(requests.length,count);
$('fpOpponentLocalClear').onclick();await checkOpponentFolder(day);assert.equal(requests.length,count);
day='2024-12-29';render();await new Promise(r=>setImmediate(r));
assert.equal(opponentLocalReport,null);assert.equal(requests.at(-1),'ARC_RACE_OPPONENT_2024-12-29.json');
// A slow auto read cannot display a stale previous day.
day='2024-12-28';mtime++;let release;delayed=new Promise(resolve=>{release=resolve});render();
await new Promise(r=>setImmediate(r));day='2024-12-29';render();release(old);
await new Promise(r=>setImmediate(r));assert.equal(opponentLocalReport,null);
delayed=null;
// Test one-time chooser, remembered handle restoration, reconnect and explicit forgetting.
let stored=folder,storeOps=[];
opponentFolderStore=async(action,value)=>{storeOps.push(action);if(action==='get')return stored;if(action==='put')stored=value;if(action==='delete')stored=null;};
global.window={showDirectoryPicker:async opts=>{assert.equal(opts.mode,'read');return folder;},addEventListener(){},setInterval(){}};
opponentFolder=null;opponentFolderStarted=false;day='2024-12-28';render();
await new Promise(r=>setImmediate(r));
assert.equal(opponentFolder,folder);assert.equal(opponentLocalReport.full,1);
await $('fpOpponentFolderForget').onclick();
assert.equal(stored,null);assert.equal(opponentLocalReport,null);
assert.equal(opponentFolder,null);
await $('fpOpponentFolderConnect').onclick();await new Promise(r=>setImmediate(r));
assert.equal(stored,folder);assert.equal(opponentLocalReport.full,1);
assert.deepEqual(storeOps,['get','delete','put']);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        proc = subprocess.run(["node", "-e", prefix + JS_BLOCK + code],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
