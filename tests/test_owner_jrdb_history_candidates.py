"""Synthetic only: same cohort, strictly prior records and conservative joins."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_jrdb_history_candidates import local_report, markdown, report
from owner_jrdb_joint_research import joint_report, AuditError
from test_owner_jrdb_joint_research import sample
from test_owner_jrdb_combination_coverage import moved, join


def race(day, key):
    return moved(sample(), day, key)


def missing(data):
    data = deepcopy(data)
    for row in data["dky"]:
        row.update(lastrace_resultkey1=None, rotation=0, distance_aptitude_cd1="0")
    for row in data["dpd"]:
        row["weight_cycling"] = None
    return data


def measure(data):
    a = report(2025, {2025: data})
    gap = joint_report(2025, data, field_gap_coverage=True)["field_gap_coverage"]
    assert a["annual"]["eligible_races"] == gap["eligible_races"]
    assert a["annual"]["eligible_horses"] == gap["eligible_horses"]
    assert a["annual"]["baseline_all_ten_races"] == gap["all_ten_common_races"]
    for name, n in gap["factor_complete_races"].items():
        assert a["annual"]["factors"][name]["baseline_races"] == n
    return a


class HistoryTests(unittest.TestCase):
    def test_prior_only_same_cohort_and_no_raw_values(self):
        early = missing(race("20250102", "05250101"))
        later = missing(race("20250202", "05251101"))
        # Intentionally reverse file order.
        result = measure(join(later, early))
        a = result["annual"]
        for f in ("recent", "course_distance", "rotation", "body_weight"):
            self.assertEqual(a["factors"][f]["baseline_races"], 0)
            self.assertEqual(a["factors"][f]["candidate_races"], 1)
            self.assertEqual(a["factors"][f]["extra_candidate_horses"], 3)
        self.assertEqual(a["baseline_all_ten_races"], 0)
        self.assertEqual(a["candidate_all_ten_races"], 1)
        self.assertEqual(result["monthly"]["202501"]["candidate_all_ten_races"], 0)
        self.assertEqual(result["monthly"]["202502"]["candidate_all_ten_races"], 1)
        self.assertEqual(a["rotation_reference_absent_missing_horses"], 3)
        for token in ("synthetic-", "05250101", "010203", "12340", "unread"):
            self.assertNotIn(token, str(result))
        self.assertFalse(result["model_performance_measured"])
        self.assertFalse(result["actual_previous_race_verified"])
        self.assertIn("候補", markdown(result))

    def test_same_day_multiple_entries_no_candidate_or_history(self):
        one = missing(race("20250102", "05250101"))
        two = missing(race("20250102", "05250102"))
        third = missing(race("20250202", "05251101"))
        a = measure(join(one, two, third))["annual"]
        self.assertEqual(a["eligible_races"], 3)
        self.assertEqual(a["ambiguous_same_day_horses"], 6)
        self.assertEqual(a["factors"]["recent"]["candidate_races"], 0)

    def test_ambiguous_visible_slots_and_abnormal_never_supply_history(self):
        one = race("20250102", "05250101")
        two = race("20250102", "05250201")
        abnormal = race("20250103", "05250102")
        abnormal["dse"][0]["trouble_classification"] = "1"
        later = missing(race("20250202", "05251101"))
        a = measure(join(one, two, abnormal, later))["annual"]
        self.assertEqual(a["eligible_races"], 1)
        self.assertEqual(a["factors"]["recent"]["candidate_races"], 0)

    def test_mixed_horse_ids_and_mismatched_late(self):
        early = race("20250102", "05250101")
        later = missing(race("20250202", "05251101"))
        for src in ("dky", "dse", "dpd"):
            later[src][0]["horse_id"] = "other-horse"
        later["dpd"][1]["horse_id"] = "late-error"
        a = measure(join(early, later))["annual"]
        self.assertEqual(a["factors"]["recent"]["extra_candidate_horses"], 2)
        self.assertEqual(a["factors"]["recent"]["candidate_races"], 1)  # early baseline only
        self.assertEqual(a["factors"]["body_weight"]["extra_candidate_horses"], 1)

    def test_course_exact_vs_relaxed_and_unknown(self):
        early = race("20250102", "05250101")
        other_venue = missing(race("20250202", "06251101"))
        different_surface = missing(race("20250302", "06252101"))
        different_surface["dra"][0]["track_type"] = "2"
        a = measure(join(early, other_venue, different_surface))["annual"]
        self.assertEqual(a["factors"]["course_distance"]["candidate_races"], 1)
        self.assertEqual(a["course_surface_distance_relaxed_races"], 2)
        self.assertEqual(a["factors"]["course_distance"]["extra_candidate_horses"], 0)

    def test_reference_conflicts_hold_rotation_and_body_weight(self):
        early = race("20250102", "05250101")
        later = missing(race("20250202", "05251101"))
        for row, val in zip(later["dky"], ("1234567820250102", "1234567820250201", "1234567820250202")):
            row["lastrace_resultkey1"] = val
        a = measure(join(early, later))["annual"]
        self.assertEqual(a["rotation_reference_date_agrees_missing_horses"], 1)
        self.assertEqual(a["rotation_reference_conflict_or_invalid_missing_horses"], 2)
        self.assertEqual(a["factors"]["rotation"]["extra_candidate_horses"], 1)
        self.assertEqual(a["factors"]["body_weight"]["extra_candidate_horses"], 1)
        self.assertEqual(a["factors"]["rotation"]["candidate_races"], 1)

    def test_cross_year_lookback_and_no_future_year(self):
        prior = race("20241229", "05241101")
        later = missing(race("20250102", "05250101"))
        far = missing(race("20251230", "05251101"))
        # No matching horse IDs for the middle race; old history expires.
        for src in ("dky", "dse", "dpd"):
            for i, row in enumerate(later[src]):
                row["horse_id"] = f"jan-horse-{i}"
        a = report(2025, {2024: prior, 2025: join(later, far)})
        self.assertEqual(a["annual"]["eligible_races"], 2)
        self.assertEqual(a["annual"]["factors"]["rotation"]["extra_candidate_horses"], 0)
        near = missing(race("20250102", "05250101"))
        self.assertEqual(report(2025, {2024: prior, 2025: near})["annual"]["candidate_all_ten_races"], 1)
        with self.assertRaises(AuditError):
            report(2025, {2025: near, 2026: near})

    def test_other_factors_unchanged_and_missing_dpd(self):
        early, later = race("20250102", "05250101"), missing(race("20250202", "05251101"))
        for row in later["dky"]:
            row.update(foottype_cd=None, mudder_cd=None)
        data = join(early, later)
        del data["dpd"]
        a = measure(data)["annual"]
        for f in ("going", "pace_style", "body_weight"):
            self.assertEqual(a["factors"][f]["extra_candidate_horses"], 0)
        self.assertEqual(a["candidate_all_ten_races"], 0)

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "optional parquet reader")
    def test_local_parquet_and_plain_report(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        data = join(race("20250102", "05250101"), missing(race("20250202", "05251101")))
        with tempfile.TemporaryDirectory() as folder:
            for source, rows in data.items():
                pq.write_table(pa.Table.from_pylist(rows), Path(folder) / f"{source}_2025.parquet")
            self.assertEqual(local_report(2025, folder), measure(data))
            with self.assertRaises(AuditError):
                local_report(2025, folder, history_start=2024)


if __name__ == "__main__":
    unittest.main()
