"""Synthetic JRDB /tcy within-band ordering, strict redaction and prestart."""
import copy
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_workout_index_order import (workout_index_order, workout_numeric_comparison,
                                       workout_single_index_comparison, unavailable)

DAY = "20990101"
BEFORE = datetime.fromisoformat("2099-01-01T09:00:00+09:00")
AFTER = datetime.fromisoformat("2099-01-01T10:00:00+09:00")
KEY = "05264b01"
GRADE = {"01":"S","02":"S","03":"A","04":"A","05":"B"}
RAW = [(80,78),(77,75),(71,62),(65,62),(52,51)]


def data():
    programme=[{
        "racekey":KEY, "racedate":DAY, "track":"東京",
        "race":1, "post_time":"10:00", "headcount":5,
    }]
    entries=[]
    training=[]
    for i, pair in enumerate(RAW,1):
        num=f"{i:02d}"
        hid=f"2328aaa95a{i:02d}"
        entries.append({
            "racekey":KEY,"racedate":DAY,"horse_number":num,
            "horse_id":hid, "horse_name":"PAID-NAME"
        })
        training.append({
            "racekey":KEY,"racedate":DAY,
            "horse_number":num,"horse_id":hid,
            "oikirisisu":pair[0],"siagarisisu":pair[1],
        })
    report={
        "version":"jrdb-owner-auto-draft-1","date":DAY,"raceCount":1,
        "researchOnly":True,"privateOwnerOnly":True,
        "officialJraVerified":False,"overallPredictionReady":False,
        "races":[{
            "track":"東京","race":1,"status":"hold",
            "reason":"ambiguous_equal_grade_boundary","postTime":"10:00",
            "runners":[{"number":i,"training":GRADE[f"{i:02d}"]}
                       for i in range(1,6)]
        }]
    }
    return programme,entries,training,report


