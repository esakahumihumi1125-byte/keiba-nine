"""Synthetic tests, no live API or proprietary data."""
from collections import defaultdict
from datetime import date
from fractions import Fraction as F
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_jrdb_opponent_signal import (
    METHODS, _adjust, _scores, _run_year, report, local_report, markdown, AuditError,
)
from test_owner_jrdb_history_candidates import race
from test_owner_jrdb_combination_coverage import join
from test_owner_jrdb_course_signal import finish


def fixture():
    races = [race(f"202412{n:02}", f"0524110{i+1}") for i,n in enumerate((1,8,15,22))]
    for r in races:
        r["dra"][0]["condition_cd"] = "05"
    target = race("20250102", "05250101")
    target["dra"][0]["condition_cd"] = "04"
    return join(*races), target


class OpponentTests(unittest.TestCase):
    def test_subject_excluded_and_missing_held(self):
        field = ["x","a","b","c","d"]
        self.assertEqual(_adjust(F(1,2),"x",field,{"x":F(0),"a":F(1),"b":F(1)}), F(3,4))
        self.assertEqual(_adjust(F(1,2),"x",field,{"x":F(1),"a":F(1),"b":F(1)}), F(3,4))
        self.assertIsNone(_adjust(F(1,2),"x",field,{"a":F(1)}))
        self.assertIsNone(_adjust(F(1,2),"x",field+["e"],{"a":F(1),"b":F(1)}))

    def test_same_prior_records_and_dates(self):
        course = ("05","1",1600)
        h = [(date(2024,12,1), course, F(1,2), F(3,4), "1"),
             (date(2024,12,8), course, F(0), F(1,4), "1"),
             (date(2024,12,22), course, F(1), None, "2"),
             (date(2025,1,2), course, F(1), F(1), "1"),
             (date(2025,1,3), course, F(1), F(1), "1"),
             (date(2023,12,1), course, F(1), F(1), "1")]
        scores = _scores(h, date(2025,1,2), course, "1")
        self.assertEqual(scores["opponent"], (F(1,4),F(1,2)))
        self.assertEqual(scores["near_opponent"], (F(1,4),F(1,2)))
        self.assertEqual(scores["same_class"], (F(1,2),F(1,4)))
        self.assertIsNone(_scores(h,date(2025,1,2),course,None)["same_class"][1])

    def test_full_reports_and_current_label_flip(self):
        past, target = fixture()
        r = report(2025,{2024:past,2025:target})
        for m in METHODS:
            c = r["annual"]["methods"][m]
            self.assertEqual((c["races"],c["pairs"],c["all_horses_races"]), (1,3,1))
            self.assertEqual(c["agreement_percent"], 100)
            self.assertEqual(c["baseline_percent"], 100)
        self.assertEqual(r["annual"]["known_class_races"],1)
        self.assertEqual(r["annual"]["adjustable_history_added"],3)
        self.assertEqual(r["annual"],r["periods"]["01-06"])
        self.assertFalse(r["official_factor_weights_changed"])
        for token in ("synthetic-","05250101","010203","12340"):
            self.assertNotIn(token,str(r))
        self.assertIn("的中率ではありません", markdown(r))
        flipped = report(2025,{2024:past,2025:finish(target,(3,2,1))})
        self.assertEqual(flipped["annual"]["methods"]["opponent"]["agreement_percent"],0)

    def test_only_two_prior_starts_not_two_adjusted_starts(self):
        past,target = fixture()
        hist = defaultdict(list)
        _run_year(2024,past,hist)
        for starts in hist.values():
            self.assertEqual([v[3] is None for v in starts], [True,True,False,False])

    def test_unknown_class_still_other_comparisons(self):
        past,target = fixture()
        target["dra"][0]["condition_cd"] = "unknown"
        a=report(2025,{2024:past,2025:target})["annual"]
        self.assertEqual(a["known_class_races"],0)
        self.assertIsNone(a["methods"]["same_class"]["agreement_percent"])
        self.assertEqual(a["methods"]["opponent"]["races"],1)

    def test_same_day_duplicates_do_not_supply_history(self):
        past,target = fixture()
        other = race("20250102","05250102")
        a=report(2025,{2024:past,2025:join(target,other)})["annual"]
        self.assertEqual(a["ambiguous_horses"],6)
        self.assertEqual(a["adjustable_history_added"],0)
        self.assertEqual(a["methods"]["opponent"]["races"],0)

    def test_prior_year_required(self):
        _, target = fixture()
        with self.assertRaises(AuditError):
            report(2025,{2025:target})

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "optional parquet reader")
    def test_local_parquet_optional_class_data(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        past,target=fixture()
        sources={2024:past,2025:target}
        with tempfile.TemporaryDirectory() as folder:
            for y, src in sources.items():
                for key,rows in src.items():
                    pq.write_table(pa.Table.from_pylist(rows),Path(folder)/f"{key}_{y}.parquet")
            self.assertEqual(local_report(2025,folder),report(2025,sources))
            del target["dra"][0]["condition_cd"]
            pq.write_table(pa.Table.from_pylist(target["dra"]),Path(folder)/"dra_2025.parquet")
            self.assertEqual(local_report(2025,folder),report(2025,sources))

if __name__ == "__main__":
    unittest.main()
