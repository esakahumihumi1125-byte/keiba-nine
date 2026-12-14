"""Synthetic tests for separate research79 archive; no production database."""
import copy
import json
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_research79_archive import (
    FLAG, INSERT, SELECT, save_research79_first, read_research79_day,
)
from owner_receipt_archive import ArchiveAuthorizationRequired, ArchiveUnavailable, SIGNING_KEY
from owner_research6_draft_receipts import issue_research6_draft_receipts, _sign
from test_owner_research6_draft_receipts import setup, DAY, NOW, SECRET
from test_owner_receipt_archive import ARCHIVE_CONFIG
from owner_google_receipt_archive import (
    FLAG as GOOGLE_FLAG, URL_KEY as GOOGLE_URL, TOKEN_KEY as GOOGLE_TOKEN,
    GoogleArchiveAuthorizationRequired, GoogleArchiveDeadlinePassed,
)


class FakeArchive:
    def __init__(self):
        self.rows = {}
        self.now = NOW + timedelta(minutes=1)
        self.commands = []
        self.fail = False

    def connect(self, dsn):
        assert "db.invalid" in dsn
        return Transaction(self)


class Transaction:
    def __init__(self, db):
        self.db = db
        self.staged = copy.deepcopy(db.rows)
        self.last = []

    def __enter__(self):
        return self

    def __exit__(self, kind, value, traceback):
        if kind is None:
            self.db.rows = self.staged
        return False

    def cursor(self):
        return self

    def execute(self, sql, params):
        from datetime import datetime
        self.db.commands.append(sql)
        if self.db.fail:
            raise RuntimeError("private error")
        if sql == INSERT:
            day, track, race, payload, off, capture = params
            if datetime.fromisoformat(capture) <= self.db.now < datetime.fromisoformat(off):
                self.staged.setdefault((day, track, race), json.loads(payload))
        elif sql == SELECT:
            day, = params
            self.last = [(k[1], k[2], copy.deepcopy(v))
                         for k, v in sorted(self.staged.items()) if k[0] == day]
        else:
            raise AssertionError("Unexpected statement")

    def fetchall(self):
        return self.last


