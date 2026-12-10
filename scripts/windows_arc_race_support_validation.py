"""Local-only optional support-factor holdout input.

A retrospective RA/SE archive is NOT a prestart capture. This adapter reads
only an already available separate chronological capture dataset and returns
aggregate diagnostics. It never creates that dataset or invents timestamps.
Keep licensed material private, never upload it.
"""
import json
from datetime import datetime
from pathlib import Path

from owner_support_factor_holdout import evaluate_support_holdout, GROUPS
from owner_support_six_cohort_study import JST, _time_checked

FILENAME = "support-factor-captures-v1.json"
MAX_BYTES = 32 * 1024 * 1024


def _unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate JSON property")
        result[key] = value
    return result


def _invalid_constant(_):
    raise ValueError("Invalid JSON constant")


def optional_support_validation(folder, *, as_of_day):
    """No extra reads if absent; no fallback to retrospective snapshots."""
    folder = Path(folder)
    if not folder.is_absolute() or folder.is_symlink() or folder.parent.is_symlink():
        raise ValueError("Invalid private archive path")
    path = folder / FILENAME
    if path.is_symlink():
        raise ValueError("Invalid capture path")
    try:
        with path.open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
    except FileNotFoundError:
        return {"status": "capture_dataset_unavailable", "report": None}
    if len(raw) > MAX_BYTES:
        raise ValueError("Capture dataset too large")
    try:
        as_of = datetime.strptime(as_of_day, "%Y%m%d").date()
        dataset = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object,
                             parse_constant=_invalid_constant)
        if (not isinstance(dataset, dict) or set(dataset) !=
                {"version", "splitDay", "history", "captures"}
                or dataset["version"] != "owner-support-capture-dataset-1"
                or not isinstance(dataset["history"], list)
                or not isinstance(dataset["captures"], list)
                or len(dataset["history"]) > 2500 or len(dataset["captures"]) > 100):
            raise ValueError()
        split = datetime.strptime(dataset["splitDay"], "%Y-%m-%d").date()
        if split.isoformat() != dataset["splitDay"] or split >= as_of:
            raise ValueError()
        for row in dataset["history"] + dataset["captures"]:
            if not isinstance(row, dict):
                raise ValueError()
            day = datetime.strptime(row["raceDate"], "%Y-%m-%d").date()
            if day.isoformat() != row["raceDate"] or day >= as_of:
                raise ValueError()
        cutoff = datetime.combine(as_of, datetime.min.time(), tzinfo=JST)
        if any(_time_checked(row["resultAvailableAt"]) >= cutoff
               for row in dataset["history"]):
            raise ValueError()
        # The existing holdout evaluator also validates the claimed time
        # ordering, whole rosters, conditions and outcome availability.
        report = evaluate_support_holdout(dataset["history"], dataset["captures"],
                                          split_day=dataset["splitDay"])
    except (ValueError, TypeError, KeyError, UnicodeError, RecursionError):
        raise ValueError("Invalid local support capture dataset") from None
    return {"status": "descriptive_only", "report": report}


def support_summary_lines(result):
    yield "SUPPORT_CAPTURE_SCOPE=" + result["status"].upper()
    report = result["report"]
    if report is not None:
        yield "SUPPORT_CAPTURE_MATCHED=" + str(report["matchedCaptures"]) + "/" + str(report["capturesProvided"])
        for group in GROUPS:
            row = report["byGroup"][group]
            prefix = "SUPPORT_" + group.upper()
            yield prefix + "_RACES=" + str(row["comparedRaces"])
            yield prefix + "_RUNNERS=" + str(row["comparedRunners"])
            yield prefix + "_COHORT_BRIER=" + str(row["cohortTopThreeBrier"])
            yield prefix + "_BASELINE_BRIER=" + str(row["baselineTopThreeBrier"])
    yield "SUPPORT_CAPTURE_PROVENANCE_INDEPENDENTLY_VERIFIED=NO"
    yield "SUPPORT_FORMAL_SCORE_READY=NO"
