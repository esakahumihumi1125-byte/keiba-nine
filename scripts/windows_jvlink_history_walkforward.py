"""Private retrospective research, not verified prestart replay or a wager.

Reads a completed local SQLite archive read-only. Only RA7/SE7 groups with
complete normal finishing orders. Prior observations must have a strictly
earlier race AND creation day. Current final roster/course are retrospective,
so metrics are not deployable forecast accuracy. No exported rows or model.
"""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from itertools import groupby
import os
from pathlib import Path
import sqlite3
import sys

from jrdb_coverage import CoverageError
from owner_jvdata_horse_history_coverage import _past_result_identity
from owner_jvdata_horse_history_preview import (
    _historical_ra_context, parse_historical_se7_observation,
)
from windows_jvlink_2026_history_store import DATABASE, _record
from windows_jvlink_weekly_read import JST, JvLocalCheckError


def completed_races(conn, *, as_of_day, include_going=False, include_positions=False):
    """Yield retrospective labels only, never expose paid rows to a caller UI."""
    manifest = dict(conn.execute("SELECT key,value FROM manifest"))
    if (manifest.get("schema") != "arc-race-local-history-1"
            or manifest.get("stream_completed") != "yes"):
        raise JvLocalCheckError("WALKFORWARD_ARCHIVE_INVALID")
    limit = (datetime.strptime(as_of_day, "%Y%m%d") + timedelta(days=1)).strftime("%Y%m%d")
    cursor = conn.execute(
        "SELECT race_key,kind,category,created_day,raw,digest,race_day "
        "FROM records ORDER BY race_key")
    for key, group in groupby(cursor, key=lambda r:r[0]):
        rows = list(group)
        if len(rows) > 500:
            raise JvLocalCheckError("WALKFORWARD_TOO_MANY_REVISIONS")
        if not rows or key[:8] >= as_of_day:
            continue
        valid = True
        for stored_key, kind, category, created, raw, digest, day in rows:
            parsed = _record(raw)
            if (parsed is None or parsed[:6] != (digest, kind, category, day, stored_key, created)
                    or created > as_of_day):
                valid = False
                break
        if not valid:
            yield key, None, "archive_row_conflict"
            continue
        # Conservative: deletion or cancellation and any conflicting
        # final revisions remain excluded; do not guess source precedence.
        if any(r[2] in ("0","9") for r in rows):
            yield key, None, "cancel_or_delete"
            continue
        ras = [r for r in rows if r[1:3] == ("RA","7")]
        ses = [r for r in rows if r[1:3] == ("SE","7")]
        if (len(ras) != 1 or not 4 <= len(ses) <= 18
                or any(r[3] < key[:8] for r in ras+ses)):
            yield key, None, "missing_or_conflicting_final_rows"
            continue
        try:
            _, context = _historical_ra_context(ras[0][4], limit, as_of_day)
            n = context["historicalStarterCount"]
            if (context["surface"] not in ("芝","ダート")
                    or context["distanceMeters"] is None
                    or n != len(ses) or context["historicalFinishersCount"] != n):
                raise CoverageError("Incomplete normal field")
            horses, numbers, places, positions = [], set(), set(), {}
            for row in ses:
                raw = row[4]
                horse, _ = _past_result_identity(raw, limit)
                run = parse_historical_se7_observation(raw, limit)
                number = int(raw[28:30])
                finish = run["finishPosition"]
                if (not 1 <= number <= 18 or number in numbers or finish is None
                        or run["hasAbnormalCode"] or finish in places
                        or any(h[0] == horse for h in horses)):
                    raise CoverageError("Ambiguous result")
                numbers.add(number)
                places.add(finish)
                horses.append((horse, finish))
                corner = run["cornerPositions"][-1]
                if type(corner) is int and 1 <= corner <= n:
                    positions[horse] = (corner - 1) / (n - 1)
            if places != set(range(1,n+1)):
                raise CoverageError("Missing finishing positions")
        except (ValueError, TypeError, CoverageError):
            yield key, None, "incomplete_or_abnormal_field"
            continue
        result = (max(r[3] for r in ras+ses), key[8:10],
                  context["surface"], context["distanceMeters"], horses)
        if include_going:
            result += (context["going"],)
        if include_positions:
            result += (positions,)
        yield key, result, None


COURSE_HOLDOUT_START = "20260701"


