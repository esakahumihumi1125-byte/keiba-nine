"""Run the owner-local JRDB research preparation in one pass.

Run without arguments to enter a local folder and year range interactively.
Or: python owner_jrdb_research_run.py --folder C:\\JRDB-data --from-year 2021 --to-year 2025
Requires Python and pyarrow already installed. No automatic installation,
network access, archive or report writes, betting, scoring, training or official linkage.
Default stdout: Japanese Markdown; use --format json for aggregate details.
Exit 0: report made; 2: invalid setup or held data. Success is not proof of
sufficient coverage or predictive performance.
"""
import argparse
import json
import sys
from datetime import datetime

from owner_jrdb_archive_preflight import local_preflight
from owner_jrdb_bulk_audit import AuditError
from owner_jrdb_joint_research import local_joint_report
from owner_jrdb_research_readiness import readiness_plan
from owner_jrdb_research_summary import LABELS, markdown as coverage_markdown, summary
from owner_jrdb_walkforward import JST, _years

STATUS_LABELS = {
    "missing": "未取得",
    "not_regular_file": "通常のファイルではない",
    "unreadable": "アクセス不能",
    "unreadable_or_invalid_parquet": "読み込み不能・形式不正",
    "invalid_metadata": "メタデータ不正",
    "missing_required_columns": "必要列不足",
    "empty": "空ファイル",
}


def run(first, last, folder):
    years = _years(first, last)
    inventory = local_preflight(first, last, folder)
    result = {
        "schema": "arc-jrdb-owner-research-run-v1",
        "from_year": first,
        "to_year": last,
        "status": "held_preflight",
        "preflight": inventory,
        "archive_read_attempted_years": [],
        "archive_read_completed_years": [],
        "failed_year": None,
        "coverage_summary": None,
        "chronological_readiness": None,
        "prestart_snapshot_verified": False,
        "jra_official_verified": False,
        "factor_values_calibrated": False,
        "model_trained": False,
        "prediction_or_roi_calculated": False,
        "coverage_only": True,
    }
    # Never quietly shorten the requested interval to a more favorable one.
    # Missing dpd is allowed for partial coverage diagnostics, not all-ten
    # availability; corrupt or missing required files hold the entire run.
    if not inventory["all_requested_years_joint_audit_metadata_candidate"]:
        return result

    reports = {}
    for year in years:
        result["archive_read_attempted_years"].append(year)
        try:
            reports[year] = local_joint_report(year, folder, condition_coverage=True)
        except (AuditError, OSError, ValueError, TypeError):
            # No underlying error text or private local path goes into a report.
            result["status"] = "held_archive_read"
            result["failed_year"] = year
            return result
        result["archive_read_completed_years"].append(year)
    try:
        # Both outputs use the exact same in-memory aggregate reports.
        # Archives are not scanned again for each report.
        coverage = summary(first, last, reports)
        readiness = readiness_plan(first, last, reports)
    except AuditError:
        result["status"] = "held_aggregate_validation"
        return result
    result.update(status="coverage_report_created",
                  coverage_summary=coverage, chronological_readiness=readiness)
    return result


def _period_row(label, window):
    c = window["coverage"]["overall"]["all"]
    status = "充足候補" if c["status"] == "coverage_candidate" else "保留"
    reasons = {
        "calendar_months_without_program_records": "番組記録なしの月",
        "insufficient_common_races": "共通R数不足",
        "insufficient_common_months": "共通Rのある月数不足",
    }
    detail = "、".join(reasons[r] for r in c["reasons"]) or "なし"
    return (f'| {label} | {window["start_month"]}–{window["end_month"]} | '
            f'{c["common_races"]:,} | {c["months_with_common_races"]} | {status} | {detail} |')


