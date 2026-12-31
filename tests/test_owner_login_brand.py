"""Offline checks for original login artwork and unchanged authentication boundary."""
import unittest
from unittest.mock import patch

from private_service import create_app
from test_private_service import SETTINGS, AUTH, call


class OwnerLoginBrandTests(unittest.TestCase):
    def test_login_uses_shared_artwork_without_owner_session(self):
        path = "/login-brand-horse-20261231.png"
        for flags in ({}, {"KEIBA_RENDER_PRIVATE_ONLY": "1"},
                      {"KEIBA_RENDER_PRIVATE_ONLY": "1", "KEIBA_RENDER_PREVIEW_ONLY": "1"}):
            app = create_app({**SETTINGS, **flags})
            with patch("private_service.fetch_race_program") as provider:
                page = call(app, "/login", auth="")
                self.assertEqual(page["status"], "200 OK")
                self.assertIn(('src="' + path + '"').encode(), page["body"])
                self.assertIn(b'arc-owner-brand-20261231', page["body"])
                self.assertIn(b'<p class="arc-brand-owner">OWNER</p>', page["body"])
                self.assertNotIn(b'arc-brand-gold', page["body"])
                self.assertIn(b'name="login_csrf"', page["body"])
                self.assertIn("img-src 'self'", page["headers"]["Content-Security-Policy"])
                icon = call(app, path, auth="")
                self.assertEqual(icon["status"], "200 OK")
                self.assertEqual(icon["headers"]["Content-Type"], "image/png")
                self.assertEqual(icon["body"], call(app, "/owner-brand-horse.png", auth=AUTH)["body"])
                self.assertEqual(icon["body"][:8], bytes.fromhex("89504e470d0a1a0a"))
                self.assertIn("no-store", icon["headers"]["Cache-Control"])
                self.assertNotIn("Set-Cookie", icon["headers"])
                self.assertEqual(call(app, "/owner-brand-horse.png", auth="")["status"], "401 Unauthorized")
                self.assertEqual(call(app, "/api/status", auth="")["status"], "401 Unauthorized")
                self.assertEqual(call(app, "/owner-preday-forecast", auth="")["status"], "303 See Other")
                self.assertEqual(call(app, path, auth="", QUERY_STRING="x=1")["status"], "401 Unauthorized")
                self.assertEqual(call(app, path, auth="", method="POST")["status"], "401 Unauthorized")
                self.assertEqual(call(app, path, auth="", **{"wsgi.url_scheme": "http"})["status"],
                                 "426 Upgrade Required")
                provider.assert_not_called()


if __name__ == "__main__":
    unittest.main()
