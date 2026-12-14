"""No-live-credentials regression tests for opt-in owner receipt archiving."""
import copy
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_receipt_archive import (
    FLAG, DSN_KEY, SIGNING_KEY, INSERT, SELECT, ArchiveDeadlinePassed,
    ArchiveUnavailable, ArchiveAuthorizationRequired, archive_config,
    archive_setup_status, save_first_and_read, read_day)
from owner_prestart_receipt import issue_preview_receipts
from test_owner_prestart_receipt import DAY, sample_race, forecast, setup, post
from private_service import create_app
from test_private_service import call, SETTINGS
from owner_google_receipt_archive import (
    FLAG as GOOGLE_FLAG, URL_KEY as GOOGLE_URL, TOKEN_KEY as GOOGLE_TOKEN,
    GoogleArchiveAuthorizationRequired,
)

ARCHIVE_CONFIG = {
    **setup(sample_race()),
    FLAG: "1",
    DSN_KEY: "postgresql://fake_owner:fake_password@db.invalid/keiba_private",
    SIGNING_KEY: "synthetic-independent-signing-secret-0123456789-ABCDEFGHIJKLMNOPQRSTUVWXYZ",
}


class MemoryPostgres:
    """Transactional fake with the FIRST INSERT winning and a DB clock gate."""
    def __init__(self, now=None):
        self.rows = {}
        self.now = now or datetime(2099, 4, 11, 11, tzinfo=timezone.utc)
        self.fail = False
        self.commands = []

    def connect(self, dsn):
        if "db.invalid" not in dsn:
            raise ValueError("unexpected test connection")
        return Transaction(self)


class Transaction:
    def __init__(self, database):
        self.db = database
        self.staged = dict(database.rows)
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
        self.db.commands.append(sql)
        if self.db.fail:
            raise RuntimeError("Fake database outage. No secrets in error.")
        if sql == INSERT:
            day, track, race, encoded, off = params
            if self.db.now < datetime.fromisoformat(off):
                self.staged.setdefault((day, track, race), json.loads(encoded))
        elif sql == SELECT:
            day, = params
            self.last = [(copy.deepcopy(self.staged[k]),)
                         for k in sorted(self.staged) if k[0] == day]
        else:
            raise AssertionError("Unexpected archive query")
    def fetchall(self):
        return list(self.last)


