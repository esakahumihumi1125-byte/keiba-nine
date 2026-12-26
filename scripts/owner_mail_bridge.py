"""Read only an owner's minimally summarized Gmail prestart notes from Apps Script.

The private preview never receives raw paid emails, proprietary rankings,
odds, provider metrics, or the Apps Script shared secret in an HTTP response.
Transport only runs when explicitly configured; it changes no forecasts or bets.
"""
import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from owner_live_notes import parse_live_notes, LiveNoteError

BRIDGE_SCHEMA = "keiba-nine-mail-bridge-v1"
BRIDGE_URL = "KEIBA_MAIL_BRIDGE_URL"
BRIDGE_TOKEN = "KEIBA_MAIL_BRIDGE_TOKEN"
TRACKS = ("札幌", "函館", "福島", "新潟", "東京",
          "中山", "中京", "京都", "阪神", "小倉")
_ALLOWED_URL = re.compile(r"https://script\.google\.com/macros/s/[A-Za-z0-9_-]{20,}/exec")
_TIME = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d")
_DATE = re.compile(r"20\d{2}-\d{2}-\d{2}")


class BridgeUnavailable(Exception):
    pass


def bridge_enabled(settings):
    url, token = settings.get(BRIDGE_URL, ""), settings.get(BRIDGE_TOKEN, "")
    return (isinstance(url, str) and _ALLOWED_URL.fullmatch(url) is not None
            and isinstance(token, str) and 32 <= len(token) <= 256
            and re.fullmatch("[A-Za-z0-9_-]+", token) is not None)


def _minute(value):
    h, m = map(int, value.split(":"))
    return h * 60 + m


def validate_bridge_feed(feed, expected_date, race_times, *, partial_calendar=False, isolated_calendar_keys=()):
    """Reject records for the wrong race, date, or late-arriving mail.

    race_times is derived from the owner-authenticated pre-day forecast or
    independently verified prestart archive. A scripted email cannot add a race.
    For a partial signed archive, ignore unmatched coordinates (never use
    their provider values); known races retain the strict start-time gate.
    """
    if not isinstance(feed, dict) or feed.get("schema") != BRIDGE_SCHEMA:
        raise BridgeUnavailable("Invalid bridge reply")
    if (feed.get("date") != expected_date or not isinstance(expected_date, str)
            or not _DATE.fullmatch(expected_date)):
        raise BridgeUnavailable("The remote day does not match")
    entries = feed.get("races")
    if not isinstance(entries, list) or len(entries) > 36:
        raise BridgeUnavailable("Invalid bridge race count")
    checked = []
    seen = set()
    for r in entries:
        if not isinstance(r, dict):
            raise BridgeUnavailable("Invalid record")
        track, race = r.get("track"), r.get("race")
        if (track not in TRACKS or type(race) is not int or not 1 <= race <= 12
                or (track, race) in seen):
            raise BridgeUnavailable("Invalid race reference")
        seen.add((track, race))
        if partial_calendar and (track, race) not in race_times:
            continue
        start, observed = r.get("time"), r.get("observedAt")
        if (not isinstance(start, str) or not _TIME.fullmatch(start)
                or not isinstance(observed, str) or not _TIME.fullmatch(observed)
                or race_times.get((track, race)) != start
                or not 0 <= _minute(observed) <= _minute(start) - 2):
            if (track, race) in isolated_calendar_keys:
                continue
            raise BridgeUnavailable("Wrong start or after-start mail")
        going = r.get("ground")
        if going not in ("良", "稍重", "重", "不良", "未確認"):
            raise BridgeUnavailable("Invalid going")
        picks = r.get("paddock")
        if (not isinstance(picks, list) or not 1 <= len(picks) <= 5
                or any(type(n) is not int or not 1 <= n <= 18 for n in picks)
                or len(set(picks)) != len(picks)):
            raise BridgeUnavailable("Invalid top numbers")
        note = ("Gmailの発走前メールから要点のみ抽出。予想・馬券は変更しません。"
                "JRA公式の取消・馬場・発走時刻との最終照合が必要。")
        checked.append({"track": track, "race": race, "time": start,
                        "observedAt": observed, "ground": going,
                        "paddock": picks, "note": note})
    if not checked:
        return None
    payload = {"schema": "keiba-nine-owner-live-notes-v1",
               "date": expected_date, "races": checked}
    try:
        return parse_live_notes(json.dumps(payload, ensure_ascii=False))
    except LiveNoteError as exc:
        raise BridgeUnavailable("Rejected remote brief") from exc


def fetch_mail_brief(settings, expected_date, race_times, opener=urlopen, *,
                     partial_calendar=False, isolated_calendar_keys=()):
    """Make a short server-only POST. The browser never receives the token."""
    if not bridge_enabled(settings):
        return None
    url = settings[BRIDGE_URL]
    token = settings[BRIDGE_TOKEN]
    request = Request(
        url,
        data=json.dumps({"action": "read", "token": token,
                         "date": expected_date}).encode("utf-8"),
        headers={"Content-Type": "text/plain; charset=utf-8",
                 "Accept": "application/json"},
        method="POST",
    )
    try:
        with opener(request, timeout=5) as response:
            raw = response.read(12001)
        if len(raw) > 12000:
            raise BridgeUnavailable("Remote payload too large")
        doc = json.loads(raw.decode("utf-8"))
        if isinstance(doc, dict) and doc.get("ok") is False:
            raise BridgeUnavailable("Remote rejected request")
        return validate_bridge_feed(doc, expected_date, race_times,
                                    partial_calendar=partial_calendar,
                                    isolated_calendar_keys=isolated_calendar_keys)
    except HTTPError as exc:
        # Report only a coarse HTTP status category, never response bodies,
        # redirected URLs, credentials, or private request content.
        safe_status = exc.code if exc.code in (401, 403, 404, 405, 429, 500, 502, 503) else None
        raise BridgeUnavailable("Remote HTTP " + str(safe_status) if safe_status
                                else "Remote HTTP failure") from exc
    except json.JSONDecodeError as exc:
        raise BridgeUnavailable("Remote non-JSON response") from exc
    except (URLError, TimeoutError, OSError, UnicodeError) as exc:
        raise BridgeUnavailable("Remote source unavailable") from exc


