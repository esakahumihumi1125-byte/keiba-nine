"""Owner-local historical evidence availability; not scores or a backtest.

Same normal-result/complete-entry/unique-slot cohort as gap diagnostics.
Only strictly earlier calendar dates, same horse ID, validated archive records.
Current outcomes are used solely for retrospective cohort eligibility, never
as features. Annual archive revision and original publication times are unknown.
No network, writes, raw IDs, individual records, predictions, or return calculations.
"""
import argparse
from collections import Counter, defaultdict
from datetime import date, datetime
import json
from pathlib import Path
import sys

from owner_jrdb_bulk_audit import AuditError, FIELDS, _classify, _horses, _race
from owner_jrdb_factor_coverage import FACTORS, _present
from owner_jrdb_gap_diagnostics import FACTOR_LABELS, _late_rows
from owner_jrdb_joint_research import PROJECT, REQUIRED, SOURCES, _visible_slot

FOCUS = ("recent", "course_distance", "rotation", "body_weight")
LOOKBACK_DAYS = 365


def _day(s):
    return date(int(s[:4]), int(s[4:6]), int(s[6:]))


def _course(identity, program):
    surface, distance = program.get("track_type"), program.get("distance")
    if isinstance(distance, str) and distance.isascii() and distance.isdigit() and len(distance) <= 4:
        distance = int(distance)
    if surface not in ("1", "2", "3") or type(distance) is not int or not 800 <= distance <= 5000:
        return None
    return identity[1][:2], surface, distance


def _baseline(day, program, entry, late):
    row = {"dra": program, "dky": entry, "dpd": late}
    return {key: all(_present(row[src].get(field), kind, day) for src, field, kind in specs)
            for key, specs in FACTORS.items()}


def _counts():
    return {
        "eligible_races": 0, "eligible_horses": 0,
        "baseline_all_ten_races": 0, "candidate_all_ten_races": 0,
        "factors": {name: dict(baseline_horses=0, baseline_races=0,
                                extra_candidate_horses=0, candidate_races=0)
                    for name in FACTORS},
        "course_surface_distance_relaxed_races": 0,
        "course_same_exact_two_history_missing_horses": 0,
        "rotation_reference_date_agrees_missing_horses": 0,
        "rotation_reference_absent_missing_horses": 0,
        "rotation_reference_conflict_or_invalid_missing_horses": 0,
        "no_usable_prior_horses": 0,
        "ambiguous_same_day_horses": 0,
    }


def _group(year, sources):
    if not set(FIELDS) <= set(sources) <= set(SOURCES):
        raise AuditError("four required archive sources, optionally dpd")
    groups = {source: defaultdict(list) for source in SOURCES}
    dates = defaultdict(set)
    for source, rows in sources.items():
        for row in rows:
            if not set(REQUIRED[source]) <= row.keys():
                raise AuditError(f"{source}: missing required columns")
            identity = _race(row, year)
            dates[identity[1]].add(identity[0])
            groups[source][identity].append({col: row.get(col) for col in PROJECT[source]})
    if any(len(days) > 1 for days in dates.values()):
        raise AuditError("race key has conflicting dates")
    return groups


def _eligible(groups):
    slots = Counter(_visible_slot(identity) for identity in groups["dra"])
    for identity, programs in groups["dra"].items():
        if len(programs) != 1 or slots[_visible_slot(identity)] != 1:
            continue
        rows = [groups[src].get(identity, []) for src in FIELDS]
        if _classify(rows) != "matched_normal_candidate":
            continue
        entries = _horses(rows[1])
        if any(e["withdrawn_flag"] not in ("0", 0) for e in entries.values()):
            continue
        late = _late_rows(groups["dpd"].get(identity, []), entries)
        yield identity, programs[0], entries, late


def _reference_state(entry, day, previous_day):
    # The date suffix is already used by the existing presence validator.
    # Date agreement does not establish the exact previous race or its identity.
    value = entry.get("lastrace_resultkey1")
    if value is None or isinstance(value, str) and not value.strip():
        return "absent"
    if _present(value, "prior_key", day) and _day(value[-8:]) == previous_day:
        return "agrees"
    return "conflict_or_invalid"


