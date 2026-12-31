"""Owner-PC-only one-day JRDB historical coverage probe.

Run only after the AI-course historical-access entitlement is confirmed.
python owner_jrdb_api_probe.py --day 2026-12-27
Both keys are entered at a hidden terminal prompt, never in command arguments.
Four read-only requests at most; no retries, files, scheduler, or server upload.
The API schema has been matched against the public docs, not a live response.
https://api.jrdb.com/docs/request-response
https://api.jrdb.com/docs/authentication
https://api.jrdb.com/docs/endpoints/history/dhj
"""
import argparse
from datetime import date, datetime, timedelta, timezone
import getpass
import http.client
import json
import re
import ssl
import sys
import time
from urllib.parse import urlencode
import warnings

from owner_jrdb_bulk_audit import AuditError, FIELDS, audit

HOST = "api.bigtime.world"
LIMIT = 2000
MAX_BODY = 16 * 1024 * 1024
JST = timezone(timedelta(hours=9))


class ProbeError(ValueError):
    pass


def _day(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ProbeError("Use YYYY-MM-DD for a completed historical day.")
    try:
        day = date.fromisoformat(value)
    except ValueError:
        raise ProbeError("Invalid calendar day.") from None
    if day.year < 1999 or day >= datetime.now(JST).date():
        raise ProbeError("Only completed historical days from 1999 are allowed.")
    return day


def _validate_key(value):
    if (not isinstance(value, str) or not 8 <= len(value) <= 512
            or not re.fullmatch(r"[!-~]+", value)):
        raise ProbeError("Invalid key format. No request was sent.")


def _decode(raw, endpoint, day):
    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeError, RecursionError):
        raise ProbeError(f"{endpoint}: invalid response format.") from None
    if not isinstance(payload, dict) or not isinstance(payload.get("result"), dict):
        raise ProbeError(f"{endpoint}: unexpected response envelope.")
    result = payload["result"]
    if result.get("status") != 200:
        raise ProbeError(f"{endpoint}: API did not report success. Check entitlement.")
    if result.get("endpoint_uri") != f"/v1/{endpoint}":
        raise ProbeError(f"{endpoint}: endpoint mismatch.")
    rows, count = result.get("data"), result.get("result_count")
    if (not isinstance(rows, list) or type(count) is not int or len(rows) != count
            or count >= LIMIT or count < 0):
        raise ProbeError(f"{endpoint}: count mismatch or possible truncation.")
    fields = FIELDS[endpoint]
    if any(not isinstance(row, dict) or row.get("racedate") != day
           or any(field not in row for field in fields) for row in rows):
        raise ProbeError(f"{endpoint}: date or field mismatch.")
    return [{field: row[field] for field in fields} for row in rows]


def _fetch(endpoint, day, api_key, auth_key):
    if endpoint not in FIELDS:
        raise ProbeError("Unsupported endpoint.")
    path = f"/v1/{endpoint}?" + urlencode({"api_key": api_key})
    # For dhj, the endpoint docs specify just the date range. All endpoints
    # have the same conservative local count and response-size guard.
    payload = {"start_racedate": day, "end_racedate": day}
    if endpoint != "dhj":
        payload["limit"] = LIMIT
    headers = {"Content-Type": "application/json", "Accept": "application/json",
               "x-user-key": auth_key, "Accept-Encoding": "identity"}
    conn = None
    try:
        conn = http.client.HTTPSConnection(HOST, timeout=25,
                                           context=ssl.create_default_context())
        conn.request("POST", path, body=json.dumps(payload).encode("utf-8"), headers=headers)
        response = conn.getresponse()
        # HTTPSConnection never follows redirects. No error response body
        # or exception text may be printed (it may contain sensitive data).
        if response.status != 200:
            if response.status in (401, 403):
                raise ProbeError(f"{endpoint}: authentication or access denied.")
            if response.status == 429:
                raise ProbeError(f"{endpoint}: rate limited. Stopped without retry.")
            raise ProbeError(f"{endpoint}: HTTP {response.status}. Stopped without retry.")
        if response.getheader("Content-Encoding", "identity").lower() != "identity":
            raise ProbeError(f"{endpoint}: unexpected response encoding.")
        raw = response.read(MAX_BODY + 1)
        if len(raw) > MAX_BODY:
            raise ProbeError(f"{endpoint}: response exceeded safety limit.")
    except (OSError, http.client.HTTPException, ValueError) as error:
        if isinstance(error, ProbeError):
            raise
        raise ProbeError(f"{endpoint}: connection failed. Stopped without retry.") from None
    finally:
        if conn is not None:
            conn.close()
    return _decode(raw, endpoint, day)


def probe(day, api_key, auth_key):
    parsed = _day(day)
    _validate_key(api_key)
    _validate_key(auth_key)
    compact = parsed.strftime("%Y%m%d")
    sources = {}
    for endpoint in FIELDS:
        if sources:
            time.sleep(1)
        rows = _fetch(endpoint, compact, api_key, auth_key)
        sources[endpoint] = rows
        if endpoint == "dra" and not rows:
            raise ProbeError("No program rows for this day; stopped before other requests.")
    try:
        report = audit(parsed.year, sources)
    except AuditError:
        raise ProbeError("Race identity/audit validation failed; no partial report.") from None
    report["schema"] = "arc-jrdb-single-day-coverage-probe-v1"
    report["day"] = parsed.isoformat()
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--day", required=True, help="Completed day (YYYY-MM-DD, JST)")
    args = parser.parse_args(argv)
    try:
        _day(args.day)
        if not sys.stdin.isatty() or not sys.stderr.isatty():
            raise ProbeError("Run interactively on the owner PC; hidden input is required.")
        print("Read-only: at most four requests to the official API. No data files are saved.")
        if input("AI course access confirmed and proceed? [y/N]: ").strip().lower() != "y":
            print("Cancelled; no request sent.")
            return 0
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            api_key = getpass.getpass("API key: ")
            auth_key = getpass.getpass("Personal x-user-key: ")
        report = probe(args.day, api_key, auth_key)
    except (ProbeError, getpass.GetPassWarning, EOFError, KeyboardInterrupt) as error:
        print(str(error) if isinstance(error, ProbeError) else "Cancelled or hidden input unavailable.",
              file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
