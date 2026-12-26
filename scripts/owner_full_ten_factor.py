"""Private full-ten-factor ranking gate for independently checked prestart inputs.

Does not fetch or authenticate JRDB/JRA, grade raw provider fields, or publish
predictions. The caller must validate evidence provenance and official checks
server-side; never pass client-asserted verification flags into this helper.
Incomplete, late, tied-boundary, or unverified evidence yields zero tickets.
"""
from datetime import datetime

from evaluation_policy import (OWNER_FORMAL_FACTORS as FACTORS,
    OWNER_FORMAL_POLICY_VERSION as POLICY_VERSION, POINTS,
    supported, timestamp, formal_policy_weights, OWNER_APPROVED_POLICY_VERSION,
    OWNER_CURRENT_FORMAL_POLICY_VERSION, formal_grade_thresholds)
from jrdb_coverage import CoverageError
from owner_formal_formation import formal_formation_sizes
from keiba_trifecta_builder import REQUIRED_EVIDENCE, build_trifecta
from owner_upset_alternative import build_upset_alternative, _hold as hold_upset

VERSION = "owner-full-ten-factor-gate-1"
RECHECK_VERSION = "owner-full-ten-winner-recheck-1"
UNASSESSED = "未評価"
# Two different source families, not just two correlated labels, are needed
# before a lower-ranked horse can be put on the explicit winner review list.
RECHECK_FACTORS = ("training", "course_distance", "pace")
OFFICIAL = ("jra_starters_verified", "jra_scratches_verified",
            "jra_going_verified", "jra_posttime_verified")
assert len(FACTORS) == 10 and sum(FACTORS.values()) == 100


def _clock(value):
    dt = timestamp(value) if isinstance(value, str) else value
    if not isinstance(dt, datetime) or dt.tzinfo is None or dt.utcoffset() is None:
        raise CoverageError("Timezone-aware server clock required")
    return dt


def _grade(weighted, raw_total=100, *, policy_version=POLICY_VERSION):
    # Compare exact integers, not rounded display scores. Policy version
    # distinguishes new bands from immutable historical grades.
    for grade, threshold in formal_grade_thresholds(policy_version).items():
        if 100 * weighted >= 3 * raw_total * threshold:
            return grade
    return UNASSESSED


def _empty_recheck():
    return {
        "version": RECHECK_VERSION,
        "lowerRankCandidates": [], "recentLossCandidates": [],
        "changesTrifecta": False, "addsFirstPlaceAutomatically": False,
        "researchOnly": True, "requiresIndependentPrestartSources": True,
    }


def _has_independent_pair(support):
    """Corroboration needs separate source rows AND separate provider families.

    A different row ID from the same provider is not independent evidence.
    Missing provenance cannot justify a higher-ranked winner-review claim.
    """
    records = tuple(support.values())
    return any(
        left["ids"].isdisjoint(right["ids"])
        and left["families"].isdisjoint(right["families"])
        for i, left in enumerate(records)
        for right in records[i + 1:]
    )



def _evidence_blocker(item, cutoff):
    """Only fixed diagnostic codes leave the private prestart evaluator.

    A malformed or late source must make its factor *unassessed*, not crash
    every other race's work or allow an invented S/A/B/C grade.
    Source values, URLs, freeform reasons and timestamps never leave here.
    """
    if item is None or item["grade"] == UNASSESSED:
        return "factor_unassessed"
    try:
        if supported(item, cutoff):
            return None
    except (ValueError, TypeError, OverflowError, AttributeError):
        return "evidence_timestamp_invalid"
    sources = item.get("evidence")
    if isinstance(sources, list):
        for source in sources:
            if not isinstance(source, dict):
                continue
            raw = source.get("availableAt")
            if raw is None:
                continue
            try:
                if timestamp(raw) > cutoff:
                    return "evidence_after_prediction_cutoff"
            except (ValueError, TypeError, OverflowError, AttributeError):
                return "evidence_timestamp_invalid"
    return "evidence_unverified"


