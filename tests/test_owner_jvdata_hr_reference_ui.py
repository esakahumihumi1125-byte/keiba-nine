"""The HR reference control is additive and never persists result state."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_jvdata_hr_reference_ui import JS


class HrReferenceUiTests(unittest.TestCase):
    def test_ui_uses_signed_local_receipts_and_reference_only_route(self):
        self.assertIn("keiba-nine-owner-research6-draft-receipts-v1", JS)
        self.assertIn("/api/owner-jvdata-hr-reference-review", JS)
        self.assertIn("officialJraWebsiteVerified!==false", JS)
        self.assertIn("jvDataSourceAuthenticityVerified!==false", JS)
        self.assertIn("settlementReady!==false", JS)
        self.assertIn("oddsUsed!==false", JS)
        self.assertIn("popularityUsed!==false", JS)
        self.assertIn("changesOfficialRoi!==false", JS)
        self.assertIn("selected.size>120000", JS)
        self.assertNotIn("localStorage.setItem", JS)
        self.assertNotIn("/purchase", JS.lower())
        self.assertNotIn("localStorage.removeItem", JS)

    def test_private_forecast_script_serves_additive_control(self):
        from private_service import create_app
        from test_private_service import call, SETTINGS
        app = create_app({
            **SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
            "KEIBA_RENDER_PREVIEW_ONLY": "0", "JRDB_PRIVATE_ENABLED": "1",
            "JRDB_API_KEY": "synthetic-api", "JRDB_AUTH_KEY": "synthetic-auth",
        })
        response = call(app, "/owner-auto-forecast.js")
        self.assertEqual(response["status"], "200 OK")
        body = response["body"].decode()
        self.assertIn("autoResearch6HrReference", body)
        self.assertEqual(body.count("owner-jvdata-hr-reference-review"), 1)


if __name__ == "__main__":
    unittest.main()
