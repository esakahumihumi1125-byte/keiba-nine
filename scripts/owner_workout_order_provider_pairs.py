"""Read-only postrace concordance study for HMAC-VERIFIED prestart workout order.

Inputs are verified HMAC snapshots + caller-injected JRDB /tse rows, never
browser-supplied outcomes. Exact full-field provisional finish orders are
required. Only aggregate within-band INDEX-ORDER pairs are compared. No
individual JRDB index, horse, race key, finish or payout leaves this module.
A positive concordance is NOT a validated point rubric or win probability.
"""
import re
from datetime import datetime, timezone
from fractions import Fraction

from jrdb_program_preview import TRACKS
from owner_workout_order_receipts import (
    _validate, _clock, WorkoutLockError, BANDS, VERSION as LOCK_VERSION,
)

VERSION = "owner-workout-order-provider-pairs-1"
MAX_ROWS = 2160
MAX_RACES = 36
# Grade-order hypothesis to evaluate, not a proven performance ordering.
# These have disjoint source labels from numeric within-band index ranks.
CROSS_BAND_PAIRS = ("S>A", "S>B", "S>C", "A>B", "A>C", "B>C")


def _top3_expected_capture(horses, actual, *, refine):
    """Expected number of actual podium runners in a fixed 3-runner set.

    Split ties at the third-place selection boundary uniformly, never by
    horse number or the subsequently known finishing order. Preserve the
    S>A>B>C order; the challenger only separates the original same-band
    workout index ranks that were sealed BEFORE the race.
    """
    groups = {}
    for h in horses:
        key = (BANDS.index(h["trainingBand"]),
               h["withinBandRank"] if refine else 0)
        groups.setdefault(key, []).append(h["number"])
    slots = 3
    captured = Fraction(0)
    for key in sorted(groups):
        members = groups[key]
        take = min(slots, len(members))
        captured += Fraction(take * sum(n in actual for n in members), len(members))
        slots -= take
        if not slots:
            break
    return captured


def _top3_summary(pairs):
    n = len(pairs)
    baseline = sum((x[0] for x in pairs), Fraction(0))
    refined = sum((x[1] for x in pairs), Fraction(0))
    def percent(value):
        return round(float(100 * value / (3 * n)), 2) if n else None
    return {
        "method": "training-band-vs-within-band-top3-v1",
        "comparedRaceCount": n,
        "improvedRaceCount": sum(b > a for a, b in pairs),
        "unchangedRaceCount": sum(b == a for a, b in pairs),
        "worsenedRaceCount": sum(b < a for a, b in pairs),
        "baselineCapturePercent": percent(baseline),
        "refinedCapturePercent": percent(refined),
        "differencePercentagePoints": percent(refined - baseline),
        "researchOnly": True, "officialJraVerified": False,
        "modelCalibrated": False, "resultsSigned": False,
        "newProviderRequests": 0,
    }


