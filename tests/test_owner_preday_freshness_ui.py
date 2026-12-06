"""Owner forecast must not show old races as if they were current."""
import sys
import json
from datetime import datetime, timezone, timedelta
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_preday_forecast_ui import HTML, JS, with_chat_reference
from private_service import HTML as HOME


class OwnerForecastFreshnessTests(unittest.TestCase):
    def test_chat_reference_is_separate_date_limited_and_never_changes_forecast(self):
        jst = timezone(timedelta(hours=9))
        now = datetime(2026, 12, 6, 14, 32, tzinfo=jst)
        data = {"date":"2026-12-06","track":"中京","race":11,"time":"15:40",
                "first":[11,5],"second":[11,5,12,10,13],"third":[11,5,12,10,13,7,4]}
        page = with_chat_reference(HTML, json.dumps(data), now=now)
        self.assertIn("チャット分析版（別枠・参考）", page)
        self.assertIn("参考組合せ 40点", page)
        self.assertIn("4,000円", page)
        self.assertIn("既存予想・収支には反映しません", page)
        self.assertNotIn("fpChatReference", JS)
        self.assertEqual(with_chat_reference(HTML,json.dumps(data),now=now+timedelta(days=1)),HTML)
        self.assertIn("発走予定時刻を経過",with_chat_reference(HTML,json.dumps(data),now=now+timedelta(hours=2)))
        for bad in ({**data,"track":"<script>"},{**data,"first":[11,11]},
                    {**data,"third":list(range(1,19))}):
            self.assertEqual(with_chat_reference(HTML,json.dumps(bad),now=now),HTML)

    def test_stale_races_hidden_before_any_cards_are_rendered(self):
        self.assertIn("function todayJst()", JS)
        self.assertIn("timeZone:'Asia/Tokyo'", JS)
        self.assertIn("if(current.date<todayJst())", JS)
        self.assertIn("古い暫定予想は非表示", JS)
        self.assertLess(JS.index("if(current.date<todayJst())"),
                        JS.index("for(const r of rows)"))
        self.assertIn("host.replaceChildren();", JS)
        self.assertIn("if(current&&current.date>safe.date)", JS)

    def test_refreshes_after_ios_webapp_resumes(self):
        self.assertIn("document.addEventListener('visibilitychange',refreshOnReturn)", JS)
        self.assertIn("window.addEventListener('pageshow'", JS)
        self.assertIn("nextAutoCheck=Date.now()+60000", JS)
        self.assertIn("credentials:'same-origin',cache:'no-store'", JS)

    def test_home_opens_private_forecast_first_without_hardcoded_day(self):
        self.assertLess(HOME.index('href="/owner-preday-forecast"'),
                        HOME.index('href="/my-scorecard"'))
        self.assertIn("登録済みなら自動表示", HOME)
        self.assertIn("正式10項目とJRA公式照合は未完成", HOME)
        self.assertNotIn("④ 11月7日・前日予想36R", HOME)
        self.assertIn("過去の開催日の予想は自動的に非表示", HTML)

    def test_race_navigation_not_buried_under_diagnostics(self):
        start = HTML.index('<details class="forecast-tools" id="fpTools">')
        nav = HTML.index('id="fpVenueTabs"')
        self.assertLess(start, HTML.index('id="fpFreezeAll"'))
        self.assertLess(HTML.index('id="fpJraAdvance"'), nav)
        self.assertIn('</details><div class="venue-tabs"', HTML[start:nav])
        self.assertIn('id="fpRaces"', HTML[nav:])
        self.assertIn('ARC RACE｜本人用の前日予想', HTML)


if __name__ == "__main__":
    unittest.main()
