"""Opt-in, owner-only durable archive for signed prestart research receipts.

Feature flags are OFF by default. Storage can use separately provisioned private
Postgres or the owner's authenticated Google Sheets Apps Script bridge.
No paid JRDB rows, purchase history or official JRA result claims are stored.
The earliest inserted receipt wins; a retry cannot replace historical picks.
"""
import json
from urllib.parse import urlsplit

from owner_prestart_receipt import (
    _selected_day, verify_preview_receipts, ReceiptError,
)
from owner_google_receipt_archive import (
    FLAG as GOOGLE_FLAG, google_archive_enabled, google_archive_missing_keys,
    save_google_first, read_google_day,
    GoogleArchiveUnavailable, GoogleArchiveDeadlinePassed,
    GoogleArchiveAuthorizationRequired,
)

FLAG = "KEIBA_OWNER_RECEIPT_ARCHIVE_ENABLED"
DSN_KEY = "KEIBA_OWNER_RECEIPT_ARCHIVE_DATABASE_URL"
SIGNING_KEY = "KEIBA_OWNER_RECEIPT_SIGNING_SECRET"
MAX_DAY = 36

INSERT = """
INSERT INTO owner_prestart_receipts
 (race_day, track, race_no, receipt_json)
SELECT %s, %s, %s, CAST(%s AS jsonb)
WHERE clock_timestamp() < CAST(%s AS timestamptz)
ON CONFLICT (race_day, track, race_no) DO NOTHING
"""
SELECT = """
SELECT receipt_json FROM owner_prestart_receipts
WHERE race_day = %s ORDER BY track, race_no
"""


class ArchiveUnavailable(RuntimeError):
    pass


class ArchiveDeadlinePassed(ArchiveUnavailable):
    """The storage clock rejected an expired batch before writing."""


class ArchiveAuthorizationRequired(ArchiveUnavailable):
    """The configured owner storage requires Sheets authorization."""


def archive_enabled(settings):
    return settings.get(FLAG) == "1" or google_archive_enabled(settings)


def archive_setup_status(settings):
    """Return secret-free diagnostics for the authenticated owner UI."""
    google_missing = google_archive_missing_keys(settings)
    secret = settings.get(SIGNING_KEY)
    if (not isinstance(secret, str) or len(secret) < 48 or len(secret) > 512
            or len(set(secret)) < 16):
        google_missing.append(SIGNING_KEY)

    if settings.get(FLAG) == "1":
        backend = "postgres"
        try:
            archive_config(settings)
            missing = []
        except ArchiveUnavailable:
            # Never disclose which component of a private DSN is invalid.
            missing = [DSN_KEY] + ([SIGNING_KEY]
                                  if SIGNING_KEY in google_missing else [])
    elif settings.get(GOOGLE_FLAG) == "1":
        backend, missing = "google_sheets", google_missing
    else:
        backend, missing = "none", google_missing
    return {
        "storageBackend": backend,
        "requiresOwnerSetup": bool(missing),
        "missingEnvironmentKeys": missing,
        "additionalPaidServiceRequired": False,
    }


def archive_signing_secret(settings):
    """Use an independent long-lived secret, never the owner's login password.

    Enabling persistence without it must fail closed. A changed login password
    must not invalidate the separately signed historical research receipts.
    """
    if not archive_enabled(settings):
        raise ArchiveUnavailable("Archive is disabled")
    value = settings.get(SIGNING_KEY)
    if (not isinstance(value, str) or len(value) < 48
            or len(value) > 512 or len(set(value)) < 16):
        raise ArchiveUnavailable("Independent archive signing key missing")
    return value


def archive_config(settings):
    """Configuration validation without ever logging connection details."""
    if settings.get(FLAG) != "1":
        raise ArchiveUnavailable("Archive is not enabled")
    if settings.get("KEIBA_RENDER_PRIVATE_ONLY") != "1" or settings.get(
            "KEIBA_RENDER_PREVIEW_ONLY") == "1":
        raise ArchiveUnavailable("Private service required")
    if settings.get("GITHUB_ACTIONS") == "true":
        raise ArchiveUnavailable("CI must not contact archive")
    archive_signing_secret(settings)
    dsn = settings.get(DSN_KEY)
    if not isinstance(dsn, str) or not 30 <= len(dsn) <= 4096:
        raise ArchiveUnavailable("Persistent Postgres not configured")
    try:
        parsed = urlsplit(dsn)
        if (parsed.scheme not in ("postgres", "postgresql")
                or not parsed.hostname or not parsed.path.strip("/")
                or not parsed.username or not parsed.password or parsed.fragment):
            raise ArchiveUnavailable("Invalid archive connection settings")
    except (ValueError, AttributeError):
        raise ArchiveUnavailable("Invalid archive connection settings") from None
    return dsn


