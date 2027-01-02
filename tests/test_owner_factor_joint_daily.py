"""Current-read anonymous exact pair-group study; offline synthetic only."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_factor_observation_receipts import FACTORS, WEIGHTS, VERSION, OWNER_FORMAL_POLICY_VERSION, _sign
from owner_factor_outcome_review import issue_factor_outcomes, verify_factor_outcomes, verify_joint_days, JOINT_SCALE
from owner_factor_observation_receipts import FactorCaptureError

DAY = "20261219"
SECRET = "synthetic-joint-daily-test-key-not-deployed"
NOW = "2026-12-19T07:00:00Z"


def fixture():
    records, rows = [], []
    for race in range(1, 13):
        horses = []
        for h in range(4):
            slots = []
            for i, k in enumerate(FACTORS):
                if i not in (0, 1, 2, 3, 4) or (race == 12 and i == 1):
                    slots.append(["未評価", None])
                    continue
                grade_index = [0, 2, 1, 3][h] if i in (1, 3) and race != 11 else h
                slots.append(["SABC"[grade_index], ((3 - grade_index) * WEIGHTS[k] // 3) * 10000])
            horses.append({"number": h + 1, "slots": slots})
            rows.append({"racekey": f"092611{race:02d}", "racedate": DAY,
                         "horse_number": f"{h+1:02d}", "order_of_finish": str(h+1)})
        snap = {"version": VERSION, "policyVersion": OWNER_FORMAL_POLICY_VERSION,
                "date": DAY, "track": "阪神", "race": race, "capturedAt": "2026-12-19T02:00:00Z",
                "scheduledOffAt": "2026-12-19T04:00:00Z", "sourceKind": "same-request-seven-factor-research",
                "status": "partial", "factorKeys": list(FACTORS), "runnerCount": 4, "horses": horses,
                "researchOnly": True, "formalScoreReady": False, "officialJraVerified": False,
                "actualPurchase": False}
        records.append({"snapshot": snap, "signature": _sign(snap, SECRET)})
    return records, rows


def signed_context(prestart, going="良", surface="芝", distance=1600):
    from owner_draw_weight_study import LOCK, CONTRACT, _sign as sign_draw
    p = prestart["snapshot"]
    snap = {k: p[k] for k in ("date", "track", "race", "capturedAt", "scheduledOffAt", "runnerCount")}
    snap.update(version=LOCK, contract=CONTRACT, surface=surface, distanceM=distance,
                turn="右", going=going, runners=[[1,"inner","close"], [2,"middle","close"],
                [3,"middle","close"], [4,"outer","close"]], researchOnly=True,
                officialJraVerified=False, formalScoreReady=False, actualPurchase=False)
    return {"snapshot": snap, "signature": sign_draw(snap, SECRET, LOCK)}


class OwnerJointDailyTests(unittest.TestCase):
    def test_admission_exact_groups_and_no_new_storage(self):
        records, rows = fixture()
        before = copy.deepcopy(records)
        report = issue_factor_outcomes(records, rows, SECRET, DAY, now=NOW, source_read_count=1)
        self.assertEqual(records, before)
        self.assertEqual(report["observedRaceCount"], 12)
        self.assertEqual(report["additionalProviderReads"], 0)
        self.assertEqual(len(verify_factor_outcomes(report["receipts"], records, SECRET, DAY)), 12)
        study = report["factorJointDailyStudy"]
        self.assertFalse(study["stored"])
        self.assertEqual(study["additionalProviderReads"], 0)
        self.assertEqual(study["observedRaceCount"], 12)
        a = study["pairResults"][0]
        self.assertEqual((a["raceCount"], a["gradeHoldCount"], a["groupHoldCount"]), (10, 1, 1))
        self.assertEqual(a["overlap"], {"both": 12, "left": 10, "right": 10, "neither": 12})
        self.assertEqual(a["groups"]["both"], {"heads": 10, "wins": 10, "top3": 10,
                                                "meanWin": 1.0, "meanTop3": 1.0})
        self.assertEqual(a["groups"]["one"], {"heads": 20, "wins": 0, "top3": 20,
                                               "meanWin": 0.0, "meanTop3": 1.0})
        self.assertEqual(a["groups"]["neither"]["top3"], 0)
        self.assertEqual(study["pairResults"][1]["raceCount"], 11)
        self.assertNotIn("factorJointDailyStudy", report["receipts"][0]["snapshot"])
        raw = json.dumps(study, ensure_ascii=False)
        for sensitive in ("阪神", "horse_number", "horses", "order_of_finish", "signature", "runnerCount"):
            self.assertNotIn(sensitive, raw)
        missing = issue_factor_outcomes(records, rows[1:], SECRET, DAY, now=NOW, source_read_count=1)
        self.assertEqual(missing["pendingReasonCounts"]["runnerMismatch"], 1)
        a = missing["factorJointDailyStudy"]["pairResults"][0]
        self.assertEqual(a["raceCount"], 9)
        self.assertFalse(a["ratesShown"])
        self.assertIsNone(a["groups"]["both"]["meanWin"])
        none = issue_factor_outcomes(records, [], SECRET, DAY, now=NOW, source_read_count=0)
        self.assertEqual(none["factorJointDailyStudy"]["observedRaceCount"], 0)
        self.assertEqual(none["factorJointDailyStudy"]["pairResults"][0]["raceCount"], 0)

    def test_joint_archive_distinct_days_exact_race_weights(self):
        self.assertEqual(JOINT_SCALE, 12252240)
        days = []
        for day, count in (("20261219", 3), ("20261220", 4), ("20261226", 5)):
            pre, rows = fixture()
            date = day[:4] + "-" + day[4:6] + "-" + day[6:]
            for row in pre:
                s = row["snapshot"]
                s["date"] = day
                for key in ("capturedAt", "scheduledOffAt"):
                    s[key] = date + s[key][10:]
                row["signature"] = _sign(s, SECRET)
            for row in rows:
                row["racedate"] = day
            # A different winner on the longest day: race-weighted, not day-weighted.
            if count == 5:
                for row in rows:
                    if row["horse_number"] == "01":
                        row["order_of_finish"] = "4"
                    elif row["horse_number"] == "04":
                        row["order_of_finish"] = "1"
            report = issue_factor_outcomes(pre[:count], rows[:4*count], SECRET, day,
                                           now=date+"T07:00:00Z", source_read_count=1)
            self.assertFalse(report["factorJointDailyStudy"]["pairResults"][0]["ratesShown"])
            receipt = report["factorJointDayReceipt"]
            self.assertIsNotNone(receipt)
            raw = json.dumps(receipt, ensure_ascii=False)
            for sensitive in ('"track"', '"race"', "horse_number", "horses", "order_of_finish", "runnerCount"):
                self.assertNotIn(sensitive, raw)
            self.assertIn("阪神", raw)  # anonymous venue bucket only
            days.append(receipt)
        partial = verify_joint_days(days[:2], SECRET)
        self.assertFalse(partial["pairResults"][0]["ratesShown"])
        v = verify_joint_days(days, SECRET)
        self.assertEqual((v["verifiedDayCount"], v["observedRaceCount"], v["providerCalls"]), (3,12,0))
        p = v["pairResults"][0]
        self.assertEqual((p["raceCount"], p["dayCount"]), (12,3))
        self.assertTrue(p["ratesShown"])
        self.assertAlmostEqual(p["groups"]["both"]["meanWin"], 7/12)
        self.assertAlmostEqual(p["groups"]["neither"]["meanWin"], 5/12)
        self.assertFalse(v["formalScoreReady"])
        with self.assertRaises(FactorCaptureError):
            verify_joint_days(days + [days[0]], SECRET)
        bad = copy.deepcopy(days)
        bad[0]["signature"] = "0"*64
        with self.assertRaises(FactorCaptureError):
            verify_joint_days(bad, SECRET)
        bad = copy.deepcopy(days)
        bad[0]["snapshot"]["pairResults"][0]["groups"]["both"]["winUnits"] -= 1
        with self.assertRaises(FactorCaptureError):
            verify_joint_days(bad, SECRET)
        pre, rows = fixture()
        before = issue_factor_outcomes(pre, rows, SECRET, DAY, now="2026-12-19T03:00:00Z", source_read_count=1)
        self.assertIsNone(before["factorJointDayReceipt"])
        no_source = issue_factor_outcomes(pre, [], SECRET, DAY, now=NOW, source_read_count=0)
        self.assertIsNone(no_source["factorJointDayReceipt"])

    def test_joint_context_mixed_version_coverage_and_going(self):
        from owner_factor_outcome_review import _joint_day_sign, JOINT_DAY_LEGACY, JOINT_DAY_VERSION
        days = []
        for day in ("20261219","20261220","20261226","20261227"):
            pre, rows = fixture()
            date = day[:4]+"-"+day[4:6]+"-"+day[6:]
            for r in pre:
                p = r["snapshot"]
                p["date"] = day
                for k in ("capturedAt","scheduledOffAt"):
                    p[k] = date+p[k][10:]
                r["signature"] = _sign(p,SECRET)
            for r in rows:
                r["racedate"] = day
            # 4 valid芝・良, 1 unknown going with known distance, 1 bad signature,
            # 1 duplicate coordinate, 1 validダート・重, 1 no context.
            locks = [signed_context(p) for p in pre[:4]]
            locks += [signed_context(pre[4],going="未確認")]
            bad_lock = signed_context(pre[5])
            bad_lock["signature"] = "0"*64
            locks += [bad_lock,signed_context(pre[6]),signed_context(pre[6]),
                      signed_context(pre[7],going="重",surface="ダート",distance=1200)]
            report = issue_factor_outcomes(pre[:9],rows[:36],SECRET,day,now=date+"T07:00:00Z",
                                           source_read_count=1,course_context_receipts=locks)
            r = report["factorJointDayReceipt"]
            self.assertEqual(r["snapshot"]["version"],JOINT_DAY_VERSION)
            self.assertEqual(report["observedRaceCount"],9)
            self.assertEqual(report["sourceReadCount"],1)
            self.assertEqual(report["additionalProviderReads"],0)
            if day=="20261227":
                # Genuine old schema/domain: no reconstruction of missing context.
                r["snapshot"].pop("contextPairs")
                r["snapshot"]["version"]=JOINT_DAY_LEGACY
                r["signature"]=_joint_day_sign(r["snapshot"],SECRET)
            days.append(r)
        v=verify_joint_days(days,SECRET)
        self.assertEqual(v["pairResults"][0]["raceCount"],36)
        study=v["contextStudy"]["pairResults"][0]
        self.assertEqual((study["eligibleRaceCount"],study["legacyRaceCount"],study["contextDayCount"]),(36,9,3))
        dims={d["dimension"]:d for d in study["dimensions"]}
        self.assertEqual((dims["venue"]["knownRaceCount"],dims["venue"]["contextHoldCount"]),(27,0))
        self.assertEqual((dims["surface"]["knownRaceCount"],dims["surface"]["contextHoldCount"]),(18,9))
        self.assertEqual((dims["distanceBand"]["knownRaceCount"],dims["distanceBand"]["contextHoldCount"]),(18,9))
        self.assertEqual((dims["surfaceGoing"]["knownRaceCount"],dims["surfaceGoing"]["contextHoldCount"]),(15,12))
        going={g["key"]:g for g in dims["surfaceGoing"]["groups"]}
        self.assertEqual((going["芝・良"]["raceCount"],going["芝・良"]["dayCount"]),(12,3))
        self.assertTrue(going["芝・良"]["ratesShown"])
        self.assertEqual(going["芝・良"]["groups"]["both"]["meanWin"],1.)
        self.assertFalse(going["ダート・重"]["ratesShown"])
        self.assertIsNone(going["ダート・重"]["groups"]["both"]["meanWin"])
        old=verify_joint_days([days[-1]],SECRET)
        self.assertEqual(old["contextStudy"]["pairResults"][0]["legacyRaceCount"],9)
        self.assertEqual(old["contextStudy"]["pairResults"][0]["dimensions"][0]["knownRaceCount"],0)
        # Even a correctly signed malformed duplicate bucket must fail closed.
        invalid=copy.deepcopy(days)
        bucket=invalid[0]["snapshot"]["contextPairs"][0][0]["groups"]
        bucket.append(copy.deepcopy(bucket[0]))
        invalid[0]["signature"]=_joint_day_sign(invalid[0]["snapshot"],SECRET)
        with self.assertRaises(FactorCaptureError):
            verify_joint_days(invalid,SECRET)
        tampered=copy.deepcopy(days)
        tampered[0]["snapshot"]["contextPairs"][0][3]["groups"][0][0]="芝・重"
        with self.assertRaises(FactorCaptureError):
            verify_joint_days(tampered,SECRET)

    def test_class_and_size_context_three_versions(self):
        from owner_factor_observation_receipts import CLASS_VERSION
        from owner_factor_outcome_review import (_joint_day_sign, JOINT_DAY_VERSION,
                                                 JOINT_DAY_CONTEXT_LEGACY, JOINT_DAY_LEGACY)
        days=[]
        for index,day in enumerate(("20261212","20261213","20261219","20261220","20261226")):
            date=day[:4]+"-"+day[4:6]+"-"+day[6:]
            pre,_=fixture()
            rows=[]
            for i,r in enumerate(pre[:6]):
                s=r["snapshot"]
                s["date"]=day
                for k in ("capturedAt","scheduledOffAt"):
                    s[k]=date+s[k][10:]
                count=4 if i<4 else 8 if i==4 else 13
                original=copy.deepcopy(s["horses"])
                s["horses"]=[{"number":h+1,"slots":copy.deepcopy(original[h%4]["slots"])} for h in range(count)]
                s["runnerCount"]=count
                if i<5:
                    s.update(version=CLASS_VERSION,raceClass="1勝クラス" if i<4 else "未勝利")
                r["signature"]=_sign(s,SECRET)
                rows.extend({"racekey":f"092611{i+1:02d}","racedate":day,"horse_number":f"{h+1:02d}",
                             "order_of_finish":str(h+1)} for h in range(count))
            report=issue_factor_outcomes(pre[:6],rows,SECRET,day,now=date+"T07:00:00Z",source_read_count=1)
            self.assertEqual(report["observedRaceCount"],6)
            receipt=report["factorJointDayReceipt"]
            self.assertEqual(receipt["snapshot"]["version"],JOINT_DAY_VERSION)
            if index==0:
                receipt["snapshot"].pop("contextPairs");receipt["snapshot"]["version"]=JOINT_DAY_LEGACY
                receipt["signature"]=_joint_day_sign(receipt["snapshot"],SECRET)
            elif index==1:
                receipt["snapshot"]["contextPairs"]=[dims[:4] for dims in receipt["snapshot"]["contextPairs"]]
                receipt["snapshot"]["version"]=JOINT_DAY_CONTEXT_LEGACY
                receipt["signature"]=_joint_day_sign(receipt["snapshot"],SECRET)
            days.append(receipt)
        verified=verify_joint_days(days,SECRET)
        pair=verified["contextStudy"]["pairResults"][0]
        self.assertEqual(pair["eligibleRaceCount"],30)
        self.assertEqual(pair["legacyRaceCount"],6)
        dims={d["dimension"]:d for d in pair["dimensions"]}
        self.assertEqual(dims["venue"]["olderFormatRaceCount"],6)
        size=dims["runnerBand"]
        self.assertEqual((size["knownRaceCount"],size["olderFormatRaceCount"],size["contextHoldCount"]),(18,12,0))
        bins={g["key"]:g for g in size["groups"]}
        self.assertEqual((bins["4-7"]["raceCount"],bins["4-7"]["dayCount"]),(12,3))
        self.assertTrue(bins["4-7"]["ratesShown"])
        self.assertFalse(bins["8-12"]["ratesShown"])
        self.assertFalse(bins["13-18"]["ratesShown"])
        cl=dims["raceClass"]
        self.assertEqual((cl["knownRaceCount"],cl["olderFormatRaceCount"],cl["contextHoldCount"]),(15,12,3))
        groups={g["key"]:g for g in cl["groups"]}
        self.assertTrue(groups["1勝クラス"]["ratesShown"])
        self.assertEqual(groups["1勝クラス"]["groups"]["both"]["meanWin"],1.)
        self.assertFalse(groups["未勝利"]["ratesShown"])
        invalid=copy.deepcopy(days)
        group=invalid[-1]["snapshot"]["contextPairs"][0][4]["groups"][0]
        group[0]="13-18"
        invalid[-1]["signature"]=_joint_day_sign(invalid[-1]["snapshot"],SECRET)
        with self.assertRaises(FactorCaptureError):
            verify_joint_days(invalid,SECRET)
        self.assertEqual(verified["providerCalls"],0)
        if shutil.which("node"):
            src=(Path(__file__).resolve().parents[1]/"scripts"/"owner_100yen_review_ui.py").read_text(encoding="utf8")
            logic=src[src.index("const JOINT_DAY_KEY="):src.index("function checkedFactorJointDaily(")]
            harness="""
