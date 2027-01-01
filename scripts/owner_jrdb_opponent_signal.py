"""Owner-PC study of previous opponents' prior form and race condition groups.

Read local annual archives only; aggregate association, no official scores.
"""
import argparse
from collections import defaultdict
from datetime import datetime
from fractions import Fraction
import json
from pathlib import Path
import sys

from owner_jrdb_bulk_audit import AuditError, _horses, _race
from owner_jrdb_course_signal import _cell, _compare, _duplicate_horses, _mean, _pct, _pp
from owner_jrdb_history_candidates import (
    LOOKBACK_DAYS, _course, _day, _eligible, _group, _local_sources,
)
from owner_jrdb_joint_research import PROJECT, REQUIRED

# JRDB official condition groups: https://api.jrdb.com/docs/codes
# Not an ordinal strength scale; OP includes different grades.
CLASS_GROUP = {"04": "1", "05": "1", "08": "2", "09": "2", "10": "2",
               "15": "3", "16": "3", "A1": "0", "A2": "0", "A3": "0", "OP": "9"}
METHODS = ("opponent", "near_opponent", "same_class")
LABELS = {"opponent": "過去対戦相手補正", "near_opponent": "同馬場±200m・相手補正",
          "same_class": "同条件グループ"}
PERIODS = ("01-06", "07-09", "10-12")


def _prior(history, today):
    return [p for p in history if 0 < (today - p[0]).days <= LOOKBACK_DAYS]


def _form(history, today):
    return _mean([p[2] for p in _prior(history, today)])


def _adjust(raw, horse, field, forms):
    # Each other runner gets one vote. Missing or ambiguous histories do not
    # silently become zero. Never include the subject's own prior form.
    known = [forms[h] for h in field if h != horse and forms.get(h) is not None]
    if len(known) < 2 or 2 * len(known) < len(field) - 1:
        return None
    # Fixed exploratory coefficient, not fitted or a calibrated probability.
    return raw + (sum(known, Fraction(0)) / len(known) - Fraction(1, 2)) / 2


def _scores(history, today, course, class_group):
    prior = _prior(history, today)
    adjusted = [p for p in prior if p[3] is not None]
    near = [p for p in adjusted if course is not None and p[1] is not None
            and p[1][1] == course[1] and abs(p[1][2] - course[2]) <= 200]
    same = [p[2] for p in prior if class_group is not None and p[4] == class_group]
    # For opponent tests, the *same* historical starts are in both means.
    # Class restriction is a different test: all starts vs same-group starts.
    return {
        "opponent": (_mean([p[2] for p in adjusted]), _mean([p[3] for p in adjusted])),
        "near_opponent": (_mean([p[2] for p in near]), _mean([p[3] for p in near])),
        "same_class": (_mean([p[2] for p in prior]), _mean(same)),
    }


def _bucket():
    return {"eligible_races": 0, "eligible_horses": 0, "known_class_races": 0,
            "ambiguous_horses": 0, "adjustable_history_added": 0,
            "methods": {m: _cell() for m in METHODS}}


def _measure(bucket, rows, n, known_class, ambiguous):
    bucket["eligible_races"] += 1
    bucket["eligible_horses"] += n
    bucket["known_class_races"] += known_class
    bucket["ambiguous_horses"] += ambiguous
    for m in METHODS:
        matched = []
        for scores, rank in rows:
            base, candidate = scores[m]
            if base is not None and candidate is not None:
                matched.append(({"overall": base, m: candidate}, rank))
        _compare(bucket["methods"][m], matched, m, n)


