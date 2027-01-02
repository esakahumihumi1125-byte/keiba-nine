"""Synthetic-only tests for past-programme comparison by historic race keys."""
import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from jrdb_course_history import (
    build_course_history_observations, summarize_course_history_observations,
    summarize_owner_course_condition_breakdown
)
from jrdb_coverage import CoverageError
from test_jrdb_evidence_readiness import sample


def fixture():
    programme, entries, _, previous = sample()
    programme[0].update(surface="芝", distance_m=1600, turn="左")
    programme[1].update(surface="ダート", distance_m=1800, turn="右")
    previous[0].update(
        race_back_1_racekey="05264a01",
        race_back_1_order_of_finish=2,
        race_back_2_racedate="20260920",
        race_back_2_racekey="05264903",
        race_back_2_order_of_finish=4,
        horse_name="PRIVATE-HORSE-SECRET")
    previous.append({
        "racekey": "05264b01", "racedate": "20261101",
        "horse_number": "02", "horse_id": "2328aaa95a06",
        "race_back_1_racedate": "20261004",
        "race_back_1_racekey": "05264a02",
        "race_back_1_order_of_finish": 1
    })
    historical = [
        {"racekey": "05264a01", "racedate": "20261004",
         "track_type": "1", "distance": "1600", "turn_cd": "2",
         "horse_name": "LICENSED-PAST-SECRET"},
        {"racekey": "05264903", "racedate": "20260920",
         "track_type": "1", "distance": "1400", "turn_cd": "2"},
        {"racekey": "05264a02", "racedate": "20261004",
         "track_type": "2", "distance": "1600", "turn_cd": "2"},
    ]
    return programme, entries, previous, historical