def _empty(status, *, missing=None, missing_reasons=None, evidence=None,
           factor_readiness=None, policy_version=POLICY_VERSION):
    result = {
        "version": VERSION, "policyVersion": policy_version,
        "status": status, "researchOnly": True, "publishable": False,
        "bettingReady": False, "autoPurchase": False, "overallReady": False,
        "ranking": [], "missingByNumber": missing or {},
        "missingReasonCodesByNumber": missing_reasons or {},
        "factorReadinessByNumber": factor_readiness or {},
        "winnerRecheck": _empty_recheck(),
        "upsetAlternative": hold_upset("full_ten_not_ready"),
        "trifecta": build_trifecta([1, 2, 3, 4], evidence=evidence),
    }
    if policy_version in (OWNER_APPROVED_POLICY_VERSION, OWNER_CURRENT_FORMAL_POLICY_VERSION):
        result.update(rawWeightTotal=sum(formal_policy_weights(policy_version).values()), totalWeight=100)
    return result


def full_ten_factor_preview(snapshot, *, now, policy_version=POLICY_VERSION):
    """Compute a private research ranking and conditionally gated 3連単 draft.

    Expected input is a verified *internal* assessment snapshot, not an HTTP
    request or provider payload. Both each S/A/B/C and each official approval
    must have been independently checked by the upstream private service.
    """
    # Legacy callers keep research-6. The trusted live-day adapter explicitly
    # selects the owner-approved 105-raw-weight version.
    weights = formal_policy_weights(policy_version)
    raw_total = sum(weights.values())
    updated = policy_version in (OWNER_APPROVED_POLICY_VERSION, OWNER_CURRENT_FORMAL_POLICY_VERSION)

    def empty(status, **kwargs):
        return _empty(status, policy_version=policy_version, **kwargs)

    if not isinstance(snapshot, dict) or snapshot.get("mode") != "owner_verified_prestart_v1":
        raise CoverageError("Invalid full-factor input")
    as_of, off = timestamp(snapshot.get("asOf")), timestamp(snapshot.get("offAt"))
    current = _clock(now)
    if not as_of < off:
        raise CoverageError("Prediction timestamp is not before the race")
    # Never recalculate a horse ranking after its expected off-time.
    if current >= off or current < as_of:
        return empty("outside_prestart_window")

    horses = snapshot.get("horses")
    if not isinstance(horses, list) or not 4 <= len(horses) <= 18:
        raise CoverageError("Expected 4-18 independently checked starters")
    official = snapshot.get("independentJra")
    if not isinstance(official, dict):
        official = {}
    valid_official = {k: official.get(k) is True for k in OFFICIAL}
    numbers, ranking, missing, missing_reasons, support_by_number = set(), [], {}, {}, {}
    readiness_by_number = {}
    blocked_numbers = set()
    for horse in horses:
        if not isinstance(horse, dict):
            raise CoverageError("Invalid runner assessment")
        n = horse.get("number")
        if type(n) is not int or not 1 <= n <= 18 or n in numbers:
            raise CoverageError("Invalid or duplicate runner number")
        numbers.add(n)
        a = horse.get("assessments")
        if not isinstance(a, dict) or set(a) - set(FACTORS):
            raise CoverageError("Invalid factor names")
        weighted, absent, reason_codes, grades, contributions = 0, [], {}, {}, {}
        for key, weight in weights.items():
            item = a.get(key)
            if item is not None and (
                not isinstance(item, dict) or item.get("grade") not in (*POINTS, UNASSESSED)
            ):
                raise CoverageError("Invalid factor grade")
            blocked_reason = _evidence_blocker(item, as_of)
            if blocked_reason:
                absent.append(key)
                reason_codes[key] = blocked_reason
                grades[key] = UNASSESSED
                continue
            grades[key] = item["grade"]
            # Exact integer third-points avoid 100-point rounding drift.
            # Contribution is informational; only complete evidence can
            # activate a race score or a ranking. Do not leak source IDs.
            numerator = POINTS[item["grade"]] * weight
            weighted += numerator
            contributions[key] = {
                "grade": item["grade"], "weight": weight,
                "earned100": round(100 * numerator / (3 * raw_total), 2),
                "rawThirdPoints": numerator,
            }
            if updated:
                contributions[key]["normalizedWeight100"] = round(100 * weight / raw_total, 6)
        if absent:
            missing[n] = absent
            missing_reasons[n] = reason_codes
        # An *evidence coverage* indicator, NOT a partial ability score.
        # C is an observed grade with zero earned points and MUST count
        # toward coverage. Unassessed/late inputs never count. No grade,
        # score or provider reference is emitted in this diagnostic.
        traced_raw_weight = sum(weights[k] for k in contributions)
        traced_weight = (round(100 * traced_raw_weight / raw_total, 6)
                         if updated else traced_raw_weight)
        readiness_by_number[n] = {
            "traceableFactorCount": len(contributions),
            "traceableWeight": traced_weight,
            "unassessedFactorCount": len(FACTORS) - len(contributions),
            "unassessedWeight": (round(100 * (raw_total - traced_raw_weight) / raw_total, 6)
                                 if updated else 100 - traced_weight),
            "allTenEvidenceTraceable": not absent,
            "coverageIsNotAbilityScore": True,
        }

        if updated:
            readiness_by_number[n]["traceableRawWeight"] = traced_raw_weight
            readiness_by_number[n]["unassessedRawWeight"] = raw_total - traced_raw_weight

        # These flags do NOT create a win pick. They only make a horse
        # eligible for a separate, explicitly reviewed lower-rank hypothesis.
        # Never copy provider references or free-form reasons to the client.
        concerns = horse.get("blockingConcerns", [])
        if not isinstance(concerns, list) or len(concerns) > 12:
            raise CoverageError("Malformed race blocking concerns")
        if concerns:
            blocked_numbers.add(n)
        source_ids = {}
        if not concerns:
            for factor in RECHECK_FACTORS:
                item = a.get(factor)
                if (grades[factor] in ("S", "A")
                        and item is not None
                        and item.get("winSupport") is True):
                    evidence_rows = item["evidence"]
                    families = [e.get("sourceFamily") for e in evidence_rows]
                    # sourceFamily is private, provenance-verified metadata
                    # supplied by the upstream assessment process, never
                    # inferred from an arbitrary sourceId or client input.
                    if all(isinstance(f, str) and f.strip() for f in families):
                        source_ids[factor] = {
                            "ids": frozenset(
                                e["sourceId"].strip() for e in evidence_rows
                            ),
                            "families": frozenset(
                                f.strip().casefold() for f in families
                            ),
                        }
        support_by_number[n] = {
            "sources": source_ids, "blocked": bool(concerns),
        }
        ranking.append({
            "number": n, "grades": grades, "weightedPoints": weighted,
            "factorContributions": contributions,
        })

    # Do not extrapolate or sort partial 2-factor material into a full ranking.
    if missing:
        return empty("missing_evidence", missing=missing,
                      missing_reasons=missing_reasons,
                      factor_readiness=readiness_by_number)

    # Official starter/scratch *flags* cannot prove that the right horses
    # were graded. A trusted future JRA adapter must supply its exact
    # independently checked active-starter roster, never a browser claim.
    # One omitted, extra, duplicated or changed horse blocks the entire
    # formal ranking and all first-place alternatives. The private 2-factor
    # research service is unchanged and does not use this gate.
    confirmed = official.get("confirmedStarterNumbers")
    roster_valid = (type(confirmed) is list
                    and len(confirmed) == len(numbers)
                    and all(type(n) is int and 1 <= n <= 18 for n in confirmed)
                    and len(set(confirmed)) == len(confirmed)
                    and set(confirmed) == numbers)
    if not roster_valid:
        return empty("unverified_starter_roster",
                      factor_readiness=readiness_by_number)

    ranking.sort(key=lambda h: (-h["weightedPoints"], h["number"]))
    for pos, horse in enumerate(ranking):
        horse["score100"] = round(100 * horse["weightedPoints"] / (3 * raw_total), 2)
        # With all ten factors, the exact contribution sum MUST equal the
        # unrounded total used for S/A/B/C and finishing order.
        assert (len(horse["factorContributions"]) == len(FACTORS)
                and sum(row["rawThirdPoints"]
                        for row in horse["factorContributions"].values())
                == horse["weightedPoints"]
                and sum(row["weight"]
                        for row in horse["factorContributions"].values()) == raw_total)
        horse["overallGrade"] = _grade(horse["weightedPoints"], raw_total, policy_version=policy_version)
        horse["rank"] = (ranking[pos - 1]["rank"]
                         if pos and ranking[pos - 1]["weightedPoints"] == horse["weightedPoints"]
                         else pos + 1)

    approval = (snapshot.get("assessmentValidated") is True
                and snapshot.get("predictionValidated") is True)

    recheck = _empty_recheck()
    # An unsupported or stale assessment never contributes, because the
    # full ranking is blocked above when any one factor is unassessed.
    if snapshot.get("assessmentValidated") is True:
        for horse in ranking:
            details = support_by_number[horse["number"]]
            sources = details["sources"]
            if details["blocked"] or not _has_independent_pair(sources):
                continue
            candidate = {
                "number": horse["number"], "rank": horse["rank"],
                "supportFactors": [k for k in RECHECK_FACTORS if k in sources],
                "overallGrade": horse["overallGrade"],
                "decision": "manual_recheck_only",
            }
            if 4 <= horse["rank"] <= 6:
                recheck["lowerRankCandidates"].append(candidate)
            if horse["grades"]["recent"] in ("B", "C"):
                recheck["recentLossCandidates"].append(candidate.copy())
    evidence = {k: valid_official[k] for k in OFFICIAL}
    evidence.update({
        "ten_factor_assessments_verified": snapshot.get("assessmentValidated") is True,
        "prediction_validated": approval,
        "before_off_time": True,
    })
    # Keep the official check and ranking even when generation is blocked.
    response = {
        "version": VERSION, "policyVersion": policy_version,
        "status": "research_only", "researchOnly": True,
        "publishable": False, "bettingReady": False,
        "autoPurchase": False, "overallReady": True,
        "ranking": ranking, "missingByNumber": {},
        "missingReasonCodesByNumber": {},
        "factorReadinessByNumber": readiness_by_number,
        "winnerRecheck": recheck,
        "independentJraVerified": all(valid_official.values()),
        "blockedRunnerCount": len(blocked_numbers),
    }
    if updated:
        response.update(rawWeightTotal=raw_total, totalWeight=100)
    # Even perfect 100-point evidence cannot override an unresolved
    # scratched/uncertain runner. Do not build or display a formation while
    # any horse still has a race-level blocking concern.
    if blocked_numbers:
        response["status"] = "unresolved_runner_blocker"
        response["winnerRecheck"] = _empty_recheck()
        response["upsetAlternative"] = hold_upset("full_ten_not_ready")
        response["trifecta"] = build_trifecta(
            [h["number"] for h in ranking], evidence=None)
        return response
    # Source-based ties cannot be broken by horse number merely to fill slots.
    # The formal ten-factor gate has a separate up-to-48 selector.
    # Older two-factor signed 40-point drafts remain unchanged.
    # Exact equal-score groups are never cut just to fill a point target.
    sizes = formal_formation_sizes(ranking, raw_weight_total=raw_total)
    if sizes is None:
        response["status"] = "ambiguous_score_cutoff"
        response["upsetAlternative"] = hold_upset("ambiguous_score_cutoff")
        response["trifecta"] = build_trifecta(
            [h["number"] for h in ranking], evidence=None)
        return response
    first_size, second_size, third_size = sizes
    response["trifecta"] = build_trifecta(
        [h["number"] for h in ranking], evidence=evidence,
        first=[h["number"] for h in ranking[:first_size]],
        second=[h["number"] for h in ranking[:second_size]],
        third=[h["number"] for h in ranking[:third_size]],
    )
    if response["trifecta"]["status"] == "review_only":
        response["status"] = "review_only"
    # An independently supported lower-ranked winner is an ALTERNATIVE
    # hypothesis only; never edit/replace the sealed primary formation.
    # Fail closed if 4 JRA checks, 10 grades or prestart review are absent.
    response["upsetAlternative"] = build_upset_alternative(
        ranking, recheck, evidence, response["trifecta"],
    )
    return response
