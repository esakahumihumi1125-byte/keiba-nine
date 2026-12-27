"""Prestart factor observation receipt tests (synthetic fixtures only)."""
from copy import deepcopy
from datetime import datetime
import unittest
import json
from pathlib import Path
import shutil
import subprocess

from test_owner_seven_factor_coverage import example
from owner_factor_observation_receipts import (
    issue_factor_captures, verify_factor_captures, FactorCaptureError, FACTORS,
)

SECRET = "test-secret-only-for-fixture-123456"
BEFORE = datetime.fromisoformat("2099-01-01T09:00:00+09:00")
OFF = datetime.fromisoformat("2099-01-01T12:00:00+09:00")


class FactorObservationTests(unittest.TestCase):
    def report(self):
        r = example()
        r["raceCount"] = len(r["races"])
        return r

    def test_frozen_ten_slots_preserve_unknown_and_zero(self):
        report = self.report()
        before = deepcopy(report)
        receipts = issue_factor_captures(report, SECRET, BEFORE)
        self.assertEqual(report, before)
        self.assertEqual(len(receipts), 1)
        snap = verify_factor_captures(receipts, SECRET, report["date"])[0]
        self.assertEqual(snap["factorKeys"], list(FACTORS))
        self.assertEqual(snap["policyVersion"], "research-6")
        self.assertEqual(snap["runnerCount"], 4)
        self.assertEqual(snap["horses"][0]["slots"][0], ["S", 300000])
        self.assertEqual(snap["horses"][0]["slots"][4], ["未評価", None])
        self.assertEqual(snap["horses"][1]["slots"][1], ["C", 0])
        self.assertEqual(snap["horses"][0]["slots"][5], ["未評価", None])
        self.assertEqual(snap["horses"][0]["slots"][6], ["未評価", None])
        self.assertEqual(snap["horses"][0]["slots"][9], ["未評価", None])
        self.assertFalse(snap["formalScoreReady"])
        self.assertFalse(snap["officialJraVerified"])
        self.assertFalse(snap["actualPurchase"])

    def test_no_capture_at_or_after_off_or_on_old_day(self):
        self.assertEqual(issue_factor_captures(self.report(), SECRET, OFF), [])
        late = datetime.fromisoformat("2099-01-02T09:00:00+09:00")
        self.assertEqual(issue_factor_captures(self.report(), SECRET, late), [])

    def test_mismatched_roster_or_points_not_captured(self):
        report = self.report()
        report["automaticFactorScores"]["races"][0]["horses"][0]["number"] = 8
        self.assertEqual(issue_factor_captures(report, SECRET, BEFORE), [])
        report = self.report()
        report["automaticFactorScores"]["races"][0]["horses"][0]["factors"]["pace"]["points"] = 17
        self.assertEqual(issue_factor_captures(report, SECRET, BEFORE), [])

    def test_tamper_wrong_date_duplicate_and_wrong_key(self):
        receipt = issue_factor_captures(self.report(), SECRET, BEFORE)[0]
        bad = deepcopy(receipt)
        bad["snapshot"]["horses"][0]["slots"][2][1] -= 1
        for rows, key, day in (
            ([bad], SECRET, "20990101"),
            ([receipt], SECRET, "20990102"),
            ([receipt, receipt], SECRET, "20990101"),
            ([receipt], SECRET + "different", "20990101"),
        ):
            with self.assertRaises(FactorCaptureError):
                verify_factor_captures(rows, key, day)

    @unittest.skipUnless(shutil.which("node"), "Node required for browser-storage test")
    def test_device_first_write_is_immutable(self):
        report = self.report()
        from owner_seven_factor_coverage import seven_factor_research_coverage
        report["sevenFactorCoverage"] = seven_factor_research_coverage(report, now=BEFORE)
        report["factorObservationReceipts"] = issue_factor_captures(report, SECRET, BEFORE)
        report["factorObservationReceiptCount"] = 1
        new = deepcopy(report)
        new["factorObservationReceipts"] = issue_factor_captures(
            new, SECRET, datetime.fromisoformat("2099-01-01T10:00:00+09:00"))
        src = (Path(__file__).resolve().parents[1] / "scripts" /
               "owner_auto_forecast_ui.py").read_text(encoding="utf-8")
        code = src[src.index("const FACTOR_OBS_STORAGE="):
                   src.index("function savedWorkoutLocksDay(day){")]
        harness = """
const assert=require('node:assert/strict');
const cache=new Map(), elements=new Map();
const $=id=>{if(!elements.has(id))elements.set(id,{});return elements.get(id);};
const localStorage={getItem:k=>cache.get(k)??null,setItem:(k,v)=>cache.set(k,v)};
const reports=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
""" + code + """
saveFactorObservations(reports[0],'20990101');
const first=localStorage.getItem(FACTOR_OBS_STORAGE);
assert.ok(first);
assert.equal(savedFactorObservations('20990101').selected.length,1);
assert.equal(savedFactorObservations('20990102').selected.length,0);
saveFactorObservations(reports[1],'20990101');
assert.equal(localStorage.getItem(FACTOR_OBS_STORAGE),first);
const bad=structuredClone(reports[1]);
bad.factorObservationReceipts[0].snapshot.horses[0].slots[4][1]=0;
assert.throws(()=>saveFactorObservations(bad,'20990101'));
assert.equal(localStorage.getItem(FACTOR_OBS_STORAGE),first);
"""
        subprocess.run(["node","-e",harness], input=json.dumps([report,new]),
                       text=True, check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