class CourseHistoryTests(unittest.TestCase):
    def run_audit(self, data=None):
        return build_course_history_observations(
            *(data if data is not None else fixture()), "20261101")

    def test_exact_surface_near_distance_and_track(self):
        rows = self.run_audit()
        first = rows[0]["byNumber"]["01"]
        self.assertEqual(first["datedRuns"], 2)
        self.assertEqual(first["linkedPastProgrammes"], 2)
        self.assertEqual(first["sameSurfaceRuns"], 2)
        self.assertEqual(first["nearDistanceRuns"], 2)
        self.assertEqual(first["sameTrackRuns"], 2)
        self.assertEqual(first["sameTurnRuns"], 2)
        self.assertEqual(first["sameSurfaceNearDistanceRuns"], 2)
        self.assertEqual(first["topThreeComparableRuns"], 1)
        second = rows[0]["byNumber"]["02"]
        self.assertEqual(second["nearDistanceRuns"], 1)
        self.assertEqual(second["sameSurfaceNearDistanceRuns"], 0)
        self.assertEqual(rows[1]["byNumber"]["01"]["datedRuns"], 0)
        self.assertFalse(rows[0]["courseSuitabilityAssessed"])

    def test_disjoint_condition_groups_and_unobserved_finishes(self):
        p,e,z,h = fixture()
        first = self.run_audit((p,e,z,h))[0]["byNumber"]["01"]
        self.assertEqual((first["sameVenueExactRuns"],first["sameVenueExactFinishObserved"],
                          first["sameVenueExactTopThree"]), (1,1,1))
        self.assertEqual((first["sameVenueNearRuns"],first["sameVenueNearFinishObserved"],
                          first["sameVenueNearTopThree"]), (1,1,0))
        self.assertEqual(first["otherComparableRuns"],0)
        # Different venue, or unknown/different turn, is not exact course.
        for mode in ("venue", "turn", "unknown_turn"):
            p,e,z,h=fixture()
            if mode=="venue":
                z[0]["race_back_1_racekey"]="06264a01"
                h[0]["racekey"]="06264a01"
            else:
                h[0]["turn_cd"]="1" if mode=="turn" else None
            z[0]["race_back_1_order_of_finish"]=0
            first=self.run_audit((p,e,z,h))[0]["byNumber"]["01"]
            self.assertEqual(first["sameVenueExactRuns"],0)
            self.assertEqual(first["sameVenueNearRuns"],1)
            self.assertEqual((first["otherComparableRuns"],first["otherComparableFinishObserved"],
                              first["otherComparableTopThree"]),(1,0,0))
            self.assertEqual(first["sameSurfaceNearDistanceRuns"],2)
        p,e,z,h=fixture()
        h.pop(0)
        first=self.run_audit((p,e,z,h))[0]["byNumber"]["01"]
        self.assertEqual(first["missingPastProgrammes"],1)
        self.assertEqual(first["sameVenueExactRuns"],0)
        self.assertEqual(first["sameVenueNearRuns"],1)

    def test_condition_summary_reconciles_legacy_counts_and_rejects_tampering(self):
        rows=self.run_audit()
        history={"version":"owner-runner-course-going-observation-2",
                 "officialJraVerified":False,"gradeReady":False,"predictionReady":False,
                 "raceCount":len(rows),"races":[
                    {"track":r["track"],"race":r["race"],"runnerCount":len(r["byNumber"]),
                     "runners":[{"number":int(n),"comparableRuns":v["sameSurfaceNearDistanceRuns"],
                                 "comparableTopThreeRuns":v["topThreeComparableRuns"]}
                                for n,v in r["byNumber"].items()]} for r in rows]}
        before=copy.deepcopy((rows,history))
        out=summarize_owner_course_condition_breakdown(rows,history)
        first=out["races"][0]["runners"][0]
        self.assertEqual(first["sameVenueExact"],{"runs":1,"finishObserved":1,"topThree":1})
        self.assertEqual(first["sameVenueNear"],{"runs":1,"finishObserved":1,"topThree":0})
        self.assertEqual(first["otherComparable"],{"runs":0,"finishObserved":0,"topThree":0})
        self.assertEqual(out["newProviderRequests"],0)
        self.assertFalse(out["formalGradeReady"])
        self.assertFalse(out["changesExistingScores"])
        self.assertEqual((rows,history),before)
        for secret in ("racekey","horse_id","PRIVATE-HORSE","05264a01"):
            self.assertNotIn(secret,repr(out))
        for field,value in (("sameVenueExactRuns",2),("sameVenueExactFinishObserved",0),
                            ("sameVenueExactTopThree",True),("otherComparableRuns",-1)):
            bad=copy.deepcopy(rows)
            bad[0]["byNumber"]["01"][field]=value
            with self.assertRaises(CoverageError):
                summarize_owner_course_condition_breakdown(bad,history)

    def test_relative_finish_uses_grouped_valid_headcounts_without_scoring(self):
        p,e,z,h=fixture()
        # 2nd of 4 versus 4th of 10: both are 2/3 of the way to first
        # on the programme size scale. Keep them in the exact cohort.
        h[0]["headcount"]=4
        h[1].update(headcount=10,distance="1600")
        rows=self.run_audit((p,e,z,h))
        first=rows[0]["byNumber"]["01"]
        self.assertEqual(first["sameVenueExactRelativeFinishCount"],2)
        self.assertEqual(first["sameVenueExactRelativeFinishSumBps"],13334)
        history={"version":"owner-runner-course-going-observation-2",
                 "officialJraVerified":False,"gradeReady":False,"predictionReady":False,
                 "raceCount":len(rows),"races":[
                    {"track":r["track"],"race":r["race"],"runnerCount":len(r["byNumber"]),
                     "runners":[{"number":int(n),"comparableRuns":v["sameSurfaceNearDistanceRuns"],
                                 "comparableTopThreeRuns":v["topThreeComparableRuns"]}
                                for n,v in r["byNumber"].items()]} for r in rows]}
        before=copy.deepcopy((rows,history))
        out=summarize_owner_course_condition_breakdown(rows,history)
        x=out["races"][0]["runners"][0]
        self.assertEqual(x["sameVenueExact"],{"runs":2,"finishObserved":2,"topThree":1})
        self.assertEqual(x["relativeFinish"]["sameVenueExact"],{"sampleCount":2,"meanPercent":66.7})
        self.assertEqual(x["relativeFinish"]["sameVenueNear"],{"sampleCount":0,"meanPercent":None})
        self.assertEqual((rows,history),before)
        self.assertNotIn("RelativeFinishSumBps",repr(out))
        self.assertNotIn("headcount",repr(out))
        self.assertFalse(out["changesExistingScores"])
        for field,value in (("sameVenueExactRelativeFinishCount",3),
                            ("sameVenueExactRelativeFinishSumBps",20001),
                            ("sameVenueNearRelativeFinishSumBps",1)):
            bad=copy.deepcopy(rows)
            bad[0]["byNumber"]["01"][field]=value
            y=summarize_owner_course_condition_breakdown(bad,history)["races"][0]["runners"][0]
            self.assertNotIn("relativeFinish",y)
            self.assertEqual(y["sameVenueExact"],x["sameVenueExact"])

    def test_relative_finish_skips_missing_and_impossible_history(self):
        for field in (None,3,True,"10",19,0):
            p,e,z,h=fixture()
            h[0]["headcount"]=field
            h[1]["headcount"]=4
            first=self.run_audit((p,e,z,h))[0]["byNumber"]["01"]
            self.assertEqual(first["sameVenueExactRelativeFinishCount"],0)
            self.assertEqual(first["sameVenueNearRelativeFinishCount"],1)
            self.assertEqual(first["sameVenueNearRelativeFinishSumBps"],0)
        p,e,z,h=fixture()
        h[0]["headcount"]=4
        h[1]["headcount"]=10
        z[0]["race_back_1_order_of_finish"]=5
        self.assertEqual(self.run_audit((p,e,z,h))[0]["byNumber"]["01"]
                         ["sameVenueExactRelativeFinishCount"],0)
        z[0]["race_back_1_order_of_finish"]=1
        z[0]["race_back_2_racedate"]=z[0]["race_back_1_racedate"]
        h[1]["racedate"]=h[0]["racedate"]
        first=self.run_audit((p,e,z,h))[0]["byNumber"]["01"]
        self.assertEqual(first["sameSurfaceNearDistanceRuns"],2)
        self.assertEqual(first["sameVenueExactRelativeFinishCount"],0)
        self.assertEqual(first["sameVenueNearRelativeFinishCount"],0)

    def test_only_redacted_aggregates_cross_boundary(self):
        report = summarize_course_history_observations(self.run_audit())
        row = report["races"][0]
        self.assertEqual(row["runnerCount"], 2)
        self.assertEqual(row["linkedPastRuns"], 3)
        self.assertEqual(row["unlinkedPastRuns"], 0)
        self.assertEqual(row["runnersWithComparableRun"], 1)
        self.assertEqual(row["runnersWithTwoComparableRuns"], 1)
        self.assertEqual(row["topThreeComparableObservations"], 1)
        self.assertFalse(report["predictionReady"])
        for secret in ("horse_number", "horse_id", "05264a01",
                       "PRIVATE-HORSE", "LICENSED-PAST", "byNumber", "racekey"):
            self.assertNotIn(secret, repr(report))

    def test_missing_programmes_are_not_assumed_mismatches(self):
        p, e, z, h = fixture()
        h.pop(1)
        first = self.run_audit((p, e, z, h))[0]["byNumber"]["01"]
        self.assertEqual(first["datedRuns"], 2)
        self.assertEqual(first["linkedPastProgrammes"], 1)
        self.assertEqual(first["missingPastProgrammes"], 1)
        self.assertEqual(first["sameSurfaceNearDistanceRuns"], 1)

    def test_missing_past_key_is_unknown(self):
        p, e, z, h = fixture()
        z[0].pop("race_back_2_racekey")
        h.pop(1)
        first = self.run_audit((p, e, z, h))[0]["byNumber"]["01"]
        self.assertEqual(first["datedRuns"], 2)
        self.assertEqual(first["missingPastProgrammes"], 1)

    def test_empty_date_markers_do_not_create_phantom_history(self):
        for marker in ("00000000", "   ", "", None):
            p, e, z, h = fixture()
            z[0]["race_back_3_racedate"] = marker
            data = (p, e, z, h)
            expected = self.run_audit()
            self.assertEqual(self.run_audit(data), expected)
            z[0]["race_back_3_racekey"] = "05264803"
            with self.assertRaises(CoverageError):
                self.run_audit(data)

    def test_past_key_without_date_is_invalid(self):
        p, e, z, h = fixture()
        z[0]["race_back_3_racekey"] = "05264803"
        with self.assertRaises(CoverageError):
            self.run_audit((p, e, z, h))

    def test_different_dates_with_same_past_key_rejected(self):
        p, e, z, h = fixture()
        z[0]["race_back_2_racekey"] = "05264a01"
        with self.assertRaises(CoverageError):
            self.run_audit((p, e, z, h))

    def test_historical_date_must_match_race_back_date(self):
        p, e, z, h = fixture()
        h[0]["racedate"] = "20261005"
        with self.assertRaises(CoverageError):
            self.run_audit((p, e, z, h))

    def test_duplicate_past_programme_rejected(self):
        p, e, z, h = fixture()
        h.append(copy.deepcopy(h[0]))
        with self.assertRaises(CoverageError):
            self.run_audit((p, e, z, h))

    def test_historic_wrong_track_or_future_date_rejected(self):
        for key, value in (("racekey", "11264a01"),
                           ("racedate", "20261101"),
                           ("distance", "not-a-number")):
            p, e, z, h = fixture()
            h[0][key] = value
            # invalid distance means the distance is unknown, not a fatal
            # historical assertion; no match is inferred.
            if key == "distance":
                match = self.run_audit((p, e, z, h))[0]["byNumber"]["01"]
                self.assertEqual(match["nearDistanceRuns"], 1)
                continue
            with self.subTest(key=key), self.assertRaises(CoverageError):
                self.run_audit((p, e, z, h))

    def test_extra_history_rows_rejected(self):
        p, e, z, h = fixture()
        h.append({"racekey": "05264801", "racedate": "20260801",
                  "track_type": "1", "distance": "1600", "turn_cd": "2"})
        with self.assertRaises(CoverageError):
            self.run_audit((p, e, z, h))

    def test_wrong_horse_id_prevents_broken_join(self):
        p, e, z, h = fixture()
        z[0]["horse_id"] = "2328aaa95a99"
        with self.assertRaises(CoverageError):
            self.run_audit((p, e, z, h))

    def test_no_historical_rows_stays_unknown(self):
        p, e, z, _ = fixture()
        rows = self.run_audit((p, e, z, []))
        report = summarize_course_history_observations(rows)
        self.assertEqual(report["races"][0]["linkedPastRuns"], 0)
        self.assertEqual(report["races"][0]["unlinkedPastRuns"], 3)
        self.assertFalse(report["races"][0]["courseSuitabilityAssessed"])

    def test_input_immutability(self):
        data = fixture()
        before = copy.deepcopy(data)
        self.run_audit(data)
        self.assertEqual(data, before)

    def test_summary_rejects_counts_beyond_linked_history(self):
        for field in ("sameSurfaceRuns", "nearDistanceRuns", "sameTrackRuns", "sameTurnRuns"):
            rows = self.run_audit()
            rows[0]["byNumber"]["01"][field] = 3
            with self.assertRaises(ValueError):
                summarize_course_history_observations(rows)
        rows = self.run_audit()
        rows[0]["byNumber"]["01"].update(datedRuns=6, missingPastProgrammes=4)
        with self.assertRaises(ValueError):
            summarize_course_history_observations(rows)

    def test_impossible_summary_counts_fail(self):
        rows = self.run_audit()
        rows[0]["byNumber"]["01"]["linkedPastProgrammes"] = 8
        with self.assertRaises(ValueError):
            summarize_course_history_observations(rows)


if __name__ == "__main__":
    unittest.main()