def _run_year(year, sources, histories, annual=None, periods=None, *, daily=None, race_observer=None, score_builder=_scores):
    # Preserve the optional condition column outside the existing strict
    # projection; unidentified conditions are not guessed.
    programs = list(sources["dra"])
    classes = defaultdict(list)
    for row in programs:
        value = row.get("condition_cd")
        classes[_race(row, year)].append(CLASS_GROUP.get(value) if isinstance(value, str) else None)
    groups = _group(year, {**sources, "dra": programs})
    by_day = defaultdict(list)
    for identity, program, entries, _ in _eligible(groups):
        result = _horses(groups["dse"][identity])
        if result is None or result.keys() != entries.keys():
            raise AuditError("eligible result mismatch")
        group = classes[identity][0]
        by_day[identity[0]].append((identity, program, entries, result, group))
    duplicates = _duplicate_horses(groups)
    for day in sorted(by_day):
        today = _day(day)
        period = PERIODS[0] if today.month <= 6 else PERIODS[1] if today.month <= 9 else PERIODS[2]
        pending = []
        buckets = () if annual is None else (annual, periods[period])
        if daily is not None and annual is not None:
            buckets += (daily.setdefault(today, _bucket()),)
        # Scores and opponent prior forms for every race use only pre-day
        # histories. Historical result records appended only at end of date.
        for identity, program, entries, result, group in by_day[day]:
            course = _course(identity, program)
            field = [entry["horse_id"] for entry in entries.values()]
            forms = {h: _form(histories.get(h, ()), today)
                     for h in field if h not in duplicates[day]}
            rows = []
            adjustable = 0
            for n, entry in entries.items():
                horse = entry["horse_id"]
                if horse in duplicates[day]:
                    continue
                rank = result[n]["order_of_finish"]
                if annual is not None:
                    rows.append((score_builder(histories.get(horse, ()), today, course, group), rank))
                raw = Fraction(len(entries) - rank, len(entries) - 1)
                adj = _adjust(raw, horse, field, forms)
                adjustable += adj is not None
                pending.append((horse, (today, course, raw, adj, group)))
            if annual is not None:
                if race_observer is not None:
                    race_observer(today, rows, len(field))
                for bucket in buckets:
                    _measure(bucket, rows, len(field), group is not None, len(field) - len(rows))
                    bucket["adjustable_history_added"] += adjustable
        for horse, record in pending:
            h = histories[horse]
            h[:] = _prior(h, today)
            h.append(record)


def _finish(bucket):
    r, h = bucket["eligible_races"], bucket["eligible_horses"]
    if not (0 <= bucket["known_class_races"] <= r and
            0 <= bucket["adjustable_history_added"] <= h - bucket["ambiguous_horses"] <= h):
        raise AuditError("coverage mismatch")
    for name, c in bucket["methods"].items():
        n, pairs = c["races"], c["pairs"]
        if not (0 <= c["all_horses_races"] <= n <= r and 2 * n <= c["horses"] <= h
                and pairs >= n and 0 <= c["agreement_half_units"] <= 2 * pairs
                and 0 <= c["baseline_half_units"] <= 2 * pairs
                and 0 <= c["agreement_macro_sum"] <= n and 0 <= c["baseline_macro_sum"] <= n):
            raise AuditError("pair comparison mismatch")
        if name == "same_class" and n > bucket["known_class_races"]:
            raise AuditError("class coverage mismatch")
        a, b = c.pop("agreement_macro_sum"), c.pop("baseline_macro_sum")
        c["agreement_percent"] = float(a * 100 / n) if n else None
        c["baseline_percent"] = float(b * 100 / n) if n else None
        c["difference_pp"] = float((a - b) * 100 / n) if n else None
    return bucket


def report(year, sources_by_year):
    if type(year) is not int or not 2000 <= year <= 9999 or set(sources_by_year) != {year-1, year}:
        raise AuditError("target year and prior year required")
    histories = defaultdict(list)
    annual, periods = _bucket(), {p: _bucket() for p in PERIODS}
    _run_year(year-1, sources_by_year[year-1], histories)
    _run_year(year, sources_by_year[year], histories, annual, periods)
    return {"schema": "arc-jrdb-opponent-association-v1", "year": year,
            "history_start_year": year-1, "lookback_days": LOOKBACK_DAYS,
            "minimum_prior_starts": 2, "fixed_opponent_coefficient": 0.5,
            "strictly_earlier_dates": True, "same_pairs_per_comparison": True,
            "equal_race_weight": True, "parameters_fitted": False,
            "prestart_snapshot_verified": False, "jra_official_verified": False,
            "official_factor_weights_changed": False, "bet_or_return_calculated": False,
            "annual": _finish(annual), "periods": {p: _finish(x) for p, x in periods.items()}}


def _program_rows(year, folder):
    import pyarrow.parquet as pq
    path = Path(folder) / f"dra_{year}.parquet"
    if not path.is_file() or path.is_symlink():
        raise AuditError("dra file missing or invalid")
    with path.open("rb") as stream:
        file = pq.ParquetFile(stream)
        names = file.schema_arrow.names
        if len(names) != len(set(names)) or not set(REQUIRED["dra"]) <= set(names):
            raise AuditError("dra required columns missing or duplicate")
        columns = [n for n in (*PROJECT["dra"], "condition_cd") if n in names]
        for batch in file.iter_batches(columns=columns, batch_size=8192):
            yield from batch.to_pylist()


