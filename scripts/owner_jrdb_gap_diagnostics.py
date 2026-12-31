"""Diagnose missing factor-field coverage on the same eligible owner-local races.

Only aggregate counts are returned. A rejected zero, code or value is a
rejection by the existing presence rule, not proof of missing provider data.
No changes to scoring, field acceptance, archive, authentication or network.
"""
import argparse
from datetime import date, datetime
import json
import re
import sys

from owner_jrdb_bulk_audit import AuditError, _horses
from owner_jrdb_factor_coverage import FACTORS, _present

REASONS = {
    "source_absent": "ファイル未取得",
    "column_absent": "列なし",
    "late_race_absent": "直前レース資料なし",
    "late_race_identity_invalid": "直前馬番・ID重複等",
    "late_horse_absent": "直前馬番なし",
    "late_horse_mismatch": "直前馬ID不一致",
    "late_withdrawn_or_unknown": "直前取消状態不一致等",
    "null_or_blank": "空欄・NULL",
    "zero_rejected": "ゼロ値を現行ルールが除外",
    "prior_date_not_before": "近走参照日が当日以降",
    "rule_rejected": "型・値等が現行ルール外",
}
SPECS = tuple(dict.fromkeys(spec for specs in FACTORS.values() for spec in specs))
FACTOR_LABELS = dict(zip(FACTORS, (
    "調教", "近走", "コース・距離", "展開・脚質", "馬場", "血統", "枠・斤量",
    "騎手・厩舎", "ローテーション", "馬体重",
)))


def _field_key(spec):
    return ".".join(spec[:2])


def gap_counter():
    return {
        "eligible_races": 0,
        "eligible_horses": 0,
        "all_ten_common_races": 0,
        "factor_complete_races": dict.fromkeys(FACTORS, 0),
        "fields": {
            _field_key(spec): {
                "present_horses": 0, "present_races": 0,
                "reasons": {r: {"horses": 0, "races": 0} for r in REASONS},
            } for spec in SPECS
        },
    }


def _late_rows(rows, entries):
    if not rows:
        return {n: ({}, "late_race_absent") for n in entries}
    late = _horses(rows)
    if late is None:
        return {n: ({}, "late_race_identity_invalid") for n in entries}
    result = {}
    for n, entry in entries.items():
        candidate = late.get(n)
        if candidate is None:
            reason = "late_horse_absent"
        elif candidate["horse_id"] != entry["horse_id"]:
            reason = "late_horse_mismatch"
        elif candidate["withdrawn_flag"] not in ("0", 0):
            reason = "late_withdrawn_or_unknown"
        else:
            reason = None
        result[n] = (candidate if reason is None else {}, reason)
    return result


def _reason(spec, row, late_reason, sources, columns, day):
    source, field, kind = spec
    if source not in sources:
        return "source_absent"
    if field not in columns.get(source, ()):
        return "column_absent"
    if source == "dpd" and late_reason:
        return late_reason
    value = row[source].get(field)
    if _present(value, kind, day):
        return None
    if value is None or (isinstance(value, str) and not value.strip()):
        return "null_or_blank"
    if ((type(value) in (int, float) and value == 0)
            or (isinstance(value, str) and re.fullmatch(r"-?0+(?:\.0+)?", value))):
        return "zero_rejected"
    if kind == "prior_key" and isinstance(value, str) and re.fullmatch(r"[0-9]{16}", value):
        try:
            previous = date(int(value[-8:-4]), int(value[-4:-2]), int(value[-2:]))
        except ValueError:
            pass
        else:
            if previous.strftime("%Y%m%d") >= day:
                return "prior_date_not_before"
    return "rule_rejected"


def add_gap(counter, identity, grouped, sources, columns, fields):
    # Invoked only for existing normal-result complete-entry cohort with
    # ambiguous visible slots excluded. Recheck exact agreement per race.
    program = grouped["dra"][identity][0]
    entries = _horses(grouped["dky"][identity])
    if not entries:
        raise AuditError("gap cohort entry mismatch")
    late = _late_rows(grouped["dpd"].get(identity, []), entries)
    counter["eligible_races"] += 1
    counter["eligible_horses"] += len(entries)
    missing = {spec: set() for spec in SPECS}
    for n, entry in entries.items():
        candidate, late_reason = late[n]
        row = {"dra": program, "dky": entry, "dpd": candidate}
        for spec in SPECS:
            record = counter["fields"][_field_key(spec)]
            reason = _reason(spec, row, late_reason, sources, columns, identity[0])
            if reason is None:
                record["present_horses"] += 1
            else:
                record["reasons"][reason]["horses"] += 1
                missing[spec].add(reason)
    for spec, reasons in missing.items():
        record = counter["fields"][_field_key(spec)]
        record["present_races"] += not reasons
        for reason in reasons:
            record["reasons"][reason]["races"] += 1

    complete = {name: all(not missing[spec] for spec in specs) for name, specs in FACTORS.items()}
    if any(complete[name] != (fields["factors"][name]["all_horses_present_races"] == 1)
           for name in FACTORS):
        raise AuditError("gap report disagrees with factor coverage")
    if all(complete.values()) != (fields["all_ten_field_groups_present_races"] == 1):
        raise AuditError("gap report disagrees with common cohort")
    for name, present in complete.items():
        counter["factor_complete_races"][name] += present
    counter["all_ten_common_races"] += all(complete.values())


