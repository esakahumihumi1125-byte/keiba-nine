"""Synthetic paired block tests, never a historical performance claim."""
from copy import deepcopy
from datetime import date, timedelta
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_jrdb_opponent_stability import stability_report, markdown, AuditError


def days(difference):
    result={}
    for y in (2022,2023,2024):
        dates={}
        monday=date(y,2,1)
        monday-=timedelta(days=monday.weekday())
        for i in range(12):
            # Both dates in the same week are kept together.
            saturday=monday+timedelta(weeks=i,days=5)
            dates[saturday]=(3,3*difference(i))
            dates[saturday+timedelta(days=1)]=(7,7*difference(i))
        result[y]=dates
    return result


class StabilityTests(unittest.TestCase):
    def test_consistent_paired_gain_and_reproducible_resampling(self):
        data=days(lambda i:F(1,10))
        old=deepcopy(data)
        r=stability_report(data)
        self.assertEqual(data,old)
        self.assertEqual(r,stability_report({y:dict(reversed(list(d.items()))) for y,d in reversed(list(data.items()))}))
        self.assertEqual(r["compared_races"],360)
        self.assertEqual(r["comparison_days"],72)
        self.assertEqual(r["comparison_weeks"],36)
        self.assertAlmostEqual(r["difference_pp"],10)
        for x in r["weekly_bootstrap_95_percentile_range_pp"]:
            self.assertAlmostEqual(x,10)
        self.assertEqual(r["omit_week_range_pp"],[10,10])
        self.assertEqual(r["day_signs"]["positive"],72)
        self.assertEqual(r["bootstrap_replicates"],2000)
        self.assertEqual(r["screen"],"独立検証へ進む研究候補")
        self.assertFalse(r["formal_score_ready"])
        self.assertFalse(r["future_holdout"])
        self.assertNotIn("2022-02-",json.dumps(r))
        self.assertIn("開催週再抽出95%範囲pt", "\n".join(markdown(r)))

    def test_mixed_week_effect_does_not_pass(self):
        r=stability_report(days(lambda i:F(1,5) if i%2==0 else F(-1,5)))
        self.assertEqual(r["difference_pp"],0)
        lo,hi=r["weekly_bootstrap_95_percentile_range_pp"]
        self.assertLess(lo,0)
        self.assertGreater(hi,0)
        self.assertEqual(r["week_signs"],{"positive":18,"zero":0,"negative":18})
        self.assertEqual(r["screen"],"不確実性保留")

    def test_race_weight_not_equal_week_weight_and_single_week_sensitivity(self):
        data=days(lambda i:F(-1,20))
        day=next(iter(data[2022]))
        data[2022][day]=(200,F(150))
        r=stability_report(data)
        n,d=sum(n for ds in data.values() for n,_ in ds.values()),sum(v for ds in data.values() for _,v in ds.values())
        self.assertAlmostEqual(r["difference_pp"],float(100*d/n))
        self.assertGreater(r["difference_pp"],0)
        self.assertLess(r["omit_week_range_pp"][0],0)
        self.assertEqual(r["screen"],"不確実性保留")

    def test_insufficient_data_and_invalid_counts(self):
        d=date(2022,2,5)
        r=stability_report({2022:{d:(2,F(1,2)),d+timedelta(1):(0,F(0))}})
        self.assertIsNone(r["weekly_bootstrap_95_percentile_range_pp"])
        self.assertEqual(r["comparison_days"],1)
        self.assertEqual(r["comparison_weeks"],1)
        self.assertEqual(r["screen"],"資料量保留")
        self.assertEqual(r["bootstrap_replicates"],0)
        for pair in ((0,F(1)),(2,F(3)),(True,F(0)),(2,.1)):
            with self.assertRaises(AuditError):
                stability_report({2022:{d:pair}})
        with self.assertRaises(AuditError):
            stability_report({2023:{d:(2,F(1))}})
        self.assertIsNone(stability_report({2022:{}})["difference_pp"])


if __name__=="__main__":
    unittest.main()