def _archived_race_times(settings, today):
    """Use only today's independently signature-checked stored race coordinates."""
    from owner_receipt_archive import (archive_enabled, archive_signing_secret,
                                       read_day, ArchiveUnavailable)
    from owner_prestart_receipt import verify_preview_receipts, ReceiptError
    if (settings.get("KEIBA_RENDER_PRIVATE_ONLY") != "1"
            or settings.get("KEIBA_RENDER_PREVIEW_ONLY") == "1"
            or settings.get("GITHUB_ACTIONS") == "true"
            or not archive_enabled(settings)):
        return {}
    try:
        secret = archive_signing_secret(settings)
        records = read_day(settings, secret, today)
        verify_preview_receipts(records, secret, today)
        return {(r["snapshot"]["track"], r["snapshot"]["race"]):
                datetime.fromisoformat(r["snapshot"]["scheduledOffAt"])
                .astimezone(ZoneInfo("Asia/Tokyo")).strftime("%H:%M")
                for r in records}
    except (ArchiveUnavailable, ReceiptError, ValueError, TypeError, KeyError):
        return {}


def _research79_race_times(settings, today):
    """Fallback to independently verified, same-day research archive only."""
    from owner_receipt_archive import archive_signing_secret, ArchiveUnavailable
    from owner_research79_archive import research79_archive_enabled, read_research79_day
    from owner_research6_draft_receipts import verify_research6_draft_receipts, DraftReceiptError
    if (settings.get("KEIBA_RENDER_PRIVATE_ONLY") != "1"
            or settings.get("KEIBA_RENDER_PREVIEW_ONLY") == "1"
            or settings.get("GITHUB_ACTIONS") == "true"
            or not research79_archive_enabled(settings)):
        return {}
    try:
        day = today.replace("-", "")
        secret = archive_signing_secret(settings)
        records = read_research79_day(settings, day)
        snapshots = verify_research6_draft_receipts(records, secret, day)
        return {(p["track"], p["race"]):
                datetime.fromisoformat(p["scheduledOffAt"])
                .astimezone(ZoneInfo("Asia/Tokyo")).strftime("%H:%M")
                for p in snapshots}
    except (ArchiveUnavailable, DraftReceiptError, ValueError, TypeError, KeyError):
        return {}