class WorkoutIndexOrderTests(unittest.TestCase):
    def test_same_s_is_separated_by_real_index_order_without_claimed_points(self):
        inputs=data()
        before=copy.deepcopy(inputs)
        output=workout_index_order(*inputs,DAY,now=BEFORE)
        self.assertEqual(inputs,before)
        self.assertEqual((output["raceCount"],output["studiedRaceCount"]),(1,1))
        self.assertEqual(output["races"][0]["runners"],[
            {"number":1,"trainingBand":"S","withinBandRank":1},
            {"number":2,"trainingBand":"S","withinBandRank":2},
            {"number":3,"trainingBand":"A","withinBandRank":1},
            {"number":4,"trainingBand":"A","withinBandRank":1},
            {"number":5,"trainingBand":"B","withinBandRank":1},
        ])
        self.assertEqual(output["races"][0]["differentIndexPairsWithinBand"],1)
        self.assertEqual(output["races"][0]["exactTiePairsWithinBand"],1)
        for forbidden in ("racekey","horse_id","horse_name",
                          "PAID-NAME","2328aaa95a01",
                          "oikirisisu","siagarisisu","78.0"):
            self.assertNotIn(forbidden,repr(output))
        self.assertFalse(output["scoreReady"])
        self.assertFalse(output["predictionReady"])
        self.assertEqual(output["ticketsIssued"],0)
        self.assertEqual(output["newProviderRequests"],0)
        self.assertFalse(output["changesExistingReceipts"])

    def test_numeric_comparison_requires_verified_roster_and_complete_active_cohort(self):
        p,e,t,r=data()
        for entry in e:
            entry["withdrawn_flag"]="0"
        order=workout_index_order(p,e,t,r,DAY,now=BEFORE)
        before=copy.deepcopy((p,e,t,r,order))
        result=workout_numeric_comparison(p,e,t,order,DAY,now=BEFORE)
        self.assertEqual(result["studiedRaceCount"],1)
        self.assertEqual(result["races"][0]["runners"],[
            {"number":1,"trainingResearch30":30},
            {"number":2,"trainingResearch30":22.5},
            {"number":3,"trainingResearch30":11.25},
            {"number":4,"trainingResearch30":11.25},
            {"number":5,"trainingResearch30":0},
        ])
        self.assertEqual((p,e,t,r,order),before)
        self.assertFalse(result["formalGradeReady"])
        self.assertEqual(result["newProviderRequests"],0)
        for forbidden in ("horse_id","racekey","oikirisisu","siagarisisu"):
            self.assertNotIn(forbidden,repr(result))
        self.assertEqual(workout_numeric_comparison(p,e,t,order,DAY,now=AFTER)
                         ["studiedRaceCount"],0)
        for mutation in ("withdrawal","missing_flag","missing_index","wrong_number"):
            pp,ee,tt,rr,oo=copy.deepcopy(before)
            if mutation=="withdrawal": ee[0]["withdrawn_flag"]="1"
            if mutation=="missing_flag": ee[0].pop("withdrawn_flag")
            if mutation=="missing_index": tt[0]["oikirisisu"]=None
            if mutation=="wrong_number": oo["races"][0]["runners"][0]["number"]=18
            self.assertEqual(workout_numeric_comparison(pp,ee,tt,oo,DAY,now=BEFORE)
                             ["studiedRaceCount"],0)

    def test_current_and_last_week_component_ranks_are_independent(self):
        p,e,t,r=data()
        for entry,row,w in zip(e,t,(30,90,60,60,52)):
            entry["withdrawn_flag"]="0"
            row["oikirisisu_lastweek"]=w
        before=copy.deepcopy((p,e,t,r))
        order=workout_index_order(p,e,t,r,DAY,now=BEFORE)
        result=workout_numeric_comparison(p,e,t,order,DAY,now=BEFORE)
        row=result["races"][0]
        self.assertEqual(row["componentRanks"],[
            {"number":1,"workoutRank":1,"finishRank":1,"lastWeekRank":5},
            {"number":2,"workoutRank":2,"finishRank":2,"lastWeekRank":1},
            {"number":3,"workoutRank":3,"finishRank":3,"lastWeekRank":2},
            {"number":4,"workoutRank":4,"finishRank":3,"lastWeekRank":2},
            {"number":5,"workoutRank":5,"finishRank":5,"lastWeekRank":4},
        ])
        self.assertEqual((p,e,t,r),before)
        self.assertFalse(result["formalGradeReady"])
        self.assertNotIn("oikirisisu",repr(result))
        for invalid in (None,0,"60",True,-1,201,float("inf")):
            bad=copy.deepcopy(t)
            bad[0]["oikirisisu_lastweek"]=invalid
            view=workout_numeric_comparison(p,e,bad,order,DAY,now=BEFORE)["races"][0]
            self.assertEqual(view["runners"],row["runners"])
            self.assertTrue(all(h["lastWeekRank"] is None for h in view["componentRanks"]))
        self.assertEqual(workout_numeric_comparison(p,e,t,order,DAY,now=AFTER)["studiedRaceCount"],0)

    def test_single_index_research_requires_complete_same_field_and_keeps_primary(self):
        for absent, metric, expected in (
            ("siagarisisu", "workout_only", [30, 22.5, 15, 7.5, 0]),
            ("oikirisisu", "finish_only", [30, 22.5, 11.25, 11.25, 0]),
        ):
            p,e,t,r=data()
            for entry in e:
                entry["withdrawn_flag"]="0"
            r["races"][0].update(reason="missing_factors",horseCount=5)
            t[0][absent]=None
            r["races"][0]["runners"][0].update(training="未評価",missingReasons=["missing_training_indices"])
            before=copy.deepcopy((p,e,t,r))
            out=workout_single_index_comparison(p,e,t,r,DAY,now=BEFORE)
            self.assertEqual(out["studiedRaceCount"],1)
            row=out["races"][0]
            self.assertEqual(row["metric"],metric)
            self.assertEqual([h["researchPoints30"] for h in row["runners"]],expected)
            self.assertEqual([h["observedRank"] for h in row["runners"]],
                             [1,2,3,4,5] if metric=="workout_only" else [1,2,3,3,5])
            self.assertEqual((p,e,t,r),before)
            self.assertEqual(out["newProviderRequests"],0)
            self.assertEqual(out["ticketsIssued"],0)
            self.assertFalse(out["formalGradeReady"])
            self.assertFalse(out["predictionReady"])
            for private in ("horse_id","racekey","oikirisisu","siagarisisu","PAID-NAME"):
                self.assertNotIn(private,repr(out))
            self.assertEqual(workout_single_index_comparison(p,e,t,r,DAY,now=AFTER)
                             ["studiedRaceCount"],0)

    def test_single_index_research_never_mixes_fields_or_rescues_bad_identity(self):
        p,e,t,r=data()
        for entry in e:
            entry["withdrawn_flag"]="0"
        r["races"][0].update(reason="missing_factors",horseCount=5)
        t[0]["siagarisisu"]=None
        r["races"][0]["runners"][0].update(training="未評価",missingReasons=["missing_training_indices"])
        for mutate in (
            lambda p,e,t,r: t[1].update(oikirisisu=None),
            lambda p,e,t,r: t[0].update(siagarisisu="bad"),
            lambda p,e,t,r: t[0].update(racedate="20980101"),
            lambda p,e,t,r: t[0].update(horse_number="02"),
            lambda p,e,t,r: t.append(copy.deepcopy(t[0])),
            lambda p,e,t,r: t.pop(),
            lambda p,e,t,r: e[0].update(withdrawn_flag="1"),
            lambda p,e,t,r: e[0].pop("withdrawn_flag"),
            lambda p,e,t,r: r["races"][0]["runners"][0].update(training="S"),
            lambda p,e,t,r: r["races"][0]["runners"][1].update(number=18),
            lambda p,e,t,r: r["races"][0].update(status="provisional_draft"),
            lambda p,e,t,r: p[0].update(headcount=6),
        ):
            inputs=copy.deepcopy((p,e,t,r))
            mutate(*inputs)
            self.assertEqual(workout_single_index_comparison(*inputs,DAY,now=BEFORE)
                             ["studiedRaceCount"],0)
        # Both complete belongs exclusively to the original paired model.
        t[0]["siagarisisu"]=78
        r["races"][0]["runners"][0]["training"]="S"
        self.assertEqual(workout_single_index_comparison(p,e,t,r,DAY,now=BEFORE)
                         ["studiedRaceCount"],0)

    def test_post_time_including_boundary_never_creates_new_order(self):
        for date in (AFTER,datetime.fromisoformat("2099-01-01T12:00:00+09:00")):
            result=workout_index_order(*data(),DAY,now=date)
            self.assertEqual(result,unavailable(DAY,1))

    def test_incomplete_unmatched_and_inconsistent_data_is_not_ranked(self):
        for mutator in (
            lambda p,e,t,r: t[0].update(siagarisisu=None),
            lambda p,e,t,r: t.append(copy.deepcopy(t[0])),
            lambda p,e,t,r: r["races"][0]["runners"][0].update(training="A"),
            lambda p,e,t,r: t[0].update(horse_number="02"),
            lambda p,e,t,r: r["races"][0].update(reason="provider_withdrawal"),
        ):
            with self.subTest(mutator=str(mutator)):
                inputs=data()
                mutator(*inputs)
                result=workout_index_order(*inputs,DAY,now=BEFORE)
                self.assertEqual(result["studiedRaceCount"],0)
                self.assertEqual(result["races"],[])

    def test_invalid_source_or_misrepresented_mode_fails(self):
        inputs=data()
        inputs[3]["officialJraVerified"]=True
        with self.assertRaises(Exception):
            workout_index_order(*inputs,DAY,now=BEFORE)
        inputs=data()
        with self.assertRaises(Exception):
            workout_index_order(*inputs,DAY,now=datetime.now())


if __name__=="__main__":
    unittest.main()

