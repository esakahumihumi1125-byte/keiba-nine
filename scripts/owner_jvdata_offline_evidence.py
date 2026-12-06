"""Offline ARC RACE evidence readiness from an existing PRIVATE per-race report.

No JV-Link, JRDB, HTTP, Render, GitHub, account access or odds. Input is
the already sanitized JSON left on the owner's PC by the RACE+RCVN probe.
It must never convert history observations into scores/grades or bets.
"""
from datetime import datetime
from html import escape
from pathlib import Path
import re

from evaluation_policy import OWNER_FORMAL_FACTORS
from jrdb_coverage import CoverageError
from jrdb_evidence_readiness import _valid_date
from jrdb_program_preview import TRACKS

VERSION = "arc-race-offline-factor-evidence-1"
SOURCE_VERSION = "owner-jvdata-local-day-history-bridge-1"
MAX_RUNNERS = 18
MAX_RECENT = 5
MAX_OBSERVED = 5000
NUMERIC_KEYS = ("finishPosition", "last3fTenths", "historicalRunningStyleCode")
FACTORS_JP = {
    "training": "調教", "recent": "近走", "course_distance": "コース・距離",
    "pace": "展開・脚質", "ground": "馬場", "pedigree": "血統",
    "draw_weight": "枠・斤量", "jockey_stable": "騎手・厩舎",
    "rotation": "ローテ", "body_condition": "馬体重",
}
assert set(OWNER_FORMAL_FACTORS) == set(FACTORS_JP)


def _int_in(value, low, high):
    return type(value) is int and low <= value <= high