const assert=require('node:assert/strict');
const fixture=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const node=(tag,text)=>({tag,text,children:[],append(...x){this.children.push(...x)},replaceChildren(...x){this.children=x}});
const nodes=new Map(),$=k=>{if(!nodes.has(k))nodes.set(k,node(k,''));return nodes.get(k)},el=node;
const FACTOR_OUTCOME_NAMES=['調教','近走','コース距離','展開脚質','馬場'];
"""+"const FACTOR_OUTCOME_FACTORS="+json.dumps(list(FACTORS))+";\n"+logic+"""
const snapshots=fixture.days.map(jointDaySnapshot);
renderVerifiedJointDays(fixture.report,snapshots);
const output=JSON.stringify($('factorJointArchiveRows'));
assert.match(output,/出走頭数：確認 18R／保留 0R／旧形式 12R/);
assert.match(output,/番組クラス（明記のみ）：確認 15R／保留 3R／旧形式 12R/);
assert.match(output,/1勝クラス｜12R／3日/);
const bad=structuredClone(fixture.report);bad.contextStudy.pairResults[0].dimensions[4].olderFormatRaceCount--;
assert.throws(()=>renderVerifiedJointDays(bad,snapshots));
"""
            subprocess.run(["node","-e",harness],input=json.dumps({"days":days,"report":verified},ensure_ascii=False),
                           text=True,check=True,capture_output=True)

    def test_private_route_verifies_only_anonymous_days(self):
        from test_private_service import SETTINGS, call
        from private_service import create_app
        from owner_factor_outcome_review import _joint_day_sign
        pre, rows = fixture()
        receipt = issue_factor_outcomes(pre, rows, SECRET, DAY, now=NOW, source_read_count=1)["factorJointDayReceipt"]
        receipt["signature"] = _joint_day_sign(receipt["snapshot"], SETTINGS["KEIBA_OWNER_PASSWORD"])
        app = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1"})
        path = "/api/owner-factor-joint-archive-verify"
        result = call(app, path, "POST", data={"records": [receipt]})
        self.assertEqual(result["status"], "200 OK")
        self.assertEqual(json.loads(result["body"])["providerCalls"], 0)
        self.assertEqual(call(app, path, "POST", auth="", data={"records": [receipt]})["status"], "401 Unauthorized")
        self.assertEqual(call(app, path, "POST", data={"records": [receipt, receipt]})["status"], "400 Bad Request")
        self.assertEqual(call(app, path, "POST", data={"records": [receipt], "extra": True})["status"], "400 Bad Request")
        self.assertEqual(call(create_app(SETTINGS), path, "POST", data={"records": [receipt]})["status"], "404 Not Found")

    @unittest.skipUnless(shutil.which("node"), "Node needed for archive UI validation")
    def test_archive_explicit_save_and_verified_render(self):
        pre, rows = fixture()
        report = issue_factor_outcomes(pre, rows, SECRET, DAY, now=NOW, source_read_count=1,
                                       course_context_receipts=[signed_context(p) for p in pre])
        receipt = report["factorJointDayReceipt"]
        verified = verify_joint_days([receipt], SECRET)
        src = (Path(__file__).resolve().parents[1] / "scripts" / "owner_100yen_review_ui.py").read_text(encoding="utf8")
        logic = src[src.index("const JOINT_DAY_KEY="):src.index("function checkedFactorJointDaily(")]
        js = """