def _period_summary(stats):
    def average(loss, n):
        return round(loss / n, 6) if n else None
    return {
        "strictRaces": stats["strictRaces"],
        "strictRunners": stats["strictRunners"],
        "strictModelBrier": average(stats["strictLoss"], stats["strictRunners"]),
        "strictUniformBrier": average(stats["strictUniform"], stats["strictRunners"]),
        "partialRaces": stats["partialRaces"],
        "fieldRunners": stats["fieldRunners"],
        "observedRunners": stats["observedRunners"],
        "unknownRunners": stats["fieldRunners"] - stats["observedRunners"],
        "modelBrier": average(stats["partialLoss"], stats["fieldRunners"]),
        "uniformBrier": average(stats["partialUniform"], stats["fieldRunners"]),
        "observedModelBrier": average(stats["observedLoss"], stats["observedRunners"]),
        "observedUniformBrier": average(stats["observedUniform"], stats["observedRunners"]),
    }


GOING_LABELS = ("良", "稍重", "重", "不良")


def _going_summary(stats):
    n = stats["observedRunners"]
    return {
        "racesWithKnownGoing": stats["knownRaces"],
        "racesWithMatchedHistory": stats["matchedRaces"],
        "fieldRunners": stats["fieldRunners"],
        "observedRunners": n,
        "unknownRunners": stats["fieldRunners"] - n,
        "goingModelBrier": round(stats["goingLoss"] / n, 6) if n else None,
        "courseOnlyBrier": round(stats["courseLoss"] / n, 6) if n else None,
        "uniformBrier": round(stats["uniformLoss"] / n, 6) if n else None,
    }


def _position_summary(stats):
    n = stats["evaluatedRunners"]
    return {
        "fieldRunners": stats["fieldRunners"],
        "actualPositionKnown": stats["actualPositionKnown"],
        "evaluatedRunners": n,
        "modelMeanSquaredError": round(stats["modelLoss"] / n, 6) if n else None,
        "midfieldMeanSquaredError": round(stats["baselineLoss"] / n, 6) if n else None,
    }


