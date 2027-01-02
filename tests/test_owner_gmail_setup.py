"""Private iPhone Gmail setup is read-only and never exports credentials."""
import sys
import json
from unittest.mock import patch
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from private_service import create_app
from test_private_service import SETTINGS, call


class SetupTests(unittest.TestCase):
    def test_private_setup_page_and_assets(self):
        app = create_app(SETTINGS)
        for path, marker in (
            ("/owner-gmail-setup", "Gmail直前メール連携"),
            ("/owner-gmail-setup.js", "setupCodeFallback"),
            ("/owner-gmail-setup.css", "color-scheme:dark"),
        ):
            with self.subTest(path=path):
                ok = call(app, path)
                self.assertEqual(ok["status"], "200 OK")
                self.assertIn(marker, ok["body"].decode())
                self.assertIn("no-store", ok["headers"]["Cache-Control"])
                denied = call(app, path, auth="")
                self.assertIn(denied["status"][:3], ("303", "401"))
        self.assertIn(
            'href="/owner-gmail-setup"',
            call(app, "/owner-preday-forecast")["body"].decode(),
        )
        js = call(app, "/owner-gmail-setup.js")["body"].decode()
        self.assertNotIn("innerHTML", js)
        self.assertNotIn("localStorage", js)
        self.assertNotIn("KEIBA_MAIL_BRIDGE_TOKEN", js)
        self.assertIn("X-Keiba-Request", js)

    def test_live_owner_setup_targets_current_service(self):
        live = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                           "KEIBA_RENDER_PREVIEW_ONLY": "0"})
        page = call(live, "/owner-gmail-setup")["body"].decode()
        self.assertIn('href="https://dashboard.render.com/web/srv-dbo1m515efls73cl39s0" target="_blank" rel="noopener noreferrer">本人用Renderの設定を開く', page)
        self.assertIn("既に連携を設定した方", page)
        self.assertIn("旧Renderの設定", page)
        self.assertNotIn(SETTINGS["KEIBA_OWNER_PASSWORD"], page)
        preview = create_app({**SETTINGS, "KEIBA_RENDER_PREVIEW_ONLY": "1"})
        preview_page = call(preview, "/owner-gmail-setup")["body"].decode()
        self.assertNotIn("srv-dbo1m515efls73cl39s0", preview_page)

    def test_automation_readiness_is_private_and_config_only(self):
        path = "/api/owner-automation-readiness"
        config = {**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                  "KEIBA_RENDER_PREVIEW_ONLY": "0"}
        app = create_app(config)
        with patch("private_service.load_owner_live_notes",
                   side_effect=AssertionError("No mail request")), \
             patch("private_service.read_archived_day",
                   side_effect=AssertionError("No archive request")):
            reply = call(app, path)
        self.assertEqual(reply["status"], "200 OK")
        data = json.loads(reply["body"])
        self.assertEqual(data["version"], "owner-automation-readiness-1")
        self.assertFalse(data["mailConfigured"])
        self.assertFalse(data["archiveConfigurationReady"])
        self.assertIn("KEIBA_OWNER_RECEIPT_SIGNING_SECRET", data["missingEnvironmentKeys"])
        self.assertEqual(data["externalRequests"], 0)
        self.assertEqual(data["writes"], 0)
        self.assertFalse(data["liveConnectionVerified"])
        self.assertNotIn(SETTINGS["KEIBA_OWNER_PASSWORD"], reply["body"].decode())
        self.assertEqual(call(app, path, auth="")["status"], "401 Unauthorized")
        self.assertEqual(call(app, path, HTTP_X_KEIBA_REQUEST="")["status"], "403 Forbidden")
        self.assertEqual(call(app, path, method="POST")["status"], "404 Not Found")
        preview = create_app({**config, "KEIBA_RENDER_PREVIEW_ONLY": "1"})
        self.assertEqual(call(preview, path)["status"], "404 Not Found")

        secret = "synthetic-signing-key-0123456789-ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        url = "https://script.google.com/macros/s/" + "x" * 32 + "/exec"
        configured = create_app({**config,
            "KEIBA_MAIL_BRIDGE_URL": url, "KEIBA_MAIL_BRIDGE_TOKEN": "a" * 40,
            "KEIBA_OWNER_GOOGLE_ARCHIVE_ENABLED": "1",
            "KEIBA_OWNER_GOOGLE_ARCHIVE_URL": url,
            "KEIBA_OWNER_GOOGLE_ARCHIVE_TOKEN": "b" * 40,
            "KEIBA_OWNER_RECEIPT_SIGNING_SECRET": secret})
        reply = call(configured, path)
        data = json.loads(reply["body"])
        self.assertTrue(data["mailConfigured"])
        self.assertTrue(data["archiveConfigurationReady"])
        self.assertEqual(data["missingEnvironmentKeys"], [])
        self.assertFalse(data["liveConnectionVerified"])
        for sensitive in (url, secret, "a" * 40, "b" * 40):
            self.assertNotIn(sensitive, reply["body"].decode())

    def test_allocation_readiness_is_private_explicit_and_no_auto_request(self):
        config={**SETTINGS,"KEIBA_RENDER_PRIVATE_ONLY":"1","KEIBA_RENDER_PREVIEW_ONLY":"0"}
        app=create_app(config)
        path="/api/owner-allocation-readiness"
        with patch("private_service.read_allocation_readiness") as check:
            check.return_value={"version":"arc-allocation-readiness-v1","status":"not_configured"}
            self.assertEqual(call(app,path,auth="")["status"],"401 Unauthorized")
            self.assertEqual(call(app,path,HTTP_X_KEIBA_REQUEST="")["status"],"403 Forbidden")
            self.assertEqual(call(app,path,QUERY_STRING="extra=1")["status"],"400 Bad Request")
            self.assertEqual(call(app,path,method="POST")["status"],"404 Not Found")
            self.assertEqual(call(create_app({**config,"KEIBA_RENDER_PREVIEW_ONLY":"1"}),path)["status"],"404 Not Found")
            self.assertEqual(call(create_app({**config,"GITHUB_ACTIONS":"true"}),path)["status"],"404 Not Found")
            check.assert_not_called()
            self.assertEqual(call(app,path)["status"],"200 OK")
            check.assert_called_once()
        page=call(app,"/owner-gmail-setup")["body"].decode()
        self.assertIn('id="allocationSetupCheck"',page)
        self.assertIn('id="allocationSetupStatus"',page)
        self.assertIn('id="mailSyncStatus"',page)
        self.assertIn('自動連携の実行状況を確認',page)
        js=call(app,"/owner-gmail-setup.js")["body"].decode()
        self.assertIn("allocationSetupCheck').onclick=checkAllocation",js)
        self.assertNotIn("checkAllocation();",js)
        self.assertIn('mailLastCheck',js)
        self.assertIn('outside_window',js)
        self.assertIn("owner-gmail-setup#allocationSetup",call(app,"/owner-100yen-review")["body"].decode())

    def test_script_copy_is_private_read_only(self):
        app = create_app(SETTINGS)
        path = "/api/owner-gmail-script-code"
        self.assertEqual(call(app, path, auth="")["status"], "401 Unauthorized")
        self.assertEqual(call(app, path, HTTP_X_KEIBA_REQUEST="")["status"], "403 Forbidden")
        self.assertEqual(
            call(app, path, HTTP_SEC_FETCH_SITE="cross-site")["status"],
            "403 Forbidden",
        )
        self.assertEqual(call(app, path, method="POST")["status"], "404 Not Found")
        good = call(app, path)
        self.assertEqual(good["status"], "200 OK")
        self.assertIn("text/plain", good["headers"]["Content-Type"])
        self.assertIn("no-store", good["headers"]["Cache-Control"])
        code = good["body"].decode()
        self.assertIn("function installKeibaMailTrigger()", code)
        self.assertIn("function syncKeibaMail()", code)
        self.assertIn("function keibaReadPredayCalendar_", code)
        self.assertIn("function keibaReadStageForecast_", code)
        self.assertIn("function enableArcReferenceArchive()", code)
        self.assertIn("function enableArcResultMailReview()", code)
        self.assertLessEqual(len(code), 98304)
        self.assertIn("code.length>98304", call(app, "/owner-gmail-setup.js")["body"].decode())
        self.assertNotIn(SETTINGS["KEIBA_OWNER_PASSWORD"], code)


if __name__ == "__main__":
    unittest.main()
