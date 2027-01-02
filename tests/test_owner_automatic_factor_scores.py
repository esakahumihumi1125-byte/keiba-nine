import copy
import json
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from owner_automatic_factor_scores import automatic_factor_scores
from jrdb_coverage import CoverageError
from test_private_service import call, SETTINGS
from private_service import create_app

DAY = '20261121'
NOW = datetime.fromisoformat('2026-11-21T09:00:00+09:00')


def fixture():
    p = [{'racekey': '05265501', 'racedate': DAY, 'track': '東京', 'race': 1,
          'post_time': '10:00', 'headcount': 4, 'surface': '芝', 'turn': '左'}]
    e = [{'racekey': p[0]['racekey'], 'racedate': DAY, 'horse_number': f'{n:02d}',
          'horse_id': f'{n:012d}', 'withdrawn_flag': '0', 'foottype_cd': str(n),
          'jockey_index': str(n), 'stable_index': str(n * 2)} for n in range(1, 5)]
    z = [{**{k: r[k] for k in ('racekey', 'racedate', 'horse_id', 'horse_number')},
          'race_back_1_racedate': '20261031'} for r in e]
    return p, e, z


class AutomaticFactorTests(unittest.TestCase):
    def score(self, data=None, now=NOW):
        return automatic_factor_scores(*(data or fixture()), DAY, now=now)

    def test_numeric_contributions_and_source_immutability(self):
        data = fixture()
        original = copy.deepcopy(data)
        out = self.score(data)
        horses = out['races'][0]['horses']
        self.assertEqual(horses[0]['factors']['jockey_stable']['points'], 0)
        self.assertEqual(horses[3]['factors']['jockey_stable']['points'], 10)
        self.assertEqual(horses[0]['factors']['rotation']['points'], .8)
        self.assertGreater(horses[2]['factors']['pace']['points'], horses[0]['factors']['pace']['points'])
        self.assertEqual(data, original)
        self.assertFalse(out['modelCalibrated'])
        self.assertFalse(out['overallPredictionReady'])
        for private in ('horse_id', 'racekey', 'jockey_index', 'stable_index', '20261031'):
            self.assertNotIn(private, json.dumps(out))

    def test_distance_research_provisional_no_extra_claims(self):
        data = fixture()
        data[0][0].update(surface='芝', distance_m=1600)
        for row, code in zip(data[1], ('5', '1', '2', '6')):
            row['distance_aptitude_cd1'] = code
        original = copy.deepcopy(data)
        out = self.score(data)
        got = [h['factors']['course_distance'] for h in out['races'][0]['horses']]
        self.assertEqual([x['points'] for x in got], [14.45, 11.05, 11.05, 12.75])
        self.assertEqual([x['grade'] for x in got], ['S', 'B', 'B', 'A'])
        self.assertEqual(out['maximumPoints'], 57)
        self.assertEqual(out['version'], 'owner-automatic-factor-scores-3')
        self.assertFalse(out['officialJraVerified'])
        self.assertFalse(out['overallPredictionReady'])
        self.assertEqual(data, original)
        data[1][0]['distance_aptitude_cd1'] = None
        missing = self.score(data)['races'][0]['horses'][0]['factors']['course_distance']
        self.assertIsNone(missing['points'])
        self.assertEqual(missing['reason'], 'distance_code_missing')
        data[0][0]['surface'] = '障害'
        self.assertTrue(all(h['factors']['course_distance']['points'] is None
                            for h in self.score(data)['races'][0]['horses']))
        data[0][0].update(surface='芝', distance_m=4000)
        self.assertTrue(all(h['factors']['course_distance']['points'] is None
                            for h in self.score(data)['races'][0]['horses']))

    def test_distance_uses_documented_secondary_only_when_primary_is_absent(self):
        data = fixture()
        data[0][0].update(surface='芝', distance_m=1600)
        for row, code in zip(data[1], ('5', '1', '3', '6')):
            row.update(distance_aptitude_cd1=None, distance_aptitude_cd2=code)
        original = copy.deepcopy(data)
        out = self.score(data)
        got = [h['factors']['course_distance'] for h in out['races'][0]['horses']]
        self.assertEqual([x['points'] for x in got], [14.45, 11.05, 6.8, 12.75])
        self.assertEqual([x['reason'] for x in got], [
            'distance_secondary_only_match', 'distance_secondary_only_adjacent',
            'distance_secondary_only_far', 'distance_secondary_only_versatile'])
        self.assertEqual(data, original)
        self.assertEqual(out['newProviderRequests'], 0)
        self.assertFalse(out['modelCalibrated'])
        self.assertFalse(out['officialJraVerified'])
        self.assertFalse(out['overallPredictionReady'])
        self.assertNotIn('distance_aptitude_cd2', json.dumps(out))
        # Never replace an existing primary with a more favourable secondary.
        data[1][0]['distance_aptitude_cd1'] = '3'
        data[1][1]['distance_aptitude_cd1'] = ''
        data[1][2].pop('distance_aptitude_cd1')
        got = [h['factors']['course_distance'] for h in self.score(data)['races'][0]['horses']]
        self.assertEqual(got[0]['points'], 6.8)
        self.assertEqual(got[0]['reason'], 'distance_only_far')
        self.assertEqual(got[1]['reason'], 'distance_secondary_only_adjacent')
        self.assertEqual(got[2]['reason'], 'distance_secondary_only_far')

    def test_distance_secondary_does_not_repair_invalid_codes_or_context(self):
        data = fixture()
        data[0][0].update(surface='ダート', distance_m=1800)
        row = data[1][0]
        row['distance_aptitude_cd2'] = '5'
        for invalid in ('0', '4', ' 5', 5, True, [], {}):
            row['distance_aptitude_cd1'] = invalid
            slot = self.score(data)['races'][0]['horses'][0]['factors']['course_distance']
            self.assertIsNone(slot['points'])
            self.assertEqual(slot['reason'], 'distance_code_missing')
        row['distance_aptitude_cd1'] = None
        for invalid in (None, '', '0', '4', ' 5', 5, True, [], {}):
            row['distance_aptitude_cd2'] = invalid
            self.assertIsNone(self.score(data)['races'][0]['horses'][0]
                              ['factors']['course_distance']['points'])
        row['distance_aptitude_cd2'] = '5'
        for surface, distance in (('障害', 1600), ('芝', 4000), ('芝', None)):
            data[0][0].update(surface=surface, distance_m=distance)
            slot = self.score(data)['races'][0]['horses'][0]['factors']['course_distance']
            self.assertIsNone(slot['points'])
            self.assertEqual(slot['reason'], 'course_context_missing')
        # A valid secondary cannot make a post-start race eligible.
        data[0][0].update(surface='芝', distance_m=1600)
        race = self.score(data, now=datetime.fromisoformat(
            '2026-11-21T10:00:00+09:00'))['races'][0]
        self.assertEqual(race['reason'], 'after_start')
        self.assertEqual(race['horses'], [])

    def test_muddy_going_only_from_existing_verified_context(self):
        data = fixture()
        data[0][0].update(surface='芝', distance_m=1600)
        for row, code in zip(data[1], ('1', '2', '3', None)):
            row['mudder_cd'] = code
        context = {
            'version': 'race-context-1', 'date': DAY, 'raceCount': 1,
            'conditionProviderFetchStatus': 'received',
            'races': [{'track': '東京', 'race': 1, 'surface': '芝',
                       'going': '重', 'goingAvailable': True,
                       'conditionSnapshotPresent': True,
                       'conditionUpdateRecorded': True,
                       'conditionUpdateCutoffStatus': 'before_or_at_cutoff',
                       'conditionUpdateFreshnessStatus': 'within_window'}]}
        before = copy.deepcopy(data), copy.deepcopy(context)
        out = automatic_factor_scores(*data, DAY, now=NOW, race_context=context)
        ground = [h['factors']['ground'] for h in out['races'][0]['horses']]
        self.assertEqual([x['points'] for x in ground], [10.8, 8.4, 4.2, None])
        self.assertEqual([x['grade'] for x in ground], ['S', 'A', 'C', '未評価'])
        self.assertEqual(out['maximumPoints'], 57)
        self.assertEqual(out['newProviderRequests'], 0)
        self.assertFalse(out['overallPredictionReady'])
        self.assertEqual((data, context), before)
        after_lock = copy.deepcopy(context)
        after_lock['races'][0]['conditionUpdateCutoffStatus'] = 'after_cutoff'
        ungraded = automatic_factor_scores(*data, DAY, now=NOW,
                                           race_context=after_lock)
        for horse in ungraded['races'][0]['horses']:
            self.assertEqual(horse['factors']['ground']['grade'], '未評価')
            self.assertIsNone(horse['factors']['ground']['points'])
            self.assertEqual(horse['factors']['ground']['reason'],
                             'ground_source_after_cutoff')
            self.assertIsNotNone(horse['factors']['pace']['points'])
        self.assertEqual(ungraded['newProviderRequests'], 0)
        # A pre-lock observation remains a provisional grade, not an
        # official or calibrated ground ability assessment.
        for timing in ({'conditionUpdateCutoffStatus': 'unknown'},
                       {'conditionUpdateCutoffStatus': None},
                       {'conditionUpdateRecorded': False},
                       {'conditionUpdateFreshnessStatus': 'outside_window'},
                       {'conditionUpdateFreshnessStatus': 'unknown'},
                       {'conditionUpdateFreshnessStatus': None}):
            with self.subTest(timing=timing):
                unknown = copy.deepcopy(context)
                unknown['races'][0].update(timing)
                withheld = automatic_factor_scores(*data, DAY, now=NOW,
                                                   race_context=unknown)
                for horse in withheld['races'][0]['horses']:
                    self.assertIsNone(horse['factors']['ground']['points'])
                    self.assertEqual(horse['factors']['ground']['reason'],
                                     'ground_going_unknown')
                    self.assertIsNotNone(horse['factors']['pace']['points'])
        legacy = copy.deepcopy(context)
        legacy['races'][0].pop('conditionUpdateFreshnessStatus')
        self.assertTrue(all(h['factors']['ground']['points'] is None for h in
                            automatic_factor_scores(*data, DAY, now=NOW, race_context=legacy)['races'][0]['horses']))
        good = copy.deepcopy(context)
        good['races'][0]['going'] = '良'
        good_rows = automatic_factor_scores(*data, DAY, now=NOW, race_context=good)
        self.assertTrue(all(h['factors']['ground']['points'] is None
                            for h in good_rows['races'][0]['horses']))
        for invalid in (None, {}, {'version': 'race-context-1',
                                    'raceCount': 1, 'races': context['races'],
                                    'conditionProviderFetchStatus': 'unavailable'}):
            skipped = automatic_factor_scores(*data, DAY, now=NOW, race_context=invalid)
            self.assertTrue(all(h['factors']['ground']['points'] is None
                                for h in skipped['races'][0]['horses']))
        mismatch = copy.deepcopy(context)
        mismatch['races'][0]['track'] = '京都'
        skipped = automatic_factor_scores(*data, DAY, now=NOW, race_context=mismatch)
        self.assertTrue(all(h['factors']['ground']['points'] is None
                            for h in skipped['races'][0]['horses']))
        # The same venue/R can exist on a different date; no borrowed
        # heavy-going assessment, even if all other labels still match.
        for wrong in ('20261114', None):
            stale = copy.deepcopy(context)
            if wrong is None:
                stale.pop('date')
            else:
                stale['date'] = wrong
            unchanged = copy.deepcopy(stale)
            guarded = automatic_factor_scores(*data, DAY, now=NOW,
                                               race_context=stale)
            self.assertEqual(stale, unchanged)
            self.assertTrue(all(h['factors']['ground']['points'] is None
                                for h in guarded['races'][0]['horses']))
            self.assertTrue(all(h['factors']['ground']['reason'] ==
                                'ground_going_unknown'
                                for h in guarded['races'][0]['horses']))
            self.assertTrue(all(h['factors']['pace']['points'] is not None
                                for h in guarded['races'][0]['horses']))

    def test_old_going_source_cannot_supply_points_through_audit(self):
        from jrdb_race_context import audit_race_context
        data = fixture()
        data[0][0]['distance_m'] = 1600
        for row in data[1]:
            row['mudder_cd'] = '1'
        for stamp, expected in (
                ('2026-11-18T23:59:59+09:00', False),
                ('2026-11-19T00:00:00+09:00', True)):
            with self.subTest(stamp=stamp):
                holding = [{'holdingkey': '052655', 'racedate': DAY,
                            'turf_condition_cd': '3', 'dirt_condition_cd': '1',
                            'updated_at': stamp}]
                context = audit_race_context(data[0], holding, DAY, assessment_cutoff=NOW)
                context['conditionProviderFetchStatus'] = 'received'
                result = automatic_factor_scores(*data, DAY, now=NOW, race_context=context)
                for horse in result['races'][0]['horses']:
                    factors = horse['factors']
                    self.assertEqual(factors['ground']['points'] is not None, expected)
                    self.assertIsNotNone(factors['pace']['points'])
                    self.assertIsNotNone(factors['rotation']['points'])
                self.assertEqual(result['newProviderRequests'], 0)
                self.assertFalse(result['overallPredictionReady'])

    def test_malformed_going_coordinates_do_not_erase_other_scores(self):
        data = fixture()
        data[0][0].update(surface='芝', distance_m=1600)
        data[1][0]['mudder_cd'] = '1'
        row = {'track':'東京','race':1,'surface':'芝','going':'重',
               'goingAvailable':True,'conditionSnapshotPresent':True}
        for bad in ({'track':[]},{'race':{}},{'race':True},{'race':13},
                    {'track':None},{'race':'1'},{}):
            context = {'version':'race-context-1','date':DAY,'raceCount':2,
                       'conditionProviderFetchStatus':'received',
                       'races':[row,dict(row,**bad)]}
            before = copy.deepcopy(context)
            report = automatic_factor_scores(*data,DAY,now=NOW,race_context=context)
            for horse in report['races'][0]['horses']:
                self.assertIsNone(horse['factors']['ground']['points'])
                self.assertIsNotNone(horse['factors']['pace']['points'])
                self.assertIsNotNone(horse['factors']['rotation']['points'])
            self.assertEqual(context,before)
            self.assertFalse(report['overallPredictionReady'])

    def test_rotation_rejects_conflicting_or_malformed_horse_coordinates(self):
        for number in ("18", "02", False, 1):
            data = fixture()
            data[2][0]["horse_number"] = number
            with self.assertRaises(CoverageError):
                self.score(data)
        data = fixture()
        data[2][0]["horse_number"] = None
        self.assertEqual(self.score(data)["races"][0]["horses"][0]["factors"]["rotation"]["points"],.8)

    def test_odds_and_popularity_have_no_effect(self):
        data = fixture()
        before = self.score(data)
        for row in data[1]:
            row.update(criteria_win_odds=999, criteria_win_popularity=1, popularity_index=9000,
                       integration_index=9999, odds_mark='1')
        self.assertEqual(before, self.score(data))

    def test_equal_indices_stay_equal_and_missing_is_not_zero(self):
        data = fixture()
        for e in data[1]:
            e.update(jockey_index='2', stable_index='2')
        self.assertEqual({h['factors']['jockey_stable']['points'] for h in
                         self.score(data)['races'][0]['horses']}, {5})
        for invalid in (None, '', 'NaN', float('inf'), True, {}):
            broken = copy.deepcopy(data)
            broken[1][0]['stable_index'] = invalid
            self.assertTrue(all(h['factors']['jockey_stable']['points'] is None
                                for h in self.score(broken)['races'][0]['horses']))
        data[2].pop()
        self.assertIsNone(self.score(data)['races'][0]['horses'][-1]['factors']['rotation']['points'])

    def test_missing_beta_previous_date_does_not_erase_other_factor_scores(self):
        for marker in ("00000000", "   ", "", None):
            data = fixture()
            data[2][0]["race_back_1_racedate"] = marker
            before = copy.deepcopy(data)
            report = self.score(data)
            self.assertEqual(report["races"][0]["status"], "scored")
            self.assertEqual(report["newProviderRequests"], 0)
            horses = report["races"][0]["horses"]
            self.assertIsNone(horses[0]["factors"]["rotation"]["points"])
            self.assertEqual(horses[0]["factors"]["rotation"]["reason"],
                             "previous_date_missing")
            self.assertEqual(horses[1]["factors"]["rotation"]["points"], .8)
            self.assertEqual(horses[0]["factors"]["jockey_stable"]["points"], 0)
            self.assertIsNotNone(horses[0]["factors"]["pace"]["points"])
            self.assertEqual(data, before)
        for invalid in ("00000001", "20260230", "20261121"):
            data = fixture()
            data[2][0]["race_back_1_racedate"] = invalid
            with self.assertRaises(CoverageError):
                self.score(data)

    def test_rotation_can_reuse_existing_dated_entry_references(self):
        data = fixture()
        def set_refs(entry, dates):
            for i in range(1, 6):
                entry[f'lastrace_resultkey{i}'] = (
                    '12345678' + dates[i-1] if i <= len(dates) else None)
        # No /tze row, a row with empty dates, and a different valid
        # interval. This is date-only research, not a fake recent finish.
        set_refs(data[1][0], ['20261031', '20260920'])
        set_refs(data[1][1], ['20261112'])
        set_refs(data[1][2], ['20260801'])
        data[2].pop(0)
        data[2][0]['race_back_1_racedate'] = '00000000'
        data[2][1]['race_back_1_racedate'] = None
        before = copy.deepcopy(data)
        out = self.score(data)
        rotations = [h['factors']['rotation'] for h in out['races'][0]['horses']]
        self.assertEqual([r['points'] for r in rotations], [.8, .65, .5, .8])
        self.assertEqual([r['reason'] for r in rotations], [
            'rotation_reference_14_56', 'rotation_reference_7_90',
            'rotation_reference_outside', 'rotation_14_56'])
        self.assertEqual(out['newProviderRequests'], 0)
        self.assertFalse(out['officialJraVerified'])
        self.assertFalse(out['modelCalibrated'])
        self.assertEqual(data, before)
        for value in ('20261031', '20260920', '20261112', '20260801', 'lastrace_resultkey'):
            self.assertNotIn(value, json.dumps(out))

    def test_rotation_reference_fallback_never_resolves_unknown_or_conflicting_dates(self):
        def with_reference():
            data = fixture()
            entry = data[1][0]
            for i in range(1, 6):
                entry[f'lastrace_resultkey{i}'] = None
            entry['lastrace_resultkey1'] = '1234567820261031'
            data[2][0]['race_back_1_racedate'] = None
            return data
        for mutate in (
            lambda e: e.pop('lastrace_resultkey5'),
            lambda e: e.update(lastrace_resultkey1=None),
            lambda e: e.update(lastrace_resultkey1='12345678', lastrace_racekey1='12345678'),
            lambda e: e.update(lastrace_resultkey1='1234567820261121'),
            lambda e: e.update(lastrace_resultkey1='1234567820260230'),
            lambda e: e.update(lastrace_resultkey2='1234567820261031'),
            lambda e: e.update(lastrace_resultkey2='1234567820261110'),
            lambda e: e.update(lastrace_resultkey3='1234567820261001'),
        ):
            data = with_reference()
            mutate(data[1][0])
            rot = self.score(data)['races'][0]['horses'][0]['factors']['rotation']
            self.assertIsNone(rot['points'])
            self.assertEqual(rot['reason'], 'previous_date_missing')
        data = with_reference()
        data[2][0]['race_back_2_racedate'] = '20261001'
        rot = self.score(data)['races'][0]['horses'][0]['factors']['rotation']
        self.assertIsNone(rot['points'])
        self.assertEqual(rot['reason'], 'previous_date_missing')
        data[2][0]['race_back_1_racedate'] = '20261112'
        rot = self.score(data)['races'][0]['horses'][0]['factors']['rotation']
        self.assertIsNone(rot['points'])
        self.assertEqual(rot['reason'], 'previous_date_crossfeed_conflict')
        data[2][0]['race_back_1_racedate'] = '20261031'
        rot = self.score(data)['races'][0]['horses'][0]['factors']['rotation']
        self.assertEqual(rot['reason'], 'rotation_14_56')
        self.assertEqual(rot['points'], .8)
        expired = self.score(data, now=datetime.fromisoformat('2026-11-21T10:00:00+09:00'))
        self.assertEqual(expired['races'][0]['horses'], [])

    def test_missing_style_withholds_pace_for_whole_race(self):
        data = fixture()
        data[1][0]['foottype_cd'] = None
        self.assertTrue(all(h['factors']['pace']['points'] is None for h in
                            self.score(data)['races'][0]['horses']))
        for style in ('5', '6'):
            data[1][0]['foottype_cd'] = style
            self.assertIsNotNone(self.score(data)['races'][0]['horses'][0]['factors']['pace']['points'])

    def test_pace_scenario_study_compares_existing_rules_without_changing_points(self):
        data = fixture()
        original = self.score(data)['races'][0]
        for row in data[1]:
            row['est_pace'] = 'S'
        before = copy.deepcopy(data)
        result = self.score(data)['races'][0]
        study = result['paceScenarioStudy']
        self.assertEqual(result['horses'], original['horses'])
        self.assertEqual(study['primaryScenario'], 'fast')
        self.assertEqual(study['providerScenario'], 'slow')
        self.assertEqual(study['runnerCount'], 4)
        self.assertEqual(study['weight'], 17)
        expected = [(6.8, 10.2, 14.45), (9.35, 11.9, 13.6),
                    (14.45, 11.9, 9.35), (12.75, 10.2, 6.8)]
        self.assertEqual([(h['fastPoints'], h['balancedPoints'], h['slowPoints'])
                          for h in study['horses']], expected)
        self.assertEqual([h['fastPoints'] for h in study['horses']],
                         [h['factors']['pace']['points'] for h in result['horses']])
        self.assertEqual(data, before)
        self.assertEqual(study['newProviderRequests'], 0)
        self.assertEqual(study['ticketsIssued'], 0)
        for flag in ('modelCalibrated', 'officialJraVerified', 'predictionReady',
                     'changesExistingScores', 'changesExistingReceipts'):
            self.assertFalse(study[flag])
        for raw in ('horse_id', 'racekey', 'foottype_cd', 'est_pace'):
            self.assertNotIn(raw, json.dumps(study))
        # A conflicting or missing provider pace does not assert consensus.
        for value in ('H', None, 'h', [], True):
            new = copy.deepcopy(data)
            new[1][0]['est_pace'] = value
            self.assertIsNone(self.score(new)['races'][0]['paceScenarioStudy']['providerScenario'])
        # Coverage and expiry gates remain unchanged.
        for value in (None, '', 'bad'):
            new = copy.deepcopy(data)
            new[1][0]['foottype_cd'] = value
            self.assertNotIn('paceScenarioStudy', self.score(new)['races'][0])
        for context in ({'turn': '直線'}, {'surface': '障害'}, {'turn': None}):
            new = copy.deepcopy(data)
            new[0][0].update(context)
            self.assertNotIn('paceScenarioStudy', self.score(new)['races'][0])
        self.assertNotIn('paceScenarioStudy', self.score(
            data, now=datetime.fromisoformat('2026-11-21T10:00:00+09:00'))['races'][0])
        # Withdrawal is excluded from the active cohort; same-style ties stay tied.
        data[0][0]['headcount'] = 5
        data[1].append({**data[1][0], 'horse_number': '05',
                        'horse_id': '000000000005', 'withdrawn_flag': '1', 'est_pace': 'H'})
        data[1][1]['foottype_cd'] = '1'
        same = self.score(data)['races'][0]['paceScenarioStudy']
        self.assertEqual(same['runnerCount'], 4)
        self.assertEqual(same['providerScenario'], 'slow')
        self.assertEqual({k:v for k,v in same['horses'][0].items() if k!='number'},
                         {k:v for k,v in same['horses'][1].items() if k!='number'})

    def test_pace_scenario_study_matches_each_primary_scenario(self):
        for styles, scenario in ((('1','2','3','4'), 'fast'),
                                 (('1','2','3','3','4','5'), 'balanced'),
                                 (('3','4','5','6'), 'slow')):
            data = fixture()
            if len(styles) > 4:
                data[0][0]['headcount'] = len(styles)
                for i in (5, 6):
                    data[1].append({**data[1][0], 'horse_number': f'{i:02d}',
                                    'horse_id': f'{i:012d}'})
            for row, style in zip(data[1], styles):
                row['foottype_cd'] = style
            result = self.score(data)['races'][0]
            study = result['paceScenarioStudy']
            self.assertEqual(study['primaryScenario'], scenario)
            self.assertEqual([v[scenario+'Points'] for v in study['horses']],
                             [h['factors']['pace']['points'] for h in result['horses']])

    def test_pace_index_comparison_uses_same_scenario_and_preserves_primary(self):
        data = fixture()
        original = self.score(data)['races'][0]['horses']
        for i, entry in enumerate(data[1], 1):
            entry.update(est_pace='H', est_ten_index_rank=str(i), est_agari_index_rank=str(5-i))
        for code, scenario, points, pair_counts in (
                ('H', 'fast', [9.35, 10.2, 11.05, 11.9], (5,1,0)),
                ('S', 'slow', [11.9, 11.05, 10.2, 9.35], (6,0,0)),
                ('M', 'balanced', [11.475]*4, (0,0,6))):
            for entry in data[1]:
                entry['est_pace'] = code
            before = copy.deepcopy(data)
            result = self.score(data)['races'][0]
            self.assertEqual(result['horses'], original)
            study = result['paceScenarioStudy']['indexComparison']
            self.assertEqual(study['scenario'], scenario)
            self.assertEqual([h['indexPoints'] for h in study['horses']], points)
            self.assertEqual(tuple(study[k] for k in ('agreedPairs','disagreedPairs','tiedPairs')), pair_counts)
            self.assertTrue(study['sameSource'])
            self.assertFalse(study['modelCalibrated'])
            self.assertEqual(data, before)
            for raw in ('est_pace','est_ten_index_rank','est_agari_index_rank','horse_id','racekey'):
                self.assertNotIn(raw, json.dumps(study))
        # Bad supplemental evidence does not invalidate the primary study.
        for field, value in (('est_pace', 'H'), ('est_ten_index_rank', '0'),
                             ('est_agari_index_rank', None), ('est_ten_index_rank', 1)):
            bad = copy.deepcopy(data)
            bad[1][0][field] = value
            r = self.score(bad)['races'][0]
            self.assertEqual(r['horses'], original)
            self.assertNotIn('indexComparison', r['paceScenarioStudy'])
        # Genuine ties, cancellation and rows arriving in another order.
        for entry in data[1]:
            entry.update(est_pace='H', est_ten_index_rank='1', est_agari_index_rank='1')
        data[0][0]['headcount'] = 5
        data[1].append({**data[1][0], 'horse_number': '05', 'horse_id': '000000000005',
                        'withdrawn_flag': '1', 'est_pace': None})
        first = self.score(data)['races'][0]['paceScenarioStudy']['indexComparison']
        self.assertEqual(first['tiedPairs'], 6)
        data[1].reverse()
        second = self.score(data)['races'][0]['paceScenarioStudy']['indexComparison']
        self.assertEqual(sorted(first['horses'], key=lambda h:h['number']),
                         sorted(second['horses'], key=lambda h:h['number']))
        self.assertEqual(second['runnerCount'], 4)
        self.assertEqual(second['tiedPairs'], 6)

    def test_pace_rank_fallback_uses_complete_consensus_and_preserves_primary(self):
        data = fixture()
        primary = self.score(data)['races'][0]['horses']
        for i, entry in enumerate(data[1], 1):
            entry.update(est_pace='H', est_ten_index_rank=str(i),
                         est_agari_index_rank=str(5-i))
        # Complete styles remain the primary model, even with provider ranks.
        self.assertEqual(self.score(data)['races'][0]['horses'], primary)
        data[1][0]['foottype_cd'] = None
        for code, scenario, expected in (
                ('H', 'fast', [55, 60, 65, 70]),
                ('S', 'slow', [70, 65, 60, 55]),
                ('M', 'balanced', [67.5] * 4)):
            for entry in data[1]:
                entry['est_pace'] = code
            before = copy.deepcopy(data)
            out = self.score(data)
            horses = out['races'][0]['horses']
            slots = [h['factors']['pace'] for h in horses]
            self.assertEqual([v['score'] for v in slots], expected)
            self.assertEqual([v['points'] for v in slots],
                             [round(v * .17, 4) for v in expected])
            self.assertTrue(all(v['reason'] == 'pace_rank_fallback_' + scenario for v in slots))
            for original, horse in zip(primary, horses):
                for k in ('course_distance', 'ground', 'jockey_stable', 'rotation'):
                    self.assertEqual(horse['factors'][k], original['factors'][k])
            self.assertEqual(data, before)
            self.assertEqual(out['newProviderRequests'], 0)
            self.assertFalse(out['modelCalibrated'])
            self.assertFalse(out['overallPredictionReady'])
            for field in ('est_pace', 'est_ten_index_rank', 'est_agari_index_rank'):
                self.assertNotIn(field, json.dumps(out))
        # Genuine ties remain ties and input row order cannot affect results.
        for entry in data[1]:
            entry.update(est_pace='H', est_ten_index_rank='1',
                         est_agari_index_rank='1')
        a = self.score(data)['races'][0]['horses']
        self.assertEqual([h['factors']['pace']['score'] for h in a], [62.5] * 4)
        data[1].reverse()
        b = self.score(data)['races'][0]['horses']
        self.assertEqual(sorted(a, key=lambda h: h['number']),
                         sorted(b, key=lambda h: h['number']))

    def test_pace_rank_fallback_rejects_unsuitable_or_incomplete_sources(self):
        data = fixture()
        for i, entry in enumerate(data[1], 1):
            entry.update(est_pace='H', est_ten_index_rank=str(i),
                         est_agari_index_rank=str(5-i))
        data[1][0]['foottype_cd'] = ''
        def assert_missing(fixture_data, reason='styles_missing'):
            horses = self.score(fixture_data)['races'][0]['horses']
            self.assertTrue(all(h['factors']['pace']['score'] is None and
                                h['factors']['pace']['reason'] == reason for h in horses))
        for field, invalid_values in (
                ('est_pace', [None, 'S', 'h', '', [], True]),
                ('est_ten_index_rank', [None, '0', '5', '01', ' 1', 1, [], True]),
                ('est_agari_index_rank', [None, '0', '5', '01', ' 1', 1, [], True]),
                ('foottype_cd', ['0', '7', ' 1', 1, [], True])):
            for value in invalid_values:
                bad = copy.deepcopy(data)
                bad[1][0][field] = value
                assert_missing(bad)
        for context, reason in (({'turn': '直線'}, 'pace_course_unsupported'),
                                ({'surface': '障害'}, 'pace_course_unsupported'),
                                ({'turn': None}, 'pace_course_context_missing')):
            bad = copy.deepcopy(data)
            bad[0][0].update(context)
            assert_missing(bad, reason)
        # A withdrawn entry must not contaminate the active cohort, and the
        # original rank scale may include it before the active reranking.
        data[0][0]['headcount'] = 5
        data[1].append({**data[1][0], 'horse_number': '05', 'horse_id': '000000000005',
                        'withdrawn_flag': '1', 'est_pace': None,
                        'est_ten_index_rank': None, 'est_agari_index_rank': None})
        data[1][3]['est_ten_index_rank'] = '5'
        active = self.score(data)['races'][0]['horses']
        self.assertEqual(len(active), 4)
        self.assertTrue(all(h['factors']['pace']['reason'] == 'pace_rank_fallback_fast'
                            for h in active))
        expired = self.score(data, now=datetime.fromisoformat(
            '2026-11-21T10:00:00+09:00'))['races'][0]
        self.assertEqual(expired['reason'], 'after_start')
        self.assertEqual(expired['horses'], [])

    def test_course_specific_pace_restrictions_leave_other_observations_intact(self):
        for context in ({"surface": "障害", "turn": "右"},
                        {"surface": "芝", "turn": "直線"}):
            data = fixture()
            data[0][0].update(context)
            report = self.score(data)
            self.assertEqual(report["races"][0]["status"], "scored")
            for horse in report["races"][0]["horses"]:
                self.assertIsNone(horse["factors"]["pace"]["points"])
                self.assertEqual(horse["factors"]["pace"]["reason"],
                                 "pace_course_unsupported")
                self.assertIsNotNone(horse["factors"]["jockey_stable"]["points"])
                self.assertEqual(horse["factors"]["rotation"]["points"], .8)
        data = fixture()
        data[0][0].update(surface="芝", turn="右")
        self.assertTrue(all(h["factors"]["pace"]["points"] is not None
                            for h in self.score(data)["races"][0]["horses"]))

    def test_unknown_course_context_withholds_only_pace(self):
        for context in ({"surface": None}, {"turn": None},
                        {"surface": "不明"}, {"turn": "不明"}):
            data = fixture()
            data[0][0].update(context)
            before = copy.deepcopy(data)
            report = self.score(data)
            self.assertEqual(report["races"][0]["status"], "scored")
            for horse in report["races"][0]["horses"]:
                self.assertIsNone(horse["factors"]["pace"]["points"])
                self.assertEqual(horse["factors"]["pace"]["reason"],
                                 "pace_course_context_missing")
                self.assertIsNotNone(horse["factors"]["jockey_stable"]["points"])
                self.assertEqual(horse["factors"]["rotation"]["points"], .8)
            self.assertEqual(data, before)
        data = fixture()
        data[0][0].pop("turn")
        self.assertTrue(all(h["factors"]["pace"]["points"] is None
                            for h in self.score(data)["races"][0]["horses"]))

    def test_rotation_does_not_score_contradictory_previous_run_order(self):
        for second in ("20261114", "20261031"):
            data = fixture()
            data[2][0]["race_back_2_racedate"] = second
            before = copy.deepcopy(data)
            horses = self.score(data)["races"][0]["horses"]
            self.assertIsNone(horses[0]["factors"]["rotation"]["points"])
            self.assertEqual(horses[0]["factors"]["rotation"]["reason"],
                             "previous_date_order_conflict")
            self.assertEqual(horses[1]["factors"]["rotation"]["points"], .8)
            self.assertIsNotNone(horses[0]["factors"]["pace"]["points"])
            self.assertEqual(data, before)
        data = fixture()
        data[2][0].update(race_back_2_racedate="20261001",
                          race_back_3_racedate="00000000",
                          race_back_4_racedate="20260901")
        self.assertEqual(self.score(data)["races"][0]["horses"][0]
                         ["factors"]["rotation"]["points"], .8)

    def test_start_roster_and_withdrawal_gates(self):
        for change in ('late', 'roster', 'unknown', 'withdrawn'):
            data = fixture()
            now = NOW
            if change == 'late': now = datetime.fromisoformat('2026-11-21T10:00:00+09:00')
            if change == 'roster': data[0][0]['headcount'] = 5
            if change == 'unknown': data[1][0].pop('withdrawn_flag')
            if change == 'withdrawn': data[1][0]['withdrawn_flag'] = '1'
            row = self.score(data, now)['races'][0]
            self.assertEqual(row['status'], 'held')
            self.assertEqual(row['horses'], [])

    def test_duplicate_identity_and_future_history_rejected(self):
        for change in ('duplicate', 'future', 'wrong_horse'):
            data = fixture()
            if change == 'duplicate': data[2].append(copy.deepcopy(data[2][0]))
            if change == 'future': data[2][0]['race_back_1_racedate'] = DAY
            if change == 'wrong_horse': data[2][0]['horse_id'] = '000000000099'
            with self.assertRaises(CoverageError): self.score(data)

    def test_private_http_route_reuses_existing_fetches(self):
        from contextlib import ExitStack
        p, e, z = fixture()
        p[0].update(surface='芝', distance_m=1600)
        e[0]['mudder_cd'] = '1'
        raw = [{'racekey': '05265501', 'racedate': DAY, 'post_time': '1000',
                'headcount': 4, 'track_type': '1', 'distance': '1600', 'turn_cd': '2'}]
        config = {**SETTINGS, 'KEIBA_RENDER_PRIVATE_ONLY': '1', 'JRDB_PRIVATE_ENABLED': '1',
                  'JRDB_API_KEY': 'synthetic', 'JRDB_AUTH_KEY': 'synthetic',
                  'JRDB_API_BASE_URL': 'https://api.bigtime.world/v1'}
        app = create_app(config)
        with ExitStack() as stack:
            mocks = [stack.enter_context(patch('private_service.' + name, return_value=value))
                     for name, value in [('fetch_race_program', raw), ('fetch_horse_entries', e),
                         ('fetch_training_analysis', []), ('fetch_recent_runs', z),
                         ('fetch_venue_conditions', [{
                             'holdingkey': '052655', 'racedate': DAY,
                             'turf_condition_cd': '3', 'dirt_condition_cd': '1'}])]]
            stack.enter_context(patch('private_service._now_in_jst', return_value=NOW.isoformat()))
            response = call(app, '/api/jrdb/owner-auto-draft', QUERY_STRING='date=' + DAY)
            self.assertEqual(response['status'], '200 OK')
            result = json.loads(response['body'])
            self.assertEqual(result['raceContext']['date'], DAY)
            self.assertEqual(len(result['automaticFactorScores']['races'][0]['horses']), 4)
            self.assertEqual(result['comparableFactorResearch']['unsignedReferenceCount'], 0)
            self.assertEqual(result['comparableFactorResearch']['newProviderRequests'], 0)
            self.assertEqual(result['comparableFactorResearch']['minimumComparableWeight'], 64)
            self.assertEqual(sum(result['comparableFactorResearch']['diagnostics'].values()),
                             result['comparableFactorResearch']['reviewedHeldRaces'])
            self.assertFalse(result['comparableFactorResearch']['bettingReady'])
            self.assertEqual(
                result['raceContext']['races'][0]['conditionUpdateCutoffStatus'],
                'unknown')
            horse = result['automaticFactorScores']['races'][0]['horses'][0]
            self.assertIsNone(horse['factors']['ground']['points'])
            self.assertEqual(horse['factors']['ground']['reason'], 'ground_going_unknown')
            self.assertTrue(result['raceContext']['races'][0]['goingAvailable'])
            for mock in mocks: mock.assert_called_once()
            unauth = call(app, '/api/jrdb/owner-auto-draft', QUERY_STRING='date=' + DAY, auth='')
            self.assertEqual(unauth['status'], '401 Unauthorized')
            for mock in mocks: mock.assert_called_once()


    def test_live_owner_uses_original_lock_for_postdated_going_feed(self):
        from contextlib import ExitStack
        p, e, z = fixture()
        e[0]['mudder_cd'] = '1'
        raw = [{'racekey': '05265501', 'racedate': DAY, 'post_time': '1000',
                'headcount': 4, 'track_type': '1',
                'distance': '1600', 'turn_cd': '2'}]
        config = {**SETTINGS, 'KEIBA_RENDER_PRIVATE_ONLY': '1',
                  'JRDB_PRIVATE_ENABLED': '1',
                  'JRDB_API_KEY': 'synthetic', 'JRDB_AUTH_KEY': 'synthetic',
                  'JRDB_API_BASE_URL': 'https://api.bigtime.world/v1'}
        app = create_app(config)
        with ExitStack() as stack:
            mocks = [stack.enter_context(
                patch('private_service.' + name, return_value=value))
                for name, value in [
                    ('fetch_race_program', raw), ('fetch_horse_entries', e),
                    ('fetch_training_analysis', []), ('fetch_recent_runs', z),
                    ('fetch_venue_conditions', [{
                        'holdingkey': '052655', 'racedate': DAY,
                        'turf_condition_cd': '3', 'dirt_condition_cd': '1',
                        # Source may say it was revised AFTER forecast HMAC.
                        'updated_at': '2026-11-21T09:01:00+09:00',
                    }]),
                ]]
            stack.enter_context(patch('private_service._now_in_jst',
                                     return_value=NOW.isoformat()))
            resp = call(app, '/api/jrdb/owner-auto-draft',
                        QUERY_STRING='date=' + DAY)
            self.assertEqual(resp['status'], '200 OK')
            data = json.loads(resp['body'])
            self.assertEqual(
                data['raceContext']['races'][0]['conditionUpdateCutoffStatus'],
                'after_cutoff')
            horses = data['automaticFactorScores']['races'][0]['horses']
            self.assertEqual(len(horses), 4)
            self.assertIsNone(horses[0]['factors']['ground']['points'])
            self.assertEqual(horses[0]['factors']['ground']['reason'],
                             'ground_source_after_cutoff')
            self.assertIsNotNone(horses[0]['factors']['pace']['points'])
            self.assertFalse(data['automaticFactorScores']['officialJraVerified'])
            self.assertFalse(data['automaticFactorScores']['overallPredictionReady'])
            for mock in mocks:
                mock.assert_called_once()


if __name__ == '__main__': unittest.main()

