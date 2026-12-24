"""Owner-private research formations resilient to *missing recent form*.

The formal 10-factor policy weights workout/recent 30:3. A missing recent
S/A/B/C grade spans 0..9 ordinal research units, not an assumed zero or C.
If candidate first/second/third *membership* is invariant for EVERY possible
assignment of those missing ordinal values, we may show an UNSIGNED,
ungraded, read-only formation preview. It is never an auto-draft, purchase,
official JRA verification, or ROI item. No licensed source values, horse
identities, odds, network access or persistence.

Unlike the normal two-factor drafts this preview cannot create any signed
ticket; it exists exclusively to explain why a particular partial ordering
is or is not safely distinguishable with sparse β data.
"""
from datetime import datetime, timedelta, timezone
import re

from jrdb_coverage import CoverageError
from jrdb_owner_auto_draft import VERSION as DRAFT_VERSION
from evaluation_policy import OWNER_FORMAL_FACTORS as FACTORS

VERSION = "owner-uncertain-recent-preview-1"
JST = timezone(timedelta(hours=9))
OFF = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d\Z", re.ASCII)
DAY = re.compile(r"20\d{6}\Z", re.ASCII)
GRADES = {"S": 3, "A": 2, "B": 1, "C": 0}
MAX_RACES = 120

assert FACTORS["training"] == 30 and FACTORS["recent"] == 3


def _cutoff_proven(ranked, size):
    """Return true only if the entire upper group ALWAYS outranks lower."""
    if size == len(ranked):
        return True
    if size < 1 or size > len(ranked):
        return False
    return (min(x["floor"] for x in ranked[:size])
            > max(x["ceiling"] for x in ranked[size:]))


def _formation(race):
    horses = race.get("runners")
    if (not isinstance(horses, list)
            or not 4 <= len(horses) <= 18
            or race.get("horseCount") != len(horses)):
        return None
    seen, ranked = set(), []
    absent_recent = 0
    for h in horses:
        if (not isinstance(h, dict) or type(h.get("number")) is not int
                or not 1 <= h["number"] <= 18 or h["number"] in seen
                or h.get("training") not in GRADES
                or h.get("recent") not in (*GRADES, "未評価")):
            # Missing TRAINING is too influential for bounded fallback.
            return None
        seen.add(h["number"])
        t, r = GRADES[h["training"]], h["recent"]
        absent_recent += int(r == "未評価")
        # The unknown 3-point factor contributes a possible 0/3/6/9,
        # NEVER a fabricated grade or earned ability score.
        floor = FACTORS["training"] * t
        ceiling = floor + 3 * FACTORS["recent"]
        if r != "未評価":
            floor += FACTORS["recent"] * GRADES[r]
            ceiling = floor
        ranked.append({"number": h["number"], "floor": floor,
                       "ceiling": ceiling})
    if not absent_recent:
        return None
    ranked.sort(key=lambda h: (-h["floor"], -h["ceiling"], h["number"]))
    count = len(ranked)
    # Only 4-5 runner races may show a smaller, mathematically bounded
    # research example. Larger fields retain the established 12-48 shape.
    min_reference_points = 6 if count <= 5 else 12
    def options_with_limits(second_limit, third_limit):
        """Every boundary must survive *all* possibilities for missing recent.

        Neither a tied workout tier nor an unknown recent mark may be split
        by choosing the numerically smaller horse. A partial grade is never
        set to C/zero to make a shape fit.
        """
        result = []
        for first in (1, 2, 3):
            if not _cutoff_proven(ranked, first):
                continue
            for second in range(first + 1, min(count, second_limit) + 1):
                if not _cutoff_proven(ranked, second):
                    continue
                for third in range(second, min(count, third_limit) + 1):
                    if not _cutoff_proven(ranked, third):
                        continue
                    n = first * (second - 1) * (third - 2)
                    if min_reference_points <= n <= 48:
                        result.append((first, second, third, n))
        return result

    # Examine ALL bounded, whole-tier alternatives before choosing a shape.
    # The former staged <=5/<=10 search stopped at the first 12+ point
    # result, even when a wider stable tier gave the owner's preferred
    # 30-40-point example (e.g. 1S/3A/6B/4C: 24 vs 36).
    # A full search never splits tied training bands, and every boundary
    # must still survive all possible missing recent 3-point grades.
    # Second cutoffs beyond 8 cannot fit under 48 (minimum 1*8*7=56);
    # the third cutoff may safely extend through all 18 starters.
    options = options_with_limits(8, 18)
    if not options:
        # A second-place expansion can exceed 48 whenever the entire
        # next training band is large. Only when the previous algorithm
        # would show nothing, keep a strictly separated pair/trio in
        # both slots and retain a complete third-place band. Every
        # cutoff must still hold for ALL missing-recent assignments.
        for first in (2, 3):
            if not _cutoff_proven(ranked, first):
                continue
            for third in range(first + 1, count + 1):
                if not _cutoff_proven(ranked, third):
                    continue
                n = first * (first - 1) * (third - 2)
                if min_reference_points <= n <= 48:
                    options.append((first, first, third, n))
        if not options:
            return None
    # A ONE-horse first tier is permitted only when its minimum score
    # exceeds every other candidate's maximum possible score, including
    # unknown recent form. This remains an UNSIGNED, ungraded hypothesis.
    # In a 4-5 horse field, a stable six-point example may be all the
    # source evidence permits; never create extra combinations by guessing.
    # Prefer the usual 30-40 point research shape. If there is NO
    # mathematically stable 30-40 point option, a bounded 41-48 point
    # unsigned preview may retain a whole tied group; never fabricate
    # missing recent grades, and NEVER sign these formations as tickets.
    # A 48-point example is not a purchase recommendation.
    options.sort(key=lambda x: (
        30 <= x[3] <= 40,
        41 <= x[3] <= 48,
        x[0] == 2, x[0] == 1, x[3]), reverse=True)
    a, b, c, points = options[0]
    return {
        "track": race["track"], "race": race["race"],
        "status": "bounded_recent_uncertainty_only",
        "first": [h["number"] for h in ranked[:a]],
        "second": [h["number"] for h in ranked[:b]],
        "third": [h["number"] for h in ranked[:c]],
        "points": points, "missingRecentCount": absent_recent,
        "assessedTrainingCount": count,
        "eachCutoffProvenForAllRecentGrades": True,
        "officialJraVerified": False, "formalScoreReady": False,
        "predictionReady": False, "bettingReady": False,
        "receiptIssued": False, "actualPurchase": False,
    }