def load_owner_live_notes(settings, *, today=None, opener=urlopen, now=None):
    """Merge today-only briefs, supplementing missing calendar coordinates.

    Only a live-day server read may consult the separate authenticated preday
    calendar. Historical/test date requests never trigger that additional read
    unless a matching explicit clock is supplied by the trusted caller.
    """
    use_mail_calendar = today is None or now is not None
    current_clock = now or datetime.now(ZoneInfo("Asia/Tokyo"))
    if not isinstance(current_clock, datetime) or current_clock.tzinfo is None or current_clock.utcoffset() is None:
        raise BridgeUnavailable("Invalid live notes clock")
    live_day = current_clock.astimezone(ZoneInfo("Asia/Tokyo")).date().isoformat()
    today = today or live_day
    use_mail_calendar = use_mail_calendar and today == live_day
    configured = bridge_enabled(settings)
    current = None
    raw = settings.get("KEIBA_OWNER_LIVE_NOTES_JSON", "")
    if raw:
        try:
            parsed = parse_live_notes(raw)
        except LiveNoteError as exc:
            raise BridgeUnavailable("Stored notes invalid") from exc
        if parsed["date"] == today or not configured:
            current = parsed
    status = "未設定"
    issue = None
    calendar_count = matched_count = None
    mail_calendar_count = 0
    waku_calendar_count = 0
    waku_keys = set()
    if configured:
        try:
            from owner_forecast_delivery import (decode_plain_owner_snapshot,
                                                 decode_forecast, ENV_KEY)
            raw_plain = settings.get("KEIBA_OWNER_FORECAST_JSON", "")
            raw_packed = settings.get(ENV_KEY, "")
            forecast = (decode_plain_owner_snapshot(raw_plain) if raw_plain
                        else decode_forecast(raw_packed) if raw_packed else None)
            # A preday delivery may cover just one venue or a few races.
            # An unrelated incoming email must not suppress all valid notes.
            # Merge verified calendar sources while the delivery is partial;
            # a conflicting race is omitted from the remote projection.
            authored = ({(r["track"], r["race"]): r["time"]
                         for r in forecast["races"]}
                        if forecast and forecast["date"] == today else {})
            partial_calendar = len(authored) < 36
            times = dict(authored)
            conflicts = set()
            if partial_calendar:
                basic = _archived_race_times(settings, today)
                research = _research79_race_times(settings, today)
                for source in (basic, research):
                    for key, off in source.items():
                        if key in times and times[key] != off:
                            conflicts.add(key)
                        else:
                            times[key] = off
                times = {key: off for key, off in times.items()
                         if key not in conflicts}
            # A complete validation of the previous day's JRDB email supplies
            # race coordinates for otherwise missing forecasts. It does NOT
            # authenticate JRA, change a receipt or replace an authored time.
            # Failure of the optional bridge action leaves older calendars
            # usable (including installations still on the old GAS version).
            mail_fields = {}
            if use_mail_calendar and len(times) < 36:
                try:
                    calendar = fetch_preday_mail_calendar(
                        settings, today, now=current_clock, opener=opener)
                except (BridgeUnavailable, ValueError):
                    calendar = None
                if calendar:
                    for row in calendar["races"]:
                        key = (row["track"], row["race"])
                        if key in conflicts:
                            continue
                        if key in times:
                            # Preserve the stronger local/fixed calendar.
                            # A conflicting mail time cannot supply a roster.
                            continue
                        times[key] = row["time"]
                        mail_fields[key] = row["field"]
                    mail_calendar_count = len(mail_fields)
            # A validated numbered frame bulletin is a weaker, same-day
            # calendar. It supplements missing races without replacing the
            # preday edition or independently verified records.
            if use_mail_calendar and len(times) < 36 and wakusoku_reference_configured(settings):
                try:
                    waku = _read_wakusoku_projection(settings, today, now=current_clock, opener=opener)
                except (BridgeUnavailable, ValueError):
                    waku = None
                if waku and waku["available"]:
                    for row in waku["races"]:
                        key = (row["track"], row["race"])
                        if (key in times or key in conflicts or len(times) >= 36
                                or not row["referenceAvailable"]):
                            continue
                        times[key] = row["time"]
                        mail_fields[key] = row["field"]
                        waku_keys.add(key)
                    waku_calendar_count = len(waku_keys)
            if len(times) > 36:
                raise BridgeUnavailable("Invalid race calendar size")
            calendar_count = len(times)
            if not times:
                raise BridgeUnavailable("No matching race calendar")
            remote = fetch_mail_brief(settings, today, times, opener=opener,
                                     partial_calendar=partial_calendar,
                                     isolated_calendar_keys=waku_keys)
            # For the new mail-only coordinates, the preday headcount is the
            # bounded same-race roster for validating the mini-mail numbers.
            # Ignore a conflicting paddock record locally, not every other R.
            if remote and mail_fields:
                rows = [row for row in remote["races"]
                        if (row["track"], row["race"]) not in mail_fields
                        or all(n <= mail_fields[(row["track"], row["race"])]
                               for n in row["paddock"])]
                remote = (parse_live_notes(json.dumps({
                    "schema": "keiba-nine-owner-live-notes-v1",
                    "date": today, "races": rows}, ensure_ascii=False))
                          if rows else None)
            matched_count = len(remote["races"]) if remote else 0
            if remote:
                merged = {(r["track"], r["race"]): r for r in (
                    current["races"] if current else [])}
                for race in remote["races"]:
                    key = race["track"], race["race"]
                    if key not in merged or race["observedAt"] >= merged[key]["observedAt"]:
                        merged[key] = race
                current = parse_live_notes(json.dumps({
                    "schema": "keiba-nine-owner-live-notes-v1", "date": today,
                    "races": list(merged.values())}, ensure_ascii=False))
            status = "接続済み"
        except (BridgeUnavailable, ValueError) as exc:
            status = "要確認"
            # Only a fixed category is returned to the authenticated owner.
            # Never expose response bodies, provider text, URLs or credentials.
            issue = {
                "No matching race calendar": "calendar",
                "Remote rejected request": "rejected",
                "Remote HTTP failure": "http",
                "Remote HTTP 401": "http_401",
                "Remote HTTP 403": "http_403",
                "Remote HTTP 404": "http_404",
                "Remote HTTP 405": "http_405",
                "Remote HTTP 429": "http_429",
                "Remote HTTP 500": "http_5xx",
                "Remote HTTP 502": "http_5xx",
                "Remote HTTP 503": "http_5xx",
                "Remote non-JSON response": "non_json",
                "Remote source unavailable": "network",
            }.get(str(exc), "format")
    return current, {"configured": configured, "status": status,
                     "issue": issue, "autoChangesToPicks": False,
                     "calendarRaceCount": calendar_count,
                     "matchedMailRaceCount": matched_count,
                     "predayMailCalendarSupplementCount": mail_calendar_count,
                     "wakusokuCalendarSupplementCount": waku_calendar_count}



PREDAY_CALENDAR_SCHEMA = "arc-owner-preday-mail-calendar-v1"
PREDAY_REFERENCE_SCHEMA = "arc-owner-preday-mark-reference-v1"
# Date-specific, write-once operator fallback. Contains ONLY the same derived
# reference coordinates accepted from GAS; never source messages or scores.
PREDAY_STORED_REFERENCE_PREFIX = "KEIBA_OWNER_PREDAY_MARK_REFERENCE_"


