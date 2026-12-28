"""Synthetic trusted-source candidate and classification-only signed receipt."""
from copy import deepcopy
from datetime import datetime
import json
import shutil
import subprocess
import unittest

from owner_factor_observation_receipts import FactorCaptureError
from owner_factor_outcome_review import issue_factor_outcomes
from owner_jra_factor_reference import issue_jra_factor_reference, verify_jra_factor_reference
from owner_100yen_review_ui import HTML, JS
from test_owner_factor_outcomes import originals, results, SECRET, DAY, AFTER

DATE = "2099-01-01"
NOW = datetime.fromisoformat("2099-01-01T18:00:00+09:00")


def candidate(ticket=(4,1,3)):
    return dict(version="owner-jra-public-result-probe-1", date=DATE, track="東京", race=1,
                sourceReadCount=1, sourceHostAllowlisted=True, visibleRaceIdentityMatched=True,
                payoutLayoutParsed=True, podiumChecked=True, payoutMatchesDisplayedPodium=True,
                researchOnly=True, officialJraVerified=False, sourceAuthenticityAttested=False,
                finalityVerified=False, refundsVerified=False, settlementReady=False,
                actualPurchase=False, changesExistingReceipts=False, changesExistingRoi=False,
                podiumShape="single_third_place", displayedPostTime="12:00",
                researchRosterCandidate={"runnerCount":4,"horseNumberMask":15},
                trifectaCandidates=[{"ticket":list(ticket),"payoutYen":100}])


def pair():
    p = originals()
    o = issue_factor_outcomes(p, results(), SECRET, DAY, now=AFTER, source_read_count=1)["receipts"]
    return p[0], o[0]


def issue(p, o, c):
    return issue_jra_factor_reference(p,o,c,SECRET,DATE,"東京",1,now=NOW)


