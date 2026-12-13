"""Opt-in, separate durable archive for signed research-79 receipts.

Only already-issued server snapshots are accepted. No raw licensed provider
rows, result data, purchases, or changes to legacy archives. The database
clock must precede scheduled off and the first inserted receipt wins.
Provision migration separately; default OFF, no DB access at startup.
"""
import json
from datetime import datetime, timezone

from owner_receipt_archive import (
    ArchiveUnavailable, ArchiveAuthorizationRequired,
    archive_config, archive_signing_secret, _connect, _stored_payload,
)
from owner_research6_draft_receipts import (
    verify_research6_draft_receipts,
)
from owner_rebound_receipts import _day, _timestamp
from owner_google_receipt_archive import (
    GoogleArchiveDeadlinePassed, google_archive_enabled, save_google_first, read_google_day,
    GoogleArchiveAuthorizationRequired,
)

FLAG = "KEIBA_OWNER_RESEARCH79_ARCHIVE_ENABLED"
INSERT = """
INSERT INTO owner_research79_receipts
 (race_day, track, race_no, receipt_json)
SELECT %s, %s, %s, CAST(%s AS jsonb)
WHERE clock_timestamp() < CAST(%s AS timestamptz)
AND clock_timestamp() >= CAST(%s AS timestamptz)
ON CONFLICT (race_day, track, race_no) DO NOTHING
"""
SELECT = """
SELECT track, race_no, receipt_json FROM owner_research79_receipts
WHERE race_day = %s ORDER BY track, race_no
"""


def research79_archive_enabled(settings):
    return settings.get(FLAG) == "1" or google_archive_enabled(settings)


def _configuration(settings):
    if not research79_archive_enabled(settings):
        raise ArchiveUnavailable("Research archive disabled")
    return (None if google_archive_enabled(settings)
            and settings.get(FLAG) != "1" else archive_config(settings)), \
        archive_signing_secret(settings)


def _read(cursor, day, secret):
    cursor.execute(SELECT, (day,))
    rows = cursor.fetchall()
    if not isinstance(rows, list) or len(rows) > 36:
        raise ArchiveUnavailable("Invalid research archive row count")
    receipts = []
    for row in rows:
        if not isinstance(row, (tuple, list)) or len(row) != 3:
            raise ArchiveUnavailable("Invalid research archive row")
        track, race, raw = row
        receipt = _stored_payload(raw)
        p = receipt["snapshot"]
        if not isinstance(p, dict) or (p.get("track"), p.get("race")) != (track, race):
            raise ArchiveUnavailable("Research archive identity mismatch")
        receipts.append(receipt)
    verify_research6_draft_receipts(receipts, secret, day)
    return receipts


def save_research79_first(settings, day, receipts, *, connect=None):
    """Archive a server-issued batch signed with the independent archive key.

    Never import password-signed legacy client records here. A new table and
    stable signature key keep those records and older receipt types separate.
    """
    try:
        day = _day(day)
        dsn, secret = _configuration(settings)
        snapshots = verify_research6_draft_receipts(receipts, secret, day)
        if dsn is None:
            if not receipts:
                return read_research79_day(settings, day)
            try:
                saved = save_google_first(settings, "research79", day, receipts)
            except GoogleArchiveDeadlinePassed:
                # Apps Script rejected the entire batch before committing.
                # Retry once with the original signatures of unstarted races.
                stamp = datetime.now(timezone.utc)
                remaining = [(receipt, snapshot) for receipt, snapshot in zip(receipts, snapshots)
                             if _timestamp(snapshot["scheduledOffAt"]) > stamp]
                if len(remaining) == len(receipts):
                    raise
                if not remaining:
                    return read_research79_day(settings, day)
                snapshots = [snapshot for _, snapshot in remaining]
                saved = save_google_first(
                    settings, "research79", day, [receipt for receipt, _ in remaining])
            verified = verify_research6_draft_receipts(saved, secret, day)
            requested = {(p["track"], p["race"]) for p in snapshots}
            archived = {(p["track"], p["race"]) for p in verified}
            if not requested.issubset(archived):
                raise ArchiveUnavailable("Research archive incomplete")
            return saved
        connector = connect or _connect
        with connector(dsn) as conn:
            with conn.cursor() as cursor:
                for row, p in zip(receipts, snapshots):
                    cursor.execute(INSERT, (day, p["track"], p["race"],
                        json.dumps(row, ensure_ascii=False, separators=(",", ":")),
                        p["scheduledOffAt"], p["capturedAt"]))
                saved = _read(cursor, day, secret)
                requested = {(p["track"], p["race"]) for p in snapshots}
                archived = {(r["snapshot"]["track"], r["snapshot"]["race"]) for r in saved}
                if not requested.issubset(archived):
                    raise ArchiveUnavailable("Research archive incomplete")
                return saved
    except GoogleArchiveAuthorizationRequired:
        raise ArchiveAuthorizationRequired("Sheets permission required") from None
    except ArchiveAuthorizationRequired:
        raise
    except Exception:
        raise ArchiveUnavailable("Research archive unavailable") from None


def read_research79_day(settings, day, *, connect=None):
    """Read-only verified archive lookup; never fallback to a newer draft."""
    try:
        day = _day(day)
        dsn, secret = _configuration(settings)
        if dsn is None:
            saved = read_google_day(settings, "research79", day)
            verify_research6_draft_receipts(saved, secret, day)
            return saved
        connector = connect or _connect
        with connector(dsn) as conn:
            with conn.cursor() as cursor:
                return _read(cursor, day, secret)
    except GoogleArchiveAuthorizationRequired:
        raise ArchiveAuthorizationRequired("Sheets permission required") from None
    except Exception:
        raise ArchiveUnavailable("Research archive unavailable") from None