def compare_workout_order_with_provider(snapshots, rows, day, *,
                                        now, source_read_count=1):
    if (not isinstance(snapshots, list) or not 1 <= len(snapshots) <= MAX_RACES
            or not isinstance(rows, list) or len(rows) > MAX_ROWS
            or type(source_read_count) is not int
            or source_read_count not in (0, 1)
            or (source_read_count == 0 and rows)):
        raise WorkoutLockError("Invalid pair-study inputs")
    current = _clock(now)
    frozen, identities = [], set()
    for snap in snapshots:
        coord = _validate(snap)
        if coord[0] != day or coord in identities:
            raise WorkoutLockError("Invalid or duplicate prestart study race")
        identities.add(coord)
        frozen.append(snap)
    # Strictly check even unrelated provider data; never connect one
    # horse solely by its number without a verified course/day identity.
    provider = {}
    for raw in rows:
        if not isinstance(raw, dict):
            raise WorkoutLockError("Invalid provisional finish row")
        key = raw.get("racekey")
        racedate = raw.get("racedate")
        number = raw.get("horse_number")
        finish = raw.get("order_of_finish")
        if (not isinstance(key, str) or not re.fullmatch(r"[0-9a-f]{8}", key)
                or key[:2] not in TRACKS or key[2:4] != day[2:4]
                or not key[6:].isdigit() or not 1 <= int(key[6:]) <= 12
                or racedate != day or not isinstance(number, str)
                or not re.fullmatch(r"(?:0[1-9]|1[0-8])", number)
                or finish is not None and not isinstance(finish, str)):
            raise WorkoutLockError("Provisional result identity mismatch")
        coord = (TRACKS[key[:2]], int(key[6:]))
        race = provider.setdefault(coord, {
            "keys": set(), "places": {}, "numbers": set(), "complete": True,
        })
        n = int(number)
        race["keys"].add(key)
        if n in race["numbers"]:
            race["complete"] = False
        race["numbers"].add(n)
        trouble = raw.get("trouble_classification")
        if (not isinstance(finish, str)
                or not re.fullmatch(r"(?:0?[1-9]|1[0-8])", finish)
                or trouble not in (None, "", "0")):
            race["complete"] = False
            continue
        place = int(finish)
        if place in race["places"]:
            race["complete"] = False
        race["places"][place] = n

    summary = {grade: {"concordant": 0, "discordant": 0,
                       "equalIndexExcluded": 0} for grade in BANDS}
    cross_summary = {key: {"concordant": 0, "discordant": 0}
                     for key in CROSS_BAND_PAIRS}
    output = []
    top3_pairs = []
    for snap in frozen:
        coord = snap["track"], snap["race"]
        group = provider.get(coord)
        off = datetime.fromisoformat(snap["scheduledOffAt"]).astimezone(timezone.utc)
        n = snap["raceRunnerCount"]
        good = (current >= off and group is not None and group["complete"]
                and len(group["keys"]) == 1 and len(group["numbers"]) == n
                and set(group["numbers"]) == {h["number"] for h in snap["horses"]}
                and set(group["places"]) == set(range(1, n + 1)))
        counts = {grade: {"concordant": 0, "discordant": 0,
                          "equalIndexExcluded": 0} for grade in BANDS}
        cross_counts = {key: {"concordant": 0, "discordant": 0}
                        for key in CROSS_BAND_PAIRS}
        if good:
            finishes = {number: place for place, number in group["places"].items()}
            if n >= 4:
                actual = {group["places"][i] for i in (1, 2, 3)}
                top3_pairs.append((
                    _top3_expected_capture(snap["horses"], actual, refine=False),
                    _top3_expected_capture(snap["horses"], actual, refine=True),
                ))
            for grade in BANDS:
                peers = [h for h in snap["horses"] if h["trainingBand"] == grade]
                for index, left in enumerate(peers):
                    for right in peers[index + 1:]:
                        a, b = left["withinBandRank"], right["withinBandRank"]
                        if a == b:
                            counts[grade]["equalIndexExcluded"] += 1
                        elif ((a < b) == (finishes[left["number"]] < finishes[right["number"]])):
                            counts[grade]["concordant"] += 1
                        else:
                            counts[grade]["discordant"] += 1
            for grade in BANDS:
                for k in summary[grade]:
                    summary[grade][k] += counts[grade][k]
            # This compares ranks across *different* original training
            # S/A/B/C categories. It is not an extension of index ranks:
            # within-band ties are not involved, nor is a 30pt score.
            # Full-field finish order was already validated above.
            for key in CROSS_BAND_PAIRS:
                upper, lower = key.split(">")
                high = [h for h in snap["horses"]
                        if h["trainingBand"] == upper]
                low = [h for h in snap["horses"]
                       if h["trainingBand"] == lower]
                for a in high:
                    for b in low:
                        metric = ("concordant"
                                  if finishes[a["number"]] < finishes[b["number"]]
                                  else "discordant")
                        cross_counts[key][metric] += 1
                        cross_summary[key][metric] += 1
                if sum(cross_counts[key].values()) != len(high) * len(low):
                    raise WorkoutLockError("Cross-band pair count mismatch")
        output.append({
            "track": coord[0], "race": coord[1],
            "providerStatus": "complete_provisional_order" if good else "pending",
            "comparedRunnerCount": n if good else 0,
            "pairCounts": counts if good else None,
            "crossBandPairs": cross_counts if good else None,
            "officialJraVerified": False,
            "predictionVerified": False,
        })
    return {
        "version": VERSION, "date": day,
        "sourceKind": "jrdb-tse-provisional-workout-order-pair-review",
        "sourceReadCount": source_read_count,
        "raceCount": len(output), "races": output,
        "studiedRaceCount": sum(
            x["providerStatus"] == "complete_provisional_order" for x in output),
        "observedPairsByTrainingBand": summary,
        "observedCrossBandPairs": cross_summary,
        "top3Research": _top3_summary(top3_pairs),
        "crossBandHypothesisOnly": True,
        "crossBandResultsSigned": False,
        "sourceReadsForCrossBand": 0,
        "officialJraVerified": False, "accuracyVerified": False,
        "calibrationReady": False, "scoreReady": False,
        "newScoringRubric": False, "bettingReady": False,
        "predictionReady": False, "actualPurchase": False,
        "roiPercent": None, "payoutVerified": False,
        "researchOnly": True, "privateOwnerOnly": True,
        "note": ("発走前に固定した調教指数の同ランク内順序とJRDB暫定着順の"
                 "一致・不一致ペア数を参考集計。元指数が同点の組は対象外。"
                 "資料欠落・取消等を含むレースは未集計。"
                 "異なる調教S/A/B/C同士の優劣も同じ発走前記録と"
                "JRDB暫定着順で比較するが、ランク間の集計はこの画面限りの"
                "未署名研究値。追加JRDB照会0回。"
                "JRA公式結果未照合で、精度・勝率・30点の採点基準ではありません。"),
    }