const assert=require('node:assert/strict');
const mem=new Map(),localStorage={getItem:k=>mem.get(k)??null,setItem:(k,v)=>mem.set(k,v)};
const node=(tag,text)=>({tag,text,children:[],append(...x){this.children.push(...x)},replaceChildren(...x){this.children=x}});
const nodes=new Map(),$=k=>{if(!nodes.has(k))nodes.set(k,node(k,''));return nodes.get(k)},el=node;
$('day').value='2026-12-19';
const FACTOR_OUTCOME_NAMES=['調教','近走','コース距離','展開脚質','馬場'];
const checkedFactorJointDaily=r=>r.factorJointDailyStudy;
""" + "const FACTOR_OUTCOME_FACTORS=" + json.dumps(list(FACTORS)) + ";\n" + logic + """
const report=""" + json.dumps(report, ensure_ascii=False) + ";\nconst verified=" + json.dumps(verified, ensure_ascii=False) + """;
prepareJointDayArchive(report,new Map());
assert.equal(mem.size,0,'candidate alone does not save');
assert.equal($('factorJointDaySave').disabled,false);
saveJointDayArchive();
assert.equal(jointDayLocal().records.length,1);
const raw=mem.get(JOINT_DAY_KEY);
prepareJointDayArchive(report,new Map());
assert.equal($('factorJointDaySave').disabled,true);
saveJointDayArchive();
assert.equal(mem.get(JOINT_DAY_KEY),raw);
renderVerifiedJointDays(verified,jointDayLocal().snaps);
assert.match($('factorJointArchiveStatus').textContent,/署名確認済 1日/);
assert.match(JSON.stringify($('factorJointArchiveRows')),/割合は3群共通10R・3開催日以上まで保留/);
assert.match(JSON.stringify($('factorJointArchiveRows')),/条件別の組合せ実測成績/);
assert.match(JSON.stringify($('factorJointArchiveRows')),/芝・良｜10R／1日/);
assert.match(JSON.stringify($('factorJointArchiveRows')),/4-7頭｜10R／1日/);
assert.match(JSON.stringify($('factorJointArchiveRows')),/番組クラス（明記のみ）：確認 0R／保留 10R/);
const bad=JSON.parse(JSON.stringify(verified));
bad.contextStudy.pairResults[0].dimensions[3].knownRaceCount++;
assert.throws(()=>renderVerifiedJointDays(bad,jointDayLocal().snaps));
verified.pairResults[0].groups.both.wins++;
assert.throws(()=>renderVerifiedJointDays(verified,jointDayLocal().snaps));
"""
        subprocess.run(["node", "-e", js], check=True, text=True, capture_output=True)

    @unittest.skipUnless(shutil.which("node"), "Node needed for browser report validation")
    def test_browser_checks_real_aggregate_and_rejects_tampering(self):
        records, rows = fixture()
        report = issue_factor_outcomes(records, rows, SECRET, DAY, now=NOW, source_read_count=1)
        src = (Path(__file__).resolve().parents[1] / "scripts" / "owner_100yen_review_ui.py").read_text(encoding="utf8")
        logic = src[src.index("function factorBandCase("):src.index("function signedCalibrationStudy(")]
        render = src[src.index("function checkedFactorJointDaily("):src.index("function saveFactorOutcomeReview(")]
        js = """
