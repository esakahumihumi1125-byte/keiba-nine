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
from owner_factor_outcome_review import issue_factor_outcomes, verify_factor_outcomes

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