def validate_preday_mail_calendar(feed, expected_date, *, now, lead_days=(1, 2)):
    """Return only basic race coordinates, never raw mail/marks/odds.
    Empty mail coverage does not prove the absence of a scheduled meeting.
    """
    if (type(feed) is not dict or set(feed) != {"ok", "schema", "date", "races"}
            or feed.get("ok") is not True or feed.get("schema") != PREDAY_CALENDAR_SCHEMA
            or feed.get("date") != expected_date
            or not isinstance(expected_date, str) or not _DATE.fullmatch(expected_date)
            or not isinstance(now, datetime) or now.tzinfo is None
            or now.utcoffset() is None):
        raise BridgeUnavailable("Invalid preday calendar")
    try:
        race_day = datetime.strptime(expected_date, "%Y-%m-%d").date()
        if race_day.isoformat() != expected_date:
            raise ValueError()
    except ValueError:
        raise BridgeUnavailable("Invalid preday calendar") from None
    entries = feed["races"]
    if not isinstance(entries, list) or len(entries) > 36:
        raise BridgeUnavailable("Invalid preday calendar")
    seen, checked, venues = set(), [], {}
    for row in entries:
        if (type(row) is not dict or set(row) != {"track", "race", "time", "field", "receivedAt"}
                or row["track"] not in TRACKS or type(row["race"]) is not int
                or not 1 <= row["race"] <= 12 or type(row["field"]) is not int
                or not 1 <= row["field"] <= 18 or not isinstance(row["time"], str)
                or not _TIME.fullmatch(row["time"])
                or not isinstance(row["receivedAt"], str)
                or not re.fullmatch(r"20\d{2}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z",
                                    row["receivedAt"])):
            raise BridgeUnavailable("Invalid preday calendar")
        coord = (row["track"], row["race"])
        if coord in seen:
            raise BridgeUnavailable("Duplicate preday calendar race")
        seen.add(coord)
        try:
            received = datetime.fromisoformat(row["receivedAt"].replace("Z", "+00:00"))
            received_day = received.astimezone(ZoneInfo("Asia/Tokyo")).date()
        except ValueError:
            raise BridgeUnavailable("Invalid preday mail timestamp") from None
        if received > now or (race_day - received_day).days not in lead_days:
            raise BridgeUnavailable("Invalid preday mail timestamp")
        venues.setdefault(row["track"], []).append(row)
        checked.append(dict(row))
    if len(venues) > 3:
        raise BridgeUnavailable("Invalid preday venue count")
    for rows in venues.values():
        ordered = sorted(rows, key=lambda row: row["race"])
        if (len({row["receivedAt"] for row in rows}) != 1
                or any(a["time"] >= b["time"] for a, b in zip(ordered, ordered[1:]))):
            raise BridgeUnavailable("Inconsistent preday venue")
    return {
        "schema": PREDAY_CALENDAR_SCHEMA,
        "date": expected_date,
        "races": sorted(checked, key=lambda row: (TRACKS.index(row["track"]), row["race"])),
        "raceCount": len(checked),
        "venueCount": len(venues),
        "available": bool(checked),
        "sourceKind": "owner-private-preday-mail-calendar",
        "officialJraVerified": False,
        "predictionReady": False,
        "newJrdbApiRequests": 0,
    }


def _mark_reference_formation(reference):
    """A separate, unsigned reference based only on derived mark candidates.

    Do not split the equal support group or manufacture a score. Prefer a
    two-horse axis and 40 points for the usual six marked horses; when too
    many marks are present, narrow second place to the three explicit leaders.
    """
    first = [reference["lead"], reference["next"]]
    leaders = first + [reference["third"]]
    third = leaders + reference["support"]
    second = list(third)

    def count():
        return sum(len({a, b, c}) == 3 for a in first for b in second for c in third)

    if count() > 48:
        second = list(leaders)
    if count() > 48:
        first = first[:1]
    points = count()
    if not 1 <= points <= 48:
        raise BridgeUnavailable("Invalid preday reference formation")
    return {"first": first, "second": second, "third": third, "points": points,
            "referenceOnly": True, "formalScoreReady": False, "actualPurchase": False}


def validate_preday_mark_reference(feed, expected_date, *, now):
    """Validate the separate owner-only projection; never accept raw marks,
    source rows, inferred scores, odds or a reference recorded after off.
    """
    if (type(feed) is not dict
            or set(feed) != {"ok", "schema", "date", "races", "referenceCount"}
            or feed.get("schema") != PREDAY_REFERENCE_SCHEMA
            or type(feed.get("referenceCount")) is not int
            or not isinstance(feed.get("races"), list) or len(feed["races"]) > 36):
        raise BridgeUnavailable("Invalid preday mark reference")
    references, indices, basic = {}, {}, []
    required = {"track", "race", "time", "field", "receivedAt", "reference"}
    for row in feed["races"]:
        if type(row) is not dict or set(row) - {"predayIndex"} != required:
            raise BridgeUnavailable("Invalid preday mark reference")
        basic.append({k: v for k, v in row.items() if k not in {"reference", "predayIndex"}})
    calendar = validate_preday_mail_calendar(
        {"ok": feed["ok"], "schema": PREDAY_CALENDAR_SCHEMA,
         "date": feed["date"], "races": basic}, expected_date, now=now)
    for row in feed["races"]:
        reference = row["reference"]
        if reference is not None:
            if (type(reference) is not dict or set(reference) != {
                    "sourceKind", "lead", "next", "third", "support"}
                    or reference["sourceKind"] != "jrdb-preday-mark-derived-candidates"
                    or not isinstance(reference["support"], list)
                    or len(reference["support"]) > 15):
                raise BridgeUnavailable("Invalid preday mark reference")
            numbers = [reference["lead"], reference["next"], reference["third"],
                       *reference["support"]]
            if (any(type(n) is not int or not 1 <= n <= row["field"] for n in numbers)
                    or len(set(numbers)) != len(numbers)
                    or reference["support"] != sorted(reference["support"])):
                raise BridgeUnavailable("Invalid preday mark reference")
            coord = (row["track"], row["race"])
            references[coord] = reference
            # Older GAS versions omit the optional index. Keep the verified
            # candidates even if new optional data is missing or malformed.
            index = _validated_preday_index(row.get("predayIndex"), numbers)
            if index is not None:
                indices[coord] = index
    if feed["referenceCount"] != len(references):
        raise BridgeUnavailable("Invalid preday reference count")
    now_jst = now.astimezone(ZoneInfo("Asia/Tokyo"))
    races = []
    for row in calendar["races"]:
        reference = references.get((row["track"], row["race"]))
        off = datetime.fromisoformat(expected_date + "T" + row["time"] + ":00+09:00")
        preview = (_mark_reference_formation(reference)
                   if reference is not None and now_jst < off else None)
        result = {**row, "referenceAvailable": reference is not None,
                  "preview": preview,
                  "status": ("prestart_reference" if preview is not None
                             else "scheduled_off_passed" if now_jst >= off
                             else "mark_reference_unavailable")}
        index = indices.get((row["track"], row["race"]))
        if preview is not None and index is not None:
            result["predayIndex"] = index
        races.append(result)
    return {**calendar, "schema": PREDAY_REFERENCE_SCHEMA,
            "sourceKind": "owner-private-preday-mark-reference",
            "races": races, "referenceCount": len(references),
            "previewCount": sum(r["preview"] is not None for r in races),
            "referenceOnly": True, "formalScoreReady": False,
            "actualPurchase": False, "existingReceiptsChanged": False}