def preview_missing_recent_holds(report, day, *, now):
    """Called AFTER the final server prestart gate on an internal draft."""
    if (not isinstance(report, dict) or report.get("version") != DRAFT_VERSION
            or report.get("researchOnly") is not True
            or report.get("privateOwnerOnly") is not True
            or any(report.get(k) is not False for k in (
                "officialJraVerified", "overallPredictionReady",
                "bettingReady", "autoPurchase"))
            or type(day) is not str or not DAY.fullmatch(day)
            or report.get("date") != day
            or not isinstance(now, datetime) or now.tzinfo is None
            or now.utcoffset() is None
            or not isinstance(report.get("races"), list)
            or len(report["races"]) > MAX_RACES
            or report.get("raceCount") != len(report["races"])):
        raise CoverageError("Invalid uncertain-recent preview contract")
    now = now.astimezone(JST)
    rows, seen, reviewed = [], set(), 0
    for race in report["races"]:
        if (not isinstance(race, dict)
                or type(race.get("track")) is not str
                or type(race.get("race")) is not int
                or not 1 <= race["race"] <= 12
                or (race["track"], race["race"]) in seen
                or race.get("status") not in ("hold", "provisional_draft")):
            raise CoverageError("Invalid source race in preview")
        coord = race["track"], race["race"]
        seen.add(coord)
        if (race["status"] != "hold"
                or race.get("reason") != "missing_factors"):
            continue
        off_text = race.get("postTime")
        if not isinstance(off_text, str) or not OFF.fullmatch(off_text):
            continue
        off = datetime.strptime(day + off_text, "%Y%m%d%H:%M").replace(tzinfo=JST)
        if now >= off:
            continue
        reviewed += 1
        candidate = _formation(race)
        if candidate:
            # Never mistake an absent /tze row for proof of a debut.
            # This labels only an explicit /tra newcomer race NAME with
            # observed zero dated runs for EVERY runner in the same roster.
            # Such a label is NOT JRA-confirmed race classification, and
            # the candidate remains unsigned/ungraded and non-betting.
            horses = race["runners"]
            candidate["newcomerRaceCandidate"] = (
                race.get("newcomerRaceCandidate") is True
                and candidate["missingRecentCount"] == len(horses)
                and all(
                    isinstance(h.get("recentObserved"), dict)
                    and h["recentObserved"].get("datedRuns") == 0
                    and h["recentObserved"].get("completedRuns") == 0
                    for h in horses
                )
            )
            rows.append(candidate)
    return {
        "version": VERSION, "date": day,
        "raceCount": len(report["races"]),
        "reviewedPrestartMissingFactorRaces": reviewed,
        "safeResearchPreviewCount": len(rows), "races": rows,
        "researchOnly": True, "privateOwnerOnly": True,
        "independentJraVerified": False,
        "officialJraVerified": False, "formalTenFactorReady": False,
        "predictionReady": False, "bettingReady": False,
        "changesExistingDrafts": False, "changesExistingReceipts": False,
        "newProviderRequests": 0, "ticketsIssued": 0,
        "note": ("不足した近走3点をC・0点に決めつけず、全ての可能性でも"
                 "1/2/3着候補の区切りが変わらない場合だけ表示する署名なし研究例。"
                 "正式100点、JRA公式照合、購入可能な3連単ではない。"),
    }