def gap_summary(year, counts):
    n, horses = counts["eligible_races"], counts["eligible_horses"]
    for field in counts["fields"].values():
        if (field["present_horses"] + sum(r["horses"] for r in field["reasons"].values()) != horses
                or not 0 <= field["present_races"] <= n or any(
                    not 0 <= r["races"] <= min(r["horses"], n - field["present_races"])
                    for r in field["reasons"].values())):
            raise AuditError("gap count mismatch")
    return {
        "schema": "arc-jrdb-field-gap-diagnostics-v1",
        "year": year,
        "same_eligible_cohort_as_condition_coverage": True,
        "reason_race_counts_can_overlap": True,
        "zero_rejection_is_not_proven_data_absence": True,
        "prestart_snapshot_verified": False,
        "jra_official_verified": False,
        "factor_values_calibrated": False,
        "model_performance_measured": False,
        **counts,
    }


def local_diagnostics(year, folder):
    from owner_jrdb_archive_preflight import local_preflight
    from owner_jrdb_joint_research import local_joint_report
    preflight = local_preflight(year, year, folder)
    if not preflight["all_requested_years_joint_audit_metadata_candidate"]:
        raise AuditError("年度ファイルの点検で保留。先に通常の点検を実行してください。")
    return local_joint_report(year, folder, field_gap_coverage=True)["field_gap_coverage"]


def markdown(report):
    n = report["eligible_races"]
    lines = [
        "# ARC RACE 10項目・不足原因の点検",
        f'対象年: {report["year"]}',
        f'対象R: {n:,} / 全10項目共通R: {report["all_ten_common_races"]:,}',
        "以前の点検と同じ対象R（正常結果候補・全頭資料整合・重複疑い除外）。",
        "現行の資料判定ルールの内訳で、実際に使える評価値かどうかは未確認です。",
        "",
    ]
    for name, specs in FACTORS.items():
        present = report["factor_complete_races"][name]
        lines.append(f'## {FACTOR_LABELS[name]}: {present:,}/{n:,}R（不足 {n-present:,}R）')
        for spec in specs:
            key = _field_key(spec)
            record = report["fields"][key]
            lines.append(f'  {key}: {record["present_races"]:,}/{n:,}R')
            for reason, counts in record["reasons"].items():
                if counts["horses"]:
                    lines.append(f'    {REASONS[reason]}: {counts["races"]:,}R / {counts["horses"]:,}頭')
        lines.append("")
    lines.extend(["## 重点確認（コース・距離、ローテーション）",
                  "| 列 | 不足R | 原因別R |", "| --- | --- | --- |"])
    for name in ("course_distance", "rotation"):
        for spec in FACTORS[name]:
            key = _field_key(spec)
            record = report["fields"][key]
            reasons = " / ".join(f'{REASONS[reason]} {counts["races"]:,}R'
                                 for reason, counts in record["reasons"].items() if counts["races"])
            lines.append(f'| {key} | {n-record["present_races"]:,} | {reasons or "なし"} |')
    lines.extend(["",
        "同一Rの複数原因は重なるため、R数を足し合わせないでください。",
        "ゼロ等の除外は現行ルールの結果。真の欠損や不適性を意味するとは限りません。",
        "予想精度・回収率・正式配点・発走前取得時刻・JRA公式照合は未評価です。",
    ])
    return "\n".join(lines)


def main(argv=None):
    from owner_jrdb_walkforward import JST
    args_list = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", required=True)
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    try:
        if args_list:
            args = parser.parse_args(args_list)
            folder, year, fmt = args.folder, args.year, args.format
        else:
            print("ARC RACE 本人PC 不足原因点検（元データの外部送信なし）")
            folder = input("フォルダのパス: ").strip()
            if len(folder) >= 2 and folder[0] == folder[-1] == '"':
                folder = folder[1:-1]
            default = datetime.now(JST).year - 1
            raw = input(f"対象年 [{default}]: ").strip()
            year = int(raw) if raw else default
            fmt = "markdown"
        report = local_diagnostics(year, folder)
    except AuditError as error:
        print(str(error), file=sys.stderr)
        return 2
    except (ValueError, OSError, TypeError, EOFError, KeyboardInterrupt):
        print("設定・データを確認してください。", file=sys.stderr)
        return 2
    print(markdown(report) if fmt == "markdown" else json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