def summarize_runner(horse, *, target_day=None, target_course=None):
    """Never infer quality from positions, missing history, or running style.

    A saved prior result must predate the race being studied. This blocks
    future/same-day results from silently becoming pre-off evidence.
    """
    if target_day is not None and (type(target_day) is not str
                                   or not _valid_date(target_day)):
        raise CoverageError("Invalid target race date")
    if not isinstance(horse, dict):
        raise CoverageError("Invalid private runner summary")
    number, count, recent = (
        horse.get("number"), horse.get("observedRecordCount"),
        horse.get("recentObservedRuns"),
    )
    if (not _int_in(number, 1, MAX_RUNNERS)
            or not _int_in(count, 0, MAX_OBSERVED)
            or not isinstance(recent, list)
            or len(recent) > MAX_RECENT or len(recent) > count
            or horse.get("graded") is not False
            or horse.get("missingHistoryUnproven") is not True):
        raise CoverageError("Invalid private history collection")

    # Target context is an unverified local RA2 candidate, not official JRA.
    # A missing context stays unknown rather than zero comparable runs.
    comparable = [] if target_course is not None else None
    finishes, corners, styles, last3f, dates = [], [], [], [], []
    historical_course_rows = historical_going_rows = 0
    field_relative_runs = []
    pace_positions = [] if target_course is not None else None
    for run in recent:
        if not isinstance(run, dict) or not isinstance(run.get("date"), str):
            raise CoverageError("Invalid private prior run")
        day = run["date"]
        if not _valid_date(day):
            raise CoverageError("Invalid private prior date")
        if target_day is not None and day >= target_day:
            raise CoverageError("Historical race is not before target date")
        if day in dates:
            raise CoverageError("Duplicate private prior race date")
        dates.append(day)
        finish, closing, style = [run.get(k) for k in NUMERIC_KEYS]
        if finish is not None and not _int_in(finish, 1, 18):
            raise CoverageError("Invalid private finish position")
        if closing is not None and not _int_in(closing, 1, 998):
            raise CoverageError("Invalid private closing time")
        if style is not None and not _int_in(style, 1, 4):
            raise CoverageError("Invalid private historical style")
        raw_corners = run.get("cornerPositions")
        if not isinstance(raw_corners, list) or len(raw_corners) != 4:
            raise CoverageError("Invalid private corner data")
        if any(x is not None and not _int_in(x, 1, 18)
               for x in raw_corners):
            raise CoverageError("Invalid private corner value")
        # RA7 describes the PAST race, not the target race. Only count
        # a genuine, explicitly joined course; never infer current course
        # or current going from a past performance.
        ra_joined = run.get("historicalRaceContextMatched") is True
        past_surface = run.get("surface")
        past_distance = run.get("distanceMeters")
        past_going = run.get("going")
        if (ra_joined and past_surface in ("芝", "ダート")
                and _int_in(past_distance, 400, 10000)):
            historical_course_rows += 1
            if past_going in ("良", "稍重", "重", "不良"):
                historical_going_rows += 1
        starters = run.get("historicalStarterCount")
        finishers = run.get("historicalFinishersCount")
        # Old files lack these optional fields. Do not invent denominators.
        # The proportion beaten is descriptive, not an ability score.
        relative = None
        if (ra_joined and _int_in(starters, 2, 18)
                and _int_in(finishers, 1, starters)
                and _int_in(finish, 1, finishers)
                and run.get("hasAbnormalCode") is False
                and all(x is None or x <= starters for x in raw_corners)):
            relative = {
                "starters": starters, "finishers": finishers,
                "finishPosition": finish,
                "finisherPositionPercentile": (
                    round(100 * (finishers - finish) / (finishers - 1), 2)
                    if finishers >= 2 else None
                ),
                "finalCornerToFinishGainPerFieldPercent": (
                    round(100 * (raw_corners[-1] - finish) / (starters - 1), 2)
                    if raw_corners[-1] is not None and finishers == starters else None
                ),
            }
        if (comparable is not None and ra_joined
                and run.get("trackCode") == target_course[0]
                and past_surface == target_course[1]
                and _int_in(past_distance, 400, 10000)
                and abs(past_distance - target_course[2]) <= 200
                and run.get("hasAbnormalCode") is False):
            comparable.append({
                "exactDistance": past_distance == target_course[2],
                "fieldRelativeFinishAvailable": (
                    relative is not None
                    and relative["finisherPositionPercentile"] is not None),
            })
        # Compare normalized fourth-corner positions in normal races on
        # the same surface and within 200m, independent of finishing order.
        # Different venues remain eligible; this is a position observation,
        # not an assertion about the target course or actual race pace.
        if (pace_positions is not None and ra_joined
                and past_surface == target_course[1]
                and _int_in(past_distance, 400, 10000)
                and abs(past_distance - target_course[2]) <= 200
                and run.get("hasAbnormalCode") is False
                and _int_in(starters, 4, 18) and finishers == starters
                and _int_in(raw_corners[-1], 1, starters)):
            offset = raw_corners[-1] - 1
            span = starters - 1
            pace_positions.append("front" if 3*offset <= span else
                                  "back" if 3*offset >= 2*span else "middle")
        field_relative_runs.append(relative)
        finishes.append(finish)
        corners.append(raw_corners)
        styles.append(style)
        last3f.append(closing)
    if dates != sorted(dates, reverse=True):
        raise CoverageError("Non-chronological private observations")
    position_counts = ({k: pace_positions.count(k) for k in ("front", "middle", "back")}
                       if pace_positions is not None else None)
    position_label = "insufficient"
    if pace_positions is not None and len(pace_positions) >= 2:
        position_label = next((k for k, n in position_counts.items()
                               if 3*n >= 2*len(pace_positions)), "mixed")
    recent_evidence = any(x is not None for x in finishes)
    pace_evidence = any(x is not None for x in styles + last3f) or any(
        x is not None for row in corners for x in row
    )
    factors = {
        name: {
            "label": FACTORS_JP[name],
            "weight": weight,
            "status": ("observed_not_scored"
                       if (name == "recent" and recent_evidence)
                       or (name == "pace" and pace_evidence)
                       else "past_context_only"
                       if (name == "course_distance" and historical_course_rows)
                       or (name == "ground" and historical_going_rows)
                       else "unverified"),
            "score": None,
            "grade": None,
        }
        for name, weight in OWNER_FORMAL_FACTORS.items()
    }
    return {
        "number": number,
        "historicalRowsObserved": count,
        "visiblePriorRuns": len(recent),
        "observedFinishes": finishes,
        "fieldRelativeHistoricalObservations": field_relative_runs,
        "observedLast3fTenths": last3f,
        "observedCornerPositions": corners,
        "observedStyleCodes": styles,
        "comparableFourthCornerPositions": position_counts,
        "priorPositionPattern": position_label,
        "historicalCourseContextRowsObserved": historical_course_rows,
        "sameVenueSurfaceWithin200mObserved": (
            len(comparable) if comparable is not None else None),
        "sameVenueSurfaceExactDistanceObserved": (
            sum(x["exactDistance"] for x in comparable)
            if comparable is not None else None),
        "comparableRunsWithFieldRelativeFinish": (
            sum(x["fieldRelativeFinishAvailable"] for x in comparable)
            if comparable is not None else None),
        "historicalGoingContextRowsObserved": historical_going_rows,
        "factorEvidence": factors,
        "factorsWithObservations": [
            name for name in OWNER_FORMAL_FACTORS
            if factors[name]["status"] == "observed_not_scored"
        ],
        "totalScore": None,
        "overallGrade": None,
        "eligibleForPrediction": False,
        "historyComplete": False,
        "missingHistoryUnproven": True,
    }


