"""Private JRDB /tcy workout-index research hints.

The /tcy fields oikirisisu and siagarisisu are provider numeric indexes;
the public JRDB field guide says higher is better, with 60 as a reference.
The experimental S/A/B/C thresholds below are KEIBA NINE hypotheses, NOT
provider grades, trained probabilities, confirmed fitness, or betting advice.
Never publish the resulting hints or return horse-level provider records.
"""
import math
from collections import defaultdict
from evaluation_policy import OWNER_FORMAL_FACTORS
from jrdb_coverage import audit_race_coverage, CoverageError
from jrdb_evidence_readiness import audit_evidence_coverage, HORSE_ID, NUMBER

VERSION = "training-hypothesis-1"
THRESHOLDS = ((75, "S"), (60, "A"), (45, "B"), (0, "C"))
GRADE_LABELS = ("S", "A", "B", "C", "未評価")


def _index(value):
    if value is None or value == "":
        return None
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 200:
        raise CoverageError("Workout index format is invalid")
    return float(value)


def _grade(oikiri, finish):
    # Conservative hypothesis: both a workout AND a finishing-condition
    # index must exist, and the weaker of the two limits the grade.
    if oikiri is None or finish is None:
        return "未評価"
    lower = min(oikiri, finish)
    return next(grade for boundary, grade in THRESHOLDS if lower >= boundary)


def _build_training_hints(programme, entries, training, requested_date, *, numeric=False):
    """Return an INTERNAL number-level candidate grade, with no published data.

    Requires an unambiguous horse-id or horse-number join. Audit first, then
    reject mismatches and duplicate rows rather than picking a "best" value.
    """
    # This checks programme/roster, dates, racekeys and identity consistency.
    audit_evidence_coverage(programme, entries, training, [], requested_date)
    roster = defaultdict(dict)
    identities = {}
    valid_keys = {r["racekey"] for r in programme}
    for entry in entries:
        key, number, hid = entry["racekey"], entry["horse_number"], entry.get("horse_id")
        roster[key][number] = entry
        if hid:
            identities[(key, hid)] = number

    matched = {}
    statuses = {}
    lower_indices = {}
    components = {}
    for row in training:
        key, num, hid = row["racekey"], row.get("horse_number"), row.get("horse_id")
        if key not in valid_keys:
            raise CoverageError("Unexpected training race")
        via_number = num if isinstance(num, str) and NUMBER.fullmatch(num) and num in roster[key] else None
        via_id = identities.get((key, hid)) if isinstance(hid, str) and HORSE_ID.fullmatch(hid) else None
        if via_number and via_id and via_number != via_id:
            raise CoverageError("Training identity mismatch")
        if not (via_number or via_id):
            # No usable identity: cannot attach this value to any runner.
            continue
        number = via_id or via_number
        race_number = (key, number)
        if race_number in matched:
            raise CoverageError("Duplicate workout analysis for same runner")
        oikiri, finish = _index(row.get("oikirisisu")), _index(row.get("siagarisisu"))
        matched[race_number] = _grade(oikiri, finish)
        if numeric and oikiri is not None and finish is not None:
            lower_indices[race_number] = min(oikiri, finish)
            # Prior-week data is an optional, separate observation. A bad
            # value cannot erase the valid current paired-index research.
            try:
                week = _index(row.get("oikirisisu_lastweek"))
            except (CoverageError, OverflowError):
                week = None
            components[race_number] = (oikiri, finish, week)
        statuses[race_number] = ("missing_training_indices"
            if matched[race_number] == "未評価" else "assessed")

    by_race = []
    for race in programme:
        key = race["racekey"]
        grades = {}
        for number in sorted(roster[key]):
            grades[number] = matched.get((key, number), "未評価")
        result = {
            "racekey": key, "track": race["track"], "race": race["race"],
            "gradesByNumber": grades,
            "assessmentStatusByNumber": {n: statuses.get((key, n), "no_linked_training_record") for n in grades},
            "researchOnly": True,
            "predictionReady": False
        }
        if numeric:
            result = _numeric_research_race(race, roster[key], lower_indices, components)
        by_race.append(result)
    return by_race


def build_training_hints(programme, entries, training, requested_date):
    return _build_training_hints(programme, entries, training, requested_date)


