import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from owner_google_receipt_archive import (
    FLAG, URL_KEY, TOKEN_KEY, GoogleArchiveUnavailable, GoogleArchiveDeadlinePassed,
    GoogleArchiveAuthorizationRequired,
    google_archive_enabled, save_google_first, read_google_day,
)


URL = "https://script.google.com/macros/s/" + "A" * 40 + "/exec"
TOKEN = "token_" + "a" * 48
SETTINGS = {
    FLAG: "1", URL_KEY: URL, TOKEN_KEY: TOKEN,
    "KEIBA_RENDER_PRIVATE_ONLY": "1", "KEIBA_RENDER_PREVIEW_ONLY": "0",
}
DAY = "2026-12-12"
RECEIPT = {"snapshot": {"date": DAY, "track": "中山", "race": 1,
                        "capturedAt": "2026-12-12T00:00:00+00:00",
                        "scheduledOffAt": "2026-12-12T01:00:00+00:00"},
           "signature": "a" * 64}


class Reply:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, limit):
        return self.body[:limit]


def opener_for(receipts):
    def open_request(request, timeout):
        assert timeout == 8
        sent = json.loads(request.data)
        assert sent["token"] == TOKEN
        body = {"ok": True, "schema": "arc-race-google-archive-v1",
                "kind": sent["kind"], "date": sent["date"],
                "receipts": receipts}
        return Reply(json.dumps(body).encode())
    return open_request


class GoogleReceiptArchiveTests(unittest.TestCase):
    def test_configuration_is_private_and_exact(self):
        self.assertTrue(google_archive_enabled(SETTINGS))
        for changed in ({**SETTINGS, FLAG: "0"},
                        {**SETTINGS, URL_KEY: "https://example.com"},
                        {**SETTINGS, TOKEN_KEY: "short"},
                        {**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "0"},
                        {**SETTINGS, "GITHUB_ACTIONS": "true"}):
            self.assertFalse(google_archive_enabled(changed))

    def test_write_and_read_are_bounded_authenticated_round_trips(self):
        self.assertEqual(save_google_first(
            SETTINGS, "prestart", DAY, [RECEIPT], opener=opener_for([RECEIPT])),
            [RECEIPT])
        compact = DAY.replace("-", "")
        self.assertEqual(read_google_day(
            SETTINGS, "research79", compact, opener=opener_for([RECEIPT])),
            [RECEIPT])
        with self.assertRaises(GoogleArchiveUnavailable):
            save_google_first(SETTINGS, "prestart", DAY, [])
        with self.assertRaises(GoogleArchiveUnavailable):
            read_google_day(SETTINGS, "unknown", DAY)

    def test_timed_out_write_checks_the_archive_once_without_resubmitting(self):
        for error in (TimeoutError(), URLError(TimeoutError())):
            with self.subTest(error=type(error)):
                actions = []

                def open_request(request, timeout):
                    body = json.loads(request.data)
                    actions.append(body["action"])
                    if body["action"] == "archive_write":
                        raise error
                    self.assertNotIn("receipts", body)
                    return opener_for([RECEIPT])(request, timeout)

                self.assertEqual(save_google_first(
                    SETTINGS, "prestart", DAY, [RECEIPT], opener=open_request), [RECEIPT])
                self.assertEqual(actions, ["archive_write", "archive_read"])

    def test_access_denied_does_not_trigger_followup(self):
        actions = []

        def open_request(request, timeout):
            actions.append(json.loads(request.data)["action"])
            raise HTTPError(URL, 403, "Forbidden", {}, None)

        with self.assertRaises(GoogleArchiveUnavailable):
            save_google_first(SETTINGS, "prestart", DAY, [RECEIPT], opener=open_request)
        self.assertEqual(actions, ["archive_write"])

    def test_wrong_or_oversize_reply_fails_closed(self):
        def wrong(_request, timeout):
            return Reply(json.dumps({"ok": True, "schema": "wrong",
                                     "kind": "prestart", "date": DAY,
                                     "receipts": []}).encode())
        with self.assertRaises(GoogleArchiveUnavailable):
            read_google_day(SETTINGS, "prestart", DAY, opener=wrong)
        with self.assertRaises(GoogleArchiveUnavailable):
            read_google_day(SETTINGS, "prestart", DAY,
                            opener=lambda *_args, **_kwargs: Reply(b"x" * 250001))

    def test_only_corresponding_write_deadline_uses_the_retry_signal(self):
        def open_reply(day):
            return lambda *_args, **_kwargs: Reply(json.dumps({
                "ok": False, "schema": "arc-race-google-archive-v1",
                "kind": "prestart", "date": day, "code": "archive_deadline_passed",
            }).encode())

        with self.assertRaises(GoogleArchiveDeadlinePassed):
            save_google_first(SETTINGS, "prestart", DAY, [RECEIPT], opener=open_reply(DAY))
        with self.assertRaises(GoogleArchiveUnavailable) as error:
            save_google_first(SETTINGS, "prestart", DAY, [RECEIPT],
                              opener=open_reply("2026-12-13"))
        self.assertIs(type(error.exception), GoogleArchiveUnavailable)

    def test_sheets_scope_signal_matches_archive_identity(self):
        def reply(day):
            return lambda *_args, **_kwargs: Reply(json.dumps({
                "ok": False, "schema": "arc-race-google-archive-v1",
                "kind": "prestart", "date": day,
                "code": "archive_sheets_authorization_required",
            }).encode())
        with self.assertRaises(GoogleArchiveAuthorizationRequired):
            read_google_day(SETTINGS, "prestart", DAY, opener=reply(DAY))
        with self.assertRaises(GoogleArchiveUnavailable) as error:
            read_google_day(SETTINGS, "prestart", DAY, opener=reply("2026-12-13"))
        self.assertIs(type(error.exception), GoogleArchiveUnavailable)


if __name__ == "__main__":
    unittest.main()
