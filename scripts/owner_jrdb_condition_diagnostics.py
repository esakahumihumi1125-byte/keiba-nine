"""Predeclared, retrospective condition diagnostics for frozen additions.

Observe already-computed same-race comparisons, never refit weights or select
a subgroup for live use. Only aggregate counts and paired metric sums escape.
"""
from fractions import Fraction

from owner_jrdb_bulk_audit import AuditError

VERSION = "arc-jrdb-condition-diagnostics-v1"
METHODS = ("bloodline", "draw", "weight", "joint", "body_weight")
LABELS = {"bloodline": "血統", "draw": "枠順", "weight": "斤量", "joint": "枠＋斤", "body_weight": "馬体重"}
# Mutually exclusive, fixed before inspecting results. Two views overlap:
# count totals separately; never pool across both dimensions.
GROUPS = {
    "surface_distance": (
        "芝1400以下", "芝1401〜1800", "芝1801以上",
        "ダ1400以下", "ダ1401〜1800", "ダ1801以上", "障害", "距離・馬場不明"),
    "field_size": ("4〜9頭", "10〜13頭", "14〜18頭", "その他頭数"),
}
MIN_RACES = 300
MIN_PER_YEAR = 100


def categories(course, n):
    if type(n) is not int or n < 1:
        raise AuditError("Invalid diagnostic field size")
    size = "4〜9頭" if 4 <= n <= 9 else "10〜13頭" if 10 <= n <= 13 else "14〜18頭" if 14 <= n <= 18 else "その他頭数"
    group = "距離・馬場不明"
    if (isinstance(course, (tuple, list)) and len(course) == 3
            and type(course[2]) is int and 800 <= course[2] <= 5000):
        _, surface, distance = course
        if surface == "3":
            group = "障害"
        elif surface in ("1", "2"):
            band = "1400以下" if distance <= 1400 else "1401〜1800" if distance <= 1800 else "1801以上"
            group = ("芝" if surface == "1" else "ダ") + band
    return {"surface_distance": group, "field_size": size}


def _blank():
    return {"eligible": 0, "common": 0,
            "methods": {m: [0, Fraction(0), Fraction(0)] for m in METHODS}}


def _merge(buckets):
    out = _blank()
    for b in buckets:
        out["eligible"] += b["eligible"]
        out["common"] += b["common"]
        for m in METHODS:
            for i, value in enumerate(b["methods"][m]):
                out["methods"][m][i] += value
    return out