def _validated_preday_index(index, numbers):
    if (type(index) is not dict or set(index) != {"method", "horses"}
            or index["method"] != PREDAY_INDEX_METHOD or type(index["horses"]) is not list
            or len(index["horses"]) != len(numbers)):
        return None
    horses = index["horses"]
    if any(type(e) is not dict or set(e) != {"number", "index"}
           or type(e["number"]) is not int or type(e["index"]) is not int
           or not 0 <= e["index"] <= 100 for e in horses):
        return None
    if [e["number"] for e in horses] != sorted(numbers):
        return None
    return {"method": PREDAY_INDEX_METHOD, "horses": horses}


def stored_preday_reference_configured(settings):
    """Coarse capability: never inspect values or expose variable names."""
    return (settings.get("KEIBA_RENDER_PRIVATE_ONLY") == "1"
            and settings.get("KEIBA_RENDER_PREVIEW_ONLY") != "1"
            and any(isinstance(key, str) and re.fullmatch(
                PREDAY_STORED_REFERENCE_PREFIX + r"20[0-9]{6}", key)
                    for key in settings))


def _check_preday_window(expected_date, now, *, max_lead=2):
    try:
        selected = datetime.strptime(expected_date, "%Y-%m-%d").date()
        if (selected.isoformat() != expected_date
                or not isinstance(now, datetime) or now.tzinfo is None
                or now.utcoffset() is None
                or (selected - now.astimezone(ZoneInfo("Asia/Tokyo")).date()).days not in range(max_lead + 1)):
            raise ValueError()
    except (ValueError, TypeError) as exc:
        raise BridgeUnavailable("Invalid preday calendar date") from None
    return selected


def _stored_preday_projection(settings, expected_date, *, now, reference):
    """Read only an exact-date, private, operator-delivered derived payload.

    It has no HTTP write endpoint. The caller's authenticated owner workflow
    may deliver the bounded JSON to a dedicated date-specific environment key
    after permissions are confirmed. Malformed, stale, or raw inputs never
    reach the client. Neither source proves JRA's final racecard or a score.
    """
    if not stored_preday_reference_configured(settings):
        return None
    selected = _check_preday_window(expected_date, now)
    key = PREDAY_STORED_REFERENCE_PREFIX + selected.strftime("%Y%m%d")
    if key not in settings:
        return None
    raw = settings[key]
    if type(raw) is not str:
        raise BridgeUnavailable("Invalid stored preday reference")
    try:
        if len(raw.encode("utf-8")) > 24000:
            raise ValueError()
        doc = json.loads(raw)
    except (ValueError, TypeError, UnicodeError):
        raise BridgeUnavailable("Invalid stored preday reference") from None
    checked = validate_preday_mark_reference(doc, expected_date, now=now)
    if reference:
        return {**checked, "deliveryMode": "private_mail_supplement"}
    basic = [{k: v for k, v in row.items() if k not in {"reference", "predayIndex"}}
             for row in doc["races"]]
    calendar = validate_preday_mail_calendar({
        "ok": True, "schema": PREDAY_CALENDAR_SCHEMA, "date": expected_date,
        "races": basic}, expected_date, now=now)
    return {**calendar, "deliveryMode": "private_mail_supplement"}


def _read_preday_projection(settings, expected_date, *, now, opener, reference):
    # Prefer authenticated GAS. The private delivery may also supply a
    # strictly wider, nonconflicting complete projection. A wholly separate
    # complete venue may also supplement GAS; never splice two editions of
    # the same venue together or replace newer valid GAS data.
    _check_preday_window(expected_date, now)
    remote_error = None
    try:
        remote = _fetch_preday_bridge(settings, expected_date, now=now,
                                      opener=opener, reference=reference)
    except BridgeUnavailable as exc:
        remote, remote_error = None, exc
    try:
        stored = _stored_preday_projection(settings, expected_date, now=now,
                                           reference=reference)
    except BridgeUnavailable:
        if remote_error is not None:
            raise remote_error from None
        if remote is not None:
            return remote
        raise
    if remote and remote["available"]:
        if stored and stored["available"]:
            by_coordinate = {(r["track"], r["race"]): r for r in stored["races"]}
            same_or_wider = all(
                (r["track"], r["race"]) in by_coordinate
                and all(r[k] == by_coordinate[(r["track"], r["race"])][k]
                        for k in ("time", "field", "receivedAt"))
                and (not reference or not r["referenceAvailable"]
                     or (by_coordinate[(r["track"], r["race"])]["referenceAvailable"]
                         and r["preview"] == by_coordinate[(r["track"], r["race"])]["preview"]))
                for r in remote["races"])
            wider = (stored["raceCount"] > remote["raceCount"]
                     or (reference and stored["referenceCount"] > remote["referenceCount"]))
            if same_or_wider and wider:
                # Retain authenticated GAS indices for the exact matching
                # edition when the private supplement covers more races.
                if reference:
                    live_indices = {(r["track"], r["race"]): r["predayIndex"]
                                    for r in remote["races"] if "predayIndex" in r}
                    return {**stored, "races": [
                        {**r, "predayIndex": live_indices[(r["track"], r["race"])]}
                        if (r["track"], r["race"]) in live_indices else r
                        for r in stored["races"]]}
                return stored
            # Both inputs have already passed the same date, timestamp,
            # track, field and mark validators. A separately delivered whole
            # venue can fill a missing meeting without mixing mail editions.
            remote_tracks = {r["track"] for r in remote["races"]}
            stored_tracks = {r["track"] for r in stored["races"]}
            if (remote_tracks.isdisjoint(stored_tracks)
                    and len(remote_tracks | stored_tracks) <= 3
                    and all({r["race"] for r in stored["races"] if r["track"] == track}
                            == set(range(1, 13)) for track in stored_tracks)):
                rows = sorted(remote["races"] + stored["races"],
                              key=lambda r: (TRACKS.index(r["track"]), r["race"]))
                combined = {**remote, "races": rows, "raceCount": len(rows),
                            "venueCount": len(remote_tracks | stored_tracks),
                            "deliveryMode": "private_mail_combined_venues"}
                if reference:
                    combined.update(referenceCount=sum(r["referenceAvailable"] for r in rows),
                                    previewCount=sum(r["preview"] is not None for r in rows))
                return combined
        return remote
    if stored is not None:
        return stored
    if remote_error is not None:
        raise remote_error from None
    return remote


