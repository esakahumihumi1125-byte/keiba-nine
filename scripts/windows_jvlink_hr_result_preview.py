"""Owner-initiated, local-only JV-Link HR payout reference export.

Reads RACE once for one selected day and retains only sanitized HR identity,
3連単 payout and refund fields. No odds/popularity, horse names, filenames,
raw records or credentials are written. The JSON is a reference candidate for
comparison with immutable pre-start receipts, not JRA website verification.
"""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import time

from owner_jvdata_hr_result import normalize_hr_day, HrResultError, RECORD_LENGTH
from owner_rebound_receipts import _timestamp
from windows_jvlink_weekly_read import (
    JST, JvLocalCheckError, MAX_DOWNLOAD_WAIT_SECONDS, MAX_FILE_SWITCHES,
    MAX_READ_BYTES, default_race_day, validate_day,
)


VERSION = "owner-jvlink-local-hr-day-reference-1"
MAX_STEPS = 10000
MAX_SCAN_SECONDS = 60


def read_hr_day(day, *, jv_factory=None, sleep=None, monotonic=None,
                max_steps=MAX_STEPS, max_scan_seconds=MAX_SCAN_SECONDS,
                max_download_wait=MAX_DOWNLOAD_WAIT_SECONDS):
    validate_day(day)
    if (type(max_steps) is not int or not 1 <= max_steps <= MAX_STEPS
            or type(max_scan_seconds) not in (int, float)
            or not 0 < max_scan_seconds <= MAX_SCAN_SECONDS):
        raise JvLocalCheckError("HR_RESULT_BUDGET_INVALID")
    if struct.calcsize("P") != 8:
        raise JvLocalCheckError("PYTHON_NOT_64_BIT")
    if jv_factory is None:
        try:
            import win32com.client
        except ImportError:
            raise JvLocalCheckError("PYWIN32_NOT_INSTALLED") from None
        jv_factory = lambda: win32com.client.Dispatch("JVDTLab.JVLink")
    sleep, monotonic = sleep or time.sleep, monotonic or time.monotonic
    opened, first_pending, records = False, None, []
    try:
        jv = jv_factory()
        if jv.JVInit("UNKNOWN") != 0:
            raise JvLocalCheckError("JVINIT_FAILED")
        response = jv.JVOpen("RACE", day + "000000", 2, 0, 0, "")
        if (not isinstance(response, (tuple, list)) or not response
                or type(response[0]) is not int):
            raise JvLocalCheckError("HR_RESULT_OPEN_SHAPE_INVALID")
        if response[0] == -1:
            raise JvLocalCheckError("HR_RESULT_NO_NEW_DATA")
        if response[0] != 0:
            raise JvLocalCheckError("HR_RESULT_RACE_UNAVAILABLE")
        opened = True
        switches, started = 0, monotonic()
        for _ in range(max_steps):
            if monotonic() - started >= max_scan_seconds:
                raise JvLocalCheckError("HR_RESULT_TIME_LIMIT")
            result = jv.JVGets(bytearray(), MAX_READ_BYTES, bytearray())
            if (not isinstance(result, (tuple, list)) or len(result) != 3
                    or type(result[0]) is not int):
                raise JvLocalCheckError("HR_RESULT_READ_SHAPE_INVALID")
            code, raw, _filename = result
            if code == 0:
                break
            if code == -1:
                switches += 1
                if switches > MAX_FILE_SWITCHES:
                    raise JvLocalCheckError("HR_RESULT_TOO_MANY_FILES")
                continue
            if code == -3:
                first_pending = monotonic() if first_pending is None else first_pending
                remaining = max_download_wait - (monotonic() - first_pending)
                if remaining <= 0:
                    raise JvLocalCheckError("HR_RESULT_DOWNLOAD_PENDING")
                sleep(min(2, remaining))
                continue
            if code < -1:
                raise JvLocalCheckError("HR_RESULT_READ_FAILED")
            first_pending = None
            try:
                row = raw.tobytes() if hasattr(raw, "tobytes") else bytes(raw)
            except (AttributeError, TypeError, ValueError, OverflowError):
                raise JvLocalCheckError("HR_RESULT_RECORD_INVALID") from None
            if code < 2 or code > MAX_READ_BYTES or len(row) < code:
                raise JvLocalCheckError("HR_RESULT_RECORD_INVALID")
            row = row[:code]
            # Unknown/other RACE record types are expected and skipped.
            if row[:2] != b"HR":
                continue
            if len(row) != RECORD_LENGTH or row[-2:] != b"\r\n":
                raise JvLocalCheckError("HR_RESULT_RECORD_INVALID")
            if row[11:19] == day.encode("ascii"):
                records.append(row)
        else:
            raise JvLocalCheckError("HR_RESULT_BUDGET_LIMIT")
    except JvLocalCheckError:
        raise
    except Exception:
        raise JvLocalCheckError("HR_RESULT_LOCAL_READ_FAILED") from None
    finally:
        if opened:
            try:
                if jv.JVClose() != 0:
                    raise JvLocalCheckError("HR_RESULT_CLOSE_FAILED")
            except JvLocalCheckError:
                raise
            except Exception:
                raise JvLocalCheckError("HR_RESULT_CLOSE_FAILED") from None
    try:
        races = normalize_hr_day(records, day)
    except HrResultError:
        raise JvLocalCheckError("HR_RESULT_INCOMPLETE_OR_CONFLICTING") from None
    if not records:
        raise JvLocalCheckError("HR_RESULT_NO_MATCHING_HR")
    return {
        "version": VERSION, "date": day,
        "capturedAt": datetime.now(JST).isoformat(),
        "raceCount": len(races), "races": races,
        "privateOwnerOnly": True, "localJvLinkRead": True,
        "recordStructureVerified": True,
        # A local COM read proves only what this process received.  It is not
        # independent proof of provider authenticity or JRA-site finality.
        "jvDataSourceAuthenticityVerified": False,
        "officialJraWebsiteVerified": False, "settlementReady": False,
        "oddsUsed": False, "popularityUsed": False,
        "actualPurchase": False, "changesExistingReceipts": False,
        "changesOfficialRoi": False,
    }