def _candidate_data(identity, program, entry, late, history, ambiguous):
    today = _day(identity[0])
    prior = [] if ambiguous else [p for p in history
                                  if 0 < (today - p[0]).days <= LOOKBACK_DAYS]
    course = _course(identity, program)
    exact = sum(course is not None and p[1] == course for p in prior)
    relaxed = any(course is not None and p[1] is not None and p[1][1:] == course[1:]
                  for p in prior)
    state = _reference_state(entry, identity[0], prior[-1][0]) if prior else None
    prev_usable = bool(prior) and state in ("absent", "agrees")
    return {
        "recent": bool(prior),
        "course_distance": exact >= 1,
        "rotation": prev_usable,
        "body_weight": (prev_usable and prior[-1][2]
                        and _present(late.get("horse_weight"), "positive", identity[0])),
        "course_relaxed": relaxed,
        "course_exact_two": exact >= 2,
        "reference_state": state,
        "no_prior": not prior,
    }


def _measure(bucket, identity, program, entries, late, histories, duplicate_ids):
    bucket["eligible_races"] += 1
    bucket["eligible_horses"] += len(entries)
    old_all = dict.fromkeys(FACTORS, True)
    new_all = dict.fromkeys(FACTORS, True)
    relaxed_all = True
    for n, entry in entries.items():
        horse = entry["horse_id"]
        ambiguous = horse in duplicate_ids
        before = _baseline(identity[0], program, entry, late[n][0])
        candidate = _candidate_data(identity, program, entry, late[n][0],
                                    histories.get(horse, ()), ambiguous)
        bucket["ambiguous_same_day_horses"] += ambiguous
        bucket["no_usable_prior_horses"] += candidate["no_prior"]
        for name in FACTORS:
            extra = not before[name] and name in FOCUS and candidate[name]
            now = before[name] or extra
            stats = bucket["factors"][name]
            stats["baseline_horses"] += before[name]
            stats["extra_candidate_horses"] += extra
            old_all[name] &= before[name]
            new_all[name] &= now
        relaxed_all &= before["course_distance"] or candidate["course_relaxed"]
        bucket["course_same_exact_two_history_missing_horses"] += (
            not before["course_distance"] and candidate["course_exact_two"])
        state = candidate["reference_state"]
        if not before["rotation"] and state is not None:
            bucket[f"rotation_reference_{'date_agrees' if state == 'agrees' else state}_missing_horses"] += 1
    for name in FACTORS:
        bucket["factors"][name]["baseline_races"] += old_all[name]
        bucket["factors"][name]["candidate_races"] += new_all[name]
    bucket["baseline_all_ten_races"] += all(old_all.values())
    bucket["candidate_all_ten_races"] += all(new_all.values())
    bucket["course_surface_distance_relaxed_races"] += relaxed_all


def _run_year(year, sources, histories, annual=None, monthly=None):
    groups = _group(year, sources)
    races_by_day = defaultdict(list)
    for race in _eligible(groups):
        races_by_day[race[0][0]].append(race)
    # Any multiple distinct race entries for a horse on one day are suspect,
    # even if the second race is ineligible. Ignore those horses as history.
    slots_by_day_horse = defaultdict(set)
    for identity, entries in groups["dky"].items():
        for row in entries:
            horse = row.get("horse_id")
            if isinstance(horse, str) and horse and horse == horse.strip():
                slots_by_day_horse[(identity[0], horse)].add(identity)
    duplicates = defaultdict(set)
    for (day, horse), slots in slots_by_day_horse.items():
        if len(slots) > 1:
            duplicates[day].add(horse)
    for day in sorted(races_by_day):
        races = races_by_day[day]
        # Measure ALL races of the day before adding any history for that day.
        # Missing/invalid rows never supply evidence, and future rows cannot enter.
        if annual is not None:
            for identity, program, entries, late in races:
                _measure(annual, identity, program, entries, late, histories, duplicates[day])
                _measure(monthly[day[:6]], identity, program, entries, late, histories, duplicates[day])
        for identity, program, entries, late in races:
            for n, entry in entries.items():
                horse = entry["horse_id"]
                if horse in duplicates[day]:
                    continue
                today = _day(day)
                history = histories[horse]
                history[:] = [p for p in history if (today - p[0]).days <= LOOKBACK_DAYS]
                # Only a date, programme condition, and whether a valid weight
                # exists are retained in memory. Results were used for eligibility.
                history.append((today, _course(identity, program),
                                _present(late[n][0].get("horse_weight"), "positive", day)))