def _workout_observation_counts(coverage, numbers):
    """Read only bounded observation counts; never trust a saved index as a grade."""
    if coverage is None:
        return {}
    if (not isinstance(coverage, dict)
            or coverage.get("formalTrainingGradeReady") is not False
            or coverage.get("coverageVerified") is not False
            or coverage.get("prestartAvailabilityVerified") is not False
            or coverage.get("researchOnly") is not True
            or type(coverage.get("newProviderRequests")) is not int
            or coverage["newProviderRequests"] != 0
            or not isinstance(coverage.get("byNumber"), list)
            or len(coverage["byNumber"]) != len(numbers)
            or not isinstance(coverage.get("heldWorkoutKeysBySpec"), dict)):
        raise CoverageError("Invalid saved workout observation contract")
    scope = set(coverage["heldWorkoutKeysBySpec"])
    if (not scope or not scope <= {"SLOP", "WOOD"}
            or any(not _int_in(x, 0, 1000000)
                   for x in coverage["heldWorkoutKeysBySpec"].values())):
        raise CoverageError("Invalid saved workout scope")
    result = {}
    for row in coverage["byNumber"]:
        if (not isinstance(row, dict) or type(row.get("number")) is not int
                or row["number"] not in numbers or row["number"] in result
                or not isinstance(row.get("bySpec"), dict)
                or set(row["bySpec"]) != scope):
            raise CoverageError("Saved workout roster mismatch")
        counts = {}
        for spec, item in row["bySpec"].items():
            if (not isinstance(item, dict)
                    or not _int_in(item.get("observedWorkouts"), 0, 10000)):
                raise CoverageError("Invalid saved workout count")
            n = item["observedWorkouts"]
            keys = ("last1FCount", "accelerationCount", "fourFCount")
            if (any(not _int_in(item.get(k), 0, n) for k in keys)
                    or (not _int_in(item.get("sixFCount"), 0, n) if spec == "WOOD"
                        else item.get("sixFCount") is not None)):
                raise CoverageError("Saved workout measurements disagree")
            counts[spec] = {k: item[k] for k in ("observedWorkouts", *keys, "sixFCount")}
        result[row["number"]] = counts
    if set(result) != set(numbers):
        raise CoverageError("Saved workout roster incomplete")
    return result


