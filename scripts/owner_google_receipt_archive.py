"""Free owner-private Google Sheets transport for immutable signed receipts.

The Apps Script web app owns the spreadsheet and accepts only authenticated,
pre-start, first-write-wins rows.  This adapter never treats Sheets as trusted:
every returned receipt is verified again by the existing server-side signature
and timestamp validators before it is exposed or graded.
"""
import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


FLAG = "KEIBA_OWNER_GOOGLE_ARCHIVE_ENABLED"
URL_KEY = "KEIBA_OWNER_GOOGLE_ARCHIVE_URL"
TOKEN_KEY = "KEIBA_OWNER_GOOGLE_ARCHIVE_TOKEN"
_URL = re.compile(r"https://script\.google\.com/macros/s/[A-Za-z0-9_-]{20,}/exec")
_TOKEN = re.compile(r"[A-Za-z0-9_-]{32,256}")
_KINDS = {"prestart", "research79"}


class GoogleArchiveUnavailable(RuntimeError):
    pass


class GoogleArchiveDeadlinePassed(GoogleArchiveUnavailable):
    """The archive rejected an expired batch without adding any rows."""


class GoogleArchiveAuthorizationRequired(GoogleArchiveUnavailable):
    """The authenticated Apps Script needs access to Google Sheets."""


class _GoogleArchiveTimeout(GoogleArchiveUnavailable):
    """The request timed out, so a write may have already committed."""


def google_archive_enabled(settings):
    return (settings.get(FLAG) == "1"
            and settings.get("KEIBA_RENDER_PRIVATE_ONLY") == "1"
            and settings.get("KEIBA_RENDER_PREVIEW_ONLY") != "1"
            and settings.get("GITHUB_ACTIONS") != "true"
            and isinstance(settings.get(URL_KEY), str)
            and _URL.fullmatch(settings[URL_KEY]) is not None
            and isinstance(settings.get(TOKEN_KEY), str)
            and _TOKEN.fullmatch(settings[TOKEN_KEY]) is not None)


def google_archive_missing_keys(settings):
    """List invalid/missing setting names without returning secret values."""
    missing = []
    if settings.get(FLAG) != "1":
        missing.append(FLAG)
    url, token = settings.get(URL_KEY), settings.get(TOKEN_KEY)
    if not isinstance(url, str) or _URL.fullmatch(url) is None:
        missing.append(URL_KEY)
    if not isinstance(token, str) or _TOKEN.fullmatch(token) is None:
        missing.append(TOKEN_KEY)
    return missing


def _call(settings, action, kind, day, receipts=None, *, opener=urlopen):
    if not google_archive_enabled(settings) or kind not in _KINDS:
        raise GoogleArchiveUnavailable("Google archive is not configured")
    body = {"action": action, "token": settings[TOKEN_KEY],
            "kind": kind, "date": day}
    if receipts is not None:
        body["receipts"] = receipts
    raw_request = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
    if len(raw_request) > 250000:
        raise GoogleArchiveUnavailable("Google archive request is too large")
    request = Request(settings[URL_KEY], data=raw_request,
                      headers={"Content-Type": "text/plain; charset=utf-8",
                               "Accept": "application/json"}, method="POST")
    try:
        with opener(request, timeout=8) as response:
            raw = response.read(250001)
        if len(raw) > 250000:
            raise GoogleArchiveUnavailable("Google archive reply is too large")
        result = json.loads(raw.decode("utf-8"))
    except TimeoutError:
        raise _GoogleArchiveTimeout("Google archive request timed out") from None
    except URLError as exc:
        if not isinstance(exc, HTTPError) and isinstance(exc.reason, TimeoutError):
            raise _GoogleArchiveTimeout("Google archive request timed out") from None
        raise GoogleArchiveUnavailable("Google archive unavailable") from None
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise GoogleArchiveUnavailable("Google archive unavailable") from None
    if (not isinstance(result, dict)
            or result.get("schema") != "arc-race-google-archive-v1"
            or result.get("kind") != kind or result.get("date") != day):
        raise GoogleArchiveUnavailable("Google archive rejected the request")
    if (action == "archive_write" and result.get("ok") is False
            and result.get("code") == "archive_deadline_passed"):
        raise GoogleArchiveDeadlinePassed("Archive batch expired")
    if (result.get("ok") is False
            and result.get("code") == "archive_sheets_authorization_required"):
        raise GoogleArchiveAuthorizationRequired("Sheets permission required")
    if (result.get("ok") is not True
            or not isinstance(result.get("receipts"), list)
            or len(result["receipts"]) > 36):
        raise GoogleArchiveUnavailable("Google archive rejected the request")
    return result["receipts"]


def save_google_first(settings, kind, day, receipts, *, opener=urlopen):
    if not isinstance(receipts, list) or not 1 <= len(receipts) <= 36:
        raise GoogleArchiveUnavailable("Invalid receipt batch")
    try:
        return _call(settings, "archive_write", kind, day, receipts, opener=opener)
    except _GoogleArchiveTimeout:
        # A response timeout does not tell us whether Apps Script wrote the
        # batch. Read once without resubmitting it. Archive callers verify
        # signatures and require every requested coordinate before success.
        return read_google_day(settings, kind, day, opener=opener)


def read_google_day(settings, kind, day, *, opener=urlopen):
    return _call(settings, "archive_read", kind, day, opener=opener)