def _validate_counts(bucket):
    n, h = bucket["eligible_races"], bucket["eligible_horses"]
    if not 0 <= bucket["baseline_all_ten_races"] <= bucket["candidate_all_ten_races"] <= n:
        raise AuditError("common cohort count mismatch")
    if not bucket["factors"]["course_distance"]["candidate_races"] <= bucket["course_surface_distance_relaxed_races"] <= n:
        raise AuditError("course count mismatch")
    for name, s in bucket["factors"].items():
        if not (0 <= s["baseline_races"] <= s["candidate_races"] <= n
                and 0 <= s["baseline_horses"] <= s["baseline_horses"] + s["extra_candidate_horses"] <= h):
            raise AuditError("factor count mismatch")
        if name not in FOCUS and (s["extra_candidate_horses"] or s["baseline_races"] != s["candidate_races"]):
            raise AuditError("unmodified factor count mismatch")
    rotation = bucket["factors"]["rotation"]["extra_candidate_horses"]
    if rotation != bucket["rotation_reference_date_agrees_missing_horses"] + bucket["rotation_reference_absent_missing_horses"]:
        raise AuditError("rotation candidate count mismatch")


def report(year, sources_by_year):
    if type(year) is not int or not 1999 <= year <= 9999:
        raise AuditError("invalid year")
    years = sorted(sources_by_year)
    if years not in ([year], [year - 1, year]) or years[0] < 1999:
        raise AuditError("target year and optionally immediately preceding year only")
    histories = defaultdict(list)
    annual, monthly = _counts(), defaultdict(_counts)
    for y in years:
        _run_year(y, sources_by_year[y], histories,
                  annual if y == year else None, monthly if y == year else None)
    _validate_counts(annual)
    for bucket in monthly.values():
        _validate_counts(bucket)
    return {
        "schema": "arc-jrdb-history-evidence-coverage-v1",
        "year": year, "history_start_year": years[0],
        "max_lookback_days": LOOKBACK_DAYS, "same_cohort_as_gap_diagnostics": True,
        "strictly_earlier_calendar_dates": True, "current_result_for_cohort_only": True,
        "original_snapshot_verified": False, "actual_previous_race_verified": False,
        "jra_official_verified": False, "factor_values_calibrated": False,
        "model_performance_measured": False,
        "annual": annual, "monthly": dict(sorted(monthly.items())),
    }


def _local_sources(year, folder):
    import pyarrow.parquet as pq
    for source in SOURCES:
        path = Path(folder) / f"{source}_{year}.parquet"
        if source == "dpd" and not path.exists():
            continue
        if not path.is_file() or path.is_symlink():
            raise AuditError(f"{source}: local annual file missing or invalid")
        # Yield one iterable per source; the handle lives only during iteration.
        def rows(path=path, source=source):
            with path.open("rb") as stream:
                file = pq.ParquetFile(stream)
                names = file.schema_arrow.names
                if len(names) != len(set(names)) or not set(REQUIRED[source]) <= set(names):
                    raise AuditError(f"{source}: required columns missing or duplicate")
                columns = [name for name in PROJECT[source] if name in names]
                for batch in file.iter_batches(columns=columns, batch_size=8192):
                    yield from batch.to_pylist()
        yield source, rows()


def local_report(year, folder, *, history_start=None):
    if type(year) is not int or not 1999 <= year <= 9999:
        raise AuditError("invalid year")
    if not isinstance(folder, str) or "://" in folder or not Path(folder).is_dir():
        raise AuditError("use a local authorized archive folder")
    start = year if history_start is None else history_start
    if type(start) is not int or start not in (year - 1, year) or start < 1999:
        raise AuditError("history start must be target or immediately previous year")
    try:
        from owner_jrdb_archive_preflight import local_preflight
        check = local_preflight(start, year, folder)
        if not check["all_requested_years_joint_audit_metadata_candidate"]:
            raise AuditError("年度ファイルの点検で保留。必要ファイルを確認してください。")
        return report(year, {y: dict(_local_sources(y, folder)) for y in range(start, year + 1)})
    except AuditError:
        raise
    except Exception:
        raise AuditError("local archive or schema validation failed; check files and pyarrow") from None


