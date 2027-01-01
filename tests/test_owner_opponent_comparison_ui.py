"""Synthetic comparison test; local file only, no real runner data."""
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_opponent_comparison_ui import JS_BLOCK,attach_opponent_comparison

class OpponentComparisonUITests(unittest.TestCase):
    def test_attach_requires_unique_anchors(self):
        h='<p id="autoFactorCaptureStatus"'
        j="function render(input,day){latestDisplayedReport=body;latestDisplayedDay=day;latestDisplayedReport=null;latestDisplayedDay='';}"
        html,js=attach_opponent_comparison(h,j)
        self.assertIn('autoOpponentComparisonFile',html)
        self.assertIn('setupOpponentComparison();',js)
        self.assertIn('resetOpponentComparison();',js)
        with self.assertRaises(ValueError):attach_opponent_comparison(h+h,j)
        self.assertNotIn('fetch(',JS_BLOCK)
        self.assertNotIn('localStorage',JS_BLOCK)

    @unittest.skipUnless(shutil.which("node"),"Node.js optional")
    def test_comparison_and_holds(self):
        code=r"""
const assert=require('node:assert/strict');
const vals=[4,3,2,1];
const horses=vals.map((v,i)=>({number:i+1,score:null,overallRank:null,verifiedFactorCount:0,provisionalScoreReady:true,provisionalPoints33:v}));
const arc={raceCount:1,races:[{track:'東京',race:1,status:'provisional_draft',runners:horses.map(h=>({number:h.number}))}],
 tenFactorPreview:{overallPredictionReady:false,races:[{track:'東京',race:1,runnerCount:4,overallReady:false,fullTenFactorCount:0,horses}]}};
const runners=vals.map((v,i)=>({horse_number:i+1,baseline_research_value:v/4,candidate_research_value:(5-v)/4,
 baseline_rank_range:[i+1,i+1],candidate_rank_range:[4-i,4-i]}));
const report={schema:'arc-owner-opponent-shadow-v1',target_date:'2024-01-01',coefficient:.5,lookback_days:365,minimum_history:2,minimum_corrected_history:2,
 prior_only:true,research_only:true,prestart_snapshot_verified:false,jra_official_verified:false,
 official_factor_weights_changed:false,official_forecast_saved:false,purchase_or_return_calculated:false,
 program_races:1,full_field_races:1,orphan_entry_races:0,races:[{race_key:'05240101',status:'research_full_field',
 declared_horses:4,full_field:true,evaluated_horses:4,score_changed_horses:4,runners}]};
const compare=()=>compareOpponentShadow(report,arc,'20240101');
let result=compare();assert.equal(result.compared,1);assert.equal(result.rows[0].definiteOverlap,2);
assert.equal(result.rows[0].possibleOverlap,2);assert.equal(result.formalScoreReady,false);
assert.equal(result.horseIdentityVerified,false);
const before=JSON.stringify([arc,report]);compare();assert.equal(JSON.stringify([arc,report]),before);
arc.races[0].status='hold';assert.equal(compare().arcHold,1);arc.races[0].status='provisional_draft';
horses[3].provisionalScoreReady=false;assert.equal(compare().arcHold,1);horses[3].provisionalScoreReady=true;
horses[3].number=5;arc.races[0].runners[3].number=5;assert.equal(compare().rosterHold,1);
horses[3].number=4;arc.races[0].runners[3].number=4;
assert.throws(()=>compareOpponentShadow(report,arc,'20240102'));
runners[0].candidate_rank_range=[1,1];assert.throws(compare);runners[0].candidate_rank_range=[4,4];
report.official_forecast_saved=true;assert.throws(compare);report.official_forecast_saved=false;
runners[0].candidate_research_value=.25;runners[1].candidate_research_value=.25;
runners[0].candidate_rank_range=[3,4];runners[1].candidate_rank_range=[3,4];
result=compare();assert.equal(result.rows[0].definiteOverlap,1);assert.equal(result.rows[0].possibleOverlap,3);
"""
        out=subprocess.run(["node","-e",JS_BLOCK+"\n"+code],text=True,capture_output=True)
        self.assertEqual(out.returncode,0,out.stderr)

    def test_real_module_attached(self):
        from owner_auto_forecast_ui import HTML,JS
        self.assertEqual(HTML.count('id="autoOpponentComparisonPanel"'),1)
        self.assertEqual(JS.count('function compareOpponentShadow('),1)
        self.assertIn('latestDisplayedReport=body;latestDisplayedDay=day;setupOpponentComparison();',JS)

if __name__=="__main__":unittest.main()
