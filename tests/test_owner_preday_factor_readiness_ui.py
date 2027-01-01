"""Synthetic-only tests of the coverage and score-range presentation."""
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_preday_factor_readiness_ui import JS_BLOCK
from owner_preday_forecast_ui import HTML, JS


class FactorReadinessTests(unittest.TestCase):
    def test_attachment_is_read_only(self):
        self.assertEqual(HTML.count('id="fpFactorReadiness"'), 1)
        self.assertIn('20270101-opponent-folder-factor-readiness', HTML)
        self.assertEqual(JS.count('paintFactorReadiness(day);'), 2)
        self.assertIn('appendFactorBounds(details,active,frameField);', JS)
        self.assertIn('appendFactorMaterials(details,info);', JS)
        for forbidden in ('fetch(', 'localStorage', 'sessionStorage', 'XMLHttpRequest', 'sendBeacon'):
            self.assertNotIn(forbidden, JS_BLOCK)

    @unittest.skipUnless(shutil.which("node"), "Node.js optional")
    def test_actual_score_gate_and_factor_ranges(self):
        # Reuse actual main-route validation and score matching helpers.
        weights = JS[JS.index('const SCORE_WEIGHTS='):JS.index('// The private 前情 percentile')]
        audit = JS[JS.index('const SCORE_AUDIT_WEIGHTS='):JS.index('const scoreAuditOpen=')]
        prefix = r"""
const assert=require('node:assert/strict');
const TRACKS=['中山','京都'];
const now=globalThis.Date.parse('2027-01-03T01:00:00Z');
let clock=now;
class DateFixture extends globalThis.Date { static now(){return clock;} }
const Date=DateFixture; const day='2027-01-03';
let markState='fresh',scoreReport=null,scoreChecked=now;
const markBeforeOff=(r,d)=>d===day&&r.time>'10:00';
const markRows=[
 {track:'中山',race:1,time:'12:00',field:4,referenceAvailable:true,preview:{}},
 {track:'中山',race:2,time:'12:30',field:5,referenceAvailable:true,preview:{}},
 {track:'京都',race:1,time:'09:50',field:4,referenceAvailable:true,preview:{}},
 {track:'京都',race:2,time:'13:30',field:4,referenceAvailable:false,preview:null}];
const usableMarkReport=d=>d===day?{races:markRows}:null;
const element=(tag,text='')=>({tag,textContent:String(text),children:[],append(...x){this.children.push(...x)},replaceChildren(...x){this.children=x}});
const ids={};const $=id=>ids[id]||(ids[id]=element(id));
const auditTable=(headers,rows)=>({headers,rows});
const numberChip=n=>element('span',n);
"""
        assertions = r"""
const race=(track,race,time,field,factors,maximum)=>({track,race,time,field,factors,maximum,
 horses:Array.from({length:field},(_,i)=>({number:i+1,points:i+5}))});
const pre= [race('中山',1,'12:00',4,['training','recent'],31.43),
 race('中山',2,'12:30',4,['training'],28.57),
 race('京都',1,'09:50',4,['training'],28.57)];
pre[0].materialCoverage={pedigree:4,draw_weight:2};
const doc={version:'owner-score-reference-1',policyVersion:SCORE_POLICY,date:day,
 researchOnly:true,formalScoreReady:false,officialJraVerified:false,actualPurchase:false,
 newProviderRequests:0,available:true,
 preday:{capturedAt:'2027-01-02T10:00:00Z',races:pre},
 daytime:{capturedAt:'2027-01-03T00:00:00Z',races:[race('中山',1,'12:00',4,['training','ground'],42.86)]}};
doc.daytime.races[0].materialCoverage={pedigree:0,draw_weight:4};
for(const bad of [null,{pedigree:5,draw_weight:0},{pedigree:true,draw_weight:0},{pedigree:0,draw_weight:0,extra:3}]){
 const invalid=JSON.parse(JSON.stringify(doc));invalid.preday.races[0].materialCoverage=bad;
 assert.throws(()=>validateScoreReference(invalid,day));
}
scoreReport=validateScoreReference(doc,day);
const original=JSON.stringify(scoreReport);
const check=()=>factorDayCoverage(day);
assert.equal(check().eligible,2);
assert.equal(check().matched,1);
assert.deepEqual(check().counts.training,{preday:1,daytime:1});
assert.deepEqual(check().counts.recent,{preday:1,daytime:0});
assert.deepEqual(check().counts.ground,{preday:0,daytime:1});
assert.deepEqual(check().counts.pedigree,{preday:0,daytime:0});
assert.deepEqual(check().materials.pedigree.preday,{races:1,complete:1,observed:4,field:4});
assert.deepEqual(check().materials.pedigree.daytime,{races:1,complete:0,observed:0,field:4});
paintFactorReadiness(day);
assert.match($('fpFactorReadinessSummary').textContent,/1Rに参考点/);
assert.deepEqual($('fpFactorReadinessBody').children[1].rows.find(r=>r[0]==='血統'),['血統','5.71','資料未対応','資料未対応']);
assert.deepEqual($('fpFactorReadinessBody').children[4].rows[0],['血統','1/1R・4/4頭','0/1R・0/4頭']);
assert.equal(JSON.stringify(scoreReport),original);
assert.equal(factorDayCoverage('2027-01-02').matched,0);
markState='stale';assert.equal(check().matched,0);assert.equal(check().eligible,0);
markState='fresh';scoreChecked=now-120000;assert.equal(check().matched,0);
scoreChecked=now;scoreReport=null;assert.equal(check().matched,0);
paintFactorReadiness(day);assert.match($('fpFactorReadinessSummary').textContent,/参考点待ち/);
assert.deepEqual(factorScoreBounds(20,44.76),{low:19.99,high:75.25});
assert.deepEqual(factorScoreBounds(0,0),{low:0,high:100});
assert.deepEqual(factorScoreBounds(31.43,31.43),{low:31.42,high:100});
assert.equal(factorScoreBounds(101,100),null);
const host=element('div');
appendFactorBounds(host,doc.daytime.races[0],4);
assert.equal(host.children[0].children[1].rows.length,4);
assert.match(host.children[0].children[0].textContent,/57.14点分/);
appendFactorMaterials(host,{preday:doc.preday.races[0],daytime:doc.daytime.races[0]});
assert.deepEqual(host.children[2].rows[0],['血統','4/4頭','0/4頭']);
"""
        result = subprocess.run(
            ["node", "-e", prefix + weights + audit + JS_BLOCK + assertions],
            capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
