"""Offline rolling-origin diagnostic for supporting factor evidence.

No provider reads, predictions, betting, or persistence. Each evaluation
uses only completed races whose result was available before its capture.
Compare cohort top-three rates with the same runners' field-size baseline.
This is a descriptive historical diagnostic, not a fitted or approved model.
"""
from datetime import timedelta

from owner_support_six_cohort_study import (
    SupportCohortError, support_six_cohort_study, _race, _check_horses,
    _time_checked, HISTORY_FIELDS, TARGET_FIELDS, TARGET_HORSE,
)

VERSION = "owner-support-factor-walkforward-1"
GROUPS = ("frame", "relativeWeight", "jockey", "trainer",
          "jockeyTrainerPair", "rotation")
MAX_HISTORY = 2500
MAX_HOLDOUT = 100
MIN_EVAL_RACES = 20
MIN_EVAL_RUNNERS = 100


def evaluate_support_holdout(history, captures, *, split_day):
    """Evaluate explicit historical prestart captures against later outcomes.

    Caller must provide genuine captured snapshots and full-field results.
    The routine cannot independently establish provenance. No reconstructed
    target snapshots, odds, or missing-outcome imputation are accepted.
    """
    from owner_support_six_cohort_study import _date_checked
    split = _date_checked(split_day)
    if (not isinstance(history, list) or len(history) > MAX_HISTORY
            or not isinstance(captures, list) or len(captures) > MAX_HOLDOUT):
        raise SupportCohortError("Holdout population size invalid")
    outcomes = {}
    for row in history:
        day, off = _race(row, HISTORY_FIELDS)
        _check_horses(row, day, historical=True)
        available = _time_checked(row["resultAvailableAt"])
        if available <= off:
            raise SupportCohortError("Impossible historical result timestamp")
        key = (row["raceDate"], row["track"], row["race"])
        if key in outcomes:
            raise SupportCohortError("Duplicate historical race")
        outcomes[key] = (row, available)
    metrics = {k: {"races": 0, "runners": 0, "cohortError": 0.0,
                   "baselineError": 0.0} for k in GROUPS}
    seen = set()
    matched = 0
    for target in captures:
        day, off = _race(target, TARGET_FIELDS)
        _check_horses(target, day, historical=False)
        capture = _time_checked(target["capturedAt"])
        if day < split or not timedelta(0) < off - capture <= timedelta(days=7):
            raise SupportCohortError("Invalid holdout capture or split")
        key = (target["raceDate"], target["track"], target["race"])
        if key in seen:
            raise SupportCohortError("Duplicate holdout race")
        seen.add(key)
        match = outcomes.get(key)
        if match is None:
            continue
        actual, _ = match
        # Compare exact starter roster and contextual fields; do not
        # silently turn scratches, changed conditions or weights into misses.
        context = ("scheduledOffAt", "surface", "distanceM", "going", "classCode")
        if any(target[k] != actual[k] for k in context):
            continue
        original = {h["number"]: h for h in target["runners"]}
        projected = {h["number"]: {k: h[k] for k in TARGET_HORSE}
                     for h in actual["runners"]}
        if original != projected:
            continue
        # The cohort function additionally excludes future/unpublished and
        # condition-mismatched records. Do not pass the target race itself.
        earlier = [r for k, (r, available) in outcomes.items()
                   if k != key and available < capture
                   and r["raceDate"] < target["raceDate"]]
        study = support_six_cohort_study(target, earlier)
        matched += 1
        finish = {h["number"]: h["finish"] for h in actual["runners"]}
        baseline = 3 / len(finish)
        for group in GROUPS:
            errors, naive = [], []
            for horse in study["horses"]:
                evidence = horse["cohortEvidence"][group]
                if not evidence["minimumCoverageMet"]:
                    continue
                # Use the unrounded observed proportion, not reported percent.
                p = evidence["observedTop3"] / evidence["observedRunners"]
                y = int(finish[horse["number"]] <= 3)
                errors.append((p - y) ** 2)
                naive.append((baseline - y) ** 2)
            if errors:
                m = metrics[group]
                m["races"] += 1
                m["runners"] += len(errors)
                # Race-balanced means: big fields do not dominate.
                m["cohortError"] += sum(errors) / len(errors)
                m["baselineError"] += sum(naive) / len(naive)
    by_group = {}
    for group, m in metrics.items():
        enough = m["races"] >= MIN_EVAL_RACES and m["runners"] >= MIN_EVAL_RUNNERS
        by_group[group] = {
            "comparedRaces": m["races"], "comparedRunners": m["runners"],
            "minimumHoldoutCoverageMet": enough,
            "cohortTopThreeBrier": round(m["cohortError"] / m["races"], 6) if enough else None,
            "baselineTopThreeBrier": round(m["baselineError"] / m["races"], 6) if enough else None,
            "independentlyValidated": False,
        }
    return {
        "version": VERSION, "capturesProvided": len(captures),
        "matchedCaptures": matched, "unmatchedCaptures": len(captures) - matched,
        "minimumEvaluationRaces": MIN_EVAL_RACES,
        "minimumEvaluationRunners": MIN_EVAL_RUNNERS,
        "byGroup": by_group, "researchOnly": True,
        "independentJraVerified": False, "modelCalibrated": False,
        "formalScoreReady": False, "changesExistingReceipts": False,
        "newProviderRequests": 0,
    }
