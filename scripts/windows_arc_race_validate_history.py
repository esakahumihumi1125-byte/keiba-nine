"""Single owner-triggered offline validation of existing private archives.

No JV-Link requests, writes, model persistence, or prediction issuance.
Only aggregate diagnostics are printed; historical roster is retrospective.
"""
import os
import math
from pathlib import Path
from contextlib import ExitStack, closing
from datetime import datetime
import sys

from windows_jvlink_history_walkforward import evaluate as course_evaluate
from windows_jvlink_workout_pair_study import evaluate as workout_evaluate, _open
from windows_jvlink_2026_history_store import DATABASE
from windows_jvlink_weekly_read import JST
from windows_arc_race_support_validation import optional_support_validation, support_summary_lines


def validate_local(base, *, as_of_day):
    folder = base / "ARC-RACE-private" / "licensed-history"
    if not base.is_absolute() or folder.is_symlink() or folder.parent.is_symlink():
        raise ValueError("Invalid local archive path")
    with ExitStack() as stack:
        races = stack.enter_context(closing(_open(folder, DATABASE)))
        workouts, missing = {}, []
        for spec in ("SLOP", "WOOD"):
            name = "jvdata-2026-"+spec.lower()+".sqlite3"
            path = folder / name
            # A missing file is not an error for course research. Never
            # silently downgrade a corrupt, inaccessible or linked file.
            if path.is_symlink():
                raise ValueError("Invalid workout archive path")
            try:
                path.stat()
            except FileNotFoundError:
                missing.append(spec)
                continue
            workouts[spec] = stack.enter_context(closing(_open(folder, name)))
        return {
            "support": optional_support_validation(folder, as_of_day=as_of_day),
            "course": course_evaluate(races, as_of_day=as_of_day),
            "workout": workout_evaluate(races, workouts, as_of_day=as_of_day)
                       if workouts else None,
            "workoutArchiveScope": {
                "available": list(workouts), "missing": missing,
                "status": "complete_scope" if not missing else
                          "partial_scope" if workouts else "not_available",
            },
        }


def _comparison(model, baseline, samples, *, lower_is_better):
    """Describe the observed direction only, never statistical validation."""
    if (type(samples) is not int or samples <= 0
            or any(type(x) not in (int, float) or not math.isfinite(x)
                   for x in (model, baseline))):
        return "NO_COMPARABLE_DATA"
    if model == baseline:
        return "EQUAL_TO_BASELINE"
    better = model < baseline if lower_is_better else model > baseline
    return "BETTER_THAN_BASELINE" if better else "WORSE_THAN_BASELINE"


def compact_comparisons(result):
    """Four research signals, same-sample baselines, no grade approval."""
    course, workout = result["course"], result["workout"]
    for period in ("earlier", "holdout"):
        suffix = period.upper()
        training = workout["runnerIndexStudy"][period] if workout is not None else None
        course_row = course["chronologicalStudy"][period]
        going = course["goingStudy"][period]
        corner = course["fourthCornerStudy"][period]
        yield "TRAINING_"+suffix+"_DIRECTION="+_comparison(
            training["directionalAgreementPercent"] if training else None, 50,
            training["comparablePairs"]-training["tied"] if training else 0,
            lower_is_better=False)
        yield "COURSE_"+suffix+"_DIRECTION="+_comparison(
            course_row["observedModelBrier"], course_row["observedUniformBrier"],
            course_row["observedRunners"], lower_is_better=True)
        yield "GOING_"+suffix+"_DIRECTION="+_comparison(
            going["goingModelBrier"], going["courseOnlyBrier"],
            going["observedRunners"], lower_is_better=True)
        yield "CORNER_"+suffix+"_DIRECTION="+_comparison(
            corner["modelMeanSquaredError"], corner["midfieldMeanSquaredError"],
            corner["evaluatedRunners"], lower_is_better=True)
        balanced = workout.get("raceBalancedRunnerIndexStudy", {}).get(period) if workout else None
        yield "TRAINING_"+suffix+"_RACE_BALANCED_DIRECTION="+_comparison(
            balanced["raceMeanAgreementPercent"] if balanced else None, 50,
            balanced["directionalComparableRaces"] if balanced else 0, lower_is_better=False)
        yield "TRAINING_"+suffix+"_RACE_BALANCED_AGREEMENT="+str(
            balanced["raceMeanAgreementPercent"] if balanced else None)
        yield "TRAINING_"+suffix+"_RACE_BALANCED_COVERAGE="+(
            str(balanced["directionalComparableRaces"])+"/"+str(balanced["eligibleRaces"])
            if balanced else "None")
        yield "GOING_"+suffix+"_COVERAGE="+str(going["observedRunners"])+"/"+str(going["fieldRunners"])
        yield "TRAINING_"+suffix+"_NON_TIED_PAIRS="+(
            str(training["comparablePairs"]-training["tied"]) if training else "None")
    yield "COMPARISONS_DESCRIPTIVE_ONLY=YES"
    yield "FORMAL_GRADE_APPROVAL=NO"