def markdown(result):
    a = result["annual"]
    n = a["eligible_races"]
    lines = [
        "# ARC RACE 過去履歴・補完候補の点検",
        f'対象年: {result["year"]} / 履歴開始年: {result["history_start_year"]}',
        f'対象R: {n:,} / 対象頭数: {a["eligible_horses"]:,}',
        "従来と同じ対象R（正常結果候補・全頭資料整合・重複疑い除外）。",
        "同馬ID・当日より前365日以内の正常結果候補のみ。年初や未収録レースは履歴不足。",
        "元指標の代替確定ではなく、別の評価材料があるかの候補数です。",
        "",
        "| 項目 | 従来R | 補完候補込みR | 追加候補R |",
        "| --- | ---: | ---: | ---: |",
    ]
    for name, s in a["factors"].items():
        old, new = s["baseline_races"], s["candidate_races"]
        lines.append(f'| {FACTOR_LABELS[name]} | {old:,} | {new:,} | {new-old:,} |')
    lines.extend([
        f'| 全10項目共通 | {a["baseline_all_ten_races"]:,} | {a["candidate_all_ten_races"]:,} | '
        f'{a["candidate_all_ten_races"]-a["baseline_all_ten_races"]:,} |',
        "",
        "## 補完根拠の内訳（元指標不足の頭数）",
        f'同場・同芝ダ障害・同距離の記録2走以上: {a["course_same_exact_two_history_missing_horses"]:,}頭',
        f'同芝ダ障害・同距離（場不問）の参考R: {a["course_surface_distance_relaxed_races"]:,}R（従来含む・別集計）',
        f'ローテ: 参照日一致 {a["rotation_reference_date_agrees_missing_horses"]:,}頭 / '
        f'参照日空欄 {a["rotation_reference_absent_missing_horses"]:,}頭',
        f'ローテ: 参照日不一致・無効で保留 {a["rotation_reference_conflict_or_invalid_missing_horses"]:,}頭',
        f'使える過去履歴なし（全対象頭）: {a["no_usable_prior_horses"]:,}頭',
        f'同日複数Rの馬IDで候補保留: {a["ambiguous_same_day_horses"]:,}頭',
        "",
        "近走=過去正常結果候補あり。コース距離=同場・同芝ダ障害・同距離の過去1走以上。",
        "ローテ=直近確認済み過去出走日（参照日と不一致なら保留）。実際の前走確定ではありません。",
        "馬体重=現・直近確認済みの体重資料あり。参照日矛盾は保留。差分の妥当性は未確認。",
        "展開・脚質、馬場等は今回は変更なし。原指標を上書きしません。",
        "現在の結果は比較対象抽出のみ。発走前取得時刻・JRA公式照合・正式採点・予想精度は未評価。",
    ])
    return "\n".join(lines)


def main(argv=None):
    from owner_jrdb_walkforward import JST
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", required=True)
    parser.add_argument("--year", required=True, type=int)
    parser.add_argument("--history-start", type=int)
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args_list = sys.argv[1:] if argv is None else argv
    try:
        if args_list:
            args = parser.parse_args(args_list)
            folder, year, start, fmt = args.folder, args.year, args.history_start, args.format
        else:
            print("ARC RACE 本人PC 過去履歴点検（元データの外部送信なし）")
            folder = input("フォルダのパス: ").strip().strip('"')
            default = datetime.now(JST).year - 1
            value = input(f"対象年 [{default}]: ").strip()
            year = int(value) if value else default
            start, fmt = None, "markdown"
        result = local_report(year, folder, history_start=start)
        print(markdown(result) if fmt == "markdown" else json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except AuditError as error:
        print(str(error), file=sys.stderr)
    except (ValueError, OSError, TypeError, EOFError, KeyboardInterrupt):
        print("設定・データを確認してください。", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
