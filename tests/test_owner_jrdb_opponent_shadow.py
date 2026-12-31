"""Synthetic owner research preview tests; no licensed records."""
import copy
from datetime import date
from fractions import Fraction as F
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))

from owner_jrdb_opponent_shadow import _research_pair,_preview_race,preview,AuditError
from test_owner_jrdb_opponent_signal import fixture
from test_owner_jrdb_course_signal import finish
from test_owner_jrdb_combination_coverage import join

def roster(n=4):
    program={"racedate":"20250102","racekey":"05250101","headcount":n}
    entries=[{"racedate":"20250102","racekey":"05250101","horse_number":i,
              "horse_id":f"test-only-{i}","withdrawn_flag":"0"} for i in range(1,n+1)]
    return program,entries

class ShadowTests(unittest.TestCase):
    def test_frozen_policy_keeps_unadjusted_actual_starts(self):
        today=date(2025,1,2)
        history=[(date(2024,12,1),None,F(1),None,None),
                 (date(2024,12,8),None,F(0),F(1,4),None),
                 (date(2024,12,15),None,F(1,2),F(3,4),None),
                 (today,None,F(0),F(0),None)]
        self.assertEqual(_research_pair(history,today),(F(1,2),F(2,3)))
        self.assertEqual(_research_pair(history[:2],today),(F(1,2),F(1,2)))
        self.assertEqual(_research_pair(history[:1],today),(None,None))

    def test_all_horses_ties_no_fake_ranks(self):
        p,e=roster()
        today=date(2025,1,2)
        history={row["horse_id"]:[(date(2024,12,8),None,F(1,2),F(3,4),None),
                                   (date(2024,12,15),None,F(1,2),F(3,4),None)] for row in e}
        r=_preview_race(("20250102","05250101"),[p],e,history,today,False,set())
        self.assertTrue(r["full_field"])
        self.assertEqual(r["score_changed_horses"],4)
        self.assertTrue(all(row["candidate_rank_range"]==[1,4] for row in r["runners"]))
        self.assertNotIn("test-only",str(r))
        del history[e[0]["horse_id"]]
        r=_preview_race(("20250102","05250101"),[p],e,history,today,False,set())
        self.assertFalse(r["full_field"])
        self.assertEqual(r["evaluated_horses"],3)
        self.assertTrue(all(row["candidate_rank_range"] is None for row in r["runners"]))

    def test_target_day_results_do_not_change_report(self):
        past,target=fixture()
        p,e=roster()
        # Use three known horses and one unseen: partial history is expected.
        for i,row in enumerate(target["dky"]):
            e[i]["horse_id"]=row["horse_id"]
        t=date(2025,1,2)
        a=preview(t,{2024:past,2025:target},[p],e)
        b=preview(t,{2024:past,2025:finish(target,(3,2,1))},[p],e)
        self.assertEqual(a,b)
        self.assertEqual(a["races"][0]["evaluated_horses"],3)
        self.assertFalse(a["official_forecast_saved"])
        self.assertFalse(a["prestart_snapshot_verified"])
        self.assertNotIn("test-only",str(a))

    def test_current_bad_roster_and_duplicate(self):
        past,target=fixture()
        p,e=roster()
        p2={**p,"racekey":"05250102"}
        e2=[{**r,"racekey":"05250102"} for r in e]
        t=date(2025,1,2)
        a=preview(t,{2024:past,2025:target},[p,p2],e+e2)
        self.assertTrue(all(r["status"]=="entry_integrity_hold" for r in a["races"]))
        with self.assertRaises(AuditError):
            preview(t,{2024:past},[p],e)

if __name__=="__main__": unittest.main()
