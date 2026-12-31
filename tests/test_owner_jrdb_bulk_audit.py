"""Synthetic coverage checks; no provider records, credentials or requests."""
import copy
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_jrdb_bulk_audit import AuditError, FIELDS, PAYOUT, REFUND, audit, _parquet_rows


def fixture():
    identity = {"racedate": "20250102", "racekey": "05250101"}
    horses = [dict(identity, horse_number=f"{n:02}", horse_id=f"synthetic-{n}")
              for n in range(1, 5)]
    payout = dict(identity, **dict.fromkeys(PAYOUT + REFUND))
    payout.update(trifecta_number_1="010203", trifecta_payoff_1=12340)
    return {"dra": [dict(identity, headcount=4)], "dky": horses,
            "dse": [dict(horse, order_of_finish=i, trouble_classification="0")
                    for i, horse in enumerate(horses, 1)], "dhj": [payout]}


class AuditTests(unittest.TestCase):
    def test_coverage_only(self):
        report = audit(2025, fixture())
        self.assertEqual(report["coverage"]["matched_normal_candidate"], 1)
        self.assertEqual(report["monthly"]["202501"], report["coverage"])
        self.assertFalse(report["prestart_snapshot_verified"])
        self.assertFalse(report["prediction_or_roi_calculated"])
        self.assertNotIn("synthetic", str(report))
        self.assertNotIn("010203", str(report))
        self.assertNotIn("12340", str(report))

    def test_holds(self):
        for status, edit in [
            ("missing", lambda d: d["dhj"].clear()),
            ("duplicate", lambda d: d["dky"].append(d["dky"][0])),
            ("duplicate", lambda d: d["dra"].append(d["dra"][0])),
            ("field_mismatch", lambda d: d["dse"][0].update(horse_id="other")),
            ("field_mismatch", lambda d: d["dse"].pop()),
            ("abnormal_or_tied", lambda d: d["dse"][1].update(order_of_finish=1)),
            ("abnormal_or_tied", lambda d: d["dse"][0].update(trouble_classification="1")),
            ("refund_or_payout_unclear", lambda d: d["dhj"][0].update(refund_number_1="04")),
            ("refund_or_payout_unclear", lambda d: d["dhj"][0].update(trifecta_number_1="010204")),
            ("refund_or_payout_unclear", lambda d: d["dhj"][0].update(trifecta_payoff_2=100)),
        ]:
            with self.subTest(status=status):
                data = fixture()
                edit(data)
                counts = audit(2025, data)["coverage"]
                self.assertEqual(counts[status], 1)
                self.assertEqual(sum(counts.values()), 1)

    def test_reject_mixed_dates_and_schema(self):
        for edit in [
            lambda d: d["dse"][0].update(racedate="20250103"),
            lambda d: d["dra"][0].update(racedate="20250230"),
            lambda d: d["dra"][0].update(racekey="05260101"),
            lambda d: d["dhj"][0].pop("refund_number_5"),
        ]:
            data = fixture()
            edit(data)
            with self.assertRaises(AuditError):
                audit(2025, data)

    def test_orphan_count_does_not_extend_denominator(self):
        data = fixture()
        orphan = copy.copy(data["dky"][0])
        orphan["racekey"] = "05250102"
        data["dky"].append(orphan)
        report = audit(2025, data)
        self.assertEqual(report["program_races"], 1)
        self.assertEqual(report["orphan_races"]["dky"], 1)

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "optional local parquet reader")
    def test_local_parquet_projection(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        with tempfile.TemporaryDirectory() as directory:
            sources = {}
            for name, rows in fixture().items():
                path = Path(directory) / f"{name}.parquet"
                pq.write_table(pa.Table.from_pylist([dict(row, extra="ignored") for row in rows]), path)
                sources[name] = _parquet_rows(str(path), name)
            self.assertEqual(audit(2025, sources)["coverage"]["matched_normal_candidate"], 1)


if __name__ == "__main__":
    unittest.main()