def summary_lines(result):
    scope = result["workoutArchiveScope"]
    yield "WORKOUT_ARCHIVE_SCOPE="+scope["status"].upper()
    yield "WORKOUT_ARCHIVES_AVAILABLE="+(",".join(scope["available"]) or "NONE")
    yield "WORKOUT_ARCHIVES_MISSING="+(",".join(scope["missing"]) or "NONE")
    yield from compact_comparisons(result)
    yield from support_summary_lines(result.get('support', {'status': 'capture_dataset_unavailable', 'report': None}))
    course, workout = result["course"], result["workout"]
    partial = course["partialCoverage"]
    yield "COURSE_STRICT_RACES="+str(course["evaluatedRaces"])
    yield "COURSE_PARTIAL_RACES="+str(partial["evaluatedRaces"])
    yield "COURSE_PARTIAL_COVERAGE="+str(partial["observedRunners"])+"/"+str(partial["fieldRunners"])
    for field in ("modelBrier", "uniformBrier", "observedModelBrier", "observedUniformBrier"):
        yield "COURSE_"+field.upper()+"="+str(partial[field])
    chronological = course["chronologicalStudy"]
    yield "COURSE_HOLDOUT_START="+chronological["holdoutStart"]
    for period in ("earlier", "holdout"):
        row = chronological[period]
        prefix = "COURSE_"+period.upper()
        yield prefix+"_STRICT_RACES="+str(row["strictRaces"])
        yield prefix+"_PARTIAL_RACES="+str(row["partialRaces"])
        yield prefix+"_COVERAGE="+str(row["observedRunners"])+"/"+str(row["fieldRunners"])
        for field in ("strictModelBrier", "strictUniformBrier", "modelBrier",
                      "uniformBrier", "observedModelBrier", "observedUniformBrier"):
            yield prefix+"_"+field.upper()+"="+str(row[field])
    going = course["goingStudy"]
    yield "GOING_UNKNOWN_RACES="+str(going["unknownGoingRaces"])
    yield "GOING_PRESTART_VERIFIED=NO"
    for surface, label in (("芝", "TURF"), ("ダート", "DIRT")):
        for condition, code in (("良", "GOOD"), ("稍重", "YIELDING"),
                                ("重", "HEAVY"), ("不良", "BAD")):
            row = going["bySurfaceAndGoing"][surface][condition]
            prefix = "GOING_"+label+"_"+code
            yield prefix+"_COVERAGE="+str(row["observedRunners"])+"/"+str(row["fieldRunners"])
            for field in ("goingModelBrier", "courseOnlyBrier", "uniformBrier"):
                yield prefix+"_"+field.upper()+"="+str(row[field])
    corner = course["fourthCornerStudy"]
    yield "CORNER_MIN_PRIOR_POSITIONS="+str(corner["minimumPriorPositions"])
    for label, row in (("TURF", corner["bySurface"]["芝"]),
                       ("DIRT", corner["bySurface"]["ダート"]),
                       ("EARLIER", corner["earlier"]), ("HOLDOUT", corner["holdout"])):
        prefix = "CORNER_"+label
        yield prefix+"_COVERAGE="+str(row["evaluatedRunners"])+"/"+str(row["fieldRunners"])
        yield prefix+"_ACTUAL_KNOWN="+str(row["actualPositionKnown"])
        yield prefix+"_MODEL_MSE="+str(row["modelMeanSquaredError"])
        yield prefix+"_MIDFIELD_MSE="+str(row["midfieldMeanSquaredError"])
    if workout is None:
        yield "TRAINING_STUDY=NOT_AVAILABLE"
        yield "NEW_PROVIDER_REQUESTS=0"
        yield "FORMAL_TEN_FACTOR_READY=NO"
        return
    for spec, stats in sorted(workout["bySpec"].items()):
        for name, row in sorted(stats["metrics"].items()):
            yield spec+"_"+name+"_PAIRS="+str(row["comparablePairs"])
            yield spec+"_"+name+"_AGREEMENT="+str(row["directionalAgreementPercent"])
    for period in ("earlier", "holdout"):
        for label, key in (("COMPOSITE", "compositeStudy"), ("RUNNER", "runnerIndexStudy")):
            row = workout[key][period]
            prefix = label+"_"+period.upper()
            yield prefix+"_PAIRS="+str(row["comparablePairs"])+"/"+str(row["totalPairs"])
            yield prefix+"_AGREEMENT="+str(row["directionalAgreementPercent"])
            yield prefix+"_TIES="+str(row["tied"])
            if key == "runnerIndexStudy":
                yield prefix+"_COVERAGE="+str(row["indexedRunners"])+"/"+str(row["totalRunners"])
    yield "NEW_PROVIDER_REQUESTS=0"
    yield "FORMAL_TEN_FACTOR_READY=NO"


def main():
    if os.name != "nt":
        print("ARC_RACE_VALIDATION=WINDOWS_REQUIRED")
        return 1
    print("Active personal licence required. Read-only retrospective research.")
    if input("Type YES to analyze available local archives (Enter = cancel): ").strip() != "YES":
        print("ARC_RACE_VALIDATION=CANCELLED")
        return 0
    try:
        result = validate_local(Path(os.environ.get("LOCALAPPDATA","")),
                                as_of_day=datetime.now(JST).strftime("%Y%m%d"))
        lines = list(summary_lines(result))
        print("ARC_RACE_VALIDATION=RETROSPECTIVE_ONLY")
        for line in lines:
            print(line)
        return 0
    except Exception:
        print("ARC_RACE_VALIDATION=FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(main())