class ConditionDiagnostics:
    def __init__(self, years):
        self.years = tuple(years)
        if not self.years or len(set(self.years)) != len(self.years):
            raise AuditError("Invalid diagnostic years")
        self._data = {y: {dim: {g: _blank() for g in groups}
                          for dim, groups in GROUPS.items()} for y in self.years}

    def observe(self, year, course, n, pairs, *, common):
        """pairs: method -> (0/1 compared, paired base, paired changed recall).

        Caller must supply the exact increments from the original aggregate;
        no re-ranking, new records, missing-value fill, or odds dependence.
        """
        if (type(year) is not int or year not in self._data or type(common) is not bool
                or type(n) is not int or n<1 or not isinstance(pairs, dict) or set(pairs) != set(METHODS)):
            raise AuditError("Invalid condition observation")
        for pair in pairs.values():
            if (not isinstance(pair, (tuple, list)) or len(pair) != 3
                    or type(pair[0]) is not int or pair[0] not in (0, 1)
                    or any(type(v) not in (int, Fraction) or not 0 <= v <= pair[0] for v in pair[1:])
                    or (common and pair[0] != 1)
                    or (n < 4 and pair[0])):
                raise AuditError("Invalid paired condition metric")
        # Categories are evaluated only once. Every eligible R appears once
        # per dimension, including unknown/obstacle/small-field races.
        for dim, group in categories(course, n).items():
            b = self._data[year][dim][group]
            b["eligible"] += 1
            b["common"] += int(common)
            for m, pair in pairs.items():
                for i, value in enumerate(pair):
                    b["methods"][m][i] += value

    def summarize(self, annual_totals):
        if set(annual_totals) != set(self.years):
            raise AuditError("Condition year mismatch")
        for y in self.years:
            expected = annual_totals[y]
            for dim in GROUPS:
                total = _merge(self._data[y][dim].values())
                if (total["eligible"] != expected["available"]["opponent"]["eligible"]
                        or total["common"] != expected["common"]["opponent"]["compared"]):
                    raise AuditError("Condition eligible/common totals mismatch")
                for method in METHODS:
                    b = expected["available"][method]
                    if (total["methods"][method] != [b["compared"],
                        b["base"]["top3_recall"], b["changed"]["top3_recall"]]):
                        raise AuditError("Condition paired totals mismatch")
        dimensions = {}
        for dim, groups in GROUPS.items():
            items = []
            for group in groups:
                annual = {y: self._data[y][dim][group] for y in self.years}
                total = _merge(annual.values())
                out = {"condition": group, "eligible": total["eligible"],
                       "all_methods_common": total["common"], "methods": {}}
                for m, (n, base, changed) in total["methods"].items():
                    by_year = {}
                    for y, bucket in annual.items():
                        count, a, b = bucket["methods"][m]
                        by_year[y] = {"compared": count,
                                      "difference_pp": float(100*(b-a)/count) if count else None}
                    signs = [x["difference_pp"] for x in by_year.values()]
                    out["methods"][m] = {
                        "compared": n, "coverage_percent": 100*n/total["eligible"] if total["eligible"] else None,
                        "baseline_percent": float(100*base/n) if n else None,
                        "changed_percent": float(100*changed/n) if n else None,
                        "difference_pp": float(100*(changed-base)/n) if n else None,
                        "annual": by_year,
                        "annual_signs": {"positive": sum(v is not None and v>0 for v in signs),
                                         "zero": sum(v==0 for v in signs),
                                         "negative": sum(v is not None and v<0 for v in signs),
                                         "missing": sum(v is None for v in signs)},
                        "sample_size_flag": ("目安以上" if n>=MIN_RACES and
                            all(x["compared"]>=MIN_PER_YEAR for x in by_year.values()) else "資料少"),
                    }
                items.append(out)
            dimensions[dim] = items
        return {"schema": VERSION, "metric": "top3_recall", "dimensions": dimensions,
                "minimums": {"pooled": MIN_RACES, "per_year": MIN_PER_YEAR},
                "all_conditions_reported": True, "posthoc_selection_allowed": False,
                "multiple_comparison_adjusted": False, "formal_score_ready": False,
                "future_holdout": False, "prestart_snapshot_verified": False,
                "official_jra_verified": False}


def markdown(r):
    def cell(row):
        n, delta = row["compared"], row["difference_pp"]
        if not n:
            return "0/—"
        mark = "*" if row["sample_size_flag"] == "資料少" else ""
        return f"{n:,}/{delta:+.1f}{mark}"
    lines = ["## 未採用補正・条件別の追加効果（固定区分・対比較）",
             "各方式は相手補正のみを基準とした同一Rでの比較。セルは比較R／上位3頭平均捕捉率差pt。"]
    for dim, title in (("surface_distance", "芝・ダート距離別"), ("field_size", "頭数別")):
        lines.extend([f"### {title}", "| 条件 | 対象R | 共通R | " + " | ".join(LABELS[m] for m in METHODS) + " |",
                      "| --- | ---: | ---: | " + " | ".join("---:" for _ in METHODS) + " |"])
        for item in r["dimensions"][dim]:
            lines.append(f"| {item['condition']} | {item['eligible']:,} | {item['all_methods_common']:,} | " +
                         " | ".join(cell(item["methods"][m]) for m in METHODS) + " |")
    lines.extend(["* 資料少：合計300R未満または対象年度のいずれか100R未満。",
                  "共通Rは全方式の評価が揃った数。2表は同じレースの別区分なので合算しない。各方式の比較対象が異なるため、方式間の優劣はこの表で決めない。",
                  "固定区分内でも複数比較・既使用年度の再分析。良い条件だけ選び直さず、正式採点への採用はしない。",
                  "JSON形式には年度別比較R・差pt・正負集計も含む。欠測は0点と扱わない。"])
    return lines