def summarize_one_race(report):
    """Strict version/flags + data minimization for local evidence readiness.

    Unrecognised input fields are never copied into the output, including
    the provider's private record fields, file paths and any horse IDs.
    """
    if (not isinstance(report, dict)
            or report.get("version") != SOURCE_VERSION
            or report.get("privateOwnerOnly") is not True
            or report.get("researchOnly") is not True
            or report.get("formalTenFactorReady") is not False
            or report.get("productionPredictionReady") is not False
            or report.get("bettingReady") is not False
            or report.get("historyCompletenessVerified") is not False
            or report.get("officialStarterListVerified") is not False
            or type(report.get("date")) is not str
            or not _valid_date(report["date"])
            or type(report.get("raceCount")) is not int
            or report["raceCount"] != 1
            or not isinstance(report.get("races"), list)
            or len(report["races"]) != 1
            or not isinstance(report["races"][0], dict)):
        raise CoverageError("Not a private research-only one-race report")
    race = report["races"][0]
    if (race.get("track") not in TRACKS.values()
            or not _int_in(race.get("race"), 1, 12)
            or race.get("graded") is not False
            or race.get("bettingReady") is not False
            or race.get("historyComplete") is not False
            or not isinstance(race.get("byNumber"), list)
            or not 4 <= len(race["byNumber"]) <= MAX_RUNNERS):
        raise CoverageError("Invalid research race details")
    surface = race.get("surfaceCandidate")
    distance = race.get("distanceMetersCandidate")
    track_code = next(k for k, v in TRACKS.items() if v == race["track"])
    target_course = ((track_code, surface, distance)
                     if surface in ("芝", "ダート")
                     and _int_in(distance, 400, 10000) else None)
    horses = [summarize_runner(row, target_day=report["date"],
                              target_course=target_course)
              for row in race["byNumber"]]
    numbers = [horse["number"] for horse in horses]
    if sorted(numbers) != list(range(1, len(numbers) + 1)):
        raise CoverageError("Private runner numbering incomplete")
    # Old saved JSON has no workoutCoverage. Preserve unknown rather
    # than claiming that no training occurred. Do not use compositeResearch.
    workouts = _workout_observation_counts(race.get("workoutCoverage"), numbers)
    if workouts and race.get("status") == "post_off_capture_hold":
        raise CoverageError("Post-off workout evidence is not eligible")
    for horse in horses:
        counts = workouts.get(horse["number"])
        horse["workoutObservationsBySpec"] = counts
        if counts and any(any(item[k] for k in
                              ("last1FCount", "accelerationCount", "fourFCount", "sixFCount"))
                          for item in counts.values()):
            horse["factorEvidence"]["training"]["status"] = "observed_not_scored"
            horse["factorsWithObservations"].insert(0, "training")
    # Inventory all ten factors; past-context observations are distinct
    # from raw observations and neither represents a verified grade.
    factor_coverage = {}
    for key, weight in OWNER_FORMAL_FACTORS.items():
        states = [h["factorEvidence"][key]["status"] for h in horses]
        factor_coverage[key] = {
            "weight": weight, "observedNotScored": states.count("observed_not_scored"),
            "pastContextOnly": states.count("past_context_only"),
            "unverified": states.count("unverified"), "verifiedGradeCount": 0,
        }
    observed = sum(bool(x["historicalRowsObserved"]) for x in horses)
    if not _int_in(race.get("observedHorseHistory"), 0, MAX_RUNNERS):
        raise CoverageError("Invalid private history coverage counter")
    if observed != race["observedHorseHistory"]:
        raise CoverageError("History coverage counter inconsistent")
    patterns = {k: sum(h["priorPositionPattern"] == k for h in horses)
                for k in ("front", "middle", "back", "mixed", "insufficient")}
    known = len(horses) - patterns["insufficient"]
    return {
        "version": VERSION,
        "date": report["date"],
        "track": race["track"], "race": race["race"],
        "runnerCount": len(horses),
        "runnersWithObservedHistory": observed,
        "workoutObservationScope": sorted(next(iter(workouts.values()))) if workouts else [],
        "runnersWithTrainingObservation": factor_coverage["training"]["observedNotScored"],
        "factorObservationCoverage": factor_coverage,
        "runnersWithRecentFinishObservation": sum(
            "recent" in x["factorsWithObservations"] for x in horses),
        "runnersWithPaceObservation": sum(
            "pace" in x["factorsWithObservations"] for x in horses),
        "targetCourseCandidateAvailable": target_course is not None,
        "runnersWithComparableCourseObservations": (
            sum(x["sameVenueSurfaceWithin200mObserved"] > 0 for x in horses)
            if target_course is not None else None),
        "runnersWithPastCourseContext": sum(
            x["historicalCourseContextRowsObserved"] > 0 for x in horses),
        "runnersWithFieldRelativeObservations": sum(
            any(item is not None for item in h["fieldRelativeHistoricalObservations"])
            for h in horses),
        "runnersWithPastGoingContext": sum(
            x["historicalGoingContextRowsObserved"] > 0 for x in horses),
        "priorPositionDistribution": patterns,
        "positionCoverageAdequateForResearch": known >= 3 and known*5 >= len(horses)*3,
        "frontPositionObservedCountRange": [patterns["front"], patterns["front"] + patterns["mixed"] + patterns["insufficient"]],
        "actualPaceForecastReady": False,
        "byNumber": horses,
        "factorNames": [FACTORS_JP[k] for k in OWNER_FORMAL_FACTORS],
        "tenFactorScoresReady": False,
        "formalForecastReady": False,
        "trifectaReady": False,
        "rankedByAbility": False,
        "officialStartersVerified": False,
        "sourceCompletenessVerified": False,
        "networkCalls": 0,
        "rawJvdataExported": False,
        "ownerPrivateOnly": True,
        "researchOnly": True,
        "note": (
            "過去走由来の近走・展開脚質の一部を資料として観測しただけ。"
            "過去走RA7が一致すれば当時の距離・馬場だけ観測する。"
            "今回の条件との比較、調教等の検証不足は未確認のまま。"
            "近走の着順や人気を根拠に加点せず、正式10項目採点・"
            "3連単予想・馬券購入には使わない。"
        ),
    }