class Research79ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.settings = {**ARCHIVE_CONFIG, FLAG: "1"}
        self.db = FakeArchive()
        self.p, self.h = setup()
        self.secret = self.settings[SIGNING_KEY]
        self.receipts = issue_research6_draft_receipts(
            self.h, self.p, self.secret, DAY, now=NOW)["receipts"]

    def save(self, receipts=None):
        return save_research79_first(self.settings, DAY,
            self.receipts if receipts is None else receipts, connect=self.db.connect)

    def read(self):
        return read_research79_day(self.settings, DAY, connect=self.db.connect)

    def test_first_write_wins_and_reads_are_immutable(self):
        self.assertEqual(self.save(), self.receipts)
        later = issue_research6_draft_receipts(
            self.h, self.p, self.secret, DAY,
            now=NOW + timedelta(minutes=1))["receipts"]
        self.assertNotEqual(later, self.receipts)
        self.assertEqual(self.save(later), self.receipts)
        self.assertEqual(self.read(), self.receipts)
        self.assertEqual(len(self.db.rows), 1)
        self.assertTrue(all("owner_research79_receipts" in sql
                            for sql in self.db.commands))
        self.assertTrue(all("UPDATE" not in sql and "DELETE" not in sql
                            for sql in self.db.commands))

    def test_free_google_archive_uses_same_verified_research_receipts(self):
        settings = {**self.settings, FLAG: "0", GOOGLE_FLAG: "1",
                    GOOGLE_URL: "https://script.google.com/macros/s/" + "A"*40 + "/exec",
                    GOOGLE_TOKEN: "token_" + "a"*48}
        with patch("owner_research79_archive.save_google_first",
                   return_value=self.receipts) as save:
            self.assertEqual(save_research79_first(settings, DAY, self.receipts),
                             self.receipts)
            save.assert_called_once_with(settings, "research79", DAY, self.receipts)
        with patch("owner_research79_archive.read_google_day",
                   return_value=self.receipts) as read:
            self.assertEqual(read_research79_day(settings, DAY), self.receipts)
            read.assert_called_once_with(settings, "research79", DAY)
        with (patch("owner_research79_archive.read_google_day",
                    return_value=self.receipts) as read,
              patch("owner_research79_archive.save_google_first") as save):
            self.assertEqual(save_research79_first(settings, DAY, []), self.receipts)
            read.assert_called_once_with(settings, "research79", DAY)
            save.assert_not_called()

    def test_google_scope_denial_survives_research79_write_and_empty_retry(self):
        settings = {**self.settings, FLAG: "0", GOOGLE_FLAG: "1",
                    GOOGLE_URL: "https://script.google.com/macros/s/" + "A"*40 + "/exec",
                    GOOGLE_TOKEN: "token_" + "a"*48}
        with (patch("owner_research79_archive.save_google_first",
                    side_effect=GoogleArchiveAuthorizationRequired()) as write,
              patch("owner_research79_archive.read_google_day",
                    side_effect=GoogleArchiveAuthorizationRequired()) as read):
            for rows in (self.receipts, []):
                with self.assertRaises(ArchiveAuthorizationRequired):
                    save_research79_first(settings, DAY, rows)
            write.assert_called_once()
            read.assert_called_once()

    def test_google_deadline_retries_only_unstarted_signed_races(self):
        settings = {**self.settings, FLAG: "0", GOOGLE_FLAG: "1",
                    GOOGLE_URL: "https://script.google.com/macros/s/" + "A"*40 + "/exec",
                    GOOGLE_TOKEN: "token_" + "a"*48}
        first = self.receipts[0]
        stamp = datetime.fromisoformat(first["snapshot"]["scheduledOffAt"])
        later = copy.deepcopy(first)
        later["snapshot"].update(race=2, scheduledOffAt=(stamp + timedelta(hours=1)).isoformat())
        later["signature"] = _sign(later["snapshot"], self.secret)
        incoming = [first, later]
        with (patch("owner_research79_archive.save_google_first",
                    side_effect=[GoogleArchiveDeadlinePassed(), [later]]) as save,
              patch("owner_research79_archive.datetime") as clock):
            clock.now.return_value = stamp
            self.assertEqual(save_research79_first(settings, DAY, incoming), [later])
        self.assertEqual([args.args[3] for args in save.call_args_list], [incoming, [later]])
        with (patch("owner_research79_archive.save_google_first",
                    side_effect=GoogleArchiveDeadlinePassed()) as save,
              patch("owner_research79_archive.read_google_day", return_value=[first]) as read,
              patch("owner_research79_archive.datetime") as clock):
            clock.now.return_value = stamp
            self.assertEqual(save_research79_first(settings, DAY, [first]), [first])
        save.assert_called_once()
        read.assert_called_once_with(settings, "research79", DAY)

    def test_database_clock_rejects_before_capture_and_after_off(self):
        for now in (NOW - timedelta(seconds=1), NOW + timedelta(days=1)):
            self.db.now = now
            with self.assertRaises(ArchiveUnavailable):
                self.save()
            self.assertEqual(self.db.rows, {})

    def test_disabled_or_password_signed_receipts_never_connect(self):
        connect = Mock(side_effect=AssertionError("must not connect"))
        for settings in ({**self.settings, FLAG: "0"},
                         {**self.settings, "GITHUB_ACTIONS": "true"}):
            with self.assertRaises(ArchiveUnavailable):
                save_research79_first(settings, DAY, self.receipts, connect=connect)
        legacy = issue_research6_draft_receipts(
            self.h, self.p, SECRET, DAY, now=NOW)["receipts"]
        with self.assertRaises(ArchiveUnavailable):
            save_research79_first(self.settings, DAY, legacy, connect=connect)
        connect.assert_not_called()

    def test_tampering_and_database_failure_are_not_success(self):
        self.save()
        original = copy.deepcopy(self.db.rows)
        self.db.fail = True
        with self.assertRaisesRegex(ArchiveUnavailable, "^Research archive unavailable$"):
            self.save()
        self.assertEqual(self.db.rows, original)
        self.db.fail = False
        row = next(iter(self.db.rows.values()))
        row["snapshot"]["amountYen"] = 0
        with self.assertRaises(ArchiveUnavailable):
            self.read()


