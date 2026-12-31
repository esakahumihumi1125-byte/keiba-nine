"""Synthetic course evidence tests; no real data or network."""
from copy import deepcopy
from datetime import date
from fractions import Fraction
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_jrdb_course_signal import METHODS, _bucket, _finish, _measure, _scores, local_report, markdown, report
from owner_jrdb_joint_research import joint_report, AuditError
from test_owner_jrdb_history_candidates import race
from test_owner_jrdb_combination_coverage import join


def finish(data, ranks):
    for row, rank in zip(data["dse"], ranks):
        row["order_of_finish"] = rank
    numbers = "".join(f"{i+1:02d}" for i in sorted(range(len(ranks)), key=lambda i: ranks[i])[:3])
    data["dhj"][0]["trifecta_number_1"] = numbers
    return data


def past():
    a = race("20241201", "05241101")
    b = race("20241208", "05241201")
    c = finish(race("20241215", "06241101"), (3, 2, 1))
    d = finish(race("20241222", "06241201"), (3, 2, 1))
    c["dra"][0]["distance"] = d["dra"][0]["distance"] = "2000"
    return join(a, b, c, d)


def target():
    return race("20250102", "05250101")


class CourseSignalTests(unittest.TestCase):
    def test_compare_identical_pairs_baseline_ties_and_common_cohort(self):
        data = target()
        r = report(2025, {2024: past(), 2025: data})
        a = r["annual"]
        g = joint_report(2025, data, field_gap_coverage=True)["field_gap_coverage"]
        self.assertEqual(a["eligible_races"], g["eligible_races"])
        self.assertEqual(a["eligible_horses"], g["eligible_horses"])
        for family in ("methods", "common_methods"):
            for m in METHODS:
                c = a[family][m]
                self.assertEqual((c["races"], c["horses"], c["pairs"], c["all_horses_races"]), (1, 3, 3, 1))
                self.assertEqual(c["agreement_percent"], 100)
                self.assertEqual(c["baseline_percent"], 50)
                self.assertEqual(c["difference_pp"], 50)
        self.assertEqual(r["periods"]["01-06"], a)
        self.assertIsNone(r["periods"]["10-12"]["methods"]["exact_venue"]["agreement_percent"])
        for token in ("synthetic-", "05250101", "010203", "12340", "unread"):
            self.assertNotIn(token, str(r))
        self.assertFalse(r["prestart_snapshot_verified"])
        self.assertFalse(r["bet_or_return_calculated"])
        self.assertIn("的中率ではありません", markdown(r))

    def test_current_labels_only_change_evaluation(self):
        a = report(2025, {2024: past(), 2025: finish(target(), (3, 2, 1))})["annual"]["methods"]["exact_venue"]
        self.assertEqual(a["agreement_percent"], 0)
        self.assertEqual(a["baseline_percent"], 50)
        self.assertEqual(a["difference_pp"], -50)

    def test_partial_cohort_no_claim_all_horses(self):
        d = target()
        for src in ("dky", "dse", "dpd"):
            d[src][0]["horse_id"] = "unseen"
        a = report(2025, {2024: past(), 2025: d})["annual"]
        c = a["methods"]["near_venue"]
        self.assertEqual(a["no_prior_horses"], 1)
        self.assertEqual((c["races"], c["horses"], c["pairs"], c["all_horses_races"]), (1, 2, 1, 0))
        self.assertEqual(c["agreement_percent"], 100)

    def test_course_tolerance_inclusive_and_surface_specific(self):
        today = date(2025, 1, 2)
        old = date(2024, 12, 1)
        history = [(old, ("05", "1", 1400), Fraction(1)),
                   (old, ("05", "1", 1800), Fraction(0)),
                   (old, ("06", "1", 1600), Fraction(1)),
                   (old, ("05", "2", 1600), Fraction(0)),
                   (old, ("05", "1", 1801), Fraction(0)),
                   (today, ("05", "1", 1600), Fraction(1)),
                   (date(2025, 1, 3), ("05", "1", 1600), Fraction(1)),
                   (date(2023, 12, 1), ("05", "1", 1600), Fraction(1))]
        s, count = _scores(history, today, ("05", "1", 1600))
        self.assertEqual(count, 5)
        self.assertIsNone(s["exact_venue"])
        self.assertEqual(s["near_venue"], Fraction(1, 2))
        self.assertEqual(s["near_surface"], Fraction(2, 3))
        self.assertEqual(s["overall"], Fraction(2, 5))

    def test_invalid_and_duplicate_past_races_do_not_supply_scores(self):
        a = race("20241201", "05241101")
        b = race("20241201", "05241102")
        c = race("20241208", "05241201")
        c["dse"][0]["trouble_classification"] = "1"
        d = race("20241215", "05241301")
        e = race("20241215", "05241401")  # duplicate visible slot
        r = report(2025, {2024: join(a, b, c, d, e), 2025: target()})["annual"]
        self.assertEqual(r["no_prior_horses"], 3)
        self.assertEqual(r["methods"]["near_venue"]["pairs"], 0)

    def test_same_day_duplicate_target_and_future_excluded(self):
        old = race("20241201", "05241101")
        early = target()
        same = race("20250102", "05250102")
        future = race("20251102", "05251101")
        r = report(2025, {2024: old, 2025: join(future, same, early)})
        self.assertEqual(r["annual"]["ambiguous_horses"], 6)
        self.assertEqual(r["annual"]["one_prior_horses"], 3)
        self.assertEqual(r["annual"]["methods"]["near_surface"]["races"], 0)

    def test_strict_variant_vs_broader_separate_denominators(self):
        a, b = race("20241201", "05241101"), race("20241208", "05241201")
        a["dra"][0]["distance"], b["dra"][0]["distance"] = "1400", "1800"
        r = report(2025, {2024: join(a,b), 2025: target()})["annual"]
        self.assertEqual(r["methods"]["exact_venue"]["races"], 0)
        self.assertEqual(r["methods"]["near_venue"]["races"], 1)
        self.assertTrue(all(c["pairs"] == 0 for c in r["common_methods"].values()))

    def test_missing_code_subgroup_no_valid_code_horses_in_pairs(self):
        d = target()
        d["dky"][0]["distance_aptitude_cd1"] = None
        d["dky"][1]["distance_aptitude_cd1"] = "0"
        a = report(2025, {2024: past(), 2025: d})["annual"]
        self.assertEqual(a["missing_course_code_horses"], 2)
        c = a["missing_code_methods"]["exact_venue"]
        self.assertEqual((c["races"], c["horses"], c["pairs"], c["all_horses_races"]), (1, 2, 1, 0))
        self.assertEqual(c["agreement_percent"], 100)

    def test_race_equal_weight_not_pair_weight(self):
        def row(signal, rank):
            return (dict(overall=Fraction(1,2), **dict.fromkeys(METHODS, Fraction(signal))), rank, 2, True)
        bucket = _bucket()
        _measure(bucket, [row(1,1), row(0,2)], 2, 0)
        _measure(bucket, [row(0,1), row(1,2), row(2,3)], 3, 0)
        c = _finish(bucket)["methods"]["exact_venue"]
        self.assertEqual(c["pairs"], 4)
        self.assertEqual(c["agreement_half_units"], 2)
        self.assertEqual(c["agreement_percent"], 50)
        self.assertEqual(c["baseline_percent"], 50)

    def test_prior_year_required(self):
        with self.assertRaises(AuditError):
            report(2025, {2025: target()})
        with self.assertRaises(AuditError):
            report(2025, {2024: past(), 2025: target(), 2026: target()})

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "optional local parquet reader")
    def test_local_two_year_parquet(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        source = {2024: past(), 2025: target()}
        expected = report(2025, source)
        with tempfile.TemporaryDirectory() as folder:
            for year, sources in source.items():
                for name, rows in sources.items():
                    pq.write_table(pa.Table.from_pylist(rows), Path(folder) / f"{name}_{year}.parquet")
            self.assertEqual(local_report(2025, folder), expected)


if __name__ == "__main__":
    unittest.main()