class OwnerArchiveTests(unittest.TestCase):
    def setUp(self):
        self.db = MemoryPostgres()
        self.password = ARCHIVE_CONFIG[SIGNING_KEY]
        self.receipts = issue_preview_receipts(
            forecast(sample_race()), self.password, DAY,
            now=datetime(2099,4,11,10,tzinfo=timezone.utc))["receipts"]

    def test_archive_requires_private_opt_in_and_persistent_url(self):
        for config in (
            {**ARCHIVE_CONFIG, FLAG: "0"},
            {**ARCHIVE_CONFIG, "KEIBA_RENDER_PRIVATE_ONLY":"0"},
            {**ARCHIVE_CONFIG, "KEIBA_RENDER_PREVIEW_ONLY":"1"},
            {**ARCHIVE_CONFIG, "GITHUB_ACTIONS":"true"},
            {**ARCHIVE_CONFIG, DSN_KEY:""},
            {**ARCHIVE_CONFIG, SIGNING_KEY:""},
            {**ARCHIVE_CONFIG, SIGNING_KEY:"too-weak"},
            {**ARCHIVE_CONFIG, DSN_KEY:"file:///tmp/archive.db"},
            {**ARCHIVE_CONFIG, DSN_KEY:"postgresql://fake_owner/db"},
        ):
            with self.subTest(config=list(config.keys())):
                with self.assertRaises(ArchiveUnavailable):
                    archive_config(config)
        self.assertEqual(archive_config(ARCHIVE_CONFIG), ARCHIVE_CONFIG[DSN_KEY])
        # A login password rotation does not rotate the durable archive key.
        changed_login = {**ARCHIVE_CONFIG,
                         "KEIBA_OWNER_PASSWORD": "rotated-owner-login-0123456789-ABCDEFGHIJKLMNOPQRSTUVWXYZ"}
        self.assertEqual(archive_config(changed_login), ARCHIVE_CONFIG[DSN_KEY])

    def test_setup_status_reports_only_missing_key_names(self):
        empty = archive_setup_status({
            "KEIBA_RENDER_PRIVATE_ONLY": "1",
            "KEIBA_RENDER_PREVIEW_ONLY": "0",
        })
        self.assertEqual(empty, {
            "storageBackend": "none", "requiresOwnerSetup": True,
            "missingEnvironmentKeys": [
                GOOGLE_FLAG, GOOGLE_URL, GOOGLE_TOKEN, SIGNING_KEY,
            ],
            "additionalPaidServiceRequired": False,
        })
        google = {**ARCHIVE_CONFIG, FLAG: "0", GOOGLE_FLAG: "1",
                  GOOGLE_URL: "https://script.google.com/macros/s/" + "A"*40 + "/exec",
                  GOOGLE_TOKEN: "token_" + "a"*48}
        ready = archive_setup_status(google)
        self.assertEqual(ready["storageBackend"], "google_sheets")
        self.assertFalse(ready["requiresOwnerSetup"])
        self.assertEqual(ready["missingEnvironmentKeys"], [])
        both = archive_setup_status({**google, FLAG: "1"})
        self.assertEqual(both["storageBackend"], "postgres")
        self.assertFalse(both["requiresOwnerSetup"])
        incomplete_postgres = archive_setup_status({**google, FLAG: "1", DSN_KEY: ""})
        self.assertEqual(incomplete_postgres["storageBackend"], "postgres")
        self.assertEqual(incomplete_postgres["missingEnvironmentKeys"], [DSN_KEY])
        encoded = json.dumps(ready)
        for secret in (google[GOOGLE_URL], google[GOOGLE_TOKEN], google[SIGNING_KEY],
                       google[DSN_KEY]):
            self.assertNotIn(secret, encoded)

    def test_free_google_archive_reuses_signature_and_fails_closed(self):
        config = {**ARCHIVE_CONFIG, FLAG: "0", GOOGLE_FLAG: "1",
                  GOOGLE_URL: "https://script.google.com/macros/s/" + "A"*40 + "/exec",
                  GOOGLE_TOKEN: "token_" + "a"*48}
        with patch("owner_receipt_archive.save_google_first",
                   return_value=self.receipts) as save:
            self.assertEqual(save_first_and_read(
                config, self.password, DAY, self.receipts), self.receipts)
            save.assert_called_once_with(config, "prestart", DAY, self.receipts)
        with patch("owner_receipt_archive.read_google_day",
                   return_value=self.receipts) as read:
            self.assertEqual(read_day(config, self.password, DAY), self.receipts)
            read.assert_called_once_with(config, "prestart", DAY)
        with (patch("owner_receipt_archive.read_google_day",
                    return_value=self.receipts) as read,
              patch("owner_receipt_archive.save_google_first") as save):
            self.assertEqual(save_first_and_read(config, self.password, DAY, []),
                             self.receipts)
            read.assert_called_once_with(config, "prestart", DAY)
            save.assert_not_called()
        changed = copy.deepcopy(self.receipts)
        changed[0]["signature"] = "0" * 64
        with patch("owner_receipt_archive.read_google_day", return_value=changed):
            with self.assertRaises(ArchiveUnavailable):
                read_day(config, self.password, DAY)

    def test_google_followup_without_requested_record_stays_unconfirmed(self):
        config = {**ARCHIVE_CONFIG, FLAG: "0", GOOGLE_FLAG: "1",
                  GOOGLE_URL: "https://script.google.com/macros/s/" + "A"*40 + "/exec",
                  GOOGLE_TOKEN: "token_" + "a"*48}
        with patch("owner_receipt_archive.save_google_first", return_value=[]):
            with self.assertRaises(ArchiveUnavailable):
                save_first_and_read(config, self.password, DAY, self.receipts)

    def test_incomplete_google_setup_blocks_new_freeze_and_provider_reads(self):
        config = {**ARCHIVE_CONFIG, FLAG: "0", GOOGLE_FLAG: "1",
                  "JRDB_PRIVATE_ENABLED": "1",
                  "JRDB_API_KEY": "fixture", "JRDB_AUTH_KEY": "fixture"}
        app = create_app(config)
        with (patch("private_service.issue_preview_receipts") as issue,
              patch("private_service.fetch_race_program") as programme,
              patch("private_service.save_first_and_read") as save):
            for result in (
                post(app, "/api/owner-freeze-preday", {"date": DAY}),
                call(app, "/api/jrdb/owner-auto-draft", QUERY_STRING="date=" + DAY.replace("-", "")),
            ):
                self.assertEqual(result["status"], "503 Service Unavailable")
                body = json.loads(result["body"])
                self.assertEqual(body["code"], "archive_sheets_configuration_required")
                self.assertNotIn("receipts", body)
            issue.assert_not_called()
            programme.assert_not_called()
            save.assert_not_called()

    def test_google_scope_denial_survives_freeze_and_empty_retry(self):
        config = {**ARCHIVE_CONFIG, FLAG: "0", GOOGLE_FLAG: "1",
                  GOOGLE_URL: "https://script.google.com/macros/s/" + "A"*40 + "/exec",
                  GOOGLE_TOKEN: "token_" + "a"*48}
        with (patch("owner_receipt_archive.save_google_first",
                    side_effect=GoogleArchiveAuthorizationRequired()) as save,
              patch("owner_receipt_archive.read_google_day",
                    side_effect=GoogleArchiveAuthorizationRequired()) as read):
            with self.assertRaises(ArchiveAuthorizationRequired):
                save_first_and_read(config, self.password, DAY, [])
            read.assert_called_once()
            with patch("private_service.issue_preview_receipts",
                       return_value={"receipts": self.receipts}):
                result = post(create_app(config), "/api/owner-freeze-preday", {"date": DAY})
            self.assertEqual(result["status"], "503 Service Unavailable")
            self.assertEqual(json.loads(result["body"])["code"],
                             "archive_sheets_authorization_required")
            self.assertNotIn("receipts", json.loads(result["body"]))
            save.assert_called_once()

    def test_first_saved_ticket_is_never_replaced_by_later_forecast(self):
        saved = save_first_and_read(
            ARCHIVE_CONFIG,self.password,DAY,self.receipts,connect=self.db.connect)
        self.assertEqual(saved, self.receipts)
        newer = issue_preview_receipts(
            forecast(sample_race()),self.password,DAY,
            now=datetime(2099,4,11,10,30,tzinfo=timezone.utc))["receipts"]
        self.assertNotEqual(newer[0]["signature"], self.receipts[0]["signature"])
        got = save_first_and_read(
            ARCHIVE_CONFIG,self.password,DAY,newer,connect=self.db.connect)
        self.assertEqual(got,self.receipts)
        self.assertEqual(read_day(
            ARCHIVE_CONFIG,self.password,DAY,connect=self.db.connect), self.receipts)
        self.assertEqual(len(self.db.rows),1)
        self.assertTrue(all("UPDATE" not in q and "DELETE" not in q
                            for q in self.db.commands))
        self.assertIn("ON CONFLICT", INSERT)
        self.assertIn("clock_timestamp()", INSERT)

    def test_after_race_archive_cannot_insert_even_with_signed_older_receipt(self):
        self.db.now=datetime(2099,4,12,2,tzinfo=timezone.utc)
        with self.assertRaises(ArchiveUnavailable):
            save_first_and_read(ARCHIVE_CONFIG,self.password,DAY,
                                self.receipts,connect=self.db.connect)
        self.assertEqual(self.db.rows,{})
        self.assertEqual(read_day(
            ARCHIVE_CONFIG,self.password,DAY,connect=self.db.connect),[])

    def test_database_failure_does_not_claim_saved_or_mutate_previous_races(self):
        save_first_and_read(
            ARCHIVE_CONFIG,self.password,DAY,self.receipts,connect=self.db.connect)
        original=copy.deepcopy(self.db.rows)
        self.db.fail=True
        with self.assertRaises(ArchiveUnavailable):
            save_first_and_read(
                ARCHIVE_CONFIG,self.password,DAY,self.receipts,
                connect=self.db.connect)
        self.assertEqual(self.db.rows,original)

    def test_database_tampering_or_owner_password_change_fails_closed(self):
        save_first_and_read(
            ARCHIVE_CONFIG,self.password,DAY,self.receipts,connect=self.db.connect)
        self.db.rows[(DAY,"東京",1)]["snapshot"]["trifectaTickets"][0][0]=17
        with self.assertRaises(ArchiveUnavailable):
            read_day(ARCHIVE_CONFIG,self.password,DAY,connect=self.db.connect)
        self.db.rows.clear()
        save_first_and_read(
            ARCHIVE_CONFIG,self.password,DAY,self.receipts,connect=self.db.connect)
        with self.assertRaises(ArchiveUnavailable):
            read_day(ARCHIVE_CONFIG, "replacement-owner-password-12345678", DAY,
                     connect=self.db.connect)

    def test_archive_http_round_trip_and_summary_does_not_leak_receipts(self):
        app=create_app(ARCHIVE_CONFIG)
        def save(s, password, day, receipts):
            return save_first_and_read(s,password,day,receipts,connect=self.db.connect)
        def load(s,password,day):
            return read_day(s,password,day,connect=self.db.connect)
        with (patch("private_service.save_first_and_read",side_effect=save),
              patch("private_service.read_archived_day",side_effect=load)):
            issued=post(app,"/api/owner-freeze-preday",{"date":DAY})
            self.assertEqual(issued["status"],"200 OK")
            payload=json.loads(issued["body"])
            self.assertTrue(payload["archiveEnabled"])
            self.assertEqual(payload["archiveRecordCount"],1)
            result=call(app,"/api/owner-100yen-archived",QUERY_STRING="date="+DAY)
            self.assertEqual(result["status"],"200 OK")
            view=json.loads(result["body"])
            self.assertTrue(view["archiveEnabled"])
            self.assertTrue(view["available"])
            self.assertEqual(view["review"]["pendingRaces"],1)
            self.assertEqual(view["review"]["reviewedRaces"],0)
            self.assertIsNone(view["review"]["roiPercent"])
            self.assertNotIn("signature",result["body"].decode())
            self.assertNotIn("lockedAt",result["body"].decode())
            self.assertNotIn("fake_password",result["body"].decode())
            self.assertEqual(call(
                app,"/api/owner-100yen-archived",
                QUERY_STRING="date="+DAY,auth="")["status"],"401 Unauthorized")
            self.assertEqual(call(
                app,"/api/owner-100yen-archived",
                QUERY_STRING="date="+DAY,HTTP_X_KEIBA_REQUEST="")["status"],
                "403 Forbidden")
            self.assertEqual(call(
                app,"/api/owner-100yen-archived",
                QUERY_STRING="date=2099-02-31")["status"],"400 Bad Request")

    def test_editorial_freeze_retries_only_races_still_before_off(self):
        later_race = sample_race(race=2, time="10:30")
        app = create_app({**ARCHIVE_CONFIG,
                          **setup(sample_race(), later_race)})
        issued_at = datetime(2099, 4, 12, 0, 59, 59, tzinfo=timezone.utc)
        batch = issue_preview_receipts(
            forecast(sample_race(), later_race), self.password, DAY,
            now=issued_at)
        later = batch["receipts"][1:]
        for retry_at, remaining, saved in (
            ("2099-04-12T10:00:00+09:00", later, later),
            ("2099-04-12T10:30:00+09:00", [], batch["receipts"][:1]),
        ):
            with (self.subTest(retry_at=retry_at),
                  patch("private_service.issue_preview_receipts",
                        return_value=copy.deepcopy(batch)),
                  patch("private_service._now_in_jst", return_value=retry_at),
                  patch("private_service.save_first_and_read",
                        side_effect=[ArchiveDeadlinePassed(), saved]) as save,
                  patch("private_service.read_archived_day", return_value=saved) as load):
                issued = post(app, "/api/owner-freeze-preday", {"date": DAY})
                self.assertEqual(issued["status"], "200 OK")
                payload = json.loads(issued["body"])
                self.assertEqual(payload["receipts"], saved)
                self.assertEqual(payload["issuedRaces"], len(remaining))
                self.assertEqual(payload["skippedStartedRaces"], 2 - len(remaining))
                self.assertEqual(payload["archiveRecordCount"], len(saved))
                self.assertEqual(save.call_args_list[0].args[-1], batch["receipts"])
                if remaining:
                    self.assertEqual(save.call_count, 2)
                    self.assertEqual(save.call_args.args[-1], remaining)
                    load.assert_not_called()
                else:
                    self.assertEqual(save.call_count, 1)
                    load.assert_called_once_with(ARCHIVE_CONFIG | setup(
                        sample_race(), later_race), self.password, DAY)

    def test_owner_archive_read_is_read_only_and_authenticated(self):
        # The operator has opted into persistent Postgres in this synthetic
        # test, not in the real free-tier Render workspace.
        save_first_and_read(ARCHIVE_CONFIG, self.password, DAY, self.receipts,
                            connect=self.db.connect)
        app = create_app(ARCHIVE_CONFIG)
        baseline = copy.deepcopy(self.db.rows)
        def load(settings, signing_secret, day):
            return read_day(settings, signing_secret, day,
                            connect=self.db.connect)
        with patch("private_service.read_archived_day", side_effect=load):
            result = call(app, "/api/owner-archive-read",
                          QUERY_STRING="date="+DAY)
            self.assertEqual(result["status"], "200 OK")
            body = json.loads(result["body"])
            self.assertTrue(body["archiveEnabled"])
            self.assertTrue(body["persistentStorageReady"])
            self.assertTrue(body["available"])
            self.assertEqual(body["raceCount"], 1)
            self.assertEqual(body["receipts"], self.receipts)
            self.assertFalse(body["officialScheduleVerified"])
            self.assertFalse(body["captureAuditVerified"])
            self.assertFalse(body["officialFeedConnected"])
            self.assertFalse(body["actualPurchase"])
            self.assertEqual(self.db.rows, baseline)
            self.assertNotIn("fake_password", result["body"].decode())
            self.assertNotIn("synthetic-independent-signing-secret",
                             result["body"].decode())
            self.assertEqual(
                call(app, "/api/owner-archive-read",
                     QUERY_STRING="date="+DAY, auth="")["status"],
                "401 Unauthorized")
            self.assertEqual(
                call(app, "/api/owner-archive-read",
                     QUERY_STRING="date="+DAY,
                     HTTP_X_KEIBA_REQUEST="")["status"], "403 Forbidden")
            self.assertEqual(
                call(app, "/api/owner-archive-read",
                     QUERY_STRING="date="+DAY,
                     HTTP_SEC_FETCH_SITE="cross-site")["status"], "403 Forbidden")
            for query in ("", "date=2099-02-31",
                          "date="+DAY+"&date="+DAY,
                          "date="+DAY+"&unexpected=1"):
                with self.subTest(query=query):
                    self.assertEqual(
                        call(app, "/api/owner-archive-read",
                             QUERY_STRING=query)["status"],
                        "400 Bad Request")
            self.assertEqual(self.db.rows, baseline)
        preview = create_app({**ARCHIVE_CONFIG,
                              "KEIBA_RENDER_PRIVATE_ONLY": "0",
                              "KEIBA_RENDER_PREVIEW_ONLY": "1"})
        self.assertEqual(
            call(preview, "/api/owner-archive-read",
                 QUERY_STRING="date="+DAY)["status"], "404 Not Found")

    def test_owner_archive_read_fail_closed_and_no_server_persistence_claim(self):
        disabled = create_app(setup(sample_race()))
        response = call(disabled, "/api/owner-archive-read",
                        QUERY_STRING="date="+DAY)
        self.assertEqual(response["status"], "200 OK")
        payload = json.loads(response["body"])
        self.assertEqual(payload["raceCount"], 0)
        self.assertEqual(payload["receipts"], [])
        self.assertFalse(payload["archiveEnabled"])
        self.assertFalse(payload["persistentStorageReady"])
        self.assertFalse(payload["available"])
        # An archive configured without a durable store never falls back
        # to local files or falsely returns an empty successfully-read DB.
        bad = create_app({**ARCHIVE_CONFIG, DSN_KEY: ""})
        result = call(bad, "/api/owner-archive-read",
                      QUERY_STRING="date="+DAY)
        self.assertEqual(result["status"], "503 Service Unavailable")
        self.assertNotIn("postgresql:", result["body"].decode())
        self.assertNotIn("fake_password", result["body"].decode())
        # Previously signed but tampered rows are never returned.
        save_first_and_read(ARCHIVE_CONFIG, self.password, DAY, self.receipts,
                            connect=self.db.connect)
        self.db.rows[(DAY, "東京", 1)]["snapshot"]["trifectaTickets"][0][0] = 17
        def load(settings, signing_secret, day):
            return read_day(settings, signing_secret, day,
                            connect=self.db.connect)
        with patch("private_service.read_archived_day", side_effect=load):
            blocked = call(create_app(ARCHIVE_CONFIG),
                           "/api/owner-archive-read", QUERY_STRING="date="+DAY)
        self.assertEqual(blocked["status"], "503 Service Unavailable")
        self.assertNotIn("17", blocked["body"].decode())

    def test_archive_disabled_is_safe_and_does_not_require_db(self):
        app=create_app(setup(sample_race()))
        result=call(app,"/api/owner-100yen-archived",QUERY_STRING="date="+DAY)
        self.assertEqual(result["status"],"200 OK")
        self.assertFalse(json.loads(result["body"])["archiveEnabled"])
        issued=post(app,"/api/owner-freeze-preday",{"date":DAY})
        self.assertEqual(issued["status"],"200 OK")
        self.assertFalse(json.loads(issued["body"])["archiveEnabled"])


if __name__ == "__main__":
    unittest.main()