def local_report(year, folder):
    if type(year) is not int or not 2000 <= year <= 9999:
        raise AuditError("invalid year")
    if not isinstance(folder, str) or "://" in folder or not Path(folder).is_dir():
        raise AuditError("use local authorized archive folder")
    try:
        from owner_jrdb_archive_preflight import local_preflight
        check = local_preflight(year-1, year, folder)
        if not check["all_requested_years_joint_audit_metadata_candidate"]:
            raise AuditError("前年・対象年の必要ファイルを確認してください。")
        sources = {}
        for y in (year-1, year):
            sources[y] = dict(_local_sources(y, folder))
            sources[y]["dra"] = _program_rows(y, folder)
        return report(year, sources)
    except AuditError:
        raise
    except Exception:
        raise AuditError("local archive or schema validation failed; check files and pyarrow") from None


def _table(bucket):
    lines = ["| 方式 | 比較R | 比較組数 | 全頭R | 基準 | 変更案 | 差pt |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for m, c in bucket["methods"].items():
        lines.append(f'| {LABELS[m]} | {c["races"]:,} | {c["pairs"]:,} | {c["all_horses_races"]:,} | '
                     f'{_pct(c["baseline_percent"])} | {_pct(c["agreement_percent"])} | {_pp(c["difference_pp"])} |')
    return lines


def markdown(r):
    a = r["annual"]
    lines = [f'## {r["year"]}年（履歴開始 {r["history_start_year"]}年）',
             f'対象R: {a["eligible_races"]:,} / 条件判明R: {a["known_class_races"]:,}',
             f'延べ頭数: {a["eligible_horses"]:,} / 相手補正可能な履歴追加: {a["adjustable_history_added"]:,}',
             "着順の組合せ一致率（レース均等、同点0.5）。的中率ではありません。"]
    for p, b in r["periods"].items():
        lines += [f"### {p}月", *_table(b)]
    lines += ["### 年間比較", *_table(a)]
    return "\n".join(lines)


NOTES = """相手補正: 過去走の正規化着順に、当時の他馬の過去365日・2走以上の平均成績の中立値との差×0.5を加算。
相手2頭以上かつ他馬の半数以上が評価可能な場合のみ。補正前後は同じ過去走2走以上を使用。
同馬場±200mは場不問。同条件グループはJRDB条件コード分類（OP内の格差等は区別しない）。
同条件比較の基準は全過去走、変更案は同条件の過去走2走以上。
各行の馬ペアは前後で同一、行間や年同士では異なる。比較組数は独立サンプル数ではない。
前年から1年分ずつ履歴を作り直すため、年初や履歴が短い馬は補正困難。相手指標は真の能力ではない。
全頭Rは全出走馬比較可能。各日の結果は測定後にのみ履歴追加。
取得時刻・JRA公式照合未確認。正式配点、的中率、回収率は未評価。
2025・2026年は調査済み期間。採用判断には未使用期間での検証が必要。"""


def main(argv=None):
    from owner_jrdb_walkforward import JST
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", required=True)
    parser.add_argument("--year", required=True, type=int, help="later of two target years")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    try:
        args_list = sys.argv[1:] if argv is None else argv
        if args_list:
            args = parser.parse_args(args_list)
            folder, year, fmt = args.folder, args.year, args.format
        else:
            print("ARC RACE 本人PC 相手関係・条件検証（元データ外部送信なし）")
            folder = input("フォルダのパス: ").strip().strip('"')
            default = datetime.now(JST).year - 1
            raw = input(f"比較の最終年 [{default}]: ").strip()
            year, fmt = int(raw) if raw else default, "markdown"
        if not 2001 <= year <= 9999:
            raise AuditError("invalid year")
        results = []
        for y in (year-1, year):
            print(f"{y}年を検証中...", file=sys.stderr)
            results.append(local_report(y, folder))
        if fmt == "json":
            print(json.dumps(results, ensure_ascii=False, indent=2))
        else:
            print("# ARC RACE 相手関係・条件比較")
            print(NOTES)
            for result in results:
                print(markdown(result))
            print("## 2年間・年間比較まとめ")
            print("| 年 | 方式 | 比較R | 基準 | 変更案 | 差pt |")
            print("| --- | --- | ---: | ---: | ---: | ---: |")
            for result in results:
                for m, c in result["annual"]["methods"].items():
                    print(f'| {result["year"]} | {LABELS[m]} | {c["races"]:,} | '
                          f'{_pct(c["baseline_percent"])} | {_pct(c["agreement_percent"])} | {_pp(c["difference_pp"])} |')
            print("年・方式間は対象が異なる。未使用期間で再検証するまで正式配点は変更しません。")
        return 0
    except AuditError as error:
        print(str(error), file=sys.stderr)
    except (ValueError, OSError, TypeError, EOFError, KeyboardInterrupt):
        print("設定・データを確認してください。", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
