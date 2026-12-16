"""Synthetic WIN5 schedule fixtures; no external HTTP requests."""
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_win5_schedule import parse_schedule, next_schedule, announced_schedules, Win5ScheduleError
from private_service import create_app
from test_private_service import SETTINGS, call

TODAY = date(2026, 12, 15)
TARGETS = ["阪神10R", "中山10R", "中京11R", "阪神11R", "中山11R"]


def fixture():
    def row(day, deadline, races):
        return "<tr>" + "".join("<td>" + v + "</td>" for v in
                               [day, deadline, *races]) + "</tr>"
    return ("<h2>2027年1月24日（日曜）までのWIN5対象レース</h2>"
            "<table><tr><th>月日</th><th>発売締切時刻</th>" +
            "".join('<th><img alt="ウインファイブ">' + str(n) + "レース</th>"
                    for n in range(1, 6)) + "</tr>" +
            row("12月13日（日曜）", "14時45分", TARGETS) +
            row("12月19日（土曜）", "", TARGETS) +
            row("12月20日（日曜）", "", [TARGETS[1], TARGETS[0], *TARGETS[2:]]) +
            row("1月11日（祝日・月曜）", "", TARGETS) +
            row("1月24日（日曜）", "", TARGETS) + "</table>")


class Win5ScheduleTests(unittest.TestCase):
    def test_year_boundary_and_blank_deadline(self):
        days = parse_schedule(fixture(), TODAY)
        self.assertEqual([d["date"] for d in days],
                         ["2026-12-19", "2026-12-20", "2027-01-11", "2027-01-24"])
        self.assertIsNone(days[0]["announcedDeadline"])
        self.assertEqual(days[0]["races"][0], {"track": "阪神", "race": 10})
        self.assertEqual(next_schedule(today=TODAY, fetch_html=fixture), days[0])

    def test_invalid_source_fails_closed(self):
        for html in (fixture().replace("12月19日（土曜）", "12月19日（日曜）"),
                     fixture().replace("中京11R", "阪神10R"),
                     fixture().replace("2027年1月24日", "2026年1月24日"),
                     fixture().replace("発売締切時刻", "不明")):
            with self.subTest(html=html):
                with self.assertRaises(Win5ScheduleError):
                    parse_schedule(html, TODAY)
                self.assertIsNone(next_schedule(today=TODAY, fetch_html=lambda: html))

    def test_page_renders_schedule_only_in_authenticated_owner(self):
        app = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                          "KEIBA_RENDER_PREVIEW_ONLY": "0", "GITHUB_ACTIONS": "false"})
        schedules = announced_schedules(today=TODAY, fetch_html=fixture)
        with patch("private_service.win5_announced_schedules", return_value=schedules) as read:
            self.assertEqual(call(app, "/owner-win5", auth="")["status"], "303 See Other")
            read.assert_not_called()
            html = call(app, "/owner-win5")["body"].decode()
            read.assert_called_once()
            self.assertIn("対象日：2026-12-19", html)
            self.assertIn("公表締切：未確認", html)
            self.assertIn("阪神 10R", html)
            self.assertIn("自動予想は未確認", html)
            self.assertEqual(html.count("<td>—</td>"), 5)
            self.assertIn('/owner-win5?date=2026-12-20', html)
            sunday = call(app, "/owner-win5", QUERY_STRING="date=2026-12-20")["body"].decode()
            self.assertIn("対象日：2026-12-20", sunday)
            self.assertIn("中山 10R", sunday)
            self.assertLess(sunday.index("中山 10R"), sunday.index("阪神 10R"))
            missing = call(app, "/owner-win5", QUERY_STRING="date=2026-12-21")["body"].decode()
            self.assertIn("選択日のWIN5対象レース：未確認", missing)
            self.assertNotIn("対象日：2026-12-19", missing)
            self.assertEqual(call(app, "/owner-win5", QUERY_STRING="date=bad")["status"], "400 Bad Request")
        ci = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                         "KEIBA_RENDER_PREVIEW_ONLY": "0", "GITHUB_ACTIONS": "true"})
        with patch("private_service.win5_announced_schedules") as read:
            self.assertIn("自動予想は未配信", call(ci, "/owner-win5")["body"].decode())
            read.assert_not_called()