class Research79ArchiveHttpTests(unittest.TestCase):
    def test_private_review_uses_only_server_records(self):
        from unittest.mock import patch
        from private_service import create_app
        from test_private_service import call, SETTINGS
        settings = {**SETTINGS, FLAG: "1", "KEIBA_RENDER_PRIVATE_ONLY": "1",
                    "KEIBA_RENDER_PREVIEW_ONLY": "0"}
        app = create_app(settings)
        route = "/api/owner-research79-archive-review"
        query = "date=" + DAY
        with patch("private_service.review_archived_reference_batch",
                   return_value={"pendingRaces": 1}) as review:
            self.assertEqual(call(app, route, QUERY_STRING=query, auth="")["status"], "401 Unauthorized")
            for suffix in ("&offset=-1", "&offset=4&offset=8", "&offset=3", "&url=test"):
                self.assertEqual(call(app, route, QUERY_STRING=query+suffix)["status"], "400 Bad Request")
            disabled = create_app({**settings, FLAG: "0"})
            self.assertEqual(call(disabled, route, QUERY_STRING=query)["status"], "503 Service Unavailable")
            review.assert_not_called()
            missing_revision = call(app, route, QUERY_STRING=query+"&offset=4")
            self.assertEqual(missing_revision["status"], "400 Bad Request")
            self.assertEqual(json.loads(missing_revision["body"])["code"],
                             "archive_revision_required")
            review.assert_not_called()
            revision = "a" * 64
            result = call(app, route, QUERY_STRING=query+"&offset=4&revision="+revision)
            self.assertEqual(json.loads(result["body"]), {"pendingRaces": 1})
            self.assertEqual(review.call_args.args[1:], (DAY, 4))
            self.assertEqual(review.call_args.kwargs, {"expected_revision": revision})
            review.side_effect = ArchiveUnavailable()
            self.assertEqual(call(app, route, QUERY_STRING=query)["status"], "503 Service Unavailable")

    def test_private_read_route_only_returns_verified_archive(self):
        from unittest.mock import patch
        from private_service import create_app
        from test_private_service import call, SETTINGS
        settings = {**SETTINGS, **ARCHIVE_CONFIG, FLAG: "1",
                    "KEIBA_RENDER_PRIVATE_ONLY": "1",
                    "KEIBA_RENDER_PREVIEW_ONLY": "0"}
        p, h = setup()
        receipts = issue_research6_draft_receipts(
            h, p, settings[SIGNING_KEY], DAY, now=NOW)["receipts"]
        route = "/api/owner-research79-archive-read"
        query = "date=" + DAY
        with patch("private_service.read_research79_day", return_value=receipts) as read:
            app = create_app(settings)
            self.assertEqual(call(app, route, QUERY_STRING=query, auth="")["status"],
                             "401 Unauthorized")
            read.assert_not_called()
            response = call(app, route, QUERY_STRING=query)
            self.assertEqual(response["status"], "200 OK")
            obj = json.loads(response["body"])
            self.assertEqual(obj["receipts"], receipts)
            self.assertTrue(obj["persistentStorageReady"])
            self.assertFalse(obj["settlementReady"])
            self.assertFalse(obj["actualPurchase"])
            self.assertEqual(call(app, route, QUERY_STRING=query+"&date="+DAY)["status"],
                             "400 Bad Request")
            read.assert_called_once()
            self.assertEqual(read.call_args.args[1], DAY)
        disabled = create_app({**settings, FLAG: "0"})
        with patch("private_service.read_research79_day") as read:
            response = call(disabled, route, QUERY_STRING=query)
            self.assertEqual(response["status"], "200 OK")
            obj = json.loads(response["body"])
            self.assertFalse(obj["persistentStorageReady"])
            self.assertEqual(obj["receipts"], [])
            read.assert_not_called()
        with patch("private_service.read_research79_day", return_value=[
                {**receipts[0], "signature": "0"*64}]):
            response = call(create_app(settings), route, QUERY_STRING=query)
            self.assertEqual(response["status"], "503 Service Unavailable")


if __name__ == "__main__":
    unittest.main()
