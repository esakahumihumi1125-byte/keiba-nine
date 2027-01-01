"""Owner-PC-only fixed prior-date bloodline association study.

No network, individual output, bets, official score changes, or odds inputs.
Lineage codes are broad groups, not identities or proven genetic effects.
"""
import argparse
from collections import Counter, defaultdict, deque
from fractions import Fraction
import json
from pathlib import Path
import sys

from owner_jrdb_bulk_audit import AuditError, _horses
from owner_jrdb_course_signal import _duplicate_horses, _mean, _pct, _pp
from owner_jrdb_factor_coverage import _present
from owner_jrdb_history_candidates import (
    LOOKBACK_DAYS, _course, _day, _eligible, _group, _local_sources,
)
from owner_jrdb_opponent_signal import _adjust, _form, _prior
from owner_jrdb_top3_validation import METRICS, _add, _counts, _finish, _observe

HISTORY_YEAR = 2021
YEARS = (2022, 2023, 2024)
MIN_STARTS, MIN_RACES, MIN_HORSES = 30, 10, 20
COEFFICIENT = Fraction(1, 10)
PRIMARY = "bloodline"
MIN_COMPARE_RACES = 300
MIN_MONTHS = 8
ROLES = ("sireline_cd", "mare_sireline_cd")


class Cohort:
    """Rolling exact totals; exclude the subject's own starts at query time."""
    def __init__(self):
        self.rows = deque()
        self.horses = defaultdict(dict)
        self.races = Counter()
        self.total = Fraction(0)
        self.horse_totals = defaultdict(Fraction)

    def _expire(self, today):
        while self.rows and (today - self.rows[0][0]).days > LOOKBACK_DAYS:
            _, race, horse, value = self.rows.popleft()
            self.total -= value
            self.horse_totals[horse] -= value
            del self.horses[horse][race]
            if not self.horses[horse]:
                del self.horses[horse]
                del self.horse_totals[horse]
            self.races[race] -= 1
            if not self.races[race]:
                del self.races[race]

    def append(self, day, race, horse, value):
        if self.rows and day < self.rows[-1][0]:
            raise AuditError("cohort chronology mismatch")
        self._expire(day)
        if race in self.horses.get(horse, {}):
            raise AuditError("duplicate cohort observation")
        self.rows.append((day, race, horse, value))
        self.horses[horse][race] = value
        self.races[race] += 1
        self.total += value
        self.horse_totals[horse] += value

    def mean(self, today, horse):
        if self.rows and self.rows[-1][0] >= today:
            raise AuditError("same-day or future lineage data")
        self._expire(today)
        own = self.horses.get(horse, {})
        starts = len(self.rows) - len(own)
        races = len(self.races) - sum(self.races[r] == 1 for r in own)
        horses = len(self.horses) - int(bool(own))
        if starts < MIN_STARTS or races < MIN_RACES or horses < MIN_HORSES:
            return None
        return (self.total - self.horse_totals.get(horse, Fraction(0))) / starts


