"""Owner-only rule scores from the already fetched /tky and /tze snapshot.

Versioned, uncalibrated model rules, NOT provider grades or win probabilities.
No odds/marks, extra fetch, result data, ticket mutation, or guessed values.
Rotation may reuse an explicit, strictly ordered /tky reference date
when /tze supplies no dates. Distance-only research may use the second
documented aptitude code when the first is absent. Neither is calibrated.
Incomplete running-style cohorts may use a separate, complete race-level
pace forecast and early/late index rank research hypothesis.
"""
from datetime import datetime, timedelta, timezone
import math

from evaluation_policy import OWNER_FORMAL_FACTORS, OWNER_FORMAL_POLICY_VERSION
from jrdb_coverage import CoverageError
from jrdb_evidence_readiness import audit_evidence_coverage, _missing_previous_date
from jrdb_prior_result_references import ordered_prior_reference_dates

VERSION = 'owner-automatic-factor-scores-3'
FACTORS = ('pace', 'jockey_stable', 'rotation', 'course_distance', 'ground')
JST = timezone(timedelta(hours=9))

PACE_VALUES = {'fast': {'1': 40, '2': 55, '3': 85, '4': 75, '5': 80, '6': 75},
               'slow': {'1': 85, '2': 80, '3': 55, '4': 40, '5': 70, '6': 75},
               'balanced': {'1': 60, '2': 70, '3': 70, '4': 60, '5': 75, '6': 75}}
PACE_SCENARIOS = {'H': 'fast', 'M': 'balanced', 'S': 'slow'}


def _number(value):
    if type(value) not in (str, int, float) or len(str(value)) > 24:
        return None
    try:
        n = float(value)
    except (ValueError, OverflowError):
        return None
    return n if math.isfinite(n) and -10000 <= n <= 10000 else None


def _percentile(value, values):
    # Midrank: identical observations ALWAYS receive identical scores.
    # All-equal fields carry no separation and give the neutral midpoint.
    lower = sum(x < value for x in values)
    equal = sum(x == value for x in values)
    return 100 * (lower + (equal - 1) / 2) / (len(values) - 1)


def _slot(key, value, reason):
    weight = OWNER_FORMAL_FACTORS[key]
    if value is None:
        return {'score': None, 'points': None, 'weight': weight,
                'grade': '未評価', 'reason': reason}
    score = round(value, 4)
    grade = 'S' if score >= 85 else 'A' if score >= 70 else 'B' if score >= 55 else 'C'
    return {'score': score, 'points': round(score * weight / 100, 4),
            'weight': weight, 'grade': grade, 'reason': reason}


def _pace_research(race, active, field_size):
    """One coherent research rule for every active horse; never impute styles."""
    missing = [None] * len(active)
    # The existing model was not designed for obstacles or straight courses.
    if race.get('surface') == '障害' or race.get('turn') == '直線':
        return missing, 'pace_course_unsupported'
    if race.get('surface') not in ('芝', 'ダート') or race.get('turn') not in ('右', '左'):
        return missing, 'pace_course_context_missing'
    styles = [e.get('foottype_cd') for e in active]
    valid_styles = ('1', '2', '3', '4', '5', '6')
    # Retain the primary, existing complete-style hypothesis unchanged.
    pace_values = PACE_VALUES
    if all(type(s) is str and s in valid_styles for s in styles):
        front_fraction = sum(s in ('1', '2') for s in styles) / len(active)
        scenario = 'fast' if front_fraction >= .5 else 'slow' if front_fraction <= .25 else 'balanced'
        return [pace_values[scenario][s] for s in styles], 'pace_' + scenario
    # Do not repair a nonempty malformed style. For genuinely absent style
    # data, the documented /tky forecast fields can form a distinct, complete
    # cohort hypothesis. Never assign a synthetic running-style code.
    if any(s is not None and not (type(s) is str and s in ('', *valid_styles))
           for s in styles):
        return missing, 'styles_missing'
    candidate = _pace_index_candidate(active, field_size)
    if candidate is None:
        return missing, 'styles_missing'
    scenario, values = candidate
    return values, 'pace_rank_fallback_' + scenario


