"""Synthetic trusted-source candidate and classification-only signed receipt."""
from copy import deepcopy
from datetime import datetime, timedelta
import json
import shutil
import subprocess
import unittest

from owner_factor_observation_receipts import FactorCaptureError
from owner_factor_outcome_review import issue_factor_outcomes
from owner_jra_factor_reference import issue_jra_factor_reference, verify_jra_factor_reference, verify_calibration_batch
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


def course_lock(secret=SECRET, *, offset=0, going=None, cutoff="before_or_at_cutoff"):
    from test_owner_draw_weight_study import example, BEFORE
    from owner_draw_weight_study import issue_draw_locks
    p,e,r=example()
    if going is not None:
        r["raceContext"]={"version":"race-context-1","date":"20990101",
                          "conditionProviderFetchStatus":"received","races":[
            {"track":"東京","race":1,"surface":"芝","going":going,
             "conditionSnapshotPresent":True,"goingAvailable":True,
             "conditionUpdateRecorded":True,"conditionUpdateCutoffStatus":cutoff}]}
    return issue_draw_locks(p,e,r,secret,BEFORE+timedelta(minutes=offset))[0]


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

    def test_rechecks_pair_and_classification_without_disclosing_material(self):
        p,o=pair()
        ref=issue(p,o,candidate())["receipt"]
        row=dict(prestart=p,outcome=o,reference=ref)
        before=deepcopy(row)
        verified=verify_calibration_batch([row],SECRET)
        self.assertEqual(row,before)
        self.assertEqual(verified["additionalProviderReads"],0)
        self.assertFalse(verified["officialJraVerified"])
        self.assertFalse(verified["formalScoreReady"])
        v=verified["records"][0]
        self.assertTrue(v["pairVerified"])
        self.assertEqual(v["referenceStatus"],"verified")
        self.assertEqual(v["categories"],ref["snapshot"]["categories"])
        self.assertEqual(v["referenceSignature"],ref["signature"])
        self.assertNotIn("horses",repr(verified))
        self.assertNotIn("counts",repr(verified))
        self.assertNotIn("ticket",repr(verified))
        missing=verify_calibration_batch([{**row,"reference":None}],SECRET)["records"][0]
        self.assertTrue(missing["pairVerified"])
        self.assertEqual(missing["referenceStatus"],"missing")
        altered=deepcopy(row);altered["reference"]["snapshot"]["categories"][0]="different"
        invalid=verify_calibration_batch([altered],SECRET)["records"][0]
        self.assertTrue(invalid["pairVerified"])
        self.assertEqual(invalid["referenceStatus"],"invalid")
        self.assertIsNone(invalid["categories"])
        for field in ("prestart","outcome"):
            altered=deepcopy(row);altered[field]["signature"]="0"*64
            invalid=verify_calibration_batch([altered],SECRET)["records"][0]
            self.assertFalse(invalid["pairVerified"])
            self.assertIsNone(invalid["categories"])
            self.assertIsNone(invalid["prestartSignature"])
        for records in ([],[row,row],[row]*13,[{**row,"result":candidate()}]):
            with self.assertRaises(FactorCaptureError):
                verify_calibration_batch(records,SECRET)

    def test_course_context_requires_same_signed_capture_and_roster(self):
        from owner_draw_weight_study import _sign, LOCK
        p,o=pair()
        row=dict(prestart=p,outcome=o,reference=None,courseContext=course_lock())
        original=deepcopy(row)
        result=verify_calibration_batch([row],SECRET)["records"][0]
        self.assertEqual(row,original)
        self.assertTrue(result["pairVerified"])
        self.assertEqual(result["courseContextStatus"],"verified")
        self.assertEqual(result["courseContextSignature"],row["courseContext"]["signature"])
        self.assertEqual(result["courseContext"],{"surface":"芝","distanceM":1600,"turn":"左"})
        for k in ("runners","horseName","bracket_number","weight_to_carry","weightCounts","frameCounts"):
            self.assertNotIn(k,repr(result))
        missing=verify_calibration_batch([{**row,"courseContext":None}],SECRET)["records"][0]
        self.assertEqual(missing["courseContextStatus"],"missing")
        self.assertIsNone(missing["courseContext"])
        # Valid but separately captured context is not same-capture evidence.
        different_time=course_lock(offset=1)
        tamper=deepcopy(row["courseContext"]);tamper["snapshot"]["distanceM"]=1800
        different_roster=deepcopy(row["courseContext"])
        different_roster["snapshot"]["runners"][-1][0]=5
        different_roster["signature"]=_sign(different_roster["snapshot"],SECRET,LOCK)
        different_off=deepcopy(row["courseContext"])
        different_off["snapshot"]["scheduledOffAt"]="2099-01-01T12:01:00+09:00"
        different_off["signature"]=_sign(different_off["snapshot"],SECRET,LOCK)
        for lock in (different_time,tamper,different_roster,different_off):
            v=verify_calibration_batch([{**row,"courseContext":lock}],SECRET)["records"][0]
            self.assertTrue(v["pairVerified"]) # old studies remain available
            self.assertEqual(v["courseContextStatus"],"invalid")
            self.assertIsNone(v["courseContextSignature"])
            self.assertIsNone(v["courseContext"])
        failed=verify_calibration_batch([{**row,"outcome":{**o,"signature":"0"*64}}],SECRET)["records"][0]
        self.assertFalse(failed["pairVerified"])
        self.assertEqual(failed["courseContextStatus"],"invalid")
        old=verify_calibration_batch([{k:v for k,v in row.items() if k!="courseContext"}],SECRET)["records"][0]
        self.assertNotIn("courseContextStatus",old)

    def test_ground_context_opt_in_is_signed_and_never_filled_from_late_condition(self):
        p,o=pair()
        row=dict(prestart=p,outcome=o,reference=None,includeGoing=True)
        for going in ("良","稍重","重","不良"):
            lock=course_lock(going=going)
            item={**row,"courseContext":lock}
            original=deepcopy(item)
            v=verify_calibration_batch([item],SECRET)["records"][0]
            self.assertEqual(item,original)
            self.assertEqual(v["courseContextStatus"],"verified")
            self.assertEqual(v["courseContext"],{"surface":"芝","distanceM":1600,"turn":"左","going":going})
            self.assertEqual(v["courseContextSignature"],lock["signature"])
            self.assertNotIn("runners",repr(v))
            # Old clients still receive only the original course fields.
            old=verify_calibration_batch([{k:v for k,v in item.items() if k!="includeGoing"}],SECRET)["records"][0]
            self.assertNotIn("going",old["courseContext"])
            tamper=deepcopy(lock);tamper["snapshot"]["going"]="不良" if going!="不良" else "良"
            bad=verify_calibration_batch([{**item,"courseContext":tamper}],SECRET)["records"][0]
            self.assertTrue(bad["pairVerified"])
            self.assertEqual(bad["courseContextStatus"],"invalid")
        for lock in (course_lock(),course_lock(going="重",cutoff="after_cutoff")):
            v=verify_calibration_batch([{**row,"courseContext":lock}],SECRET)["records"][0]
            self.assertEqual(v["courseContext"]["going"],"未確認")
        for item in (row,{**row,"courseContext":None,"includeGoing":False},
                     {**row,"courseContext":None,"includeGoing":1}):
            with self.assertRaises(FactorCaptureError):
                verify_calibration_batch([item],SECRET)

    @unittest.skipUnless(shutil.which("node"),"Node required")
    def test_browser_accepts_only_bound_verified_reply(self):
        p,o=pair()
        row=dict(prestart=p,outcome=o,reference=issue(p,o,candidate())["receipt"])
        report=verify_calibration_batch([row],SECRET)
        course_row={**row,"courseContext":course_lock()}
        course_report=verify_calibration_batch([course_row],SECRET)
        ground_row={**row,"courseContext":course_lock(going="重"),"includeGoing":True}
        ground_report=verify_calibration_batch([ground_row],SECRET)
        calibration=JS[JS.index("function factorGradeAgreement("):JS.index("function renderFactorWeightStudy(")]
        helpers=JS[JS.index("function checkedCalibrationBatch("):JS.index("function renderSignedCalibration(")]
        harness=r"""
const assert=require('node:assert/strict'),data=JSON.parse(require('fs').readFileSync(0,'utf8'));
function factorIdentity(s){return s.date+'|'+s.track+'|'+s.race;}
const FACTOR_OUTCOME_FACTORS=Array(10).fill('');
""" + calibration + helpers + r"""
const checked=checkedCalibrationBatch(data.report,[data.row]);
const study=signedCalibrationStudy(checked);
assert.equal(study.pairs,1);assert.equal(study.references,1);
assert.deepEqual(study.common.map(s=>s.key),['core','major','research']);
assert.equal(study.common[0].all.complete,1);assert.equal(study.common[0].matched.complete,1);
assert.equal(study.common[1].all.complete,0);assert.equal(study.common[1].all.gradeHold,1);
assert.equal(study.common[1].matched.total,0);assert.equal(study.common[2].matched.total,0);
assert.equal(study.factors[0].matched,1);assert.equal(study.factors[0].calibration.tested,0);
assert.equal(study.training.all.complete,1);
assert.equal(study.recent.all.complete,1);assert.equal(study.recent.matched.complete,1);
assert.equal(study.recent.all.tested,0);assert.equal(study.recent.all.metrics.win,null);
assert.equal(study.pace.all.complete,1);assert.equal(study.pace.matched.complete,1);
assert.equal(study.pace.all.metrics.win,null);
assert.equal(study.training.matched.complete,1);
assert.equal(study.training.all.tested,0);
assert.equal(study.training.all.metrics.win,null);
const noRef=structuredClone(data.report);
Object.assign(noRef.records[0],{referenceStatus:'missing',referenceSignature:null,categories:null});
const allOnly=signedCalibrationStudy(checkedCalibrationBatch(noRef,[{...data.row,reference:null}]));
assert.equal(allOnly.training.all.complete,1);
assert.equal(allOnly.training.matched.complete,0);
assert.equal(allOnly.recent.all.complete,1);assert.equal(allOnly.recent.matched.complete,0);
assert.equal(allOnly.common[0].all.complete,1);assert.equal(allOnly.common[0].matched.total,0);
assert.equal(allOnly.pace.all.complete,1);assert.equal(allOnly.pace.matched.complete,0);
assert.equal(study.factors[4].held,1);
const course=signedCalibrationStudy(checkedCalibrationBatch(data.courseReport,[data.courseRow]));
assert.equal(course.course.verified,1);assert.equal(course.course.zone.eligible,1);
assert.equal(course.course.exact.eligible,1);assert.equal(course.course.exact.tested,0);
assert.equal(course.course.matchedExact.eligible,1);
assert.equal(study.course.verified,0);assert.equal(study.course.zone.contextHold,1);
const contextBad=structuredClone(data.courseReport);contextBad.records[0].courseContext.distanceM=1800;
assert.throws(()=>checkedCalibrationBatch(contextBad,[data.courseRow]));
const contextHeld=structuredClone(data.courseReport);
Object.assign(contextHeld.records[0],{courseContextStatus:'invalid',courseContextSignature:null,courseContext:null});
const heldCourse=signedCalibrationStudy(checkedCalibrationBatch(contextHeld,[data.courseRow]));
assert.equal(heldCourse.course.verified,0);assert.equal(heldCourse.course.invalid,1);
assert.equal(heldCourse.training.all.complete,1);
const ground=signedCalibrationStudy(checkedCalibrationBatch(data.groundReport,[data.groundRow]));
assert.equal(ground.ground.known,1);assert.equal(ground.ground.unknown,0);
assert.equal(course.ground.known,0);assert.equal(course.ground.unknown,1);
assert.equal(ground.course.verified,1);assert.equal(ground.training.all.complete,1);
const badGoing=structuredClone(data.groundReport);badGoing.records[0].courseContext.going='良';
assert.throws(()=>checkedCalibrationBatch(badGoing,[data.groundRow]));
const unknownGoing=structuredClone(data.groundReport);unknownGoing.records[0].courseContext.going='soft';
assert.throws(()=>checkedCalibrationBatch(unknownGoing,[data.groundRow]));
assert.throws(()=>checkedCalibrationBatch(data.courseReport,[data.groundRow]));
const bad=structuredClone(data.report);bad.records[0].categories[0]='different';
assert.throws(()=>checkedCalibrationBatch(bad,[data.row]));
const failed=structuredClone(data.report);Object.assign(failed.records[0],{pairVerified:false,
 referenceStatus:'invalid',prestartSignature:null,outcomeSignature:null,referenceSignature:null,categories:null});
const held=signedCalibrationStudy(checkedCalibrationBatch(failed,[data.row]));
assert.equal(held.pairs,0);assert.equal(held.references,0);assert.equal(held.factors[0].matched,0);
assert.equal(held.training.all.complete,0);assert.equal(held.training.matched.complete,0);
assert.equal(held.recent.all.complete,0);
assert(held.common.every(s=>s.all.total===0&&s.matched.total===0));assert.equal(held.recent.matched.complete,0);
assert.equal(held.pace.all.complete,0);assert.equal(held.pace.matched.complete,0);
"""
        r=subprocess.run(["node","-e",harness],input=json.dumps(dict(row=row,report=report,courseRow=course_row,courseReport=course_report,groundRow=ground_row,groundReport=ground_report),ensure_ascii=False),text=True,capture_output=True)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertIn('id="signedCalibrationPanel"',HTML)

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
