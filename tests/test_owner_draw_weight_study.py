"""Synthetic tests of neutral, prospective draw/weight cohort research."""
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_draw_weight_study import (issue_draw_locks,verify_draw_locks,issue_draw_outcomes,
                                     verify_draw_outcomes,FactorCaptureError,calibrate_draw_history,
                                     _sign,LOCK,RESULT)

DAY="20990101"
KEY="0599ab01"
SECRET="synthetic-cohort-key-only-1234"
BEFORE=datetime.fromisoformat("2099-01-01T09:00:00+09:00")
AFTER=datetime.fromisoformat("2099-01-01T13:00:00+09:00")


def example(day=DAY):
    p=[{"racekey":KEY,"racedate":day,"track":"東京","race":1,
        "headcount":4,"surface":"芝","turn":"左","distance_m":1600,"post_time":"12:00"}]
    entries=[{"racekey":KEY,"racedate":day,"horse_number":f"{n:02d}","withdrawn_flag":"0",
              "bracket_number":str(frame),"weight_to_carry":str(kg),"sire_name":"not-retained"}
             for n,(frame,kg) in enumerate(((1,54),(3,55),(6,57),(8,58)),1)]
    report={"version":"jrdb-owner-auto-draft-1","date":day,"privateOwnerOnly":True,
            "researchOnly":True,"officialJraVerified":False,"overallPredictionReady":False,
            "bettingReady":False,"autoPurchase":False,"raceCount":1,
            "races":[{"track":"東京","race":1,"postTime":"12:00","status":"provisional_draft",
                       "runners":[{"number":n} for n in range(1,5)]}]}
    return p,entries,report


def rows(day=DAY):
    return [{"racekey":KEY,"racedate":day,"horse_number":f"{n:02d}",
             "order_of_finish":str(place)} for place,n in enumerate((4,1,3,2),1)]