def fetch_preday_mail_calendar(settings, expected_date, *, now, opener=urlopen):
    """One bounded private read, not a JRDB API query or prediction."""
    return _read_preday_projection(settings, expected_date, now=now, opener=opener,
                                   reference=False)


WAKUSOKU_SCHEMA = "arc-owner-wakusoku-mark-reference-v1"
WAKUSOKU_PREFIX = "KEIBA_OWNER_WAKUSOKU_REFERENCE_"
WAKUSOKU_BRIDGE_FLAG = "KEIBA_OWNER_WAKUSOKU_BRIDGE_ENABLED"


def wakusoku_reference_configured(settings):
    return (settings.get("KEIBA_RENDER_PRIVATE_ONLY") == "1"
            and settings.get("KEIBA_RENDER_PREVIEW_ONLY") != "1"
            and settings.get("GITHUB_ACTIONS") != "true"
            and ((settings.get(WAKUSOKU_BRIDGE_FLAG) == "1" and bridge_enabled(settings))
                 or any(isinstance(k, str) and re.fullmatch(WAKUSOKU_PREFIX + r"20\d{6}", k)
                        for k in settings)))


def validate_wakusoku_reference(feed, expected_date, *, now):
    """Only derived numbered candidates from a distinct 枠速 edition.
    Reuse the strict race/date/mark gate; do not label it 前情 or formal scoring.
    Partial special-race editions (e.g. Sunday G1) are legitimate.
    """
    _check_preday_window(expected_date, now)
    if (type(feed) is not dict or feed.get("schema") != WAKUSOKU_SCHEMA
            or not isinstance(feed.get("races"), list) or len(feed["races"]) > 36):
        raise BridgeUnavailable("Invalid frame bulletin")
    translated = {**feed, "schema": PREDAY_REFERENCE_SCHEMA, "races": []}
    for row in feed["races"]:
        if type(row) is not dict or "reference" not in row or "predayIndex" in row:
            raise BridgeUnavailable("Invalid frame bulletin row")
        ref = row["reference"]
        if ref is not None:
            if (type(ref) is not dict
                    or ref.get("sourceKind") != "jrdb-wakusoku-mark-derived-candidates"):
                raise BridgeUnavailable("Invalid frame bulletin source")
            ref = {**ref, "sourceKind": "jrdb-preday-mark-derived-candidates"}
        translated["races"].append({**row, "reference": ref})
    report = validate_preday_mark_reference(translated, expected_date, now=now)
    return {**report, "sourceKind": "owner-private-numbered-mark-reference",
            "races": [{**r, "sourceStage": "wakusoku"} for r in report["races"]]}


def _read_wakusoku_projection(settings, day, *, now, opener):
    if not wakusoku_reference_configured(settings):
        return None
    selected = _check_preday_window(day, now)
    key = WAKUSOKU_PREFIX + selected.strftime("%Y%m%d")
    stored = None
    if key in settings:
        try:
            raw = settings[key]
            if type(raw) is not str or len(raw.encode("utf-8")) > 24000:
                raise ValueError()
            stored = validate_wakusoku_reference(json.loads(raw), day, now=now)
        except (BridgeUnavailable, ValueError, TypeError, UnicodeError):
            pass
    if settings.get(WAKUSOKU_BRIDGE_FLAG) == "1" and bridge_enabled(settings):
        try:
            req = Request(settings[BRIDGE_URL], data=json.dumps({
                "action": "wakusoku_reference", "token": settings[BRIDGE_TOKEN],
                "date": day}).encode("utf-8"),
                headers={"Content-Type": "text/plain; charset=utf-8", "Accept": "application/json"},
                method="POST")
            with opener(req, timeout=5) as response:
                raw = response.read(24001)
            if len(raw) > 24000:
                raise ValueError()
            remote = validate_wakusoku_reference(json.loads(raw.decode("utf-8")), day, now=now)
            if remote["available"]:
                # Preserve a separately received partial venue edition only
                # when the live bulletin does not cover that venue.
                if stored:
                    tracks = {r["track"] for r in remote["races"]}
                    extra = [r for r in stored["races"] if r["track"] not in tracks]
                    if extra and len(tracks | {r["track"] for r in extra}) <= 3:
                        rows = sorted(remote["races"] + extra,
                                      key=lambda r: (TRACKS.index(r["track"]), r["race"]))
                        return _combined_numbered_report(remote, rows)
                return remote
            if stored is None:
                return remote
        except (BridgeUnavailable, HTTPError, URLError, OSError, ValueError, TypeError, UnicodeError):
            if stored is None:
                raise BridgeUnavailable("Frame bulletin unavailable") from None
    return stored