def render_evidence_html(result):
    """Static, readable per-horse HTML. No script, links, remote assets."""
    if (not isinstance(result, dict)
            or result.get("version") != VERSION
            or result.get("ownerPrivateOnly") is not True
            or result.get("researchOnly") is not True
            or result.get("formalForecastReady") is not False
            or result.get("trifectaReady") is not False
            or result.get("tenFactorScoresReady") is not False):
        raise CoverageError("Not an offline research-only evidence report")
    def e(value):
        return escape(str(value), quote=True)
    lines = [
        "<!doctype html><html lang='ja'><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        "<title>ARC RACE｜資料確認（PC内）</title>",
        "<style>body{font-family:system-ui,sans-serif;max-width:900px;",
        "margin:auto;padding:20px;background:#f5f7fb;color:#152237}",
        "section{background:white;padding:16px;margin:10px 0;",
        "border-radius:12px}table{border-collapse:collapse;width:100%}",
        "td,th{border-bottom:1px solid #dbe2ec;padding:8px;text-align:left}",
        ".muted{color:#49566a}.warn{padding:14px;border:1px solid #c3a763}",
        "details{margin:8px 0}summary{cursor:pointer;font-weight:700}",
        "</style><h1>ARC RACE｜10項目の資料確認（未採点）</h1>",
        "<p class='warn'>⚠ これは予想ではありません。正式採点、"
        "3連単の買い目、JRAの最終出走・取消・馬場・発走時刻は未確認。</p>",
        "<h2>" + e(result["date"]) + " "
        + e(result["track"]) + " " + e(result["race"]) + "R</h2>",
        "<p>出走馬番 " + e(result["runnerCount"])
        + "頭／過去走記録を観測 " + e(result["runnersWithObservedHistory"])
        + "頭／近走着順の観測 "
        + e(result["runnersWithRecentFinishObservation"])
        + "頭／脚質・展開関連記録の観測 "
        + e(result["runnersWithPaceObservation"])
        + "頭／過去レースのコース条件あり "
        + e(result["runnersWithPastCourseContext"])
        + "頭（今回の適性は未評価）</p>",
        "<p>過去4角の位置傾向（同芝/ダート・距離±200m、2走以上）："
        + e(result.get("priorPositionDistribution", {}))
        + "。実際のペース予測ではありません。</p>",
        "<p class='muted'>馬番順。優劣順でも人気順でもありません。"
        "過去走の記録が見つからなくても新馬とは断定しません。</p>",
    ]
    coverage = result.get("factorObservationCoverage")
    if isinstance(coverage, dict):
        lines.append("<section><h2>10項目の資料カバー率（未採点）</h2>"
                     "<table><tr><th>項目</th><th>資料あり</th><th>過去条件のみ</th><th>未確認</th></tr>")
        for key in OWNER_FORMAL_FACTORS:
            row = coverage[key]
            lines.append("<tr><td>"+e(FACTORS_JP[key])+"</td><td>"
                         +e(row["observedNotScored"])+"</td><td>"
                         +e(row["pastContextOnly"])+"</td><td>"
                         +e(row["unverified"])+"</td></tr>")
        lines.append("</table><p>正式採点済み0頭。調教資料の範囲："
                     +e("・".join(result.get("workoutObservationScope", [])) or "未確認")
                     +"</p></section>")
    for horse in result["byNumber"]:
        recent = horse["factorEvidence"]["recent"]["status"]
        pace = horse["factorEvidence"]["pace"]["status"]
        observed = lambda s: ("資料あり・未採点" if s == "observed_not_scored"
                              else "過去の条件のみ・今回の適性は未評価"
                              if s == "past_context_only" else "未確認")
        finishes = "、".join(
            "不明" if x is None else str(x) + "着"
            for x in horse["observedFinishes"]
        ) or "観測なし"
        three_f = "、".join(
            "不明" if x is None else f"{x / 10:.1f}秒"
            for x in horse["observedLast3fTenths"]
        ) or "観測なし"
        relative = "、".join(
            "不明" if item is None else
            f'{item["finishPosition"]}着/{item["starters"]}頭出走・{item["finishers"]}頭入線'
            for item in horse.get("fieldRelativeHistoricalObservations", [])
        ) or "観測なし"
        lines.append(
            "<section><details><summary>" + e(horse["number"])
            + "番｜過去走 " + e(horse["historicalRowsObserved"])
            + "件｜近走 " + observed(recent)
            + "｜展開・脚質 " + observed(pace)
            + "</summary><p>過去コース条件の観測 "
            + e(horse["historicalCourseContextRowsObserved"])
            + "走／過去の馬場条件の観測 "
            + e(horse["historicalGoingContextRowsObserved"])
            + "走（いずれも今回の適性評価ではない）</p>"
            + "<p>同競馬場・同芝/ダート・距離±200mの過去走："
            + e(horse.get("sameVenueSurfaceWithin200mObserved")
                if horse.get("sameVenueSurfaceWithin200mObserved") is not None
                else "今回の条件不明")
            + "（観測した5走以内・適性点ではない）</p>"
            + "<p>観測した着順：" + e(finishes)
            + "</p><p>上がり3F候補：" + e(three_f)
            + "</p><p>過去走の出走・入線頭数：" + e(relative)
            + "（着順の比較資料・能力点ではない）</p><table><tr><th>10項目</th><th>状態</th></tr>"
        )
        for item in horse["factorEvidence"].values():
            lines.append(
                "<tr><td>" + e(item["label"]) + "</td><td>"
                + observed(item["status"]) + "</td></tr>"
            )
        lines.append("</table></details></section>")
    lines.append(
        "<p class='muted'>調教・今回のコース適性・今回の馬場適性・血統・枠斤量・騎手厩舎・"
        "ローテ・馬体重は未確認分の補完と採点根拠の検証が必要。"
        "過去走の観測件数は強さや勝率を表しません。</p></html>"
    )
    return "".join(lines)