def _pace_index_candidate(active, field_size):
    """Reuse the same complete-cohort index hypothesis in a separate study."""
    pace_codes = [e.get('est_pace') for e in active]
    scenarios = PACE_SCENARIOS
    if (any(type(p) is not str or p not in scenarios for p in pace_codes)
            or len(set(pace_codes)) != 1):
        return None
    # The provider documents rank fields as strings. Reject zero, malformed,
    # out-of-field ranks and missing values. Cancelled horses need no ranks.
    ranks = []
    allowed = {str(n) for n in range(1, field_size + 1)}
    for field in ('est_ten_index_rank', 'est_agari_index_rank'):
        values = [e.get(field) for e in active]
        if any(type(v) is not str or v not in allowed for v in values):
            return None
        ranks.append([-int(v) for v in values])  # smaller rank is better
    early, late = ranks
    scenario = scenarios[pace_codes[0]]
    # Explicit, uncalibrated research rule: 2:1 late/early weighting in
    # fast races, the reverse in slow races, equal in balanced races.
    # Bound scores to the existing scenario's style-score range. Identical
    # input ranks remain tied, and no raw provider rank is returned.
    early_weight, late_weight = ((1, 2) if scenario == 'fast' else
                                 (2, 1) if scenario == 'slow' else (1, 1))
    low, high = min(PACE_VALUES[scenario].values()), max(PACE_VALUES[scenario].values())
    values = []
    for a, b in zip(early, late):
        strength = (early_weight * _percentile(a, early)
                    + late_weight * _percentile(b, late)) / (early_weight + late_weight)
        values.append(low + (high - low) * strength / 100)
    return scenario, values


def _pace_scenario_study(active, pace_reason, field_size):
    """Separate counterfactual scores from the existing complete-style rule.

    The three scenarios are hypotheses, not a prediction or confidence
    interval. A provider pace is shown only when every active entry agrees.
    No raw provider fields are emitted and no original points are changed.
    """
    if pace_reason not in ('pace_fast', 'pace_balanced', 'pace_slow'):
        return None
    styles = [e.get('foottype_cd') for e in active]
    if not all(type(s) is str and s in PACE_VALUES['fast'] for s in styles):
        return None
    codes = [e.get('est_pace') for e in active]
    provider = (PACE_SCENARIOS[codes[0]]
                if all(type(c) is str and c in PACE_SCENARIOS and c == codes[0]
                       for c in codes) else None)
    weight = OWNER_FORMAL_FACTORS['pace']
    study = {
        'version': 'owner-pace-scenario-sensitivity-1',
        'primaryScenario': pace_reason.removeprefix('pace_'),
        'providerScenario': provider,
        'runnerCount': len(active), 'weight': weight,
        'researchOnly': True, 'modelCalibrated': False,
        'officialJraVerified': False, 'predictionReady': False,
        'changesExistingScores': False, 'changesExistingReceipts': False,
        'ticketsIssued': 0, 'newProviderRequests': 0,
        'horses': [
            {'number': int(e['horse_number']),
             'fastPoints': round(PACE_VALUES['fast'][s] * weight / 100, 4),
             'balancedPoints': round(PACE_VALUES['balanced'][s] * weight / 100, 4),
             'slowPoints': round(PACE_VALUES['slow'][s] * weight / 100, 4)}
            for e, s in zip(active, styles)
        ],
    }
    # Use the SAME provider pace for the style and index comparisons,
    # isolating the difference between the two research rules rather than
    # confusing it with a different scenario. Both rely on the same feed.
    candidate = _pace_index_candidate(active, field_size)
    if candidate is not None and candidate[0] == provider:
        scenario, values = candidate
        style_points = [h[scenario + 'Points'] for h in study['horses']]
        index_points = [round(v * weight / 100, 4) for v in values]
        aligned = disagreed = ties = 0
        for i in range(len(active)):
            for j in range(i + 1, len(active)):
                a, b = style_points[i] - style_points[j], index_points[i] - index_points[j]
                if a == 0 or b == 0:
                    ties += 1
                elif a * b > 0:
                    aligned += 1
                else:
                    disagreed += 1
        study['indexComparison'] = {
            'version': 'owner-pace-style-index-comparison-1',
            'scenario': scenario, 'runnerCount': len(active),
            'sameSource': True, 'modelCalibrated': False,
            'agreedPairs': aligned, 'disagreedPairs': disagreed, 'tiedPairs': ties,
            'horses': [{'number': int(entry['horse_number']), 'indexPoints': v}
                       for entry, v in zip(active, index_points)],
        }
    return study


