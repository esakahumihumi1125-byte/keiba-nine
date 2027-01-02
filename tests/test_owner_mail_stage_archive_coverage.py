"""Read-only stage archive coverage: synthetic records, no provider access."""
from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which("node"), "Node needed for browser coverage test")
class MailStageArchiveCoverageTests(unittest.TestCase):
    def test_complete_stage_snapshot_and_partial_or_invalid_data(self):
        src = (Path(__file__).resolve().parents[1] / "scripts" /
               "owner_100yen_review_ui.py").read_text(encoding="utf-8")
        validation = src[src.index("const mailCoverageLabels="):src.index("function mailValue(")]
        coverage = src[src.index("function mailStageArchiveCoverage("):src.index("function paintMailReview(")]
        js = """
const assert=require('node:assert/strict');
const JRA_TRACKS=new Set(['中山','阪神']);
const mailStages=['preday','final'];
""" + validation + coverage + """
const savedPlan={points:30,status:'result_pending',candidateHit:null,candidateReturnedYen:null};
const hit={points:30,status:'candidate_compared',candidateHit:true,candidateReturnedYen:6000};
const miss={points:30,status:'candidate_compared',candidateHit:false,candidateReturnedYen:0};
const refund={...savedPlan,status:'refund_pending'};
const r={track:'阪神',race:1,preday:hit,final:{...hit,adaptive:miss}};
assert.equal(mailRaceMatches(r,'all'),true);
assert.equal(mailRaceMatches(r,'paired'),true);
assert.equal(mailRaceMatches(r,'miss'),true);
assert.equal(mailRaceMatches(r,'pending'),false);
assert.equal(mailRaceMatches(r,'missing'),false);
const partial={track:'阪神',race:2,preday:{...savedPlan,adaptive:refund},final:null};
assert.equal(mailRaceMatches(partial,'pending'),true);
assert.equal(mailRaceMatches(partial,'refund_pending'),true);
assert.equal(mailRaceMatches(partial,'result_pending'),true);
assert.equal(mailRaceMatches(partial,'missing'),true);
assert.equal(mailRaceMatches(partial,'miss'),false);
assert.equal(mailRaceMatches(partial,'paired'),false);

const row=(track,race,pre,fin)=>({track,race,preday:pre?savedPlan:null,final:fin?savedPlan:null});
const full=['中山','阪神'].flatMap(t=>Array.from({length:12},(_,i)=>row(t,i+1,true,t!=='中山'||i!==10)));
const saved={preday:24,final:23};
const original=JSON.stringify(full);
const coverage=mailStageArchiveCoverage(full,saved,true);
assert.equal(coverage.total,24);
assert.equal(coverage.both,23);
assert.equal(coverage.predayOnly,1);
assert.equal(coverage.finalOnly,0);
assert.deepEqual(coverage.byTrack.find(g=>g.track==='中山'),{track:'中山',both:11,predayOnly:[11],finalOnly:[]});
assert.equal(JSON.stringify(full),original);
assert.equal(mailStageArchiveCoverage(full,saved,false),null);
assert.equal(mailStageArchiveCoverage(full.slice(0,4),saved,true),null);
assert.equal(mailStageArchiveCoverage([...full,full[0]],{preday:25,final:24},true),null);
assert.equal(mailStageArchiveCoverage([row('中山',1,false,false)],{preday:0,final:0},true),null);
assert.equal(mailStageArchiveCoverage([row('中山',13,true,false)],{preday:1,final:0},true),null);
assert.equal(mailStageArchiveCoverage(full,{preday:23,final:23},true),null);
const mixed=mailStageArchiveCoverage([row('阪神',9,false,true),row('阪神',4,false,true),row('中山',2,true,false)],{preday:1,final:2},true);
assert.equal(mixed.both,0);
assert.deepEqual(mixed.byTrack.find(g=>g.track==='阪神').finalOnly,[4,9]);
assert.equal(mailStageArchiveCoverage([],{preday:0,final:0},true).total,0);
const node=()=>({textContent:'',children:[],append(...x){this.children.push(...x)},replaceChildren(...x){this.children=x},createTHead(){const n=node();this.append(n);return n},createTBody(){const n=node();this.append(n);return n},insertRow(){const n=node();this.append(n);return n},insertCell(){const n=node();this.append(n);return n}});
const status=node(),host=node(),$=id=>id.endsWith('Status')?status:host;
const el=(tag,text)=>{const n=node();n.textContent=text||'';return n;};
const document={createElement:()=>node()};
renderMailStageArchiveCoverage(full,saved,true);
assert.ok(status.textContent.includes('両段階 23/24R'));
assert.match(JSON.stringify(host.children),/11R/);
renderMailStageArchiveCoverage(full,saved,false);
assert.match(status.textContent,/判定しません/);
assert.equal(host.children.length,0);
renderMailStageArchiveCoverage([],{preday:0,final:0},true);
assert.match(status.textContent,/開催の有無/);
"""
        subprocess.run(["node", "-e", js], check=True, text=True, capture_output=True)

    def test_wiring_does_not_infer_missing_during_incomplete_fetch(self):
        src = (Path(__file__).resolve().parents[1] / "scripts" /
               "owner_100yen_review_ui.py").read_text(encoding="utf-8")
        self.assertEqual(src.count('id="arcMailArchiveCoverage"'), 1)
        self.assertIn("paintMailReview(rows,saved,'jra_result_page',!denied&&rows.length===total)", src)
        self.assertIn("paintMailReview(b.races,b.savedCounts,'jrdb_result_mail',true)", src)
        self.assertIn("renderMailStageArchiveCoverage(rows,saved,archiveComplete)", src)
        reset = src[src.index("function resetMailReference("):src.index("const mailCoverageLabels=")]
        self.assertIn("$('arcMailArchiveCoverageRows').replaceChildren()", reset)
