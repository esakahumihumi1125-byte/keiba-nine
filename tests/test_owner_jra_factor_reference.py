"""Synthetic source page plus signed research receipt comparison; no live reads."""
import json
import shutil
import subprocess
import unittest

from jra_official_result_probe import parse_public_result_candidate
from owner_100yen_review_ui import HTML, JS
from test_jra_official_result_probe import source, URL, DAY
from test_owner_factor_outcomes import originals, results, AFTER, DAY as RESEARCH_DAY, SECRET
from owner_factor_outcome_review import issue_factor_outcomes


class JraResearchRosterTests(unittest.TestCase):
    def test_optional_strict_finisher_set_projection(self):
        regular = (source().replace("<tr><td>3</td><td>5</td></tr>",
                                    "<tr><td>4</td><td>5</td></tr>")
                   .replace("<tr><th>3連複</th><td>5-7-8</td><td>5,510円</td><td>24番人気</td></tr>", "")
                   .replace("<tr><th>3連単</th><td>7-8-5</td><td>48,920円</td><td>158番人気</td></tr>", ""))
        report = parse_public_result_candidate(regular, URL, DAY, "京都", 8)
        self.assertEqual(report["researchRosterCandidate"], {"runnerCount": 4, "horseNumberMask": 210})
        self.assertFalse(report["officialJraVerified"])
        self.assertFalse(report["sourceAuthenticityAttested"])
        self.assertFalse(report["settlementReady"])
        # Earlier podium/payout logic remains intact even when the whole
        # finisher table is unsuitable for this separate diagnostic.
        for page in (regular.replace("<tr><td>4</td><td>5</td></tr>", ""),
                     regular.replace("<tr><td>4</td><td>5</td></tr>", "<tr><td>5</td><td>5</td></tr>"),
                     regular.replace("<tr><td>4</td><td>5</td></tr>", "<tr><td>4</td><td>7</td></tr>"),
                     regular.replace("<tr><td>4</td><td>5</td></tr>", "<tr><td>中止</td><td>5</td></tr>"),
                     regular.replace("</table>", "<tr><td>4</td><td>6</td></tr></table>", 1)):
            with self.subTest(page=page):
                candidate = parse_public_result_candidate(page, URL, DAY, "京都", 8)
                self.assertEqual(candidate["trifectaCandidates"], report["trifectaCandidates"])
                self.assertIsNone(candidate["researchRosterCandidate"])
        self.assertIsNone(parse_public_result_candidate(source(), URL, DAY, "京都", 8)["researchRosterCandidate"])


@unittest.skipUnless(shutil.which("node"), "Node required for browser comparison")
class JraFactorReferenceTests(unittest.TestCase):
    def test_same_roster_grade_counts_not_official_attestation(self):
        locks = originals()
        outcomes = issue_factor_outcomes(locks, results(), SECRET, RESEARCH_DAY,
                                         now=AFTER, source_read_count=1)["receipts"]
        validator = JS[JS.index("const FACTOR_PRESTART_KEY="):JS.index("function totalsForFactorOutcomes(")]
        time = JS[JS.index("function factorCalibrationTime("):JS.index("function factorCalibrationCases(")]
        compare = JS[JS.index("function factorJraRosterMatches("):JS.index("function renderFactorJraReference(")]
        harness = r"""
const assert=require('node:assert/strict'),data=JSON.parse(require('fs').readFileSync(0,'utf8'));
const storage=new Map();
const localStorage={getItem:k=>storage.get(k)||null,setItem:()=>{throw Error('write not allowed')}};
const fetch=()=>{throw Error('new read not allowed')};
""" + validator + time + compare + r"""
storage.set(FACTOR_PRESTART_KEY,JSON.stringify(data.locks));
storage.set(FACTOR_OUTCOME_KEY,JSON.stringify(data.outcomes));
const pre=factorPrestartIndex(),out=new Map(factorOutcomeHistory(pre).rows.map(r=>[factorIdentity(r.snapshot),r]));
const now=Date.parse('2099-01-01T18:00:00+09:00'),report={date:'2099-01-01',track:'東京',race:1,
 displayedPostTime:'12:00',podiumShape:'single_third_place',trifectaCandidates:[{ticket:[4,1,3],payoutYen:100}],
 researchRosterCandidate:{runnerCount:4,horseNumberMask:15}};
const before=JSON.stringify([...storage]);
const c=factorJraComparison(report,pre,out,now);
assert.equal(c.kind,'matched');
assert.deepEqual(c.matched,[0,1,2,3,7,8]);assert.deepEqual(c.unassessed,[4,5,6,9]);
assert.equal(c.different.length,0);
const reversed=factorJraComparison({...report,trifectaCandidates:[{ticket:[1,4,3],payoutYen:100}]},pre,out,now);
assert.equal(reversed.kind,'different');assert(reversed.different.includes(0));
assert.match(factorJraComparisonText(reversed),/差異.*調教/);
// Grade-band agreement is not equating the unassessed factors or actual whole result.
for(const r of [{...report,researchRosterCandidate:undefined},
 {...report,researchRosterCandidate:{runnerCount:4,horseNumberMask:23}},
 {...report,podiumShape:'third_place_dead_heat'},
 {...report,displayedPostTime:'12:01'}, {...report,displayedPostTime:null},
 {...report,race:2}]){
 assert.equal(factorJraComparison(r,pre,out,now).kind,'hold');
}
assert.equal(factorJraComparison(report,pre,new Map(),now).kind,'hold');
assert.equal(factorJraComparison(report,pre,out,Date.parse('2099-01-01T12:00:00+09:00')).kind,'hold');
assert.equal(JSON.stringify([...storage]),before);
"""
        result = subprocess.run(["node", "-e", harness],
                                input=json.dumps(dict(locks=locks, outcomes=outcomes), ensure_ascii=False),
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('id="integratedJraFactorDetails"', HTML)
        self.assertNotIn("localStorage.setItem", compare)
        self.assertNotIn("fetch(", compare)
        self.assertNotIn("officialJraVerified=true", compare)