def _keys(day, course, entry):
    if course is None:
        return (None, None)
    _, surface, distance = course
    # Fixed half-open 400m bands: [800,1200), [1200,1600), etc.
    return tuple((role, int(entry[role]), surface, distance // 400)
                 if _present(entry.get(role), "code", day) else None
                 for role in ROLES)


def _baseline(history, today):
    # Same fixed expanded opponent-correction candidate as the prior study:
    # two actual starts and two corrected starts before any adjustment.
    prior = _prior(history, today)
    base = _mean([p[2] for p in prior])
    if base is not None and sum(p[3] is not None for p in prior) >= 2:
        return _mean([p[3] if p[3] is not None else p[2] for p in prior])
    return base


def _pair(base, means):
    if base is None or any(m is None for m in means):
        return base, None
    # Independent exploratory coefficient, fixed before seeing results.
    # It is not the official 6-point allocation or a probability.
    signal = sum(means, Fraction(0)) / 2 - Fraction(1, 2)
    return base, base + COEFFICIENT * signal


def _new():
    return {"comparison": _counts(), "baseline_ready_races": 0,
            "lineage_ready_races": 0, "eligible_horses": 0,
            "lineage_ready_horses": 0, "ambiguous_horses": 0}


def _record(bucket, rows, field):
    bucket["eligible_horses"] += field
    bucket["ambiguous_horses"] += field - len(rows)
    ready = sum(lineage for _, _, lineage in rows)
    bucket["lineage_ready_horses"] += ready
    bucket["baseline_ready_races"] += field >= 4 and len(rows) == field and all(
        p[0] is not None for p, _, _ in rows)
    bucket["lineage_ready_races"] += field >= 4 and ready == field
    _observe(bucket["comparison"], [({PRIMARY: pair}, rank) for pair, rank, _ in rows],
             field, PRIMARY)


def _run_year(year, sources, histories, cohorts, months=None):
    groups = _group(year, sources)
    by_day = defaultdict(list)
    for identity, programme, entries, _ in _eligible(groups):
        results = _horses(groups["dse"][identity])
        if results is None or entries.keys() != results.keys():
            raise AuditError("eligible race mismatch")
        by_day[identity[0]].append((identity, programme, entries, results))
    duplicates = _duplicate_horses(groups)
    for day in sorted(by_day):
        today = _day(day)
        pending = []
        for identity, programme, entries, results in by_day[day]:
            course = _course(identity, programme)
            field = [e["horse_id"] for e in entries.values()]
            forms = {h: _form(histories.get(h, ()), today)
                     for h in field if h not in duplicates[day]}
            rows = []
            for number, entry in entries.items():
                horse = entry["horse_id"]
                if horse in duplicates[day]:
                    continue
                keys = _keys(day, course, entry)
                rank = results[number]["order_of_finish"]
                if months is not None:
                    means = [cohorts[k].mean(today, horse) if k in cohorts else None
                             for k in keys]
                    rows.append((_pair(_baseline(histories.get(horse, ()), today), means),
                                 rank, all(m is not None for m in means)))
                raw = Fraction(len(field) - rank, len(field) - 1)
                adjusted = _adjust(raw, horse, field, forms)
                pending.append((identity, horse, keys, (today, course, raw, adjusted, None)))
            if months is not None:
                _record(months[today.month], rows, len(field))
        # Never use any result on the target date, including another race.
        for identity, horse, keys, record in pending:
            h = histories[horse]
            h[:] = _prior(h, today)
            h.append(record)
            for key in keys:
                if key is not None:
                    cohorts[key].append(today, identity, horse, record[2])


def _combine(buckets):
    buckets = list(buckets)
    out = _new()
    out["comparison"] = _add([b["comparison"] for b in buckets])
    for key in out.keys() - {"comparison"}:
        out[key] = sum(b[key] for b in buckets)
    return out


def _summary(b):
    comp = _finish(b["comparison"])
    if not (0 <= comp["compared"] <= min(b["baseline_ready_races"], b["lineage_ready_races"])
            <= max(b["baseline_ready_races"], b["lineage_ready_races"]) <= comp["eligible"]
            and 0 <= b["lineage_ready_horses"] <= b["eligible_horses"]-b["ambiguous_horses"]):
        raise AuditError("lineage coverage mismatch")
    return {**{k:v for k,v in b.items() if k != "comparison"}, **comp}


def _delta(b):
    n=b["compared"]
    return (b["changed"]["top3_recall"]-b["base"]["top3_recall"])*100/n if n else None


def _assemble(years):
    all_months = [m for ms in years.values() for m in ms.values()]
    annual = {y:_combine(ms.values()) for y,ms in years.items()}
    pooled = _combine(annual.values())
    observed = [m["comparison"] for m in all_months if m["comparison"]["compared"]]
    deltas = [_delta(m) for m in observed]
    omitted = [_delta(_add(m for m in observed if m is not omit)) for omit in observed] if len(observed)>1 else []
    sufficient = all(b["comparison"]["compared"] >= MIN_COMPARE_RACES and
                     sum(m["comparison"]["compared"] > 0 for m in years[y].values()) >= MIN_MONTHS
                     for y,b in annual.items())
    if not sufficient:
        screen = "資料量保留"
    elif all(_delta(b["comparison"]) > 0 for b in annual.values()) and omitted and min(omitted)>0:
        screen = "次段階の研究候補"
    else:
        screen = "安定性保留"
    return {
        "schema":"arc-jrdb-bloodline-increment-v1", "history_year":HISTORY_YEAR,
        "years":list(years), "coefficient":float(COEFFICIENT), "lookback_days":LOOKBACK_DAYS,
        "minimum_cohort_starts":MIN_STARTS,"minimum_cohort_races":MIN_RACES,
        "minimum_cohort_horses":MIN_HORSES,"distance_band_m":400,
        "annual":{y:_summary(b) for y,b in annual.items()}, "pooled":_summary(pooled),
        "months":{f"{y}-{m:02}":_summary(b) for y,ms in years.items() for m,b in sorted(ms.items())},
        "month_signs":{"positive":sum(x>0 for x in deltas),"zero":sum(x==0 for x in deltas),
                       "negative":sum(x<0 for x in deltas)},
        "omitted_month_range_pp":[float(min(omitted)),float(max(omitted))] if omitted else None,
        "screen":screen,"minimum_compare_races_each_year":MIN_COMPARE_RACES,
        "minimum_months_each_year":MIN_MONTHS,
        "strictly_earlier_dates":True,"own_starts_excluded":True,"same_full_field_comparison":True,
        "parameters_fitted":False,"future_holdout":False,"prestart_snapshot_verified":False,
        "jra_official_verified":False,"official_factor_weights_changed":False,"bet_or_return_calculated":False,
    }


def report(factory):
    histories, cohorts=defaultdict(list),defaultdict(Cohort)
    _run_year(HISTORY_YEAR, factory(HISTORY_YEAR), histories, cohorts)
    years={}
    for y in YEARS:
        months=defaultdict(_new)
        _run_year(y, factory(y), histories, cohorts, months)
        years[y]=months
    return _assemble(years)


def local_report(folder):
    if not isinstance(folder,str) or "://" in folder or not Path(folder).is_dir():
        raise AuditError("データフォルダを確認してください。")
    try:
        from owner_jrdb_archive_preflight import local_preflight
        if not local_preflight(HISTORY_YEAR, YEARS[-1], folder)["all_requested_years_joint_audit_metadata_candidate"]:
            raise AuditError("2021〜2024年のdra/dky/dse/dhjのparquetを確認してください。")
        return report(lambda y: {name: rows for name,rows in _local_sources(y,folder) if name != "dpd"})
    except AuditError:
        raise
    except Exception:
        raise AuditError("データ形式・Python・pyarrowを確認してください。") from None


def markdown(r):
    lines=["# ARC RACE 血統系統の追加効果検証",
           "2021年履歴準備、2022〜2024年評価。相手補正を基準に血統系統情報を追加。",
           "父系・母父系別、同芝ダ等・400m距離帯、過去365日、本人馬の過去走除外。",
           "血統両群それぞれ30走・10R・異なる20頭以上、係数0.1固定。",
           "| 年 | 対象R | 基準全頭R | 血統全頭R | 同一比較R |",
           "| --- | ---: | ---: | ---: | ---: |"]
    rows=list(r["annual"].items())+[("合計",r["pooled"])]
    for y,b in rows:
        lines.append(f"| {y} | {b['eligible']:,} | {b['baseline_ready_races']:,} | {b['lineage_ready_races']:,} | {b['compared']:,} |")
    lines += ["| 年 | 指標 | 相手補正 | 血統追加 | 差pt |", "| --- | --- | ---: | ---: | ---: |"]
    for y,b in rows:
        for k,label in METRICS.items():
            m=b["metrics"][k]
            lines.append(f"| {y} | {label} | {_pct(m['baseline_percent'])} | {_pct(m['changed_percent'])} | {_pp(m['difference_pp'])} |")
    rng=r["omitted_month_range_pp"]; s=r["month_signs"]
    lines += [f"月 +/0/-: {s['positive']}/{s['zero']}/{s['negative']}",
              "1か月除外差pt: "+("〜".join(_pp(x) for x in rng) if rng else "資料不足"),
              "判定: "+r["screen"]+"（各年300R・8か月以上、各年と月除外の改善が必要）",
              "対象は全頭4頭以上、比較日より前の結果のみ。同点は均等選択期待値。",
              "血統系統の頻度差は因果・勝率ではない。過去の既使用年度で未来独立検証ではない。",
              "発走前取得時刻・JRA公式照合未確認。正式採点6点・本番予想・馬券・回収率は未変更。"]
    return "\n".join(lines)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder",required=True)
    parser.add_argument("--format",choices=("markdown","json"),default="markdown")
    try:
        raw=sys.argv[1:] if argv is None else argv
        if raw:
            args=parser.parse_args(raw); folder,fmt=args.folder,args.format
        else:
            print("ARC RACE 本人PC 血統系統の追加検証（外部送信なし）")
            folder=input("データフォルダのパス [Downloads]: ").strip().strip('"') or str(Path.home()/"Downloads")
            fmt="markdown"
        print("2021年履歴・2022〜2024年比較を集計中...",file=sys.stderr)
        r=local_report(folder)
        print(markdown(r) if fmt=="markdown" else json.dumps(r,ensure_ascii=False,indent=2))
        return 0
    except (AuditError,ValueError,OSError,TypeError,EOFError,KeyboardInterrupt) as exc:
        print(str(exc) if isinstance(exc,AuditError) else "設定・データを確認してください。",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
