"""Inventory annual JRDB parquet files before an owner-PC-only research audit.

Example: python owner_jrdb_archive_preflight.py --folder C:\\JRDB-data --from-year 2021 --to-year 2025
Read only footer/schema metadata, not data rows. Report missing, unusable or
empty files for every requested year, and whether the expected columns exist.
This is not race-level completeness, verified provenance, or model evaluation.
Keep licensed archives on the owner PC; nothing is uploaded or written.
"""
import argparse
import json
from pathlib import Path
import stat
import sys

from owner_jrdb_bulk_audit import AuditError
from owner_jrdb_factor_coverage import FACTORS, SUPPLEMENTAL
from owner_jrdb_joint_research import PROJECT, REQUIRED, SOURCES
from owner_jrdb_walkforward import _years


def _inspect(path, source, parquet):
    record = {
        "status": "missing",
        "footer_rows": None,
        "missing_required_columns": [],
        "missing_research_columns": [],
    }
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return record, set()
    except OSError:
        record["status"] = "unreadable"
        return record, set()
    # No symlinks, devices, directories or other special files.
    if not stat.S_ISREG(mode):
        record["status"] = "not_regular_file"
        return record, set()
    try:
        with path.open("rb") as stream:
            file = parquet.ParquetFile(stream)
            names = file.schema_arrow.names
            count = file.metadata.num_rows
    except Exception:
        # Parquet reader errors may contain local paths or malformed contents.
        # Do not include the underlying exception in the aggregate report.
        record["status"] = "unreadable_or_invalid_parquet"
        return record, set()
    if (not isinstance(names, list) or any(not isinstance(n, str) for n in names)
            or len(names) != len(set(names)) or type(count) is not int or count < 0):
        record["status"] = "invalid_metadata"
        return record, set()
    columns = set(names)
    record["footer_rows"] = count
    record["missing_required_columns"] = [name for name in REQUIRED[source] if name not in columns]
    record["missing_research_columns"] = [
        name for name in PROJECT[source] if name not in REQUIRED[source] and name not in columns
    ]
    if record["missing_required_columns"]:
        record["status"] = "missing_required_columns"
    elif count == 0:
        record["status"] = "empty"
    else:
        record["status"] = "metadata_ok"
    return record, columns.intersection(PROJECT[source]) if record["status"] == "metadata_ok" else set()


def _year_inventory(year, folder, parquet):
    files, columns = {}, {}
    for source in SOURCES:
        filename = f"{source}_{year}.parquet"
        report, available = _inspect(folder / filename, source, parquet)
        files[source] = {"expected_filename": filename, **report}
        columns[source] = available
    unusable_required = [
        source for source in SOURCES if source != "dpd" and files[source]["status"] != "metadata_ok"
    ]
    # The downstream joint audit can omit a missing late file; an existing
    # invalid late file would fail that audit, so it is never called ready.
    late = files["dpd"]["status"]
    joint = not unusable_required and late in ("missing", "metadata_ok")
    groups = {
        name: all(field in columns[source] for source, field, _ in fields)
        for name, fields in {**FACTORS, **SUPPLEMENTAL}.items()
    }
    all_ten = joint and all(groups[name] for name in FACTORS)
    return {
        "files": files,
        "missing_files": [f["expected_filename"] for f in files.values() if f["status"] == "missing"],
        "files_to_check": [f["expected_filename"] for f in files.values()
                           if f["status"] not in ("metadata_ok", "missing")],
        "required_files_metadata_ok": not unusable_required,
        "joint_audit_metadata_candidate": joint,
        "all_ten_expected_columns_candidate": all_ten,
        "expected_group_columns_in_usable_files": groups,
        "groups_not_established_by_metadata": [name for name in FACTORS if not groups[name]],
    }


def local_preflight(first, last, folder):
    years = _years(first, last)
    if (not isinstance(folder, str) or not folder or "://" in folder
            or folder.startswith(("//", "\\\\"))):
        raise AuditError("use an authorized local folder")
    root = Path(folder)
    if not root.is_dir():
        raise AuditError("local folder is absent or inaccessible")
    try:
        import pyarrow.parquet as parquet
    except ImportError:
        raise AuditError("pyarrow is required on the owner PC") from None
    inventory = {str(year): _year_inventory(year, root, parquet) for year in years}
    return {
        "schema": "arc-jrdb-archive-metadata-preflight-v1",
        "from_year": first,
        "to_year": last,
        "expected_naming": "<source>_<year>.parquet",
        "years": inventory,
        "years_with_joint_audit_metadata_candidate": [year for year, item in inventory.items()
                                                       if item["joint_audit_metadata_candidate"]],
        "years_with_all_ten_column_metadata_candidate": [year for year, item in inventory.items()
                                                         if item["all_ten_expected_columns_candidate"]],
        "all_requested_years_joint_audit_metadata_candidate": all(
            item["joint_audit_metadata_candidate"] for item in inventory.values()),
        "all_requested_years_all_ten_column_metadata_candidate": all(
            item["all_ten_expected_columns_candidate"] for item in inventory.values()),
        "missing_file_count": sum(len(item["missing_files"]) for item in inventory.values()),
        "files_to_check_count": sum(len(item["files_to_check"]) for item in inventory.values()),
        "data_rows_read": False,
        "race_level_completeness_verified": False,
        "prestart_snapshot_verified": False,
        "jra_official_verified": False,
        "model_performance_measured": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", required=True)
    parser.add_argument("--from-year", type=int, required=True)
    parser.add_argument("--to-year", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        report = local_preflight(args.from_year, args.to_year, args.folder)
    except AuditError as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