def evaluate(conn, *, as_of_day):
    """Sequential top-three frequency baseline versus uniform field chance.

    A prior horse's exact venue, surface and distance bucket (200m) are
    matched. Smooth with three pseudo-observations of uniform field chance.
    Only races with evidence for all horses are scored. Earlier observations
    are admitted when their *creation day* is strictly before the target.
    """
    skipped, pending, history = Counter(), [], defaultdict(lambda:[0,0])
    count = runners = 0
    baseline_loss = model_loss = 0.0
    # Separate relaxed research view; never replace the strict baseline.
    nearby = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    partial_races = partial_runners = observed_runners = 0
    partial_loss = partial_uniform = observed_loss = observed_uniform = 0.0
    periods = {name: Counter() for name in ('earlier', 'holdout')}
    going_history = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    going_stats = {(surface, going): Counter() for surface in ("芝", "ダート")
                   for going in GOING_LABELS}
    going_periods = {name: Counter() for name in ("earlier", "holdout")}
    unknown_going_races = 0
    position_history = defaultdict(lambda: [0, 0.0])
    position_stats = {surface: Counter() for surface in ("芝", "ダート")}
    position_periods = {name: Counter() for name in ("earlier", "holdout")}
    for key, record, reason in completed_races(
            conn, as_of_day=as_of_day, include_going=True, include_positions=True):
        if reason:
            skipped[reason] += 1
            continue
        day = key[:8]
        period = periods['earlier' if day < COURSE_HOLDOUT_START else 'holdout']
        # Keep the same-day boundary even when multiple venues are read.
        ready = [x for x in pending if x[0] < day]
        pending = [x for x in pending if x[0] >= day]
        for _, venue, surface, distance, horses, old_going, old_positions in ready:
            for horse, finish in horses:
                stats = history[(horse,venue,surface,distance//200)]
                stats[0] += 1
                stats[1] += int(finish <= 3)
                prior = nearby[(horse, venue, surface)][distance]
                prior[0] += 1
                prior[1] += int(finish <= 3)
                if old_going in GOING_LABELS:
                    condition = going_history[(horse, venue, surface, old_going)][distance]
                    condition[0] += 1
                    condition[1] += int(finish <= 3)
            for horse, position in old_positions.items():
                history_position = position_history[(horse, surface)]
                history_position[0] += 1
                history_position[1] += position
        available, venue, surface, distance, horses, going, positions = record
        # Research target is normalized next-race fourth-corner position,
        # NOT finishing place, actual pace or a formal factor assessment.
        # Require two prior known positions on the same surface, admitted
        # strictly before this date. Compare on identical observed runners.
        position_groups = (position_stats[surface],
                           position_periods['earlier' if day < COURSE_HOLDOUT_START else 'holdout'])
        for group in position_groups:
            group["fieldRunners"] += len(horses)
            group["actualPositionKnown"] += len(positions)
        for horse, actual in positions.items():
            count_and_sum = position_history.get((horse, surface))
            if not count_and_sum or count_and_sum[0] < 2:
                continue
            predicted = count_and_sum[1] / count_and_sum[0]
            for group in position_groups:
                group["evaluatedRunners"] += 1
                group["modelLoss"] += (predicted - actual)**2
                group["baselineLoss"] += (.5 - actual)**2
        # Match exact venue and surface, distance within inclusive 200m.
        # Missing history stays unknown; uniform probability is only a
        # comparator fallback, not evidence or an assigned factor grade.
        matches = []
        for horse, _ in horses:
            samples = [v for d, v in nearby.get((horse, venue, surface), {}).items()
                       if abs(d - distance) <= 200]
            matches.append((sum(v[0] for v in samples), sum(v[1] for v in samples)))
        # Compare going-specific and course-only estimates on the SAME
        # observed runners. No advantage from selecting different samples.
        # Current going is retrospective RA7, not prestart verified going.
        if going in GOING_LABELS:
            groups = (going_stats[(surface, going)],
                      going_periods['earlier' if day < COURSE_HOLDOUT_START else 'holdout'])
            for group in groups:
                group["knownRaces"] += 1
                group["fieldRunners"] += len(horses)
            matched_any = False
            p = 3 / len(horses)
            for (horse, finish), (course_n, course_hits) in zip(horses, matches):
                samples = [v for d, v in going_history.get(
                    (horse, venue, surface, going), {}).items()
                           if abs(d - distance) <= 200]
                n, hits = sum(v[0] for v in samples), sum(v[1] for v in samples)
                if not n:
                    continue
                matched_any = True
                y = int(finish <= 3)
                for group in groups:
                    group["observedRunners"] += 1
                    group["goingLoss"] += ((hits + 3*p)/(n+3) - y)**2
                    group["courseLoss"] += ((course_hits + 3*p)/(course_n+3) - y)**2
                    group["uniformLoss"] += (p-y)**2
            if matched_any:
                for group in groups:
                    group["matchedRaces"] += 1
        else:
            unknown_going_races += 1
        if any(n for n, _ in matches):
            p = 3 / len(horses)
            partial_races += 1
            partial_runners += len(horses)
            period['partialRaces'] += 1
            period['fieldRunners'] += len(horses)
            for (_, finish), (n, hits) in zip(horses, matches):
                y = int(finish <= 3)
                predicted = (hits + 3 * p) / (n + 3) if n else p
                loss, uniform = (predicted - y)**2, (p - y)**2
                partial_loss += loss
                partial_uniform += uniform
                period['partialLoss'] += loss
                period['partialUniform'] += uniform
                if n:
                    observed_runners += 1
                    observed_loss += loss
                    observed_uniform += uniform
                    period['observedRunners'] += 1
                    period['observedLoss'] += loss
                    period['observedUniform'] += uniform
        stats = [history.get((h,venue,surface,distance//200)) for h,_ in horses]
        if all(s is not None and s[0] > 0 for s in stats):
            p = 3/len(horses)
            count += 1
            runners += len(horses)
            period['strictRaces'] += 1
            period['strictRunners'] += len(horses)
            for (_,finish), (n,hits) in zip(horses,stats):
                y = int(finish <= 3)
                predicted = (hits+3*p)/(n+3)
                loss, uniform = (predicted-y)**2, (p-y)**2
                model_loss += loss
                baseline_loss += uniform
                period['strictLoss'] += loss
                period['strictUniform'] += uniform
        else:
            skipped["prior_course_history_incomplete"] += 1
        pending.append(record)
    return {"evaluatedRaces":count,"evaluatedRunners":runners,
            "skippedRaces":dict(skipped),
            "modelBrier":round(model_loss/runners,6) if runners else None,
            "uniformBrier":round(baseline_loss/runners,6) if runners else None,
            "partialCoverage": {
                "evaluatedRaces": partial_races, "fieldRunners": partial_runners,
                "observedRunners": observed_runners,
                "unknownRunners": partial_runners - observed_runners,
                "modelBrier": round(partial_loss / partial_runners, 6) if partial_runners else None,
                "uniformBrier": round(partial_uniform / partial_runners, 6) if partial_runners else None,
                "observedModelBrier": round(observed_loss / observed_runners, 6) if observed_runners else None,
                "observedUniformBrier": round(observed_uniform / observed_runners, 6) if observed_runners else None,
                "distanceToleranceMeters": 200, "missingEvidenceGraded": False,
            },
            "chronologicalStudy": {
                "holdoutStart": COURSE_HOLDOUT_START,
                "ruleSelectedBeforeHoldout": False,
                "earlier": _period_summary(periods["earlier"]),
                "holdout": _period_summary(periods["holdout"]),
            },
            "goingStudy": {
                "unknownGoingRaces": unknown_going_races,
                "retrospectiveGoing": True,
                "prestartGoingVerified": False,
                "bySurfaceAndGoing": {
                    surface: {going: _going_summary(going_stats[(surface, going)])
                              for going in GOING_LABELS}
                    for surface in ("芝", "ダート")
                },
                "earlier": _going_summary(going_periods["earlier"]),
                "holdout": _going_summary(going_periods["holdout"]),
            },
            "fourthCornerStudy": {
                "minimumPriorPositions": 2,
                "normalizedPositionRange": "0..1",
                "prestartAvailabilityVerified": False,
                "actualPacePredicted": False,
                "bySurface": {surface: _position_summary(stats)
                              for surface, stats in position_stats.items()},
                "earlier": _position_summary(position_periods["earlier"]),
                "holdout": _position_summary(position_periods["holdout"]),
            },
            "retrospectiveFinalRoster":True,"prestartAvailabilityVerified":False,
            "formalTenFactorReady":False,"modelSaved":False,
            "newProviderRequests":0}


def main():
    if os.name != "nt":
        print("ARC_RACE_WALKFORWARD=WINDOWS_REQUIRED")
        return 1
    print("Active licence required. Local retrospective course study, no data exported.")
    if input("Type YES to analyze (Enter = cancel): ").strip() != "YES":
        print("ARC_RACE_WALKFORWARD=CANCELLED")
        return 0
    try:
        base = Path(os.environ.get("LOCALAPPDATA",""))
        path = base/"ARC-RACE-private"/"licensed-history"/DATABASE
        if not base.is_absolute() or path.is_symlink() or not path.is_file():
            raise JvLocalCheckError("WALKFORWARD_ARCHIVE_NOT_FOUND")
        conn = sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)
        try:
            conn.execute("PRAGMA query_only=ON")
            report = evaluate(conn, as_of_day=datetime.now(JST).strftime("%Y%m%d"))
        finally:
            conn.close()
        print("ARC_RACE_WALKFORWARD=RETROSPECTIVE_ONLY")
        print("EVALUATED_RACES="+str(report["evaluatedRaces"]))
        print("EVALUATED_RUNNERS="+str(report["evaluatedRunners"]))
        print("MODEL_BRIER="+str(report["modelBrier"]))
        print("UNIFORM_BRIER="+str(report["uniformBrier"]))
        partial = report["partialCoverage"]
        print("PARTIAL_RACES="+str(partial["evaluatedRaces"]))
        print("PARTIAL_OBSERVED_RUNNERS="+str(partial["observedRunners"])+"/"+str(partial["fieldRunners"]))
        print("PARTIAL_MODEL_BRIER="+str(partial["modelBrier"]))
        print("PARTIAL_UNIFORM_BRIER="+str(partial["uniformBrier"]))
        print("PARTIAL_OBSERVED_MODEL_BRIER="+str(partial["observedModelBrier"]))
        print("PARTIAL_OBSERVED_UNIFORM_BRIER="+str(partial["observedUniformBrier"]))
        print("FORMAL_TEN_FACTOR_READY=NO")
        return 0
    except Exception:
        print("ARC_RACE_WALKFORWARD=FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(main())