def _numeric_research_race(race, roster, lower_indices, components):
    """A separate within-field numeric comparator, not a calibrated grade.

    The weaker of the two provider indices is the same conservative signal
    used by the existing bands. Midrank retains distinctions within a band
    without breaking genuine ties. Only a complete active cohort is compared.
    """
    key = race["racekey"]
    weight = OWNER_FORMAL_FACTORS["training"]
    active = sorted(n for n, entry in roster.items()
                    if entry.get("withdrawn_flag") == "0")
    reason = None
    if (type(race.get("headcount")) is not int
            or race["headcount"] != len(roster)
            or not 4 <= len(roster) <= 18):
        reason = "roster_incomplete"
    elif any(entry.get("withdrawn_flag") not in ("0", "1")
             for entry in roster.values()):
        reason = "withdrawal_unknown"
    elif len(active) < 4:
        reason = "too_few_active"
    elif any((key, n) not in lower_indices for n in active):
        reason = "missing_training_indices"
    points = {n: None for n in active}
    component_ranks = None
    if reason is None:
        values = [lower_indices[key, n] for n in active]
        for n, value in zip(active, values):
            below = sum(x < value for x in values)
            tied = sum(x == value for x in values)
            points[n] = round(weight * (2 * below + tied - 1)
                              / (2 * (len(values) - 1)), 4)
        # Keep the two current measures independent. For this optional
        # view, zero/absent values are not trusted as useful observations.
        # A week rank requires the entire SAME active cohort; never fill
        # blanks or subtract index magnitudes across workout conditions.
        observed = [components[key, n] for n in active]
        if all(a > 0 and b > 0 for a, b, _ in observed):
            full_week = all(w is not None and w > 0 for _, _, w in observed)
            def rank(value, column):
                return 1 + sum(row[column] > value for row in observed)
            component_ranks = [
                {"number": int(n), "workoutRank": rank(a, 0),
                 "finishRank": rank(b, 1),
                 "lastWeekRank": rank(w, 2) if full_week else None}
                for n, (a, b, w) in zip(active, observed)
            ]
    return {
        "track": race["track"], "race": race["race"],
        "researchPointsByNumber": points,
        "componentRanks": component_ranks,
        "weight": weight, "holdReason": reason,
        "researchOnly": True, "modelCalibrated": False,
        "prestartAvailabilityVerified": False,
        "formalGradeReady": False, "predictionReady": False,
    }


def build_training_numeric_research(programme, entries, training, requested_date):
    """Internal comparison for later validation; never publish as provider grades.

    No new reads, no results, no time-of-publication assertion, no changes
    to existing band assessments or forecasts. Raw indices are not returned.
    """
    return {
        "version": "training-numeric-research-1",
        "date": requested_date,
        "races": _build_training_hints(programme, entries, training,
                                       requested_date, numeric=True),
        "researchOnly": True, "modelCalibrated": False,
        "formalGradeReady": False, "predictionReady": False,
        "newProviderRequests": 0,
    }


def summarize_training_hints(hints):
    """Redact identifiers and indexes: only safe per-race aggregate counts."""
    if not isinstance(hints, list) or len(hints) > 120:
        raise ValueError("Invalid training hints")
    out = []
    seen = set()
    for row in hints:
        if not isinstance(row, dict) or not isinstance(row.get("gradesByNumber"), dict):
            raise ValueError("Invalid internal training race")
        key = (row.get("track"), row.get("race"))
        if key in seen:
            raise ValueError("Duplicate training race")
        seen.add(key)
        counts = {grade: 0 for grade in GRADE_LABELS}
        for grade in row["gradesByNumber"].values():
            if grade not in counts:
                raise ValueError("Invalid training grade")
            counts[grade] += 1
        out.append({
            "track": row["track"], "race": row["race"],
            "gradeCounts": counts, "graded": sum(counts[g] for g in GRADE_LABELS[:4]),
            "missing": counts["未評価"], "researchOnly": True, "predictionReady": False
        })
    return {
        "version": VERSION, "races": out, "predictionReady": False,
        "policy": ("追切指数・仕上指数の両方がある場合だけ、暫定の独自閾値で判定。"
                   "S>=75、A>=60、B>=45、C<45。これらはJRDB公式の"
                   "評価ランクでも予測勝率でもなく、調教一項目の研究仮説です。"
                   "他の評価項目・取消・当日馬場が未確認のため買い目は作りません。")
    }
