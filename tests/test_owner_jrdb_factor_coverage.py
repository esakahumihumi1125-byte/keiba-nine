"""Synthetic local field-presence checks; no outcome, provider data or network."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_jrdb_factor_coverage import ALLOWED, FACTORS, AuditError, factor_coverage, local_report


def fixture():
    identity = dict(racedate="20250102", racekey="05250101")
    dra = [dict(identity, headcount=3, distance="1600", track_type="1", lap_time="ignored")]
    horses = [dict(identity, horse_number=f"0{n}", horse_id=f"synthetic-{n}", withdrawn_flag="0")
              for n in range(1, 4)]
    dky = [dict(row, training_index="0.0", lastrace_resultkey1="1234567820241230",
                distance_aptitude_cd1="2", foottype_cd="2", est_ten_index_rank="1",
                est_pace_index_rank="2", est_agari_index_rank="3", mudder_cd="2",
                sireline_cd="1108", mare_sireline_cd="1503", bracket_number="2",
                weight_to_carry="58.0", jockey_cd="12345", trainer_cd="23456",
                jockey_index="0.0", stable_index="-0.1", rotation=3,
                integration_index="unread", criteria_win_popularity="unread") for row in horses]
    dpd = [dict(row, turf_condition_cd="11", horse_weight=480, weight_cycling=0,
                paddock_index="2.0", win_odds="unread") for row in horses]
    return {"dra": dra, "dky": dky, "dpd": dpd}


class CoverageTests(unittest.TestCase):
    def test_all_groups_only_availability(self):
        report = factor_coverage(2025, fixture())
        self.assertEqual(set(report["factors"]), set(FACTORS))
        self.assertEqual(len(report["factors"]), 10)
        self.assertEqual(report["all_ten_field_groups_present_races"], 1)
        self.assertTrue(all(x["present_horses"] == 3 for x in report["factors"].values()))
        self.assertFalse(report["prestart_snapshot_verified"])
        self.assertFalse(report["factor_values_calibrated"])
        self.assertFalse(report["prediction_or_roi_calculated"])
        for hidden in ("synthetic-", "05250101", "unread", "1234567820241230"):
            self.assertNotIn(hidden, str(report))
        self.assertTrue(all("odds" not in col and "popularity" not in col and col != "lap_time"
                            for fields in ALLOWED.values() for col in fields))

    def test_missing_and_future_reference(self):
        data = fixture()
        del data["dpd"]
        del data["dky"][0]["training_index"]
        data["dky"][1]["lastrace_resultkey1"] = "1234567820250102"
        result = factor_coverage(2025, data)
        self.assertEqual(result["factors"]["training"]["present_horses"], 2)
        self.assertEqual(result["factors"]["recent"]["present_horses"], 2)
        self.assertEqual(result["factors"]["body_weight"]["present_horses"], 0)
        self.assertEqual(result["factors"]["going"]["present_horses"], 0)
        self.assertEqual(result["all_ten_field_groups_present_races"], 0)

    def test_mismatched_late_horse_and_duplicate_entry(self):
        data = fixture()
        data["dpd"][0]["horse_id"] = "wrong-id"
        report = factor_coverage(2025, data)
        self.assertEqual(report["late_matched_horses"], 2)
        self.assertEqual(report["factors"]["body_weight"]["present_horses"], 2)
        self.assertEqual(report["factors"]["training"]["present_horses"], 3)
        data["dky"].append(data["dky"][0])
        report = factor_coverage(2025, data)
        self.assertEqual(report["held_entry_races"], 1)
        self.assertEqual(report["eligible_horses"], 0)

    def test_cancel_and_date_conflict_held(self):
        data = fixture()
        data["dky"][0]["withdrawn_flag"] = "1"
        self.assertEqual(factor_coverage(2025, data)["held_entry_races"], 1)
        data["dpd"][0]["racedate"] = "20250103"
        with self.assertRaises(AuditError):
            factor_coverage(2025, data)

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "optional parquet reader")
    def test_parquet_projection_three_files(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        with tempfile.TemporaryDirectory() as folder:
            paths = {}
            for source, rows in fixture().items():
                path = Path(folder) / (source + ".parquet")
                pq.write_table(pa.Table.from_pylist(rows), path)
                paths[source] = str(path)
            self.assertEqual(local_report(2025, paths)["all_ten_field_groups_present_races"], 1)


if __name__ == "__main__":
    unittest.main()