const assert=require('node:assert/strict');
const factorIdentity=s=>s.date+'|'+s.track+'|'+s.race;
""" + "const FACTOR_OUTCOME_FACTORS=" + json.dumps(list(FACTORS)) + ";\n" + logic + render + """
const FACTOR_OUTCOME_NAMES=['調教','近走','コース距離','展開脚質','馬場'];
const node=(tag,text)=>({tag,text,children:[],append(...x){this.children.push(...x)},replaceChildren(){this.children=[]}});
const host=node('div',''),$=()=>host,el=node;
""" + "const result=" + json.dumps(report, ensure_ascii=False) + ";\n" + "const records=" + json.dumps(records, ensure_ascii=False) + ";\n" + """
const pre=new Map(records.map(r=>[factorIdentity(r.snapshot),r]));
const before=JSON.stringify(result);
assert.equal(checkedFactorJointDaily(result,pre),result.factorJointDailyStudy);
renderFactorJointDaily(result,pre);
assert.match(JSON.stringify(host),/両方S\\/A：10頭／1着 10頭／3着内 10頭/);
assert.match(JSON.stringify(host),/今回の全頭照合 12R/);
assert.equal(JSON.stringify(result),before);
const tampered=JSON.parse(before);
tampered.factorJointDailyStudy.pairResults[0].groups.both.wins=9;
assert.throws(()=>checkedFactorJointDaily(tampered,pre));
renderFactorJointDaily(tampered,pre);
assert.match(JSON.stringify(host),/表示保留/);
delete tampered.factorJointDailyStudy;
renderFactorJointDaily(tampered,pre);
assert.match(JSON.stringify(host),/旧形式/);
"""
        subprocess.run(["node", "-e", js], check=True, text=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