def _distance_aptitude_only(race, entry):
    """Uncalibrated distance-only research, not proof of course suitability."""
    distance = race.get('distance_m')
    if (race.get('surface') not in ('芝', 'ダート') or type(distance) is not int
            or not 800 <= distance <= 3600):
        return None, 'course_context_missing'
    code = entry.get('distance_aptitude_cd1')
    bands = ('1', '5', '2', '3')
    reason = 'distance_only_'
    # JRDB /tky documents two distance aptitude code fields, both optional.
    # Keep all existing primary-code grades unchanged, even when the second
    # code looks more favourable. Use a valid secondary observation only
    # when the primary is absent, never to repair a malformed primary.
    # Same provisional distance bands; no claim of course or surface fit.
    if code is None or (type(code) is str and code == ''):
        code = entry.get('distance_aptitude_cd2')
        reason = 'distance_secondary_only_'
    if type(code) is not str or code not in (*bands, '6'):
        return None, 'distance_code_missing'
    if code == '6':
        return 75, reason + 'versatile'
    target = ('1' if distance <= 1400 else '5' if distance <= 1800 else
              '2' if distance <= 2400 else '3')
    gap = abs(bands.index(code) - bands.index(target))
    return ((85, reason + 'match') if gap == 0 else
            (65, reason + 'adjacent') if gap == 1 else
            (40, reason + 'far'))


def _ground_condition_research(race, entry, context):
    """Study muddy-going codes only when the same-race /tka going is present.

    A good-going race receives no synthetic ground score; JRDB heavy-ground
    aptitude is not evidence of performance on a fast, dry or firm track.
    """
    if not isinstance(context, dict) or context.get('conditionProviderFetchStatus') != 'received':
        return None, 'ground_going_unknown'
    if (context.get('track') != race.get('track')
            or context.get('race') != race.get('race')
            or context.get('surface') != race.get('surface')
            or context.get('surface') not in ('芝', 'ダート')
            or context.get('conditionSnapshotPresent') is not True
            or context.get('goingAvailable') is not True):
        return None, 'ground_going_unknown'
    cutoff_status = context.get('conditionUpdateCutoffStatus')
    if cutoff_status == 'after_cutoff':
        return None, 'ground_source_after_cutoff'
    going = context.get('going')
    if going == '良':
        return None, 'ground_good_not_scored'
    if going not in ('稍重', '重', '不良'):
        return None, 'ground_going_unknown'
    # A condition can be visible without an offset-aware timestamp. It
    # remains useful as a display observation, but it cannot grade a horse
    # unless the feed revision can be placed before the prediction cutoff.
    if (cutoff_status != 'before_or_at_cutoff'
            or context.get('conditionUpdateRecorded') is not True
            # An offset-aware, pre-lock update can still be stale. Only
            # the source audit's explicit JST race-window check permits
            # provisional points. Older contexts lack that evidence.
            or context.get('conditionUpdateFreshnessStatus') != 'within_window'):
        return None, 'ground_going_unknown'
    mudder = entry.get('mudder_cd')
    if type(mudder) is not str or mudder not in ('1', '2', '3'):
        return None, 'ground_mudder_code_missing'
    # Provisional 0-100 rule, NOT provider ability points or a win chance.
    table = {'稍重': {'1': 80, '2': 65, '3': 45},
             '重': {'1': 90, '2': 70, '3': 35},
             '不良': {'1': 90, '2': 70, '3': 35}}
    return table[going][mudder], 'ground_soft_mudder_' + mudder


def _rotation_research(past, target, entry):
    # The feed's race_back_1 is supposed to be the most recent run.
    # Do not quietly choose a different date when the order is inconsistent.
    dates = [past.get(f'race_back_{i}_racedate') for i in range(1, 6)]
    present = [d for d in dates if not _missing_previous_date(d)]
    if any(a <= b for a, b in zip(present, present[1:])):
        return None, 'previous_date_order_conflict'
    references = ordered_prior_reference_dates(entry, target.strftime('%Y%m%d'))
    reference_only = False
    if _missing_previous_date(dates[0]):
        # Do not choose a later /tze slot as the newest run, or resolve a
        # partially dated history by guessing that the two feeds align.
        if present or not references:
            return None, 'previous_date_missing'
        day = references[0]
        reference_only = True
    else:
        day = dates[0]
        # An explicit reliable latest /tky reference disagreeing with the
        # dated /tze record is a conflict, not a reason to pick either.
        if references and references[0] != day:
            return None, 'previous_date_crossfeed_conflict'
    gap = (target - datetime.strptime(day, '%Y%m%d').date()).days
    reason = 'rotation_reference_' if reference_only else 'rotation_'
    if 14 <= gap <= 56:
        return 80, reason + '14_56'
    if 7 <= gap <= 90:
        return 65, reason + '7_90'
    return 50, reason + 'outside'


