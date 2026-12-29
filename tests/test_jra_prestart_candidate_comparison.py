"""Pure and handler-level regression for JRA/JRDB candidate comparison; no live requests."""
from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which("node"), "Node required for browser candidate comparison")
class JraPrestartCandidateComparisonTests(unittest.TestCase):
    def test_candidate_fields_and_stale_async_responses(self):
        src = (Path(__file__).resolve().parents[1] / "scripts" /
               "owner_auto_forecast_ui.py").read_text(encoding="utf-8")
        code = src[src.index("function resetResolvedJraCard(){"):
                   src.index("// A JRA public-result page is a CANDIDATE")]
        js = r"""
const assert=require('node:assert/strict');
let jraCardSelectionRevision=0,latestDisplayedDay='20990101',latestDisplayedReport=null;
const nodes=new Map(),$=id=>{if(!nodes.has(id))nodes.set(id,{value:'',textContent:'',disabled:false});return nodes.get(id);};
const date='2099-01-01',track='東京',race=1;
const url='https://www.jra.go.jp/JRADB/accessD.html?CNAME=sw01dde0105209901010120990101/ab';
const current={track,race,postTime:'12:00',horseCount:4,runners:[1,2,3,4].map(number=>({number}))};
const ctx={track,race,distance_m:1600,surface:'芝',going:'良',goingAvailable:true,conditionSnapshotPresent:true};
const info={version:'owner-jra-prestart-card-candidate-1',date,track,race,
 officialHostAllowlisted:true,visibleRaceHeaderMatched:true,pageContentsParsed:true,researchOnly:true,
 independentSourceAuthenticated:false,officialStartersVerified:false,officialScratchesVerified:false,
 officialGoingVerified:false,officialPostTimeVerified:false,formalTenFactorReady:false,bettingReady:false,
 changesExistingReceipts:false,changesExistingTickets:false,newJrdbProviderRequests:0,
 postTimeCandidate:'12:00',distanceMCandidate:1600,courseSurfaceCandidate:'芝',
 goingCandidate:'良',goingCandidatePresent:true,horseNumbersCandidate:[1,2,3,4],cancellationCueCandidate:null};
const source=(r=current,c=[ctx])=>({races:[r],raceContext:{races:c,conditionProviderFetchStatus:'received'}});
latestDisplayedReport=source();
$('autoDay').value=date;$('autoRacePick').value='東京|1';$('autoOfficialCardUrl').value=url;
let requests=[],resolve;
const fetch=(u)=>{requests.push(u);return new Promise(r=>{resolve=r});};
const respond=(body=info)=>resolve({ok:true,json:async()=>body});
""" + code + r"""
const original=JSON.stringify({info,current,ctx});
const compare=(i=info,r=current,c=ctx,f='received')=>classifyJraPrestartCandidates(i,r,c,f);
assert.deepEqual(compare(),{post:'matched',distance:'matched',surface:'matched',going:'matched',numbers:'matched',cancellation:'held'});
assert.equal(compare(info,{...current,runners:[1,1,3,4].map(number=>({number}))}).numbers,'held');
assert.equal(compare(info,{...current,runners:[{number:1},,{number:3},{number:4}]}).numbers,'held');
assert.equal(compare(info,{...current,horseCount:5}).numbers,'held');
assert.equal(compare(info,{...current,runners:[1,2,3,5].map(number=>({number}))}).numbers,'different');
assert.equal(compare({...info,horseNumbersCandidate:null}).numbers,'held');
assert.equal(compare({...info,horseNumbersCandidate:[1,1,3,4]}).numbers,'held');
assert.equal(compare({...info,horseNumbersCandidate:[1,,3,4]}).numbers,'held');
assert.equal(compare(info,{...current,postTime:null}).post,'held');
assert.equal(compare(info,{...current,postTime:'12:05'}).post,'different');
assert.equal(compare(info,current,{...ctx,distance_m:null}).distance,'held');
assert.equal(compare(info,current,{...ctx,distance_m:1800}).distance,'different');
assert.equal(compare(info,current,{...ctx,surface:'ダート'}).surface,'different');
assert.equal(compare(info,current,{...ctx,surface:'ダート'}).going,'held');
assert.equal(compare(info,current,ctx,'unavailable').going,'held');
assert.equal(compare(info,current,{...ctx,goingAvailable:false}).going,'held');
assert.equal(compare(info,current,{...ctx,going:'重'}).going,'different');
assert.equal(compare(info,current,null).distance,'held');
assert.equal(compare({...info,cancellationCueCandidate:true}).cancellation,'cue');
assert.match(jraPrestartClassificationText(compare()),/取消の有無は未確認/);
assert.equal(JSON.stringify({info,current,ctx}),original);

(async()=>{
 const status=$('autoOfficialCardStatus');
 let p=$('autoOfficialCardCheck').onclick();respond();await p;
 assert.match(status.textContent,/馬番候補は一致/);
 assert.match(status.textContent,/正式な出走馬.*未照合/);
 assert.equal(requests.length,1);
 // An invalid local roster must never claim a match.
 latestDisplayedReport=source({...current,runners:[1,1,3,4].map(number=>({number}))});
 p=$('autoOfficialCardCheck').onclick();respond();await p;
 assert.match(status.textContent,/馬番候補は未確認（照合保留）/);
 // Duplicate course context is held, not resolved by taking the first row.
 latestDisplayedReport=source(current,[ctx,{...ctx,distance_m:1800}]);
 p=$('autoOfficialCardCheck').onclick();respond();await p;
 assert.match(status.textContent,/距離候補は未確認/);
 assert.match(status.textContent,/馬場状態候補は未確認/);
 // A new report (same date and race) invalidates the old request.
 latestDisplayedReport=source();
 p=$('autoOfficialCardCheck').onclick();
 latestDisplayedReport=source({...current,postTime:'12:05'});
 status.textContent='新しい資料';
 respond();await p;assert.equal(status.textContent,'新しい資料');
 // Switching away and back invalidates the old selection even if keys coincide.
 p=$('autoOfficialCardCheck').onclick();
 resetResolvedJraCard();status.textContent='選択変更';
 respond();await p;assert.equal(status.textContent,'選択変更');
 // URL edit while fetching cannot overwrite the current status.
 p=$('autoOfficialCardCheck').onclick();
 $('autoOfficialCardUrl').value=url+'1';$('autoOfficialCardUrl').oninput();
 respond();await p;assert.match(status.textContent,/URLを変更しました.*未確認/);
 $('autoOfficialCardUrl').value=url;
 latestDisplayedReport=source();
 p=$('autoOfficialCardDiscover').onclick();
 const prior=requests.length;
 resetResolvedJraCard();
 respond({});await p;
 assert.equal(requests.length,prior); // no follow-up fetch on stale selection
 assert.match($('autoOfficialCardLinkStatus').textContent,/未検索/);
 assert.ok(requests.every(u=>u.startsWith('/api/jra/')));
 assert.equal($('autoOfficialCardCheck').disabled,false);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        subprocess.run(["node", "-e", js], check=True, text=True, capture_output=True)
