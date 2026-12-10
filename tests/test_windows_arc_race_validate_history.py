import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from windows_arc_race_validate_history import validate_local, summary_lines, _comparison


class CombinedValidationTests(unittest.TestCase):
    def test_both_evaluators_share_readonly_race_connection(self):
        connections = [MagicMock() for _ in range(3)]
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            folder = base / "ARC-RACE-private" / "licensed-history"
            folder.mkdir(parents=True)
            for spec in ("slop", "wood"):
                (folder / ("jvdata-2026-"+spec+".sqlite3")).touch()
            with patch("windows_arc_race_validate_history._open", side_effect=connections) as op, \
                 patch("windows_arc_race_validate_history.course_evaluate", return_value={"course":1}) as c, \
                 patch("windows_arc_race_validate_history.workout_evaluate", return_value={"workout":2}) as w:
                result = validate_local(base, as_of_day="20261128")
        self.assertEqual(result, {"support":{"status":"capture_dataset_unavailable","report":None},
            "course":{"course":1},"workout":{"workout":2},
            "workoutArchiveScope":{"available":["SLOP","WOOD"],"missing":[],"status":"complete_scope"}})
        self.assertEqual(op.call_count,3)
        c.assert_called_once_with(connections[0],as_of_day="20261128")
        w.assert_called_once_with(connections[0],{"SLOP":connections[1],"WOOD":connections[2]},as_of_day="20261128")
        for conn in connections:
            conn.close.assert_called_once()

    def test_missing_workouts_do_not_block_course_research(self):
        for present in ((), ("SLOP",), ("WOOD",)):
            with self.subTest(present=present), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                folder = base / "ARC-RACE-private" / "licensed-history"
                folder.mkdir(parents=True)
                for spec in present:
                    (folder / ("jvdata-2026-"+spec.lower()+".sqlite3")).touch()
                connections = [MagicMock() for _ in range(1+len(present))]
                with patch("windows_arc_race_validate_history._open", side_effect=connections), \
                     patch("windows_arc_race_validate_history.course_evaluate", return_value={"course":1}) as c, \
                     patch("windows_arc_race_validate_history.workout_evaluate", return_value={"workout":2}) as w:
                    report = validate_local(base, as_of_day="20261128")
                self.assertEqual(report["course"], {"course":1})
                self.assertEqual(report["workoutArchiveScope"]["available"], list(present))
                self.assertEqual(report["workoutArchiveScope"]["status"],
                                 "partial_scope" if present else "not_available")
                c.assert_called_once()
                if present:
                    w.assert_called_once()
                else:
                    w.assert_not_called()
                    self.assertIsNone(report["workout"])

    def test_baseline_direction_never_treats_missing_as_success(self):
        for model, baseline, samples in ((None, .2, 10), (.1, .2, 0),
                                          (float("nan"), .2, 10)):
            self.assertEqual(_comparison(model, baseline, samples, lower_is_better=True),
                             "NO_COMPARABLE_DATA")
        self.assertEqual(_comparison(.3, .2, 10, lower_is_better=True),
                         "WORSE_THAN_BASELINE")
        self.assertEqual(_comparison(60, 50, 10, lower_is_better=False),
                         "BETTER_THAN_BASELINE")

    def test_summary_contains_only_aggregate_fields(self):
        period = {"comparablePairs":2,"totalPairs":6,"directionalAgreementPercent":50.0,
                  "tied":0,"indexedRunners":3,"totalRunners":4,"private":"SECRET"}
        course_period = {"strictRaces":1,"partialRaces":2,
                         "observedRunners":5,"fieldRunners":8,
                         "strictModelBrier":0.2,"strictUniformBrier":0.22,
                         "modelBrier":0.2,"uniformBrier":0.22,
                         "observedModelBrier":0.18,"observedUniformBrier":0.22}
        going_row = {"observedRunners":3,"fieldRunners":8,
                     "goingModelBrier":0.2,"courseOnlyBrier":0.21,"uniformBrier":0.22}
        going_study = {"unknownGoingRaces":1,"earlier":going_row,"holdout":going_row,"bySurfaceAndGoing":{
            surface:dict.fromkeys(("良","稍重","重","不良"),going_row)
            for surface in ("芝","ダート")}}
        corner_row = {"evaluatedRunners":3,"fieldRunners":8,"actualPositionKnown":6,
                      "modelMeanSquaredError":0.1,"midfieldMeanSquaredError":0.2}
        corner = {"minimumPriorPositions":2,
                  "bySurface":dict.fromkeys(("芝","ダート"),corner_row),
                  "earlier":corner_row,"holdout":corner_row}
        result = {
            "workoutArchiveScope":{"available":["SLOP","WOOD"],"missing":[],"status":"complete_scope"},
            "course":{"evaluatedRaces":1,"fourthCornerStudy":corner,"goingStudy":going_study,"chronologicalStudy":{
                "holdoutStart":"20260701","earlier":course_period,"holdout":course_period},
                "partialCoverage":{
                "evaluatedRaces":4,"observedRunners":10,"fieldRunners":20,
                "modelBrier":0.2,"uniformBrier":0.22,
                "observedModelBrier":0.18,"observedUniformBrier":0.22}},
            "workout":{"bySpec":{},"compositeStudy":dict.fromkeys(("earlier","holdout"),period),
                       "runnerIndexStudy":dict.fromkeys(("earlier","holdout"),period),
                       "raceBalancedRunnerIndexStudy":dict.fromkeys(("earlier","holdout"),
                           {"eligibleRaces":3,"directionalComparableRaces":2,"raceMeanAgreementPercent":50.0})},
        }
        lines = list(summary_lines(result))
        self.assertIn("TRAINING_HOLDOUT_DIRECTION=EQUAL_TO_BASELINE",lines)
        self.assertIn("TRAINING_HOLDOUT_RACE_BALANCED_DIRECTION=EQUAL_TO_BASELINE",lines)
        self.assertIn("TRAINING_HOLDOUT_RACE_BALANCED_COVERAGE=2/3",lines)
        self.assertIn("COURSE_HOLDOUT_DIRECTION=BETTER_THAN_BASELINE",lines)
        self.assertIn("GOING_HOLDOUT_DIRECTION=BETTER_THAN_BASELINE",lines)
        self.assertIn("CORNER_HOLDOUT_DIRECTION=BETTER_THAN_BASELINE",lines)
        self.assertIn("GOING_HOLDOUT_COVERAGE=3/8",lines)
        self.assertIn("FORMAL_GRADE_APPROVAL=NO",lines)
        self.assertIn("SUPPORT_CAPTURE_SCOPE=CAPTURE_DATASET_UNAVAILABLE",lines)
        self.assertIn("SUPPORT_FORMAL_SCORE_READY=NO",lines)
        self.assertIn("COURSE_PARTIAL_COVERAGE=10/20",lines)
        self.assertIn("COURSE_HOLDOUT_COVERAGE=5/8",lines)
        self.assertIn("COURSE_HOLDOUT_START=20260701",lines)
        self.assertIn("GOING_TURF_HEAVY_COVERAGE=3/8",lines)
        self.assertIn("GOING_PRESTART_VERIFIED=NO",lines)
        self.assertIn("CORNER_HOLDOUT_COVERAGE=3/8",lines)
        self.assertIn("CORNER_HOLDOUT_MODEL_MSE=0.1",lines)
        self.assertIn("RUNNER_HOLDOUT_COVERAGE=3/4",lines)
        self.assertIn("NEW_PROVIDER_REQUESTS=0",lines)
        self.assertIn("FORMAL_TEN_FACTOR_READY=NO",lines)
        self.assertNotIn("SECRET",repr(lines))
        result["workoutArchiveScope"] = {"available":[],"missing":["SLOP","WOOD"],
                                         "status":"not_available"}
        result["workout"] = None
        lines = list(summary_lines(result))
        self.assertIn("TRAINING_STUDY=NOT_AVAILABLE",lines)
        self.assertIn("TRAINING_HOLDOUT_DIRECTION=NO_COMPARABLE_DATA",lines)
        self.assertIn("COURSE_HOLDOUT_DIRECTION=BETTER_THAN_BASELINE",lines)
        self.assertIn("FORMAL_TEN_FACTOR_READY=NO",lines)


if __name__ == "__main__":
    unittest.main()