def automatic_factor_scores(programme, entries, recent, day, *, now, race_context=None):
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise CoverageError('Server clock must include timezone')
    audit_evidence_coverage(programme, entries, [], recent, day)
    target = datetime.strptime(day, '%Y%m%d').date()
    # Optional normalized, already-fetched /tka context: no new provider read.
    going_by_race = {}
    if (isinstance(race_context, dict)
            and race_context.get('version') == 'race-context-1'
            # A track/R repeats weekly; reject another date's /tka context.
            # Missing date is unverified, NEVER implicitly today's going.
            and race_context.get('date') == day
            and race_context.get('conditionProviderFetchStatus') == 'received'
            and type(race_context.get('raceCount')) is int
            and isinstance(race_context.get('races'), list)
            and race_context['raceCount'] == len(race_context['races'])
            and len(race_context['races']) <= 120):
        for ctx in race_context['races']:
            if not isinstance(ctx, dict):
                going_by_race = {}
                break
            coordinate = ctx.get('track'), ctx.get('race')
            if (type(coordinate[0]) is not str or not coordinate[0]
                    or type(coordinate[1]) is not int or not 1 <= coordinate[1] <= 12
                    or coordinate in going_by_race):
                going_by_race = {}
                break
            going_by_race[coordinate] = {**ctx, 'conditionProviderFetchStatus': 'received'}
    by_number = {(e['racekey'], e['horse_number']): e for e in entries}
    by_id = {(e['racekey'], e['horse_id']): e for e in entries if e.get('horse_id')}
    history = {}
    for row in recent:
        entry = by_id.get((row['racekey'], row.get('horse_id')))
        if entry is None:
            entry = by_number.get((row['racekey'], row.get('horse_number')))
        if entry is None:
            continue
        key = entry['racekey'], entry['horse_number']
        if key in history:
            raise CoverageError('Duplicate recent source')
        history[key] = row
    races = []
    for race in programme:
        key = race['racekey']
        rows = [e for e in entries if e['racekey'] == key]
        reason = None
        if race.get('headcount') != len(rows) or not 4 <= len(rows) <= 18:
            reason = 'roster_incomplete'
        if any(e.get('withdrawn_flag') not in ('0', '1') for e in rows):
            reason = 'withdrawal_unknown'
        active = [e for e in rows if e.get('withdrawn_flag') == '0']
        if len(active) < 4:
            reason = reason or 'too_few_active'
        try:
            off = datetime.fromisoformat(target.isoformat() + 'T' + race['post_time'] + ':00+09:00')
        except (ValueError, KeyError, TypeError):
            off = None
        if off is None:
            reason = 'post_time_unknown'
        elif now >= off:
            reason = 'after_start'
        # Current snapshots must never masquerade as historical predictions.
        if target < now.astimezone(JST).date():
            reason = 'after_start'
        result = {'track': race['track'], 'race': race['race'],
                  'status': 'held' if reason else 'scored', 'reason': reason,
                  'postTime': race.get('post_time'), 'horses': []}
        if reason:
            races.append(result)
            continue
        pace_scores, pace_reason = _pace_research(race, active, len(rows))
        pace_study = _pace_scenario_study(active, pace_reason, len(rows))
        if pace_study is not None:
            result['paceScenarioStudy'] = pace_study
        jockeys = [_number(e.get('jockey_index')) for e in active]
        stables = [_number(e.get('stable_index')) for e in active]
        staff_complete = None not in jockeys and None not in stables
        for i, entry in enumerate(active):
            past = history.get((key, entry['horse_number']), {})
            rotation, rotation_reason = _rotation_research(past, target, entry)
            staff = ((_percentile(jockeys[i], jockeys) + _percentile(stables[i], stables)) / 2
                     if staff_complete else None)
            distance_score, distance_reason = _distance_aptitude_only(race, entry)
            ground_score, ground_reason = _ground_condition_research(
                race, entry, going_by_race.get((race['track'], race['race'])))
            slots = {
                'course_distance': _slot('course_distance', distance_score, distance_reason),
                'ground': _slot('ground', ground_score, ground_reason),
                'pace': _slot('pace', pace_scores[i], pace_reason),
                'jockey_stable': _slot('jockey_stable', staff,
                                     'staff_relative_midrank' if staff_complete else 'staff_missing'),
                'rotation': _slot('rotation', rotation, rotation_reason),
            }
            result['horses'].append({'number': int(entry['horse_number']), 'factors': slots})
        races.append(result)
    return {'version': VERSION, 'policyVersion': OWNER_FORMAL_POLICY_VERSION,
            'date': day, 'capturedAt': now.isoformat(), 'races': races,
            'factorKeys': list(FACTORS), 'maximumPoints': sum(OWNER_FORMAL_FACTORS[k] for k in FACTORS),
            'modelCalibrated': False, 'officialJraVerified': False,
            'overallPredictionReady': False, 'newProviderRequests': 0}