def _combined_numbered_report(base, rows):
    return {**base, "sourceKind": "owner-private-numbered-mark-reference",
            "races": rows, "raceCount": len(rows), "available": bool(rows),
            "venueCount": len({r["track"] for r in rows}),
            "referenceCount": sum(r["referenceAvailable"] for r in rows),
            "previewCount": sum(r["preview"] is not None for r in rows)}


PREDAY_INDEX_PREFIX = "KEIBA_OWNER_PREDAY_INDEX_"
PREDAY_INDEX_SCHEMA = "arc-owner-preday-percentile-index-v1"
PREDAY_INDEX_METHOD = "preday-rating-midrank-percentile-v1"


def _attach_preday_index(settings, expected_date, report):
    """Optional private, date-bound percentile projection, not a formal score.

    A new edition, candidate mismatch, earlier stage or expired forecast
    must never inherit a stale index. No raw provider ratings or odds.
    Invalid optional data leaves the verified numbered report untouched.
    """
    if (not report or report.get("date") != expected_date
            or settings.get("KEIBA_RENDER_PRIVATE_ONLY") != "1"
            or settings.get("KEIBA_RENDER_PREVIEW_ONLY") == "1"):
        return report
    raw = settings.get(PREDAY_INDEX_PREFIX + expected_date.replace("-", ""))
    if type(raw) is not str:
        return report
    try:
        if len(raw.encode("utf-8")) > 24000:
            return report
        doc = json.loads(raw)
        if (type(doc) is not dict or set(doc) != {"schema", "method", "date", "races"}
                or doc["schema"] != PREDAY_INDEX_SCHEMA
                or doc["method"] != PREDAY_INDEX_METHOD or doc["date"] != expected_date
                or type(doc["races"]) is not list or len(doc["races"]) > 36):
            return report
        indexed = {}
        for row in doc["races"]:
            if (type(row) is not dict or set(row) != {
                    "track", "race", "time", "field", "receivedAt", "indices"}
                    or row["track"] not in TRACKS or type(row["race"]) is not int
                    or not 1 <= row["race"] <= 12 or type(row["field"]) is not int
                    or not 2 <= row["field"] <= 18 or type(row["indices"]) is not list
                    or not 1 <= len(row["indices"]) <= row["field"]):
                return report
            coord = (row["track"], row["race"])
            if coord in indexed:
                return report
            numbers = []
            for entry in row["indices"]:
                if (type(entry) is not dict or set(entry) != {"number", "index"}
                        or type(entry["number"]) is not int
                        or not 1 <= entry["number"] <= row["field"]
                        or type(entry["index"]) is not int or not 0 <= entry["index"] <= 100):
                    return report
                numbers.append(entry["number"])
            if numbers != sorted(set(numbers)):
                return report
            indexed[coord] = row
        rows = []
        for row in report["races"]:
            entry = indexed.get((row["track"], row["race"]))
            if (entry and "predayIndex" not in row and row.get("preview")
                    and row.get("sourceStage") != "wakusoku"
                    and all(row[k] == entry[k] for k in ("time", "field", "receivedAt"))
                    and sorted(row["preview"]["third"]) ==
                        [e["number"] for e in entry["indices"]]):
                row = {**row, "predayIndex": {"method": PREDAY_INDEX_METHOD,
                                              "horses": entry["indices"]}}
            rows.append(row)
        return {**report, "races": rows}
    except (ValueError, TypeError, UnicodeError, RecursionError):
        return report


def fetch_preday_mark_reference(settings, expected_date, *, now, opener=urlopen):
    report = _fetch_numbered_mark_reference(settings, expected_date, now=now, opener=opener)
    return _attach_preday_index(settings, expected_date, report)


def _fetch_numbered_mark_reference(settings, expected_date, *, now, opener=urlopen):
    """Prefer actual 前情; use distinct 枠速 only for missing race candidates."""
    preday_error = None
    try:
        preday = _read_preday_projection(settings, expected_date, now=now,
                                        opener=opener, reference=True)
    except BridgeUnavailable as exc:
        preday, preday_error = None, exc
    try:
        waku = _read_wakusoku_projection(settings, expected_date, now=now, opener=opener)
    except BridgeUnavailable:
        if preday is None:
            raise preday_error or BridgeUnavailable("Numbered reference unavailable")
        return preday
    if waku and waku["available"]:
        if not preday or not preday["available"]:
            return waku
        # Never replace a valid later-stage reference, even if already off.
        # An absent reference can inherit only an identical numbered race's
        # earlier bulletin; conflicting time/headcount remains unfilled.
        rows = {(r["track"], r["race"]): r for r in preday["races"]}
        tracks = {r["track"] for r in rows.values()}
        for r in waku["races"]:
            coord = (r["track"], r["race"])
            old = rows.get(coord)
            if old is None:
                if r["track"] not in tracks and len(tracks) >= 3:
                    continue
                tracks.add(r["track"])
                rows[coord] = r
            elif (not old["referenceAvailable"] and r["referenceAvailable"]
                  and old["time"] == r["time"] and old["field"] == r["field"]):
                rows[coord] = r
        ordered = sorted(rows.values(), key=lambda r: (TRACKS.index(r["track"]), r["race"]))
        if any(r.get("sourceStage") == "wakusoku" for r in ordered):
            return _combined_numbered_report(preday, ordered)
        return preday
    if preday is not None:
        return preday
    if preday_error is not None:
        raise preday_error
    return waku


