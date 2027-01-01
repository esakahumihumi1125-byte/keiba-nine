"""Private iPhone home navigation stays simple and environment-aware.

Synthetic WSGI tests only; no provider calls or authentication changes.
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from private_service import create_app
from test_private_service import SETTINGS, call

WIN5_URL = ("https://esakahumihumi1125-byte.github.io/keiba-nine/"
            "keiba-nine-beta51-feed-record.html#win5")


class OwnerPrimaryNavigationTests(unittest.TestCase):
    def page(self, private):
        settings = {**SETTINGS,
                    "KEIBA_RENDER_PRIVATE_ONLY": "1" if private else "0",
                    "KEIBA_RENDER_PREVIEW_ONLY": "0" if private else "1"}
        return call(create_app(settings), "/")["body"].decode("utf-8")

    def main_nav(self, page):
        matches = re.findall(
            r'<nav class="owner-home-four"[^>]*>(.*?)</nav>', page, re.S)
        self.assertEqual(len(matches), 1)
        return re.findall(r'<a\s+[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
                          matches[0], re.S)

    def test_private_main_nav_is_four_real_destinations(self):
        page = self.page(True)
        links = self.main_nav(page)
        self.assertEqual([href for href, _ in links], [
            "/owner-preday-forecast", "/owner-100yen-review",
            "/my-tickets", WIN5_URL
        ])
        self.assertIn("結果・100円仮想収支", links[1][1])
        self.assertIn("正式10項目・JRA公式結果照合・自動購入は未完成", page)
        self.assertNotIn("11月7日の予想反省会", page)
        self.assertNotIn("全開催36R一覧", page)
        self.assertIn("JRA公式の結果照合が未完成", page)
        self.assertIn('rel="noopener noreferrer">🏆 WIN5', page)
        self.assertIn("<details class=\"owner-home-extra\">", page)
        self.assertIn('href="/owner-auto-forecast"', page.split('<details class="owner-home-extra">',1)[1].split("</details>",1)[0])
        self.assertNotIn('href="/owner-auto-forecast"', page.split('<details class="owner-home-extra">',1)[0])
        self.assertIn("端末内12種類の記録をバックアップ・復元", page)

    def test_preview_never_links_to_private_only_results_or_auto_draft(self):
        page = self.page(False)
        self.assertEqual([href for href, _ in self.main_nav(page)], [
            "/owner-auto-trial", "/owner-daily-review", "/my-tickets", WIN5_URL
        ])
        self.assertNotIn('href="/owner-100yen-review"', page)
        self.assertNotIn('href="/owner-auto-forecast"', page)
        self.assertIn("補助機能・過去の研究画面を開く", page)
        self.assertIn('href="/owner-backup"', page)

    def test_private_shared_navigation_and_theme(self):
        app = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                          "JRDB_PRIVATE_ENABLED": "1"})
        for path in ("/", "/owner-auto-forecast", "/owner-gmail-setup",
                     "/owner-jvlink-compare", "/owner-backup", "/owner-races",
                     "/my-scorecard", "/my-tickets", "/owner-decision-audit",
                     "/owner-jrdb-day-research", "/day-pipeline", "/jrdb-mail-local", "/owner-win5"):
            with self.subTest(path=path):
                response = call(app, path)
                self.assertEqual(response["status"], "200 OK")
                page = response["body"].decode()
                self.assertEqual(page.count('class="arc-owner-unified-nav"'), 1)
                nav = page.split('class="arc-owner-unified-nav"', 1)[1].split("</nav>", 1)[0]
                self.assertEqual(re.findall(r'href="([^"]+)"', nav), [
                    "/", "/owner-preday-forecast", "/owner-100yen-review", "/owner-gmail-setup"
                ])
                self.assertEqual(nav.count('aria-current="page"'), 1)
                self.assertNotIn("WIN5", nav)
                if path != "/owner-win5":
                    self.assertIn('class="arc-owner-win5-shortcut" href="/owner-win5"', page)
                self.assertEqual(call(app, path, auth="")["status"], "303 See Other")
        for path in ("/app.css", "/owner-auto-forecast.css", "/owner-gmail-setup.css",
                     "/my-tickets.css", "/owner-backup.css"):
            self.assertIn(b".arc-owner-unified-nav", call(app, path)["body"])
            self.assertEqual(call(app, path, auth="")["status"], "401 Unauthorized")
        self.assertNotIn("arc-owner-unified-nav", self.page(False))

    def test_forecast_and_results_have_four_matching_tabs(self):
        app = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1"})
        for path in ("/owner-preday-forecast", "/owner-100yen-review"):
            page = call(app, path)["body"].decode()
            nav = page.split('class="arc-owner-bottom"', 1)[1].split("</nav>", 1)[0]
            self.assertEqual(re.findall(r'href="([^"]+)"', nav), [
                "/", "/owner-preday-forecast", "/owner-100yen-review", "/owner-gmail-setup"
            ])
            self.assertIn('href="' + path + '" aria-current="page"', nav)
            self.assertNotIn("github.io", nav)
            self.assertIn("ホーム", nav)
            self.assertNotIn("WIN5", nav)
            self.assertIn('href="/owner-win5"', page)
        settings = call(app, "/owner-gmail-setup")["body"].decode()
        self.assertIn("旧ホーム・詳細設定", settings)

    def test_native_win5_has_active_tab_and_no_fabricated_prediction(self):
        app = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                          "KEIBA_RENDER_PREVIEW_ONLY": "0", "GITHUB_ACTIONS": "true"})
        response = call(app, "/owner-win5")
        self.assertEqual(response["status"], "200 OK")
        page = response["body"].decode()
        self.assertIn('href="/" aria-current="page">ホーム', page)
        self.assertIn("自動予想は未配信", page)
        self.assertEqual(page.count('<th scope="row">WIN '), 5)
        self.assertIn("旧WIN5記録を開く", page)
        self.assertIn(b".arc-owner-unified-nav", call(app, "/owner-win5.css")["body"])
        self.assertEqual(call(app, "/owner-win5", auth="")["status"], "303 See Other")
        self.assertEqual(call(app, "/owner-win5.css", auth="")["status"], "401 Unauthorized")
        preview = create_app({**SETTINGS, "KEIBA_RENDER_PREVIEW_ONLY": "1"})
        self.assertEqual(call(preview, "/owner-win5")["status"], "404 Not Found")

    def test_home_keeps_release_check_and_other_tools_collapsed(self):
        for private in (True, False):
            page = self.page(private)
            self.assertIn('<summary>その他｜補助機能・過去の研究画面を開く</summary>', page)
            self.assertIn('<details class="owner-release-panel developer-menu">', page)
            self.assertIn('id="deployCheck"', page)
            self.assertIn('id="deployResult"', page)
            self.assertIn('arc-blue-home-20261204', page)

    def test_old_investigation_tools_remain_available_but_collapsed(self):
        page = self.page(True)
        self.assertIn("<summary>旧メニュー・詳しい設定を見る</summary>", page)
        self.assertIn('id="ownerManualSection"', page)
        self.assertIn('id="operatorFactorPanel"', page)
        self.assertIn("Safariとデータが別になることがあります", page)


if __name__ == "__main__":
    unittest.main()