DAY_VERSION = "arc-race-offline-day-factor-evidence-1"


def _material_priorities(rows):
    """Prioritize gathering missing materials, not horse quality or grades.

    Existing policy weights are used only to prioritize collection work.
    Historical context is a separate incomplete condition. An observation
    with no formal grade still requires independent evidence validation.
    """
    priorities = []
    for key, weight in OWNER_FORMAL_FACTORS.items():
        missing = sum(r["factorObservationCoverage"][key]["unverified"] for r in rows)
        past_only = sum(r["factorObservationCoverage"][key]["pastContextOnly"] for r in rows)
        observed = sum(r["factorObservationCoverage"][key]["observedNotScored"] for r in rows)
        affected = sum(bool(r["factorObservationCoverage"][key]["unverified"]
                            or r["factorObservationCoverage"][key]["pastContextOnly"]) for r in rows)
        if not missing and not past_only:
            continue
        priorities.append({
            "factor": key, "weight": weight, "missingMaterialRunners": missing,
            "pastContextOnlyRunners": past_only, "observedNotScoredRunners": observed,
            "affectedSavedRaces": affected,
            "weightedMaterialGap": weight * (missing + past_only),
        })
    priorities.sort(key=lambda r: (-r["weightedMaterialGap"],
                                    -r["affectedSavedRaces"], -r["weight"], r["factor"]))
    return priorities