def markdown(report):
    preflight = report["preflight"]
    lines = [
        "# ARC RACE 本人PC・過去資料点検",
        "",
        f'対象期間: {report["from_year"]}年〜{report["to_year"]}年',
        "このレポートは資料の有無と整合性のみを確認します。正式採点・精度評価ではありません。",
        "",
        "## 1. ファイル点検",
        "| 年 | 必須ファイル | 10項目列 | 不足・確認事項 |",
        "| --- | --- | --- | --- |",
    ]
    for year, item in preflight["years"].items():
        notes = []
        for source, f in item["files"].items():
            status = f["status"]
            if status != "metadata_ok":
                optional = "（任意・直前資料）" if source == "dpd" else ""
                notes.append(f'{f["expected_filename"]}{optional}: {STATUS_LABELS[status]}')
            if f["missing_research_columns"]:
                notes.append(f'{source}: 研究列不足 {len(f["missing_research_columns"])}件')
        missing_groups = item["groups_not_established_by_metadata"]
        if missing_groups:
            notes.append("列未充足: " + "、".join(LABELS[name] for name in missing_groups))
        required = "確認済" if item["required_files_metadata_ok"] else "不足・要確認"
        ten = "充足候補" if item["all_ten_expected_columns_candidate"] else "未充足"
        lines.append(f'| {year} | {required} | {ten} | {" / ".join(notes) or "なし"} |')
    lines.append("")
    status = report["status"]
    if status == "held_preflight":
        lines.append("保留: 必須資料または既存の直前資料に問題があります。データ行は読み取っていません。")
    elif status == "held_archive_read":
        lines.append(f'保留: {report["failed_year"]}年の行読み込み・整合性検査で停止しました。部分集計は表示しません。')
    elif status == "held_aggregate_validation":
        lines.append("保留: 集計整合性検査で停止しました。部分集計は表示しません。")
    else:
        lines.extend(["## 2. 10項目の資料充足度", "", coverage_markdown(report["coverage_summary"]), "",
                      "## 3. 時系列の検証準備（全体）",
                      "| 区分 | 期間 | 全10項目共通R | 共通Rのある月数 | 判定 | 不足理由 |",
                      "| --- | --- | --- | --- | --- | --- |"])
        readiness = report["chronological_readiness"]
        for i, fold in enumerate(readiness["folds"], 1):
            lines.append(_period_row(f"学習枠{i}", fold["training"]))
            lines.append(_period_row(f"検証枠{i}", fold["validation"]))
        lines.append(_period_row("最終学習枠", readiness["final_training"]))
        lines.append(_period_row("最終検証枠（資料点検のみ）", readiness["reserved_final_holdout_coverage"]))
        limits = readiness["provisional_coverage_thresholds"]
        lines.extend(["", "仮の資料充足基準: " + " / ".join(
            f'{label} {limits[key]["minimum_common_races"]}R・{limits[key]["minimum_common_months"]}か月以上'
            for key, label in (("training", "学習"), ("validation", "検証"), ("final_holdout", "最終検証"))),
            "期間が重なるため学習枠同士の件数は足しません。最終検証枠はモデル選択に使いません。",
            "充足候補は資料量の仮判定であり、統計的な精度保証ではありません。"])
    return "\n".join(lines)


def _interactive():
    last_default = datetime.now(JST).year - 1
    first_default = max(1999, last_default - 4)
    print("ARC RACE 本人PC 過去資料の点検（ネット接続・追加課金なし）")
    print("ダウンロード済みの年別Parquetを同一フォルダに入れてください。")
    folder = input("フォルダのパス: ").strip()
    if len(folder) >= 2 and folder[0] == folder[-1] == '"':
        folder = folder[1:-1]
    try:
        first = int(input(f"開始年 [{first_default}]: ").strip() or first_default)
        last = int(input(f"終了年 [{last_default}]: ").strip() or last_default)
    except ValueError:
        raise AuditError("year must be a whole number") from None
    return first, last, folder


def main(argv=None):
    args_list = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", required=True)
    parser.add_argument("--from-year", type=int, required=True)
    parser.add_argument("--to-year", type=int, required=True)
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    try:
        if not args_list:
            first, last, folder = _interactive()
            fmt = "markdown"
        else:
            args = parser.parse_args(args_list)
            first, last, folder, fmt = args.from_year, args.to_year, args.folder, args.format
        result = run(first, last, folder)
    except (AuditError, EOFError, KeyboardInterrupt) as error:
        print("設定を確認してください: " + (str(error) if isinstance(error, AuditError) else "中止"), file=sys.stderr)
        return 2
    print(markdown(result) if fmt == "markdown" else json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "coverage_report_created" else 2


if __name__ == "__main__":
    raise SystemExit(main())
