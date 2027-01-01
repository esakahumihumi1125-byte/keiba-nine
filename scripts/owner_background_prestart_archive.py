"""One bounded owner-service background archive job.

Uses only existing private owner-authored forecasts and the already
configured first-write archive. No provider API, purchase, new storage,
public data publication, or official result/schedule claim.
A sleeping or stopped web service cannot run this job.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import logging
from threading import Event, Thread

from owner_forecast_delivery import (
    ENV_KEY, OwnerForecastError, decode_forecast, decode_plain_owner_snapshot,
)
from owner_prestart_receipt import issue_preview_receipts, verify_preview_receipts, ReceiptError
from owner_receipt_archive import (
    ArchiveUnavailable, ArchiveAuthorizationRequired, archive_enabled,
    archive_setup_status, archive_signing_secret, read_day, save_first_and_read,
)
from keiba_100yen_review import ReviewInputError

JST = timezone(timedelta(hours=9))
FLAG = "KEIBA_OWNER_BACKGROUND_ARCHIVE_ENABLED"
RETRY_SECONDS = 300
FUTURE_CHECK_SECONDS = 1800
MAX_FAILURES = 4


@dataclass(frozen=True)
class Outcome:
    status: str
    eligible: int = 0
    submitted: int = 0
    confirmed: int = 0


def _clock():
    return datetime.now(JST)


def _local_time(clock):
    now = clock()
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Server timezone required")
    return now.astimezone(JST)


def permitted(settings):
    return (settings.get("RENDER") == "true"
            and settings.get("RENDER_SERVICE_TYPE") == "web"
            and settings.get("KEIBA_RENDER_PRIVATE_ONLY") == "1"
            and settings.get("KEIBA_RENDER_PREVIEW_ONLY") != "1"
            and settings.get("KEIBA_ALLOW_LOCAL_HTTP") != "1"
            and settings.get("GITHUB_ACTIONS") != "true"
            and settings.get(FLAG, "1") == "1")


def _verified_coordinates(receipts, secret, day):
    checked = verify_preview_receipts(receipts, secret, day)
    if len(checked) != len(receipts):
        raise ReceiptError("Archive verification count mismatch")
    return {(r["snapshot"]["track"], r["snapshot"]["race"]) for r in receipts}


def _coordinate(receipt):
    return receipt["snapshot"]["track"], receipt["snapshot"]["race"]


def run_once(settings, *, clock=_clock, stop=None):
    """State machine with a fresh server clock after storage I/O.

    All network operations are limited to the authorized receipt archive.
    The storage adapter validates signatures and enforces its own cutoff.
    """
    if not permitted(settings):
        return Outcome("disabled")
    if not archive_enabled(settings):
        return Outcome("archive_disabled")
    if archive_setup_status(settings)["requiresOwnerSetup"]:
        return Outcome("archive_unconfigured")
    plain, packed = settings.get("KEIBA_OWNER_FORECAST_JSON", ""), settings.get(ENV_KEY, "")
    if not plain and not packed:
        return Outcome("no_forecast")
    try:
        forecast = decode_plain_owner_snapshot(plain) if plain else decode_forecast(packed)
        day = forecast["date"]
        selected = datetime.strptime(day, "%Y-%m-%d").date()
        now = _local_time(clock)
        lead = (selected - now.date()).days
        if lead > 2:
            return Outcome("waiting")
        if lead < 0:
            return Outcome("past_day")
        secret = archive_signing_secret(settings)
        candidates = issue_preview_receipts(forecast, secret, day, now=now)["receipts"]
        if not candidates:
            return Outcome("no_eligible")
        if stop is not None and stop.is_set():
            return Outcome("stopped")
        # Verify historical first records before deciding what is missing.
        previous = read_day(settings, secret, day)
        found = _verified_coordinates(previous, secret, day)
        if all(_coordinate(p) in found for p in candidates):
            return Outcome("confirmed", len(candidates), 0, len(found))
        if stop is not None and stop.is_set():
            return Outcome("stopped")
        fresh = _local_time(clock)
        if fresh < now:
            return Outcome("invalid_clock")
        # Storage may have been slow: never submit previously signed races
        # whose unverified editorial off time has now passed.
        live = issue_preview_receipts(forecast, secret, day, now=fresh)["receipts"]
        pending = [p for p in live if _coordinate(p) not in found]
        if not pending:
            return Outcome("confirmed", len(live), 0, len(found))
        if stop is not None and stop.is_set():
            return Outcome("stopped")
        saved = save_first_and_read(settings, secret, day, pending)
        final = _verified_coordinates(saved, secret, day)
        if not (found | {_coordinate(p) for p in pending}).issubset(final):
            raise ArchiveUnavailable("Archive confirmation incomplete")
        # Every previously read first record must remain unchanged, including
        # its exact signature; storage uses INSERT/first-write semantics.
        existing = {_coordinate(r): r for r in saved}
        if any(existing[_coordinate(r)] != r for r in previous):
            raise ArchiveUnavailable("Historical first record mismatch")
        return Outcome("confirmed", len(live), len(pending), len(final))
    except ArchiveAuthorizationRequired:
        return Outcome("archive_authorization_required")
    except ArchiveUnavailable:
        return Outcome("retry")
    except (OwnerForecastError, ReceiptError, ReviewInputError,
            ValueError, TypeError, KeyError, OverflowError):
        return Outcome("invalid")


def run_loop(settings, stop, *, step=run_once):
    failures = 0
    last = None
    while not stop.is_set():
        try:
            result = step(settings, stop=stop)
        except Exception:
            # Optional background work must not crash the web worker or
            # expose credentials, source rows, date, race IDs or exceptions.
            result = Outcome("retry")
        if result != last:
            logging.warning("ARC_OWNER_BACKGROUND_ARCHIVE status=%s eligible=%s submitted=%s confirmed=%s",
                            result.status, result.eligible, result.submitted, result.confirmed)
            last = result
        if result.status == "waiting":
            if stop.wait(FUTURE_CHECK_SECONDS):
                return
        elif result.status == "retry":
            failures += 1
            if failures >= MAX_FAILURES or stop.wait(RETRY_SECONDS):
                return
        else:
            return


def start_background_archive(settings):
    """Called only after the existing private Gunicorn worker initializes."""
    if not permitted(settings):
        return None
    stop = Event()
    thread = Thread(target=run_loop, args=(settings, stop),
                    name="owner-prestart-archive", daemon=True)
    thread.start()
    return stop, thread


def stop_background_archive(handle):
    if handle is not None:
        stop, thread = handle
        stop.set()
        thread.join(timeout=0.5)