def summarize_saved_day(report):
    """Aggregate saved race material only; absent races have no denominator."""
    if (not isinstance(report, dict)
            or report.get("version") != SOURCE_VERSION
            or report.get("privateOwnerOnly") is not True
            or report.get("researchOnly") is not True
            or any(report.get(k) is not False for k in (
                "officialStarterListVerified", "officialScratchStateVerified",
                "officialGoingVerified", "formalTenFactorReady",
                "productionPredictionReady", "bettingReady", "autoPurchase",
                "historyCompletenessVerified", "captureTimeIndependentlyVerified"))
            or not _valid_date(report.get("date"))
            or not _int_in(report.get("raceCount"), 1, 36)
            or not isinstance(report.get("races"), list)
            or len(report["races"]) != report["raceCount"]):
        raise CoverageError("Invalid saved day evidence")
    races, seen = [], set()
    for row in report["races"]:
        one = summarize_one_race({**report, "raceCount": 1, "races": [row]})
        coord = one["track"], one["race"]
        if coord in seen:
            raise CoverageError("Duplicate saved race coordinate")
        seen.add(coord)
        races.append({k: one[k] for k in (
            "track", "race", "runnerCount", "factorObservationCoverage",
            "workoutObservationScope")})
    races.sort(key=lambda r: (r["track"], r["race"]))
    def aggregate(rows):
        return {
            "savedRaceCount": len(rows),
            "runnerCount": sum(r["runnerCount"] for r in rows),
            "materialCollectionPriority": _material_priorities(rows),
            "byFactor": {
                key: {"weight": weight, **{
                    status: sum(r["factorObservationCoverage"][key][status] for r in rows)
                    for status in ("observedNotScored", "pastContextOnly",
                                   "unverified", "verifiedGradeCount")}}
                for key, weight in OWNER_FORMAL_FACTORS.items()
            },
        }
    return {
        "version": DAY_VERSION, "date": report["date"],
        "total": aggregate(races),
        "venues": [{"track": track, **aggregate([r for r in races if r["track"] == track]),
                    "savedRaceNumbers": [r["race"] for r in races if r["track"] == track]}
                   for track in sorted({r["track"] for r in races})],
        "races": races, "collectionPriorityIsNotAbilityScore": True,
        "officialScheduleCoverageVerified": False,
        "officialStartersVerified": False, "formalForecastReady": False,
        "tenFactorScoresReady": False, "trifectaReady": False,
        "ownerPrivateOnly": True, "researchOnly": True, "networkCalls": 0,
    }


