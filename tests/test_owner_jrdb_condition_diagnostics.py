"""Synthetic-only tests of predeclared, nonselecting condition comparisons."""
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_jrdb_condition_diagnostics import ConditionDiagnostics, categories, GROUPS, METHODS, markdown
from owner_jrdb_integrated_validation import _record, _new, OPPONENT, METHODS as ALL_METHODS
from owner_jrdb_bulk_audit import AuditError


def rows(n, missing=()):
    # Synthetic base ranks put the actual bottom horse first; changed scores
    # move it to the end. Opponent is unchanged for same-baseline invariants.
    data = []
    for i in range(1, n+1):
        base = F(i, n)
        changed = F(n-i+1, n)
        scores = {m: (base, changed) if m != OPPONENT else (base, base)
                  for m in ALL_METHODS}
        if i == 1:
            for method in missing:
                scores[method] = (base, None)
        data.append((scores, i))
    return data


class ConditionTests(unittest.TestCase):
    def test_categories_are_fixed_and_exhaustive(self):
        for distance, band in ((800, "1400以下"), (1400, "1400以下"),
                               (1401, "1401〜1800"), (1800, "1401〜1800"),
                               (1801, "1801以上"), (5000, "1801以上")):
            self.assertEqual(categories(("05", "1", distance), 13)["surface_distance"], "芝"+band)
            self.assertEqual(categories(("05", "2", distance), 13)["surface_distance"], "ダ"+band)
        for n, expected in ((3,"その他頭数"), (4,"4〜9頭"), (9,"4〜9頭"), (10,"10〜13頭"),
                            (13,"10〜13頭"), (14,"14〜18頭"), (18,"14〜18頭"), (19,"その他頭数")):
            self.assertEqual(categories(None,n)["field_size"],expected)
        self.assertEqual(categories(("05","3",3000),4)["surface_distance"],"障害")
        for c in (None, ("05","1",0), ("05","2",True), ("05","x",1400)):
            self.assertEqual(categories(c,4)["surface_distance"],"距離・馬場不明")
        with self.assertRaises(AuditError):
            categories(None,0)

    def test_exact_totals_and_paired_coverage_without_cross_method_selection(self):
        d=ConditionDiagnostics((2022,2023))
        annual={y:_new() for y in d.years}
        cases=[(2022,("05","1",1400),4,()),(2022,("05","2",1800),10,("bloodline",)),
               (2023,("06","1",1400),14,()),(2023,None,3,())]
        for year,course,n,missing in cases:
            prior=rows(n,missing)
            copy=deepcopy(prior)
            _record(annual[year],prior,n,diagnostic=d,year=year,course=course)
            self.assertEqual(prior,copy)
        r=d.summarize(annual)
        self.assertFalse(r["formal_score_ready"])
        self.assertFalse(r["posthoc_selection_allowed"])
        self.assertFalse(r["future_holdout"])
        for dimension,items in r["dimensions"].items():
            self.assertEqual([x["condition"] for x in items],list(GROUPS[dimension]))
            self.assertEqual(sum(x["eligible"] for x in items),4)
            self.assertEqual(sum(x["all_methods_common"] for x in items),2)
            for m in METHODS:
                self.assertEqual(sum(x["methods"][m]["compared"] for x in items),2 if m=="bloodline" else 3)
        turf=r["dimensions"]["surface_distance"][0]
        self.assertEqual(turf["methods"]["bloodline"]["annual_signs"],{"positive":2,"zero":0,"negative":0,"missing":0})
        self.assertEqual(turf["methods"]["bloodline"]["sample_size_flag"],"資料少")
        dirt=r["dimensions"]["surface_distance"][4]
        self.assertEqual(dirt["methods"]["bloodline"]["compared"],0)
        self.assertIsNone(dirt["methods"]["bloodline"]["difference_pp"])
        self.assertGreater(dirt["methods"]["joint"]["difference_pp"],0)
        self.assertIn("良い条件だけ選び直さず", "\n".join(markdown(r)))
        incorrect=deepcopy(annual)
        incorrect[2022]["available"]["bloodline"]["base"]["top3_recall"]+=F(1,10)
        with self.assertRaises(AuditError):
            d.summarize(incorrect)
        incorrect=deepcopy(annual)
        incorrect[2022]["common"]["opponent"]["compared"]+=1
        with self.assertRaises(AuditError):
            d.summarize(incorrect)

    def test_zero_effect_is_not_missing_and_invalid_increments_rejected(self):
        d=ConditionDiagnostics((2022,))
        b=_new()
        rs=[({m:(F(1,2),F(1,2)) for m in ALL_METHODS},i) for i in range(1,5)]
        _record(b,rs,4,diagnostic=d,year=2022,course=("05","1",1400))
        item=d.summarize({2022:b})["dimensions"]["surface_distance"][0]["methods"]["bloodline"]
        self.assertEqual(item["difference_pp"],0)
        self.assertEqual(item["annual_signs"]["zero"],1)
        for bad in ((0,F(1),F(0)),(1,F(2),F(0)),(True,F(0),F(0)),(1,.5,F(0))):
            pairs={m:(0,F(0),F(0)) for m in METHODS}
            pairs["bloodline"]=bad
            with self.assertRaises(AuditError):
                d.observe(2022,None,4,pairs,common=False)
        with self.assertRaises(AuditError):
            d.observe(2022,None,4,{m:(0,F(0),F(0)) for m in METHODS},common=True)

    def test_sample_size_threshold_does_not_promote_subgroup(self):
        d=ConditionDiagnostics((2022,2023,2024))
        annual={y:_new() for y in d.years}
        for y in d.years:
            for _ in range(100):
                _record(annual[y],rows(4),4,diagnostic=d,year=y,course=("05","1",1400))
        r=d.summarize(annual)
        item=r["dimensions"]["surface_distance"][0]["methods"]["bloodline"]
        self.assertEqual(item["sample_size_flag"],"目安以上")
        self.assertEqual(item["compared"],300)
        self.assertFalse(r["formal_score_ready"])
        self.assertFalse(r["posthoc_selection_allowed"])


if __name__=="__main__":
    unittest.main()