def save_local(report, *, revision=False):
    if (not isinstance(report, dict) or report.get("version") != VERSION
            or report.get("privateOwnerOnly") is not True
            or report.get("localJvLinkRead") is not True
            or report.get("recordStructureVerified") is not True
            or report.get("jvDataSourceAuthenticityVerified") is not False
            or report.get("officialJraWebsiteVerified") is not False
            or report.get("settlementReady") is not False
            or report.get("oddsUsed") is not False
            or report.get("popularityUsed") is not False
            or type(report.get("raceCount")) is not int
            or not 0 <= report["raceCount"] <= 36
            or not isinstance(report.get("races"), list)
            or len(report["races"]) != report["raceCount"]):
        raise JvLocalCheckError("HR_RESULT_LOCAL_REPORT_INVALID")
    try:
        datetime.strptime(report.get("date", ""), "%Y%m%d")
    except (TypeError, ValueError):
        raise JvLocalCheckError("HR_RESULT_LOCAL_REPORT_INVALID") from None
    folder_text = os.environ.get("LOCALAPPDATA")
    if not folder_text or not Path(folder_text).is_absolute():
        raise JvLocalCheckError("HR_RESULT_LOCALAPPDATA_UNAVAILABLE")
    folder = Path(folder_text) / "ARC-RACE-private"
    suffix = ""
    if revision:
        try:
            stamp = _timestamp(report.get("capturedAt"))
        except ValueError:
            raise JvLocalCheckError("HR_RESULT_LOCAL_REPORT_INVALID") from None
        suffix = "-" + stamp.strftime("%Y%m%dT%H%M%SZ")
    target = folder / ("jvdata-hr-results-" + report["date"] + suffix + ".json")
    if target.exists() or target.is_symlink():
        raise JvLocalCheckError("HR_RESULT_ALREADY_SAVED")
    stage = None
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=folder, prefix=".arc-race-hr-",
            suffix=".tmp", delete=False,
        ) as output:
            stage = Path(output.name)
            json.dump(report, output, ensure_ascii=False, indent=2)
            output.flush(); os.fsync(output.fileno())
        os.link(stage, target)
    except FileExistsError:
        raise JvLocalCheckError("HR_RESULT_ALREADY_SAVED") from None
    except (OSError, TypeError, ValueError):
        raise JvLocalCheckError("HR_RESULT_LOCAL_SAVE_FAILED") from None
    finally:
        if stage is not None:
            stage.unlink(missing_ok=True)
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description="ARC RACE private JV-Data HR result reference")
    parser.add_argument("--date", default=None, help="YYYYMMDD")
    parser.add_argument("--revision", action="store_true",
                        help="Save a timestamped export alongside earlier files")
    args = parser.parse_args(argv)
    day = args.date or default_race_day()
    try:
        report = read_hr_day(day)
        target = save_local(report, revision=args.revision)
        print("ARC_RACE_HR_RESULT=SUCCESS_REFERENCE_ONLY")
        print("RACE_COUNT=" + str(report["raceCount"]))
        print("OFFICIAL_JRA_WEBSITE_VERIFIED=NO")
        print("LOCAL_JSON=" + str(target))
        return 0
    except JvLocalCheckError as error:
        print("ARC_RACE_HR_RESULT=" + str(error))
        print("OFFICIAL_JRA_WEBSITE_VERIFIED=NO")
        return 1


if __name__ == "__main__":
    sys.exit(main())
