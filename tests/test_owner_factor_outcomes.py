"""Synthetic outcome-rate study tests, no live provider access."""
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import shutil
import subprocess
import unittest

from test_owner_seven_factor_coverage import example
from test_owner_factor_observations import SECRET, BEFORE
from owner_factor_observation_receipts import issue_factor_captures, FactorCaptureError
from owner_factor_outcome_review import issue_factor_outcomes, verify_factor_outcomes
from evaluation_policy import OWNER_FORMAL_FACTORS, OWNER_APPROVED_RAW_FACTORS

DAY = "20990101"
AFTER = datetime.fromisoformat("2099-01-01T13:00:00+09:00")


def originals():
    r = example()
    r['raceCount'] = len(r['races'])
    return issue_factor_captures(r, SECRET, BEFORE)


def results():
    return [{"racekey":"0599ab01","racedate":DAY,
             "horse_number":f"{n:02d}","order_of_finish":str(place)}
            for place,n in enumerate((4,1,3,2),1)]


class FactorOutcomeTests(unittest.TestCase):
    def issue(self, rows=None, now=AFTER, source_read_count=1):
        return issue_factor_outcomes(originals(), results() if rows is None else rows,
                                     SECRET, DAY, now=now, source_read_count=source_read_count)

    def test_full_roster_counts_and_unknown_not_zero(self):
        initial, rows = originals(), results()
        old_initial, old_rows = deepcopy(initial), deepcopy(rows)
        report = issue_factor_outcomes(initial, rows, SECRET, DAY, now=AFTER, source_read_count=1)
        self.assertEqual(initial, old_initial)
        self.assertEqual(rows, old_rows)
        self.assertEqual(report["observedRaceCount"], 1)
        self.assertEqual(report["pendingRaceCount"], 0)
        self.assertEqual(report["additionalProviderReads"], 0)
        self.assertFalse(report["officialJraVerified"])
        snap = verify_factor_outcomes(report["receipts"], initial, SECRET, DAY)[0]
        # S training is horse 1 in second; C training horse 4 wins.
        self.assertEqual(snap["counts"][0], [[1,0,1,1],[1,0,0,0],
                                           [1,0,0,1],[1,1,1,1],[0,0,0,0]])
        self.assertEqual(snap["counts"][4][4], [4,1,2,3])
        self.assertEqual(snap["counts"][4][3], [0,0,0,0])
        self.assertFalse(snap["formalScoreReady"])
        self.assertFalse(snap["actualPurchase"])
        for field in ("racekey", "horse_number", "order_of_finish", "horses"):
            self.assertNotIn(field, repr(report))

    def test_same_race_joint_contribution_is_additive_tie_aware_and_held(self):
        # Synthetic signed prestart grades only: training agrees with finish,
        # recent is reversed, other evaluated factors are constant.
        from owner_factor_observation_receipts import FACTORS, _sign
        from owner_factor_outcome_review import CONTRIBUTION_SCOPES
        original = originals()[0]["snapshot"]
        supported = set(CONTRIBUTION_SCOPES["research7"])
        captures, rows = [], []
        for race in range(1, 11):
            p = deepcopy(original)
            p["race"] = race
            for h in p["horses"]:
                number = h["number"]
                h["slots"] = []
                for factor in FACTORS:
                    if factor not in supported:
                        h["slots"].append(["未評価", None])
                        continue
                    grade = ("SABC"[number-1] if factor == "training" else
                             "CBAS"[number-1] if factor == "recent" else "C")
                    units = ("CBAS".index(grade)*OWNER_FORMAL_FACTORS[factor]//3)*10000
                    h["slots"].append([grade, units])
            captures.append({"snapshot":p, "signature":_sign(p, SECRET)})
            rows.extend({"racekey":f"0599ab{race:02d}", "racedate":DAY,
                         "horse_number":f"{n:02d}", "order_of_finish":str(n)}
                        for n in range(1,5))
        saved = deepcopy(captures)
        report = issue_factor_outcomes(captures, rows, SECRET, DAY,
                                      now=AFTER, source_read_count=1)
        self.assertEqual(captures, saved)
        comparison = report["factorContributionStudy"]
        self.assertEqual(comparison["observedRaceCount"], 10)
        self.assertEqual(comparison["additionalProviderReads"], 0)
        self.assertFalse(comparison["outcomeStorageChanged"])
        self.assertFalse(comparison["calibrated"])
        self.assertEqual(len(verify_factor_outcomes(report["receipts"], captures, SECRET, DAY)), 10)
        for scope in comparison["scopeResults"]:
            with self.subTest(scope=scope["scope"]):
                self.assertEqual(scope["raceCount"], 10)
                self.assertEqual(scope["gradeHoldCount"], 0)
                self.assertTrue(scope["ratesShown"])
                for event in ("win","top3"):
                    self.assertEqual(scope["models"]["combined"][event],
                                     {"agreement":1., "tieRate":0.})
                    self.assertEqual(scope["models"]["single_training"][event]["agreement"], 1.)
                    self.assertEqual(scope["models"]["without_training"][event]["agreement"], 0.)
                    self.assertEqual(scope["models"]["single_recent"][event]["agreement"], 0.)
                    if "single_ground" in scope["models"]:
                        self.assertEqual(scope["models"]["single_ground"][event],
                                         {"agreement":.5, "tieRate":1.})
        # One unknown slot excludes the R from BOTH 5/7-scope comparison
        # models; core2 still uses it. No missing item gets a zero score.
        partial = deepcopy(captures)
        partial[0]["snapshot"]["horses"][0]["slots"][FACTORS.index("ground")] = ["未評価", None]
        partial[0]["signature"] = _sign(partial[0]["snapshot"], SECRET)
        held = issue_factor_outcomes(partial, rows, SECRET, DAY,
                                    now=AFTER, source_read_count=1)["factorContributionStudy"]
        self.assertTrue(held["scopeResults"][0]["ratesShown"])
        self.assertEqual([g["raceCount"] for g in held["scopeResults"]], [10,9,9])
        for g in held["scopeResults"][1:]:
            self.assertEqual(g["gradeHoldCount"], 1)
            self.assertFalse(g["ratesShown"])
            self.assertTrue(all(v == {"win":None,"top3":None} for v in g["models"].values()))
        # A race with ambiguous results is excluded even for core2.
        missing = issue_factor_outcomes(captures, rows[1:], SECRET, DAY,
                                       now=AFTER, source_read_count=1)["factorContributionStudy"]
        self.assertEqual(missing["observedRaceCount"], 9)
        self.assertTrue(all(g["raceCount"] == 9 and not g["ratesShown"]
                            for g in missing["scopeResults"]))

    @unittest.skipUnless(shutil.which("node"), "Node needed for browser contribution view")
    def test_optional_contribution_display_rejects_bad_counts_without_writes(self):
        from owner_100yen_review_ui import JS
        report = self.issue()
        names = JS[JS.index("const FACTOR_OUTCOME_FACTORS="):JS.index("function factorIdentity(")]
        helper = JS[JS.index("function renderFactorContribution("):JS.index("function saveFactorOutcomeReview(")]
        script = """
const assert=require('node:assert/strict'), report=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const el=(tag,text)=>({tag,text,children:[],append(...v){this.children.push(...v);},replaceChildren(){this.children=[];}});
const host=el('div',''),$=()=>host,table=(headers,rows)=>el('table',JSON.stringify([headers,rows]));
""" + names + helper + """
renderFactorContribution(report);
assert.equal(host.children.length,3);
assert.match(JSON.stringify(host),/10R未満/);
const no=structuredClone(report);delete no.factorContributionStudy;
renderFactorContribution(no);assert.match(host.children[0].text,/旧形式/);
const corrupt=structuredClone(report);
corrupt.factorContributionStudy.scopeResults[0].raceCount=100;
renderFactorContribution(corrupt);
assert.equal(host.children.length,1);
assert.match(host.children[0].text,/形式を確認できません/);
"""
        subprocess.run(["node","-e",script],input=json.dumps(report),
                       text=True,capture_output=True,check=True)

    def test_day_archive_verifies_multiple_days_without_equal_day_bias(self):
        from owner_factor_observation_receipts import FACTORS, _sign
        from owner_factor_outcome_review import verify_contribution_days
        receipts = []
        for day_number, n, mode in [(1,2,"good"),(2,3,"bad"),(3,5,"tie")]:
            day = f"209901{day_number:02d}"
            iso = f"2099-01-{day_number:02d}"
            captures, rows = [], []
            for race in range(1,n+1):
                snap = deepcopy(originals()[0]["snapshot"])
                snap.update(date=day, race=race, capturedAt=iso+"T09:00:00+09:00",
                            scheduledOffAt=iso+"T12:00:00+09:00")
                for horse in snap["horses"]:
                    k = horse["number"]-1
                    grade = "SABC"[k] if mode=="good" else "CBAS"[k] if mode=="bad" else "C"
                    horse["slots"] = [
                        [grade,10*10000*"CBAS".index(grade)] if key=="training"
                        else ["C",0] if key=="recent"
                        else ["未評価",None] for key in FACTORS
                    ]
                captures.append({"snapshot":snap,"signature":_sign(snap,SECRET)})
                rows.extend({"racekey":f"0599ab{race:02d}","racedate":day,
                             "horse_number":f"{i:02d}","order_of_finish":str(i)}
                            for i in range(1,5))
            after = datetime.fromisoformat(iso+"T13:00:00+09:00")
            report = issue_factor_outcomes(captures,rows,SECRET,day,now=after,source_read_count=1)
            receipt = report["factorContributionDayReceipt"]
            self.assertIsNotNone(receipt)
            for sensitive in ("horse_number","order_of_finish","horses","prestartSignature","track","racekey"):
                self.assertNotIn(sensitive,repr(receipt))
            receipts.append(receipt)
            before = datetime.fromisoformat(iso+"T11:00:00+09:00")
            self.assertIsNone(issue_factor_outcomes(captures,rows,SECRET,day,now=before,
                                                      source_read_count=1)["factorContributionDayReceipt"])
        old = deepcopy(receipts)
        short = verify_contribution_days(receipts[:2],SECRET)
        self.assertFalse(short["scopeResults"][0]["ratesShown"])
        cumulative = verify_contribution_days(receipts,SECRET)
        self.assertEqual(receipts,old)
        self.assertEqual(cumulative["verifiedDayCount"],3)
        self.assertEqual(cumulative["observedRaceCount"],10)
        self.assertEqual(cumulative["periodStart"],"20990101")
        self.assertEqual(cumulative["periodEnd"],"20990103")
        self.assertEqual(cumulative["providerCalls"],0)
        self.assertFalse(cumulative["formalScoreReady"])
        core = cumulative["scopeResults"][0]
        self.assertEqual(core["dayCount"],3)
        self.assertTrue(core["ratesShown"])
        for event in ("win","top3"):
            self.assertAlmostEqual(core["models"]["combined"][event]["agreement"],.45)
            self.assertAlmostEqual(core["models"]["combined"][event]["tieRate"],.5)
        for other in cumulative["scopeResults"][1:]:
            self.assertEqual(other["raceCount"],0)
            self.assertEqual(other["dayCount"],0)
            self.assertEqual(other["gradeHoldCount"],10)
            self.assertFalse(other["ratesShown"])
        changed=deepcopy(receipts)
        changed[0]["snapshot"]["scopeResults"][0]["models"]["combined"]["win"][0]-=1
        for invalid in (receipts+[receipts[0]], changed,
                        [{**receipts[0],"signature":"0"*64}], [], receipts*61):
            with self.assertRaises(FactorCaptureError):
                verify_contribution_days(invalid,SECRET)
        with self.assertRaises(FactorCaptureError):
            verify_contribution_days(receipts,"wrong-signing-secret-123")

    def test_context_archive_same_capture_legacy_and_hold(self):
        from owner_factor_observation_receipts import FACTORS, CLASS_VERSION, VERSION, _sign
        from owner_factor_outcome_review import (verify_contribution_days,
            CONTRIBUTION_SCOPES, _contribution_day_sign, CONTRIBUTION_DAY_VERSION,
            CONTRIBUTION_DAY_CONTEXT_LEGACY, _unpack_context_units)
        from owner_draw_weight_study import LOCK, CONTRACT, _sign as sign_draw
        receipts = []
        for d in range(1, 4):
            day, iso = f"209901{d:02d}", f"2099-01-{d:02d}"
            captures, rows, locks = [], [], []
            for race in range(1, 5):
                p = deepcopy(originals()[0]["snapshot"])
                p.update(date=day, race=race, version=CLASS_VERSION, raceClass="1勝クラス", capturedAt=iso+"T09:00:00+09:00",
                         scheduledOffAt=iso+"T12:00:00+09:00")
                for h in p["horses"]:
                    grade = "SABC"[h["number"]-1]
                    h["slots"] = [
                        [grade, 10*10000*"CBAS".index(grade)] if k=="training"
                        else ["C",0] if k in CONTRIBUTION_SCOPES["major5"]
                        else ["未評価",None] for k in FACTORS]
                captures.append({"snapshot":p,"signature":_sign(p,SECRET)})
                lock = {"version":LOCK,"contract":CONTRACT,"date":day,
                        "track":p["track"],"race":race,"runnerCount":p["runnerCount"],
                        "surface":"芝","distanceM":1600,"turn":"左","going":"良",
                        "capturedAt":p["capturedAt"],"scheduledOffAt":p["scheduledOffAt"],
                        "runners":[[h["number"],"inner","close"] for h in p["horses"]],
                        "researchOnly":True,"officialJraVerified":False,
                        "formalScoreReady":False,"actualPurchase":False}
                locks.append({"snapshot":lock,"signature":sign_draw(lock,SECRET,LOCK)})
                rows.extend({"racekey":f"0599ab{race:02d}","racedate":day,
                             "horse_number":f"{i:02d}","order_of_finish":str(i)}
                            for i in range(1,5))
            after = datetime.fromisoformat(iso+"T13:00:00+09:00")
            def issue(context):
                return issue_factor_outcomes(captures,rows,SECRET,day,now=after,
                    source_read_count=1,course_context_receipts=context)["factorContributionDayReceipt"]
            good = issue(locks)
            receipts.append(good)
            self.assertEqual(good["snapshot"]["scopeResults"][1]["raceCount"],4)
            self.assertEqual(good["snapshot"]["version"],CONTRIBUTION_DAY_VERSION)
            for dim in good["snapshot"]["contextDimensions"]:
                self.assertEqual(dim["holdCount"],0)
                self.assertEqual(dim["groups"][0]["raceCount"],4)
                self.assertEqual(len(dim["groups"][0]["units"]),44)
                self.assertNotIn("models",dim["groups"][0])
            shifted = deepcopy(locks)
            shifted[0]["snapshot"]["capturedAt"] = iso+"T09:01:00+09:00"
            shifted[0]["signature"] = sign_draw(shifted[0]["snapshot"],SECRET,LOCK)
            tampered = deepcopy(locks)
            tampered[0]["snapshot"]["surface"] = "ダート"
            for bad in (locks[1:], shifted, tampered, locks+[locks[0]]):
                held = issue(bad)["snapshot"]
                self.assertEqual(held["scopeResults"],good["snapshot"]["scopeResults"])
                self.assertEqual([x["holdCount"] for x in held["contextDimensions"]],[0,1,1,1,0,0])
            unknown=deepcopy(locks)
            unknown[0]["snapshot"]["going"]="未確認"
            unknown[0]["signature"]=sign_draw(unknown[0]["snapshot"],SECRET,LOCK)
            held=issue(unknown)["snapshot"]
            self.assertEqual([x["holdCount"] for x in held["contextDimensions"]],[0,0,0,1,0,0])
            old_capture=deepcopy(captures[0])
            old_capture["snapshot"].pop("raceClass");old_capture["snapshot"]["version"]=VERSION
            old_capture["signature"]=_sign(old_capture["snapshot"],SECRET)
            downgraded=issue_factor_outcomes([old_capture,*captures[1:]],rows,SECRET,day,now=after,
                     source_read_count=1,course_context_receipts=locks)["factorContributionDayReceipt"]["snapshot"]
            self.assertEqual([x["holdCount"] for x in downgraded["contextDimensions"]],[0,0,0,0,0,1])
        all_days = verify_contribution_days(receipts,SECRET)
        study = all_days["contextStudy"]
        self.assertEqual(study["eligibleRaceCount"],12)
        self.assertEqual(study["legacyRaceCount"],0)
        self.assertEqual(study["contextDayCount"],3)
        for dim, key in zip(study["dimensions"],("東京","芝","1401-1800","芝・良","4-7","1勝クラス")):
            self.assertEqual(dim["knownRaceCount"],12)
            g = dim["groups"][0]
            self.assertEqual((g["key"],g["raceCount"],g["dayCount"]),(key,12,3))
            self.assertTrue(g["ratesShown"])
            self.assertEqual(g["models"]["combined"]["win"]["agreement"],1)
            self.assertEqual(g["models"]["without_training"]["win"]["agreement"],.5)
            self.assertEqual(g["models"]["single_recent"]["win"]["tieRate"],1.)
        legacy = deepcopy(receipts[0])
        legacy["snapshot"].pop("contextDimensions")
        legacy["snapshot"]["version"] = "owner-factor-contribution-day-1"
        legacy["signature"] = _contribution_day_sign(legacy["snapshot"],SECRET)
        mixed = verify_contribution_days([legacy,*receipts[1:]],SECRET)
        self.assertEqual(mixed["scopeResults"],all_days["scopeResults"])
        self.assertEqual(mixed["contextStudy"]["legacyRaceCount"],4)
        for dim in mixed["contextStudy"]["dimensions"]:
            self.assertEqual(dim["knownRaceCount"],8)
            self.assertEqual(dim["contextHoldCount"],0)
            self.assertFalse(dim["groups"][0]["ratesShown"])
        older=deepcopy(receipts[1])
        older["snapshot"]["version"]=CONTRIBUTION_DAY_CONTEXT_LEGACY
        older["snapshot"]["contextDimensions"]=older["snapshot"]["contextDimensions"][:3]
        for dim in older["snapshot"]["contextDimensions"]:
            for group in dim["groups"]:
                group["models"]=_unpack_context_units(group.pop("units"))
        older["signature"]=_contribution_day_sign(older["snapshot"],SECRET)
        three_records=[legacy,older,receipts[2]]
        three=verify_contribution_days(three_records,SECRET)
        self.assertEqual(three["scopeResults"],all_days["scopeResults"])
        for i,dim in enumerate(three["contextStudy"]["dimensions"]):
            self.assertEqual(dim["knownRaceCount"],8 if i<3 else 4)
            self.assertEqual(dim["olderFormatRaceCount"],4 if i<3 else 8)
            self.assertEqual(dim["contextHoldCount"],0)
            self.assertFalse(dim["groups"][0]["ratesShown"])
        if shutil.which("node"):
            from owner_100yen_review_ui import JS
            names=JS[JS.index("const FACTOR_OUTCOME_FACTORS="):JS.index("function factorIdentity(")]
            helper=JS[JS.index("const FACTOR_CONTRIBUTION_ARCHIVE_KEY="):JS.index("function renderFactorContribution(")]
            harness="""
const assert=require('node:assert/strict'),data=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const nodes=new Map();
const el=(tag,text)=>({tag,textContent:text,children:[],append(...v){this.children.push(...v);},replaceChildren(){this.children=[];}});
const $=key=>{if(!nodes.has(key))nodes.set(key,el('div',''));return nodes.get(key);};
const table=(headers,rows)=>({headers,rows});
""" + names + helper + """
renderVerifiedContributionArchive(data.all,data.receipts);
const html=JSON.stringify($('factorContributionArchiveRows'));
assert.match(html,/東京.*12R・3日/);assert.match(html,/1401-1800m/);
assert.match(html,/100.0%/);assert.match(html,/芝・良/);assert.match(html,/4-7頭/);assert.match(html,/1勝クラス/);
assert.match(html,/同点 100.0%／100.0%/);
renderVerifiedContributionArchive(data.mixed,data.mixedReceipts);
assert.match(JSON.stringify($('factorContributionArchiveRows')),/旧形式 4R/);
renderVerifiedContributionArchive(data.three,data.threeRecords);
assert.match(JSON.stringify($('factorContributionArchiveRows')),/旧形式 8R/);
const badLegacy=structuredClone(data.three);badLegacy.contextStudy.dimensions[4].olderFormatRaceCount--;
assert.throws(()=>renderVerifiedContributionArchive(badLegacy,data.threeRecords));
const wrong=structuredClone(data.all);wrong.contextStudy.dimensions[0].groups[0].models.combined.win.agreement=.9;
assert.throws(()=>renderVerifiedContributionArchive(wrong,data.receipts));
"""
            subprocess.run(["node","-e",harness],input=json.dumps(
                {"all":all_days,"receipts":receipts,"mixed":mixed,
                 "mixedReceipts":[legacy,*receipts[1:]],"three":three,"threeRecords":three_records}),text=True,capture_output=True,check=True)
        altered = deepcopy(receipts)
        altered[0]["snapshot"]["contextDimensions"][1]["groups"][0]["key"] = "ダート"
        with self.assertRaises(FactorCaptureError):
            verify_contribution_days(altered,SECRET)
        malformed = deepcopy(receipts)
        malformed[0]["snapshot"]["contextDimensions"][0]["groups"][0]["units"][0] = -1
        malformed[0]["signature"] = _contribution_day_sign(malformed[0]["snapshot"],SECRET)
        with self.assertRaises(FactorCaptureError):
            verify_contribution_days(malformed,SECRET)
        inconsistent=deepcopy(receipts)
        # Legal-looking bucket values that disagree with a fully covered parent.
        inconsistent[0]["snapshot"]["contextDimensions"][0]["groups"][0]["units"][0] -= 1000
        inconsistent[0]["signature"]=_contribution_day_sign(inconsistent[0]["snapshot"],SECRET)
        with self.assertRaises(FactorCaptureError):
            verify_contribution_days(inconsistent,SECRET)

    @unittest.skipUnless(shutil.which("node"), "Node needed for temporal archive comparison")
    def test_contribution_archive_fixed_temporal_split(self):
        from owner_factor_observation_receipts import FACTORS, CLASS_VERSION, VERSION, _sign
        from owner_factor_outcome_review import (verify_contribution_days,
            CONTRIBUTION_SCOPES, _contribution_day_sign, CONTRIBUTION_DAY_VERSION,
            CONTRIBUTION_DAY_CONTEXT_LEGACY, _unpack_context_units)
        from owner_draw_weight_study import LOCK, CONTRACT, _sign as sign_draw
        receipts = []
        for d in range(1, 8):
            day, iso = f"209901{d:02d}", f"2099-01-{d:02d}"
            captures, rows, locks = [], [], []
            for race in range(1, 5 if d < 7 else 2):
                p = deepcopy(originals()[0]["snapshot"])
                p.update(date=day, race=race, version=CLASS_VERSION, raceClass="2勝クラス" if d==5 else "1勝クラス", capturedAt=iso+"T09:00:00+09:00",
                         scheduledOffAt=iso+"T12:00:00+09:00")
                for h in p["horses"]:
                    grade = "SABC"[h["number"]-1]
                    h["slots"] = [
                        [grade, 10*10000*"CBAS".index(grade)] if k=="training"
                        else ["C",0] if k in CONTRIBUTION_SCOPES["major5"]
                        else ["未評価",None] for k in FACTORS]
                captures.append({"snapshot":p,"signature":_sign(p,SECRET)})
                lock = {"version":LOCK,"contract":CONTRACT,"date":day,
                        "track":p["track"],"race":race,"runnerCount":p["runnerCount"],
                        "surface":"芝","distanceM":1600,"turn":"左","going":"良",
                        "capturedAt":p["capturedAt"],"scheduledOffAt":p["scheduledOffAt"],
                        "runners":[[h["number"],"inner","close"] for h in p["horses"]],
                        "researchOnly":True,"officialJraVerified":False,
                        "formalScoreReady":False,"actualPurchase":False}
                locks.append({"snapshot":lock,"signature":sign_draw(lock,SECRET,LOCK)})
                rows.extend({"racekey":f"0599ab{race:02d}","racedate":day,
                             "horse_number":f"{i:02d}","order_of_finish":str(5-i if 4<=d<=6 else i)}
                            for i in range(1,5))
            after = datetime.fromisoformat(iso+"T13:00:00+09:00")
            receipts.append(issue_factor_outcomes(captures,rows,SECRET,day,now=after,
                source_read_count=1,course_context_receipts=locks)["factorContributionDayReceipt"])
        verified=verify_contribution_days(receipts,SECRET)
        mixed=deepcopy(receipts)
        mixed[0]["snapshot"].pop("contextDimensions")
        mixed[0]["snapshot"]["version"]="owner-factor-contribution-day-1"
        mixed[0]["signature"]=_contribution_day_sign(mixed[0]["snapshot"],SECRET)
        mixed[3]["snapshot"]["version"]=CONTRIBUTION_DAY_CONTEXT_LEGACY
        mixed[3]["snapshot"]["contextDimensions"]=mixed[3]["snapshot"]["contextDimensions"][:3]
        for dim in mixed[3]["snapshot"]["contextDimensions"]:
            for group in dim["groups"]:
                group["models"]=_unpack_context_units(group.pop("units"))
        mixed[3]["signature"]=_contribution_day_sign(mixed[3]["snapshot"],SECRET)
        mixed_verified=verify_contribution_days(mixed,SECRET)
        from owner_100yen_review_ui import JS
        names=JS[JS.index("const FACTOR_OUTCOME_FACTORS="):JS.index("function factorIdentity(")]
        helper=JS[JS.index("const FACTOR_CONTRIBUTION_ARCHIVE_KEY="):JS.index("function renderFactorContribution(")]
        harness="""
const assert=require('node:assert/strict'),data=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const nodes=new Map();
const el=(tag,text)=>({tag,textContent:text,children:[],append(...v){this.children.push(...v);},replaceChildren(){this.children=[];}});
const $=key=>{if(!nodes.has(key))nodes.set(key,el('div',''));return nodes.get(key);};
const table=(headers,rows)=>({headers,rows});
const localStorage={getItem(){throw Error('unexpected storage read');},setItem(){throw Error('unexpected storage write');}};
""" + names + helper + """
const records=data.receipts.slice().reverse(),before=JSON.stringify(records);
const snapshots=records.map(contributionArchiveDay),study=contributionTemporalStudy(snapshots);
assert.deepEqual(study.earlyDates,['20990101','20990102','20990103']);
assert.deepEqual(study.lateDates,['20990104','20990105','20990106','20990107']);
const early=study.early.scopes[1],late=study.late.scopes[1];
assert.deepEqual([early.raceCount,early.dayCount,late.raceCount,late.dayCount],[12,3,13,4]);
assert.equal(contributionTemporalReady(early),true);assert.equal(contributionTemporalReady(late),true);
const a=contributionTemporalMetrics(early,'training','win'),b=contributionTemporalMetrics(late,'training','win');
assert.ok(Math.abs(a.single-1)<1e-8);assert.ok(Math.abs(a.delta-.5)<1e-8);
assert.ok(Math.abs(b.single-1/13)<1e-8);assert.ok(Math.abs(b.delta-(1/13-.5))<1e-8);
assert.equal(contributionTemporalDirection(a.delta,b.delta),'反転');
assert.equal(contributionTemporalDirection(.005,.2),'正方向継続');
assert.equal(contributionTemporalDirection(-.005,-.2),'負方向継続');
assert.equal(contributionTemporalDirection(.004,-.004),'小差');
assert.equal(contributionTemporalDirection(.004,-.02),'方向保留');
const eg=study.early.dims[5].groups.get('1勝クラス'),lg=study.late.dims[5].groups.get('1勝クラス');
assert.equal(eg.raceCount,12);assert.equal(lg.raceCount,9);
assert.equal(contributionTemporalReady(lg),false);
const held=JSON.stringify(contributionTemporalPair('1勝クラス',eg,lg,CONTRIBUTION_DAY_SCOPES[1][1]));
assert.match(held,/比較保留/);assert.doesNotMatch(held,/除外差/);
const few=JSON.stringify(contributionTemporalSection(snapshots.slice(0,5)));
assert.match(few,/6開催日以上まで保留/);assert.doesNotMatch(few,/単独 /);
assert.throws(()=>contributionTemporalStudy([snapshots[0],snapshots[0]]));
renderVerifiedContributionArchive(data.verified,records);
const html=JSON.stringify($('factorContributionArchiveRows'));
assert.match(html,/開催日順の前半・後半比較（事後再現性）/);
assert.match(html,/前半 20990101〜20990103（3日）／後半 20990104〜20990107（4日）/);
assert.match(html,/前半 12R・3日／後半 13R・4日/);
assert.match(html,/除外差 \\+50.0pt→-42.3pt（反転）/);
assert.match(html,/発行時刻は保存していない/);
assert.equal(JSON.stringify(records),before);
const mixedStudy=contributionTemporalStudy(data.mixed.map(contributionArchiveDay));
assert.equal(mixedStudy.early.dims[3].older,4);assert.equal(mixedStudy.late.dims[3].older,4);
assert.equal(mixedStudy.early.dims[0].older,4);assert.equal(mixedStudy.late.dims[0].older,0);
assert.equal(mixedStudy.early.scopes[1].raceCount,12);
assert.equal(mixedStudy.late.scopes[1].raceCount,13);
renderVerifiedContributionArchive(data.mixedVerified,data.mixed);
assert.match(JSON.stringify($('factorContributionArchiveRows')),/前半：旧形式 4R・未確認 0R／後半：旧形式 4R・未確認 0R/);
"""
        result=subprocess.run(["node","-e",harness],input=json.dumps(
            {"verified":verified,"receipts":receipts,"mixed":mixed,
             "mixedVerified":mixed_verified}),text=True,capture_output=True)
        self.assertEqual(result.returncode,0,result.stderr)

    @unittest.skipUnless(shutil.which("node"), "Node needed for day archive store test")
    def test_anonymous_day_store_is_first_write_and_does_not_touch_other_keys(self):
        from owner_100yen_review_ui import JS
        first=self.issue()
        # The fixture has full evaluation of core2. If it is missing, the
        # earlier test exercises the held path while this test needs a record.
        self.assertIsNotNone(first["factorContributionDayReceipt"])
        from owner_factor_outcome_review import verify_contribution_days
        verified=verify_contribution_days([first["factorContributionDayReceipt"]],SECRET)
        names=JS[JS.index("const FACTOR_OUTCOME_FACTORS="):JS.index("function factorIdentity(")]
        helper=JS[JS.index("const FACTOR_CONTRIBUTION_ARCHIVE_KEY="):JS.index("function renderFactorContribution(")]
        script="""
const assert=require('node:assert/strict'),data=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const storage=new Map([['existing','untouched']]),nodes=new Map();
const el=(tag,text)=>({tag,textContent:text,children:[],append(...v){this.children.push(...v);},replaceChildren(){this.children=[];}});
const $=key=>{if(!nodes.has(key))nodes.set(key,el('div',''));return nodes.get(key);};
const localStorage={getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,v)};
""" + names + helper + """
renderContributionArchiveLocal();assert.equal($('factorContributionArchiveVerify').disabled,true);
saveContributionArchiveDay(data.first);
const raw=localStorage.getItem(FACTOR_CONTRIBUTION_ARCHIVE_KEY);
assert.ok(raw);
assert.equal(contributionArchiveLocal().records.length,1);
assert.equal($('factorContributionArchiveVerify').disabled,false);
saveContributionArchiveDay(data.first);
assert.equal(localStorage.getItem(FACTOR_CONTRIBUTION_ARCHIVE_KEY),raw);
assert.match($('factorContributionArchiveStatus').textContent,/初回集計を維持/);
renderVerifiedContributionArchive(data.verified,contributionArchiveLocal().records);
assert.match($('factorContributionArchiveStatus').textContent,/署名確認 1日/);
assert.match(JSON.stringify($('factorContributionArchiveRows')),/10R・3日未満/);
const oldFormat=structuredClone(data.first.factorContributionDayReceipt);
oldFormat.snapshot.version='owner-factor-contribution-day-1';
delete oldFormat.snapshot.contextDimensions;
assert.equal(contributionArchiveDay(oldFormat).version,'owner-factor-contribution-day-1');
const badContext=structuredClone(data.first.factorContributionDayReceipt);
badContext.snapshot.contextDimensions[0].holdCount=1;
assert.throws(()=>contributionArchiveDay(badContext));
const pending=structuredClone(data.first);pending.pendingReasonCounts.beforeOff=1;
saveContributionArchiveDay(pending);
assert.equal(localStorage.getItem(FACTOR_CONTRIBUTION_ARCHIVE_KEY),raw);
const corrupt=structuredClone(data.verified);corrupt.scopeResults[0].raceCount=99;
assert.throws(()=>renderVerifiedContributionArchive(corrupt,contributionArchiveLocal().records));
const bad='[invalid';localStorage.setItem(FACTOR_CONTRIBUTION_ARCHIVE_KEY,bad);
saveContributionArchiveDay(data.first);
assert.equal(localStorage.getItem(FACTOR_CONTRIBUTION_ARCHIVE_KEY),bad);
assert.equal(localStorage.getItem('existing'),'untouched');
"""
        subprocess.run(["node","-e",script],
            input=json.dumps({"first":first,"verified":verified}),
            text=True,capture_output=True,check=True)

    def test_partial_duplicate_roster_withdrawal_and_preoff_hold(self):
        for rows in (results()[:3],
                     results()+[results()[0]],
                     results()[:3]+[{**results()[3],"horse_number":"05"}],
                     results()[:3]+[{**results()[3],"order_of_finish":"3"}],
                     results()[:3]+[{**results()[3],"trouble_classification":"1"}],
                     results()[:3]+[{**results()[3],"racekey":"0599bb01"}]):
            with self.subTest(rows=rows):
                report=self.issue(rows)
                self.assertEqual(report["observedRaceCount"],0)
                self.assertEqual(report["pendingRaceCount"],1)
                self.assertFalse(report["receipts"])
        self.assertEqual(self.issue(now=BEFORE)["observedRaceCount"],0)
        self.assertEqual(self.issue([],now=BEFORE,source_read_count=0)["observedRaceCount"],0)
        with self.assertRaises(FactorCaptureError):
            self.issue(source_read_count=0)

    def test_pending_reasons_are_exhaustive_and_exclusive(self):
        cases = [
            ("beforeOff", results(), BEFORE, 1),
            ("sourceNotRead", [], AFTER, 0),
            ("resultMissing", [], AFTER, 1),
            ("raceIdentityConflict", results()[:3]+[{**results()[3],"racekey":"0599bb01"}], AFTER, 1),
            ("runnerMismatch", results()[:3], AFTER, 1),
            ("runnerMismatch", results()[:3]+[{**results()[3],"horse_number":"05"}], AFTER, 1),
            ("finishIncomplete", results()+[results()[0]], AFTER, 1),
            ("finishIncomplete", results()[:3]+[{**results()[3],"order_of_finish":"3"}], AFTER, 1),
            ("finishIncomplete", results()[:3]+[{**results()[3],"trouble_classification":"1"}], AFTER, 1),
        ]
        expected = {"beforeOff","sourceNotRead","resultMissing","raceIdentityConflict",
                    "runnerMismatch","finishIncomplete"}
        for reason, rows, now, read in cases:
            with self.subTest(reason=reason):
                report = self.issue(rows, now=now, source_read_count=read)
                self.assertEqual(report["observedRaceCount"], 0)
                self.assertEqual(report["pendingRaceCount"], 1)
                self.assertEqual(report["pendingReasonCounts"],
                                 {key:int(key==reason) for key in expected})
        report = self.issue()
        self.assertEqual(report["pendingReasonCounts"], dict.fromkeys(expected, 0))
        # A race before off is held for that reason, even with no source read.
        self.assertEqual(self.issue([], now=BEFORE, source_read_count=0)
                         ["pendingReasonCounts"]["beforeOff"], 1)

    def test_tampering_and_wrong_day_cannot_verify(self):
        orig = originals()
        row = self.issue()["receipts"][0]
        bad = deepcopy(row)
        # Move the training win to another band; all totals still valid but HMAC fails.
        bad["snapshot"]["counts"][0][0][1] = 1
        bad["snapshot"]["counts"][0][3][1] = 0
        for candidates in ([bad], [row,row], [{**row,"signature":"f"*64}]):
            with self.assertRaises(FactorCaptureError):
                verify_factor_outcomes(candidates,orig,SECRET,DAY)
        wrong = deepcopy(orig)
        wrong[0]["signature"]="0"*64
        with self.assertRaises(FactorCaptureError):
            issue_factor_outcomes(wrong,results(),SECRET,DAY,now=AFTER,source_read_count=1)

    @unittest.skipUnless(shutil.which("node"), "Node needed for browser metric test")
    def test_equal_race_agreement_temporal_split_and_policy_labels(self):
        src=(Path(__file__).resolve().parents[1]/"scripts"/"owner_100yen_review_ui.py").read_text(encoding="utf-8")
        names=src[src.index("const FACTOR_OUTCOME_FACTORS="):src.index("function factorIdentity(")]
        metrics=src[src.index("const FACTOR_STUDY_RESEARCH_WEIGHTS="):src.index("function renderFactorWeightStudy(")]
        harness = """
const assert=require('node:assert/strict'), policy=JSON.parse(require('fs').readFileSync(0,'utf8'));
""" + names + metrics + """
assert.deepEqual(FACTOR_STUDY_RESEARCH_WEIGHTS,FACTOR_OUTCOME_FACTORS.map(k=>policy.research[k]));
assert.deepEqual(FACTOR_STUDY_APPROVED_RAW,FACTOR_OUTCOME_FACTORS.map(k=>policy.approved[k]));
assert.equal(FACTOR_STUDY_RAW_TOTAL,105);
const good=[[1,1,1,1],[1,0,1,1],[1,0,0,1],[1,0,0,0],[0,0,0,0]];
const bad=[[5,0,0,0],[1,0,0,1],[1,0,1,1],[1,1,1,1],[0,0,0,0]];
const tied=[[0,0,0,0],[4,1,2,3],[0,0,0,0],[0,0,0,0],[0,0,0,0]];
const missing=[[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0],[4,1,2,3]];
assert.equal(factorGradeAgreement(good,1),1);assert.equal(factorGradeAgreement(good,3),1);
assert.equal(factorGradeAgreement(bad,1),0);assert.equal(factorGradeAgreement(bad,3),0);
assert.equal(factorGradeAgreement(tied,1),0.5);assert.equal(factorGradeAgreement(tied,3),0.5);
assert.equal(factorGradeAgreement(missing,1),null);assert.equal(factorGradeAgreement(missing,3),null);
const make=(date,cells)=>({snapshot:{date,runnerCount:cells.reduce((n,c)=>n+c[0],0),
 counts:Array.from({length:10},(_,i)=>i===0?cells:[[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0],
   [cells.reduce((n,c)=>n+c[0],0),1,2,3]])}});
const rows=[make('20990103',bad),make('20990101',good),make('20990102',tied),make('20990104',missing)];
const balanced=factorAgreementSlice(rows.slice(0,2),0);assert.equal(balanced.races,2);
assert.equal(balanced.win,0.5);assert.equal(balanced.top3,0.5); // equal race, not equal horse-pair weighting
const temporal=factorTemporalSplit(rows);assert.deepEqual(temporal.earlyDates,['20990101','20990102']);
assert.deepEqual(temporal.lateDates,['20990103','20990104']);
assert.equal(factorTemporalSplit(rows.slice(0,1)).later.length,0);
const pre=new Map(rows.map((r,i)=>[String(i),{snapshot:{runnerCount:r.snapshot.runnerCount,
 horses:Array.from({length:r.snapshot.runnerCount},()=>({slots:Array.from({length:10},(_,j)=>[j===0&&i!==3?'S':'未評価',null])}))}}]));
const study=factorWeightStudy(pre,rows);
assert.equal(study.saved,4);assert.equal(study.compared,4);
const training=study.factors[0],pedigree=study.factors[5];
assert.equal(training.whole.races,3);assert.equal(training.whole.varied,2);
assert.equal(training.whole.win,0.5);assert.equal(training.whole.top3,0.5);
assert.equal(training.early.win,0.75);assert.equal(training.late.win,0);
assert.equal(training.assessed,16);assert.equal(training.completeSaved,3);
assert.equal(training.enough,false);assert.equal(training.status,'比較件数不足');
assert.equal(pedigree.whole.win,null);assert.equal(pedigree.status,'未評価（採点未実施）');
assert.equal(factorStudyRate(null),'未集計');
"""
        subprocess.run(["node","-e",harness], input=json.dumps(
            {"research":OWNER_FORMAL_FACTORS,"approved":OWNER_APPROVED_RAW_FACTORS}),
            text=True,check=True,capture_output=True)

    @unittest.skipUnless(shutil.which("node"), "Node needed for sample coverage test")
    def test_sample_coverage_uses_saved_races_and_reports_selection_difference(self):
        src=(Path(__file__).resolve().parents[1]/"scripts"/"owner_100yen_review_ui.py").read_text(encoding="utf-8")
        self.assertIn('id="factorSampleCoverageRows"', src)
        identity=src[src.index("function factorIdentity("):src.index("function factorLocalList(")]
        helpers=src[src.index("function factorSampleCoverage("):src.index("function showFactorOutcomeHistory(")]
        harness=r"""
const assert=require('node:assert/strict');
const nodes=new Map(),el=(tag,text)=>({tag,textContent:text,children:[],
 append(...items){this.children.push(...items)},replaceChildren(){this.children=[]}});
const $=id=>{if(!nodes.has(id))nodes.set(id,el('div',''));return nodes.get(id);};
""" + identity + helpers + r"""
const rec=(date,track,race,runnerCount)=>({snapshot:{date,track,race,runnerCount}});
const a=rec('20990101','東京',1,8),b=rec('20990101','東京',2,16),
 c=rec('20990102','中山',1,12),d=rec('20990102','中山',2,6);
const all=[a,b,c,d],saved=new Map(all.map(r=>[factorIdentity(r.snapshot),r]));
const observed=[a,b,c];
const overall=factorSampleCoverage(saved,observed),today=factorSampleCoverage(saved,observed,'20990102');
assert.equal(overall.saved,4);assert.equal(overall.matched,3);
assert.equal(overall.tracks.length,2);assert.equal(overall.fields.length,4);
const tokyo=overall.tracks.find(r=>r.key==='東京'),nakayama=overall.tracks.find(r=>r.key==='中山');
assert.equal(tokyo.saved,2);assert.equal(tokyo.matched,2);assert.equal(tokyo.savedHeads,24);
assert.equal(tokyo.coverage,1);assert.ok(Math.abs(tokyo.shareChange-100/6)<1e-9);
assert.equal(nakayama.saved,2);assert.equal(nakayama.matched,1);assert.equal(nakayama.savedHeads,18);
assert.equal(nakayama.matchedHeads,12);assert.equal(nakayama.coverage,.5);
assert.ok(Math.abs(nakayama.shareChange+100/6)<1e-9);
assert.equal(today.saved,2);assert.equal(today.matched,1);
assert.equal(today.tracks.length,1);assert.equal(today.tracks[0].shareChange,0);
assert.equal(today.fields.find(r=>r.key==='4〜7頭').coverage,0);
assert.equal(factorSampleCoverage(saved,[]).tracks[0].shareChange,null);
assert.equal(factorSampleCoverage(saved,observed,'20990103').tracks.length,0);
assert.deepEqual(overall.dates.map(r=>r.key),['20990102','20990101']);
renderFactorSampleCoverage(saved,observed,'20990102');
const host=$('factorSampleCoverageRows');
assert.equal(host.children.length,2);
assert.match(host.children[0].children[0].textContent,/1\/2R（50.0%）/);
assert.match(host.children[1].children[0].textContent,/3\/4R（75.0%）/);
const tracks=host.children[1].children[1];
assert.match(tracks.children[1].textContent,/東京：全頭照合 2\/2R.*24\/24頭.*\+16.7pt/);
assert.match(tracks.children[2].textContent,/中山：全頭照合 1\/2R.*12\/18頭.*-16.7pt/);
renderFactorSampleCoverage(saved,[],'20990103');
assert.match(host.children[0].children[1].textContent,/研究記録がありません/);
assert.match(host.children[1].children[1].children[1].textContent,/構成差 未集計/);
"""
        subprocess.run(["node","-e",harness],text=True,check=True,capture_output=True)

    @unittest.skipUnless(shutil.which("node"), "Node needed for device-storage test")
    def test_device_aggregate_and_first_write(self):
        first = self.issue()
        later = self.issue(list(reversed(results())),
                           now=datetime.fromisoformat("2099-01-01T14:00:00+09:00"))
        src=(Path(__file__).resolve().parents[1]/"scripts"/"owner_100yen_review_ui.py").read_text(encoding="utf-8")
        block=src[src.index("const FACTOR_PRESTART_KEY="):src.index("let preliminaryRequest=0;")]
        harness = """
const assert=require('node:assert/strict'), data=JSON.parse(require('fs').readFileSync(0,'utf8'));
const storage=new Map(), nodes=new Map();
const localStorage={getItem:key=>storage.get(key)??null,setItem:(key,value)=>storage.set(key,value)};
const el=(tag,text)=>({tag,textContent:text,children:[],append(...items){this.children.push(...items)},replaceChildren(){this.children=[]}});
const $=key=>{if(!nodes.has(key))nodes.set(key,el('div',''));return nodes.get(key);};
""" + block + """
localStorage.setItem(FACTOR_PRESTART_KEY,JSON.stringify(data.prestart));
localStorage.setItem('keiba-nine-owner-server-receipts-v1','unchanged-original');
const initial=storage.get(FACTOR_PRESTART_KEY);
const reasonCounts={beforeOff:0,sourceNotRead:0,resultMissing:1,raceIdentityConflict:0,runnerMismatch:0,finishIncomplete:0};
const pending={...data.first,observedRaceCount:0,pendingRaceCount:1,receipts:[],pendingReasonCounts:reasonCounts};
assert.match(factorPendingReasonNote(pending),/対象Rの成績なし 1R/);
saveFactorOutcomeReview(pending,data.prestart,'2099-01-01');
assert.match($('factorOutcomeStatus').textContent,/対象Rの成績なし 1R/);
assert.equal(storage.get(FACTOR_OUTCOME_KEY),undefined);
const invalid=structuredClone(data.first);invalid.pendingReasonCounts.resultMissing=1;
assert.throws(()=>saveFactorOutcomeReview(invalid,data.prestart,'2099-01-01'));
assert.equal(storage.get(FACTOR_OUTCOME_KEY),undefined);
const old={...pending};delete old.pendingReasonCounts;
assert.match(factorPendingReasonNote(old),/旧形式/);
assert.throws(()=>factorPendingReasonNote({...pending,sourceReadCount:0}));
showFactorOutcomeHistory('2099-01-01');
assert.equal(localStorage.getItem(FACTOR_OUTCOME_KEY),null);
assert.match($('factorWeightStatus').textContent,/発走前保存 1R・4頭／照合 0R/);
assert.match($('factorSampleCoverageRows').children[0].children[0].textContent,/全頭照合 0\/1R/);
assert.equal(storage.get(FACTOR_PRESTART_KEY),initial);
saveFactorOutcomeReview(data.first,data.prestart,'2099-01-01');
const first=localStorage.getItem(FACTOR_OUTCOME_KEY);
assert.ok(first);
const pre=factorPrestartIndex(),hist=factorOutcomeHistory(pre);
assert.equal(hist.rows.length,1);
assert.deepEqual(totalsForFactorOutcomes(hist.rows)[0][3],[1,1,1,1]);
assert.match($('factorWeightStatus').textContent,/照合 1R・4頭/);
assert.match($('factorSampleCoverageRows').children[0].children[0].textContent,/全頭照合 1\/1R/);
const w=factorWeightStudy(pre,hist.rows);
assert.equal(w.factors[0].whole.win,0);
assert.equal(w.factors[4].whole.win,null);
assert.equal(w.factors[4].assessed,0);
saveFactorOutcomeReview(data.later,data.prestart,'2099-01-01');
assert.equal(localStorage.getItem(FACTOR_OUTCOME_KEY),first);
const bad=structuredClone(data.later);bad.receipts[0].snapshot.counts[0][0][0]=2;
assert.throws(()=>saveFactorOutcomeReview(bad,data.prestart,'2099-01-01'));
assert.equal(localStorage.getItem(FACTOR_OUTCOME_KEY),first);
assert.equal(storage.get(FACTOR_PRESTART_KEY),initial);
assert.equal(storage.get('keiba-nine-owner-server-receipts-v1'),'unchanged-original');
"""
        subprocess.run(["node","-e",harness], input=json.dumps(
            {"prestart":originals(),"first":first,"later":later}),
            text=True,check=True,capture_output=True)


if __name__ == "__main__":
    unittest.main()