def render_saved_day_html(result):
    if (result.get("version") != DAY_VERSION
            or result.get("researchOnly") is not True
            or result.get("ownerPrivateOnly") is not True
            or any(result.get(k) is not False for k in (
                "officialScheduleCoverageVerified", "officialStartersVerified",
                "formalForecastReady", "tenFactorScoresReady", "trifectaReady"))):
        raise CoverageError("Invalid day evidence output")
    e = lambda x: escape(str(x), quote=True)
    lines = [
        "<!doctype html><html lang='ja'><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        "<title>ARC RACE｜全場資料確認</title>",
        "<style>body{font:16px/1.6 system-ui,sans-serif;max-width:900px;margin:auto;"
        "padding:16px;background:#f5f7fb;color:#152237}section,details{background:white;"
        "padding:12px;margin:8px 0;border-radius:10px}table{width:100%;border-collapse:collapse}"
        "th,td{text-align:left;padding:5px;border-bottom:1px solid #dbe2ec}"
        "summary{cursor:pointer;font-weight:700;color:#2465a8}</style>",
        "<h1>ARC RACE｜全場・10項目の資料確認</h1><p>"+e(result["date"])+"</p>",
        "<p>保存済みレースのみ。公式開催全Rの網羅は未確認。"
        "資料ありは正式採点ではなく、未確認は低評価ではありません。追加通信0回。</p>",
    ]
    def table(coverage):
        parts = ["<table><tr><th>項目</th><th>資料あり</th><th>過去条件</th><th>未確認</th></tr>"]
        for key in OWNER_FORMAL_FACTORS:
            row = coverage[key]
            parts.append("<tr><td>"+e(FACTORS_JP[key])+"</td><td>"+e(row["observedNotScored"])
                         +"</td><td>"+e(row["pastContextOnly"])+"</td><td>"+e(row["unverified"])+"</td></tr>")
        return "".join(parts)+"</table>"
    def priority_table(summary):
        rows = summary.get("materialCollectionPriority", [])
        if not rows:
            return "<p>追加資料の不足は観測されませんでした。正式採点は未確認です。</p>"
        parts = ["<p>資料補完の優先順（配点×未確認・過去条件のみの頭数）。"
                 "能力点ではなく、正式採点への承認でもありません。</p>",
                 "<table><tr><th>項目</th><th>未確認</th><th>過去条件</th><th>対象R</th></tr>"]
        for row in rows:
            parts.append("<tr><td>"+e(FACTORS_JP[row["factor"]])+"</td><td>"
                         +e(row["missingMaterialRunners"])+"</td><td>"
                         +e(row["pastContextOnlyRunners"])+"</td><td>"
                         +e(row["affectedSavedRaces"])+"</td></tr>")
        return "".join(parts)+"</table>"
    total = result["total"]
    lines.append("<section><h2>保存済み合計 "+e(total["savedRaceCount"])+"R・"
                 +e(total["runnerCount"])+"頭</h2>"+table(total["byFactor"])+"</section>")
    lines.append("<section><h2>優先して補完する資料</h2>"+priority_table(total)+"</section>")
    for venue in result["venues"]:
        lines.append("<section><h2>"+e(venue["track"])+"｜"+e(venue["savedRaceCount"])
                     +"R・"+e(venue["runnerCount"])+"頭</h2>"+table(venue["byFactor"])
                     +"<details><summary>この開催場の資料補完優先順</summary>"
                     +priority_table(venue)+"</details>")
        for race in result["races"]:
            if race["track"] != venue["track"]:
                continue
            lines.append("<details><summary>"+e(race["race"])+"R｜"+e(race["runnerCount"])
                         +"頭</summary><p>調教資料範囲："+e("・".join(race["workoutObservationScope"]) or "未確認")
                         +"</p>"+table(race["factorObservationCoverage"])+"</details>")
        lines.append("</section>")
    lines.append("<p>正式採点・公式結果照合・予想・購入は行いません。</p></html>")
    return "".join(lines)