def _fetch_preday_bridge(settings, expected_date, *, now, opener, reference):
    if not bridge_enabled(settings):
        return None
    _check_preday_window(expected_date, now)
    request = Request(
        settings[BRIDGE_URL],
        data=json.dumps({"action": "preday_mark_reference" if reference else "preday_calendar",
                         "token": settings[BRIDGE_TOKEN],
                         "date": expected_date}).encode("utf-8"),
        headers={"Content-Type": "text/plain; charset=utf-8", "Accept": "application/json"},
        method="POST",
    )
    try:
        limit = 24000 if reference else 12000
        with opener(request, timeout=5) as response:
            raw = response.read(limit + 1)
        if len(raw) > limit:
            raise BridgeUnavailable("Remote preday payload too large")
        validator = validate_preday_mark_reference if reference else validate_preday_mail_calendar
        return validator(json.loads(raw.decode("utf-8")), expected_date, now=now)
    except (HTTPError, URLError, TimeoutError, OSError, UnicodeError, json.JSONDecodeError):
        raise BridgeUnavailable("Remote preday source unavailable") from None


# Separate preparation-only projection; never treat 想確 as 前情 or horse numbers.
SOKAKU_CALENDAR_SCHEMA = "arc-owner-sokaku-calendar-v1"
SOKAKU_STORED_PREFIX = "KEIBA_OWNER_SOKAKU_CALENDAR_"


def validate_sokaku_calendar(feed, expected_date, *, now):
    if (type(feed) is not dict or set(feed) != {"ok", "schema", "date", "races"}
            or feed.get("ok") is not True or feed.get("schema") != SOKAKU_CALENDAR_SCHEMA
            or not isinstance(feed.get("races"), list) or len(feed["races"]) > 36):
        raise BridgeUnavailable("Invalid sokaku calendar")
    basic, course = [], {}
    for row in feed["races"]:
        if (type(row) is not dict or set(row) != {
                "track", "race", "time", "field", "receivedAt", "surface", "distance"}
                or row["surface"] not in ("芝", "ダ", "障害")
                or type(row["distance"]) is not int or not 800 <= row["distance"] <= 5000):
            raise BridgeUnavailable("Invalid sokaku course")
        basic.append({k: v for k, v in row.items() if k not in ("surface", "distance")})
        # Coordinates are validated before they are used as dictionary keys.
    checked = validate_preday_mail_calendar(
        {"ok": True, "schema": PREDAY_CALENDAR_SCHEMA,
         "date": feed["date"], "races": basic}, expected_date, now=now, lead_days=(1, 2, 3))
    for row in feed["races"]:
        course[(row["track"], row["race"])] = (row["surface"], row["distance"])
    # A complete edition only; truncated/equal-date conflicting editions must
    # never look like a full schedule or change a confirmed preday record.
    for track in {r["track"] for r in checked["races"]}:
        if {r["race"] for r in checked["races"] if r["track"] == track} != set(range(1, 13)):
            raise BridgeUnavailable("Incomplete sokaku meeting")
    rows = [{**r, "surface": course[(r["track"], r["race"])][0],
             "distance": course[(r["track"], r["race"])][1]} for r in checked["races"]]
    return {**checked, "schema": SOKAKU_CALENDAR_SCHEMA,
            "sourceKind": "owner-private-sokaku-calendar", "races": rows,
            "preparationOnly": True, "actualPurchase": False, "existingReceiptsChanged": False}


def sokaku_calendar_configured(settings):
    return (settings.get("KEIBA_RENDER_PRIVATE_ONLY") == "1"
            and settings.get("KEIBA_RENDER_PREVIEW_ONLY") != "1"
            and (bridge_enabled(settings) or any(isinstance(key, str) and re.fullmatch(
                SOKAKU_STORED_PREFIX + r"20[0-9]{6}", key) for key in settings)))


def fetch_sokaku_calendar(settings, expected_date, *, now, opener=urlopen):
    """Private, bounded, read-only schedule; no paid API or scoring."""
    selected = _check_preday_window(expected_date, now, max_lead=3)
    if not sokaku_calendar_configured(settings):
        return None
    stored, remote, remote_error = None, None, None
    key = SOKAKU_STORED_PREFIX + selected.strftime("%Y%m%d")
    if key in settings:
        try:
            raw = settings[key]
            if not isinstance(raw, str) or len(raw.encode("utf-8")) > 16000:
                raise ValueError()
            stored = validate_sokaku_calendar(json.loads(raw), expected_date, now=now)
        except (BridgeUnavailable, ValueError, TypeError, UnicodeError):
            # An invalid fallback may not poison a valid remote result.
            stored = None
    if bridge_enabled(settings):
        request = Request(settings[BRIDGE_URL], data=json.dumps({
            "action": "sokaku_calendar", "token": settings[BRIDGE_TOKEN],
            "date": expected_date}).encode("utf-8"),
            headers={"Content-Type": "text/plain; charset=utf-8", "Accept": "application/json"},
            method="POST")
        try:
            with opener(request, timeout=5) as response:
                raw = response.read(16001)
            if len(raw) > 16000:
                raise BridgeUnavailable("Oversized sokaku calendar")
            remote = validate_sokaku_calendar(json.loads(raw.decode("utf-8")), expected_date, now=now)
        except (BridgeUnavailable, HTTPError, URLError, OSError, ValueError, TypeError, UnicodeError):
            remote_error = True
    if remote and remote["available"]:
        # Prefer newer live GAS editions for overlapping venues.
        if stored and stored["available"]:
            tracks = {r["track"] for r in remote["races"]}
            extra = [r for r in stored["races"] if r["track"] not in tracks]
            if extra and len(tracks | {r["track"] for r in extra}) <= 3:
                rows = sorted(remote["races"] + extra,
                              key=lambda r: (TRACKS.index(r["track"]), r["race"]))
                return {**remote, "races": rows, "raceCount": len(rows),
                        "venueCount": len({r["track"] for r in rows})}
        return remote
    if stored is not None and stored["available"]:
        return {**stored, "deliveryMode": "private_mail_supplement"}
    if remote is not None:
        return remote
    if remote_error or key in settings:
        raise BridgeUnavailable("Sokaku calendar unavailable")
    return None