class DrawStudyTests(unittest.TestCase):
    def locks(self):
        return issue_draw_locks(*example(),SECRET,BEFORE)

    def results(self):
        return issue_draw_outcomes(self.locks(),rows(),SECRET,DAY,now=AFTER,source_read_count=1)

    def test_neutral_groups_no_raw_fields_or_score(self):
        data=example(); before=deepcopy(data)
        receipts=issue_draw_locks(*data,SECRET,BEFORE)
        self.assertEqual(data,before)
        self.assertEqual(len(receipts),1)
        snap=verify_draw_locks(receipts,SECRET,DAY)[0]
        self.assertEqual(snap["runners"],[[1,"inner","lighter"],[2,"middle","close"],
                                         [3,"middle","close"],[4,"outer","heavier"]])
        self.assertEqual(snap["going"],"未確認")
        self.assertFalse(snap["formalScoreReady"])
        for k in ("bracket_number","weight_to_carry","sire_name","not-retained","racekey"):
            self.assertNotIn(k,repr(receipts))

    def test_invalid_or_incomplete_active_roster_and_late_not_captured(self):
        for mutate in (
            lambda p,e,r:e[0].update(weight_to_carry="55.1"),
            lambda p,e,r:e[0].update(bracket_number=""),
            lambda p,e,r:e[0].update(withdrawn_flag="1"),
            lambda p,e,r:r["races"][0].update(runners=[{"number":1}]),
            lambda p,e,r:p[0].update(distance_m=None),
            lambda p,e,r:r["races"][0].update(status="hold",reason="after_start"),
        ):
            data=example();mutate(*data)
            self.assertEqual(issue_draw_locks(*data,SECRET,BEFORE),[])
        self.assertEqual(issue_draw_locks(*example(),SECRET,AFTER),[])

    def test_going_only_when_same_day_before_cutoff(self):
        p,e,r=example()
        r["raceContext"]={"version":"race-context-1","date":DAY,"conditionProviderFetchStatus":"received",
                          "races":[{"track":"東京","race":1,"surface":"芝","going":"重",
                                    "conditionSnapshotPresent":True,"goingAvailable":True,
                                    "conditionUpdateRecorded":True,"conditionUpdateCutoffStatus":"before_or_at_cutoff"}]}
        self.assertEqual(issue_draw_locks(p,e,r,SECRET,BEFORE)[0]["snapshot"]["going"],"重")
        r["raceContext"]["races"][0]["conditionUpdateCutoffStatus"]="after_cutoff"
        self.assertEqual(issue_draw_locks(p,e,r,SECRET,BEFORE)[0]["snapshot"]["going"],"未確認")

    def test_postrace_counts_hold_and_signature(self):
        locks=self.locks(); result=self.results()
        self.assertEqual(result["additionalProviderReads"],0)
        snap=verify_draw_outcomes(result["receipts"],locks,SECRET,DAY)[0]
        self.assertEqual(snap["frameCounts"],[[1,0,1,1],[2,0,0,1],[1,1,1,1]])
        self.assertEqual(snap["weightCounts"],snap["frameCounts"])
        self.assertNotIn("runners",snap)
        self.assertFalse(snap["officialJraVerified"])
        for bad_rows in (rows()[:3],rows()+[rows()[0]],
                         rows()[:3]+[{**rows()[3],"order_of_finish":"3"}]):
            held=issue_draw_outcomes(locks,bad_rows,SECRET,DAY,now=AFTER,source_read_count=1)
            self.assertEqual(held["pendingRaceCount"],1)
            self.assertFalse(held["receipts"])
        self.assertFalse(issue_draw_outcomes(locks,[],SECRET,DAY,now=BEFORE,source_read_count=0)["receipts"])
        bad=deepcopy(result["receipts"]);bad[0]["snapshot"]["observedAt"]="2099-01-01T14:00:00+09:00"
        with self.assertRaises(FactorCaptureError):
            verify_draw_outcomes(bad,locks,SECRET,DAY)

    def _synthetic_history(self, *, late=False):
        # Real receipt validators applied to artificial examples, no actual
        # horse racing data. Six days with 4 races per day; 12 prior samples
        # needed for the one-runner extreme bands.
        lock=self.locks()[0]["snapshot"]
        out=self.results()["receipts"][0]["snapshot"]
        batch=[]
        for day in range(1,7):
            iso=f"2099-01-{day:02d}"
            for race in range(1,5):
                p=deepcopy(lock)
                p.update(date=iso.replace("-",""),race=race,going="良",
                         capturedAt=iso+"T09:00:00+09:00",
                         scheduledOffAt=iso+"T12:00:00+09:00")
                sig=_sign(p,SECRET,LOCK)
                o=deepcopy(out)
                o.update(date=p["date"],race=race,going="良",prestartSignature=sig,
                         observedAt="2099-01-07T09:00:00+09:00" if late else iso+"T13:00:00+09:00")
                batch.append({"prestart":{"snapshot":p,"signature":sig},
                              "outcome":{"snapshot":o,"signature":_sign(o,SECRET,RESULT)}})
        return batch

    def test_signed_forward_calibration_and_abstention(self):
        batch=self._synthetic_history()
        original=deepcopy(batch)
        result=calibrate_draw_history(batch,SECRET)
        self.assertEqual(batch,original)
        self.assertEqual(result["verified"],24)
        self.assertEqual(result["additionalProviderReads"],0)
        self.assertFalse(result["officialJraVerified"])
        self.assertFalse(result["formalScoreReady"])
        for m in result["comparisons"]:
            self.assertEqual(m["tested"],12)
            self.assertEqual(m["days"],3)
            self.assertEqual(m["historyHold"],4)
            self.assertEqual(m["supportHold"],8)
            self.assertTrue(m["show"])
            self.assertFalse(m["sampleTargetMet"])
            self.assertLess(m["winLoss"],m["winBaseline"])
            self.assertLess(m["top3Loss"],m["top3Baseline"])
            self.assertAlmostEqual(m["winBaseline"],0.1875)
            self.assertAlmostEqual(m["top3Baseline"],0.1875)
        self.assertEqual(calibrate_draw_history(list(reversed(batch)),SECRET),result)
        late=calibrate_draw_history(self._synthetic_history(late=True),SECRET)
        for m in late["comparisons"]:
            self.assertEqual(m["tested"],0)
            self.assertEqual(m["lateHold"],20)
            self.assertIsNone(m["winLoss"])
        self.assertNotIn("runners",repr(result))
        self.assertNotIn("signature",repr(result))
        invalid=deepcopy(batch)
        invalid[0]["outcome"]["signature"]="0"*64
        x=calibrate_draw_history(invalid,SECRET)
        self.assertEqual(x["verified"],23)
        self.assertLess(x["comparisons"][0]["tested"],12)
        for bad in ([],[batch[0],batch[0]],[batch[0]]*361,[{**batch[0],"candidate":{}}]):
            with self.assertRaises(FactorCaptureError):
                calibrate_draw_history(bad,SECRET)

    def test_known_going_is_separate_and_exact_context(self):
        batch=self._synthetic_history()
        for entry in batch:
            p,o=entry["prestart"]["snapshot"],entry["outcome"]["snapshot"]
            p["going"]=o["going"]="未確認"
            entry["prestart"]["signature"]=_sign(p,SECRET,LOCK)
            o["prestartSignature"]=entry["prestart"]["signature"]
            entry["outcome"]["signature"]=_sign(o,SECRET,RESULT)
        study=calibrate_draw_history(batch,SECRET)
        self.assertEqual(study["comparisons"][0]["tested"],12)
        self.assertEqual(study["comparisons"][1]["unknownGoing"],24)
        self.assertIsNone(study["comparisons"][1]["top3Loss"])
        # Different distances cannot train a target, even on the same track.
        for entry in batch[12:]:
            p,o=entry["prestart"]["snapshot"],entry["outcome"]["snapshot"]
            p["distanceM"]=o["distanceM"]=2000
            entry["prestart"]["signature"]=_sign(p,SECRET,LOCK)
            o["prestartSignature"]=entry["prestart"]["signature"]
            entry["outcome"]["signature"]=_sign(o,SECRET,RESULT)
        result=calibrate_draw_history(batch,SECRET)
        self.assertEqual(result["comparisons"][0]["tested"],0)

    @unittest.skipUnless(shutil.which("node"),"Node required for UI validation")
    def test_browser_validates_aggregate_response(self):
        from owner_100yen_review_ui import JS, HTML
        block=JS[JS.index("function checkedDrawCalibration("):JS.index("function renderDrawCalibration(")]
        report=calibrate_draw_history(self._synthetic_history(),SECRET)
        harness=r"""
const assert=require('node:assert/strict');
const data=JSON.parse(require('fs').readFileSync(0,'utf8'));
""" + block + r"""
assert.equal(checkedDrawCalibration(data,24).verified,24);
const bad=structuredClone(data);bad.comparisons[0].tested+=1;
assert.throws(()=>checkedDrawCalibration(bad,24));
const fake=structuredClone(data);fake.additionalProviderReads=1;
assert.throws(()=>checkedDrawCalibration(fake,24));
assert.throws(()=>checkedDrawCalibration(data,23));
"""
        run=subprocess.run(["node","-e",harness],input=json.dumps(report),text=True,capture_output=True)
        self.assertEqual(run.returncode,0,run.stderr)
        self.assertIn('id="drawCalibrationPanel"',HTML)

    @unittest.skipUnless(shutil.which("node"),"Node required for local storage")
    def test_browser_keeps_first_observation_and_separate_cohorts(self):
        root=Path(__file__).resolve().parents[1]/"scripts"
        a=(root/"owner_auto_forecast_ui.py").read_text(encoding="utf-8")
        b=(root/"owner_100yen_review_ui.py").read_text(encoding="utf-8")
        capture=a[a.index("const DRAW_LOCK_KEY="):a.index("const FACTOR_OBS_STORAGE=")]
        output=b[b.index("const DRAW_RESULT_KEY="):b.index("const FACTOR_PRESTART_KEY=")]
        capture_body=example()[2]
        capture_body.update(drawWeightReceipts=self.locks(),drawWeightReceiptCount=1)
        script="""
const assert=require('node:assert/strict'),data=JSON.parse(require('fs').readFileSync(0,'utf8'));
const store=new Map(),nodes=new Map();
const localStorage={getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v)};
const el=(tag,text)=>({tag,textContent:text,children:[],append(...x){this.children.push(...x)},replaceChildren(){this.children=[]}});
const $=k=>{if(!nodes.has(k))nodes.set(k,el('p',''));return nodes.get(k);};
""" + capture + output + """
store.set('keiba-nine-owner-server-receipts-v1','old');
showDrawLocks('20990101');showDrawOutcomes('2099-01-01');
assert.equal(store.size,1);
saveDrawLocks(data.capture,'20990101');
const initial=store.get(DRAW_LOCK_KEY);
const later=structuredClone(data.capture);later.drawWeightReceipts[0].snapshot.capturedAt='2099-01-01T01:00:00+00:00';
saveDrawLocks(later,'20990101');assert.equal(store.get(DRAW_LOCK_KEY),initial);
saveDrawOutcomes(data.result,data.capture.drawWeightReceipts,'2099-01-01');
const history=store.get(DRAW_RESULT_KEY);
saveDrawOutcomes(data.result,data.capture.drawWeightReceipts,'2099-01-01');
assert.equal(store.get(DRAW_RESULT_KEY),history);
const item=data.result.receipts[0],other=structuredClone(item);other.snapshot.distanceM=1800;
assert.equal(drawCohortGroups([item,other]).length,2);
assert.equal(drawCohortGroups([item])[0].races,1);
assert.equal(store.get('keiba-nine-owner-server-receipts-v1'),'old');
"""
        subprocess.run(["node","-e",script],input=json.dumps({"capture":capture_body,"result":self.results()}),
                       text=True,check=True,capture_output=True)


if __name__=="__main__":
    unittest.main()