class SignedJraResearchTests(unittest.TestCase):
    def test_signed_reference_is_bound_and_contains_only_categories(self):
        p,o=pair()
        c=candidate()
        original=deepcopy((p,o,c))
        r=issue(p,o,c)
        self.assertEqual((p,o,c),original)
        self.assertTrue(r["researchReceiptsVerified"])
        self.assertFalse(r["officialJraVerified"])
        self.assertFalse(r["formalScoreReady"])
        self.assertEqual(r["status"],"compared")
        row=r["receipt"]
        s=verify_jra_factor_reference(row,p,o,SECRET,DATE,"東京",1)
        self.assertEqual(s["categories"],["matched","matched","matched","matched","hold","hold","hold","matched","matched","hold"])
        for field in ("counts","ticket","horseNumberMask","horses","payout","observedAt","capturedAt","horseName"):
            self.assertNotIn(field,repr(row))
        bad=deepcopy(row);bad["snapshot"]["categories"][0]="different"
        with self.assertRaises(FactorCaptureError):
            verify_jra_factor_reference(bad,p,o,SECRET,DATE,"東京",1)
        changed=issue(p,o,candidate((1,4,3)))["receipt"]
        self.assertNotEqual(changed["signature"],row["signature"])
        self.assertEqual(changed["snapshot"]["categories"][0],"different")

    def test_invalid_signatures_and_candidate_no_completed_receipt(self):
        p,o=pair()
        for first,second in (({**p,"signature":"0"*64},o),(p,{**o,"signature":"0"*64})):
            r=issue(first,second,candidate())
            self.assertEqual(r["status"],"record_unverified")
            self.assertFalse(r["researchReceiptsVerified"])
            self.assertIsNone(r["receipt"])
        for c in ({**candidate(),"sourceReadCount":0},{**candidate(),"officialJraVerified":True},
                  {**candidate(),"race":2},{**candidate(),"displayedPostTime":"12:01"},
                  {**candidate(),"researchRosterCandidate":None},{**candidate(),"podiumShape":"third_place_dead_heat"}):
            r=issue(p,o,c)
            self.assertEqual(r["status"],"held")
            self.assertTrue(r["researchReceiptsVerified"])
            self.assertIsNone(r["receipt"])
        r=issue_jra_factor_reference(p,o,candidate(),SECRET,DATE,"東京",1,now=AFTER.replace(hour=11))
        self.assertEqual(r["status"],"held")
        self.assertIsNone(r["receipt"])

    @unittest.skipUnless(shutil.which("node"),"Node required")
    def test_first_classification_stays_and_post_is_one_read(self):
        p,o=pair()
        c=candidate()
        c["factorReferenceReview"]=issue(p,o,c)
        other=candidate((1,4,3));other["factorReferenceReview"]=issue(p,o,other)
        data=dict(pre=p,out=o,first=c,other=other)
        validators=JS[JS.index("const FACTOR_PRESTART_KEY="):JS.index("function totalsForFactorOutcomes(")]
        time=JS[JS.index("function factorCalibrationTime("):JS.index("function factorCalibrationCases(")]
        helpers=JS[JS.index("const JRA_FACTOR_REF_KEY="):JS.index("function renderFactorJraReference(")]
        harness=r"""
const assert=require('node:assert/strict'),data=JSON.parse(require('fs').readFileSync(0,'utf8'));
const storage=new Map(),requests=[];
const localStorage={getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)};
const fetch=async(url,opts)=>{requests.push({url,opts});return {ok:true}};
Date.now=()=>Date.parse('2099-01-01T18:00:00+09:00');
""" + validators + time + helpers + r"""
(async()=>{
 storage.set(FACTOR_PRESTART_KEY,JSON.stringify([data.pre]));
 storage.set(FACTOR_OUTCOME_KEY,JSON.stringify([data.out]));
 const {pair}=await fetchJraFactorCandidate('2099-01-01','東京',1,'',{'X-Keiba-Request':'private'});
 assert.equal(requests.length,1);
 assert.equal(requests[0].url,'/api/jra/result-factor-candidate');
 assert.equal(requests[0].opts.method,'POST');
 const body=JSON.parse(requests[0].opts.body);
 assert.deepEqual(Object.keys(body).sort(),['date','factorOutcome','factorReceipt','race','track','url']);
 assert.deepEqual(body.factorReceipt,data.pre);assert.deepEqual(body.factorOutcome,data.out);
 const pre=factorPrestartIndex(),out=new Map(factorOutcomeHistory(pre).rows.map(r=>[factorIdentity(r.snapshot),r]));
 const first=verifiedJraFactorComparison(data.first,pair,pre,out);
 assert.equal(first.signing,'verified');assert.equal(first.saved,'saved');
 const raw=storage.get(JRA_FACTOR_REF_KEY);
 assert.equal(JSON.parse(raw).length,1);
 assert(!raw.includes('horseNumberMask')&&!raw.includes('trifectaCandidates')&&!raw.includes('counts'));
 const other=verifiedJraFactorComparison(data.other,pair,pre,out);
 assert.equal(other.kind,'different');assert.equal(other.saved,'first');
 assert.equal(storage.get(JRA_FACTOR_REF_KEY),raw);
 assert.equal(jraFactorSavedCounts([...jraFactorSavedIndex().values()])[0][0],1);
 const invalid=structuredClone(data.first);invalid.factorReferenceReview.status='record_unverified';
 invalid.factorReferenceReview.researchReceiptsVerified=false;invalid.factorReferenceReview.receipt=null;
 assert.equal(verifiedJraFactorComparison(invalid,pair,pre,out).kind,'hold');
 assert.equal(storage.get(JRA_FACTOR_REF_KEY),raw);
 storage.set(JRA_FACTOR_REF_KEY,'corrupt');
 assert.equal(verifiedJraFactorComparison(data.other,pair,pre,out).saved,'held');
 assert.equal(storage.get(JRA_FACTOR_REF_KEY),'corrupt');
 storage.delete(FACTOR_OUTCOME_KEY);
 await fetchJraFactorCandidate('2099-01-01','東京',1,'',{'X-Keiba-Request':'private'});
 assert.equal(requests.length,2);
 assert(requests[1].url.startsWith('/api/jra/result-auto-candidate?'));
 assert.equal(storage.get(JRA_FACTOR_REF_KEY),'corrupt');
})().catch(e=>{console.error(e);process.exitCode=1});
"""
        r=subprocess.run(["node","-e",harness],input=json.dumps(data,ensure_ascii=False),text=True,capture_output=True)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertIn('id="integratedJraFactorSavedStatus"',HTML)