def _connect(dsn):
    # Imported only when feature is explicitly enabled; no production DB is
    # opened by application startup, preview, CI or anonymous browsing.
    import psycopg
    return psycopg.connect(dsn, sslmode="require", connect_timeout=5)


def _stored_payload(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (TypeError, ValueError):
            raise ArchiveUnavailable("Invalid stored record") from None
    if (not isinstance(value, dict)
            or set(value) != {"snapshot", "signature"}):
        raise ArchiveUnavailable("Invalid stored record")
    return value


def _read_rows(cursor, day, password):
    cursor.execute(SELECT, (day,))
    rows = cursor.fetchall()
    if not isinstance(rows, list) or len(rows) > MAX_DAY:
        raise ArchiveUnavailable("Invalid archive row count")
    receipts = []
    for record in rows:
        if not isinstance(record, (tuple, list)) or len(record) != 1:
            raise ArchiveUnavailable("Invalid archive row")
        receipts.append(_stored_payload(record[0]))
    # Validates signatures, dates, uniqueness, timestamp ordering and tickets.
    try:
        verify_preview_receipts(receipts, password, day)
    except ReceiptError:
        raise ArchiveUnavailable("Archived signatures cannot be validated") from None
    return receipts


def save_first_and_read(settings, password, day, new_receipts, connect=None):
    """Insert each race at most once and return verified original receipts.

    Any storage failure aborts the request: never fallback to a new client
    receipt pretending it was archived.
    """
    _selected_day(day)
    try:
        verify_preview_receipts(new_receipts, password, day)
        if google_archive_enabled(settings) and settings.get(FLAG) != "1":
            if not new_receipts:
                return read_day(settings, password, day)
            saved = save_google_first(settings, "prestart", day, new_receipts)
            verify_preview_receipts(saved, password, day)
            requested = {(p["snapshot"]["track"], p["snapshot"]["race"])
                         for p in new_receipts}
            archived = {(p["snapshot"]["track"], p["snapshot"]["race"])
                        for p in saved}
            if not requested.issubset(archived):
                raise ArchiveUnavailable("Receipt archive is incomplete")
            return saved
        dsn = archive_config(settings)
        connector = connect or _connect
        with connector(dsn) as conn:
            with conn.cursor() as cursor:
                for receipt in new_receipts:
                    snapshot = receipt["snapshot"]
                    cursor.execute(
                        INSERT,
                        (day, snapshot["track"], snapshot["race"],
                         json.dumps(receipt, ensure_ascii=False, separators=(",", ":")),
                         snapshot["scheduledOffAt"]))
                saved = _read_rows(cursor, day, password)
                # A missing submitted race must never be called saved.
                requested = {(p["snapshot"]["track"], p["snapshot"]["race"])
                             for p in new_receipts}
                archived = {(p["snapshot"]["track"], p["snapshot"]["race"])
                            for p in saved}
                if not requested.issubset(archived):
                    raise ArchiveUnavailable("Receipt archive is incomplete")
                return saved
    except GoogleArchiveDeadlinePassed:
        raise ArchiveDeadlinePassed("Archive batch expired") from None
    except GoogleArchiveAuthorizationRequired:
        raise ArchiveAuthorizationRequired("Sheets permission required") from None
    except ArchiveAuthorizationRequired:
        raise
    except (ArchiveUnavailable, ReceiptError, GoogleArchiveUnavailable):
        raise ArchiveUnavailable("Cannot safely archive receipts") from None
    except Exception:
        # Do not log DSN, provider rows, SQL parameters or exception strings.
        raise ArchiveUnavailable("Receipt archive unavailable") from None


def read_day(settings, password, day, connect=None):
    """Retrieve previously saved signed records; never modifies the database."""
    _selected_day(day)
    try:
        if google_archive_enabled(settings) and settings.get(FLAG) != "1":
            saved = read_google_day(settings, "prestart", day)
            verify_preview_receipts(saved, password, day)
            return saved
        dsn = archive_config(settings)
        connector = connect or _connect
        with connector(dsn) as conn:
            with conn.cursor() as cursor:
                return _read_rows(cursor, day, password)
    except GoogleArchiveAuthorizationRequired:
        raise ArchiveAuthorizationRequired("Sheets permission required") from None
    except GoogleArchiveUnavailable:
        raise ArchiveUnavailable("Receipt archive unavailable") from None
    except ArchiveUnavailable:
        raise
    except Exception:
        raise ArchiveUnavailable("Receipt archive unavailable") from None
