"""Owner forecast must not show old races as if they were current."""
import sys
import json
from datetime import datetime, timezone, timedelta
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_preday_forecast_ui import (HTML, JS, with_chat_reference,
                                      chat_reference_history, with_current_chat_references)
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
        self.assertIn("chat.hidden=requestedDay!==todayJst()", JS)
        self.assertNotIn("チャット分析版（別枠・参考）", JS)
        self.assertEqual(with_chat_reference(HTML,json.dumps(data),now=now+timedelta(days=1)),HTML)
        self.assertIn("発走予定時刻を経過",with_chat_reference(HTML,json.dumps(data),now=now+timedelta(hours=2)))
        for bad in ({**data,"track":"<script>"},{**data,"first":[11,11]},
                    {**data,"third":list(range(1,19))}):
            self.assertEqual(with_chat_reference(HTML,json.dumps(bad),now=now),HTML)

    def test_chat_comparison_uses_only_same_date_race_and_time(self):
        now = datetime(2026,12,6,16,8,tzinfo=timezone(timedelta(hours=9)))
        item = {"date":"2026-12-06","track":"中京","race":11,"time":"15:40",
                "first":[11,5],"second":[11,5,12,10,13],"third":[11,5,12,10,13,7,4]}
        race = {"track":"中京","race":11,"time":"15:40","course":"ダ1800","field":16,
                "rank":[11,5,12,10,13,7,4],"first":[11,5],"second":[11,5,12,10,13],
                "third":[11,5,12,10,13,7,4],"points":40,"confidence":3,"status":"買い候補",
                "headNames":[None,None],"note":"研究用","provisional":True,
                "jraOfficialConfirmed":False,"fullFactorVerified":False}
        forecast = {"schema":"keiba-nine-private-preday-review-v1","date":item["date"],"races":[race]}
        page = with_chat_reference(HTML,json.dumps(item),forecast=forecast,now=now)
        self.assertIn("共通 40点／チャットのみ 0点／ARCのみ 0点",page)
        self.assertIn("発走予定時刻を経過",page)
        for other in ({**forecast,"date":"2026-12-05"},
                      {**forecast,"races":[{**race,"race":10}]},
                      {**forecast,"races":[{**race,"time":"15:45"}]},
                      {**forecast,"races":[{**race,"points":41}]}):
            page = with_chat_reference(HTML,json.dumps(item),forecast=other,now=now)
            self.assertIn("比較は保留",page)
            self.assertNotIn("共通 40点",page)
        other = {**race,"rank":[5,11,12,10,13,7,4],
                 "first":[5],"second":[5,11,12,10,13],"third":[5,11,12,10,13,7,4],
                 "headNames":[None],"points":20}
        page = with_chat_reference(HTML,json.dumps(item),forecast={**forecast,"races":[other]},now=now)
        self.assertIn("共通 20点／チャットのみ 20点／ARCのみ 0点",page)

    def test_chat_history_separates_days_and_rejects_invalid_archive(self):
        now = datetime(2026,12,7,9,0,tzinfo=timezone(timedelta(hours=9)))
        item = {"date":"2026-12-06","track":"中京","race":11,"time":"15:40",
                "first":[11,5],"second":[11,5,12,10,13],"third":[11,5,12,10,13,7,4]}
        other = {**item,"date":"2026-12-05","track":"阪神"}
        raw = json.dumps([item,other])
        page = chat_reference_history(raw,selected_day="2026-12-06",now=now)
        self.assertIn("中京11R",page)
        self.assertNotIn("阪神11R",page)
        self.assertIn("発走予定時刻を経過",page)
        self.assertIn("chat_date=2026-12-05",page)
        self.assertNotIn("<script",page)
        self.assertNotIn("fpFreeze",page)
        self.assertEqual(with_chat_reference(HTML,json.dumps(item),now=now),HTML)
        self.assertIn("中京11R",chat_reference_history(json.dumps(item),now=now))
        for bad in ([item,item],[item,{**other,"date":"2026-12-08"}],
                    [item,{**other,"track":"<script>"}]):
            view = chat_reference_history(json.dumps(bad),now=now)
            self.assertNotIn("中京11R",view)
            self.assertIn("形式を確認できません",view)
        self.assertNotIn("中京11R",chat_reference_history(raw,selected_day="<script>",now=now))

    def test_current_chat_reference_set_filters_and_groups_validated_today(self):
        now = datetime(2026,12,6,16,8,tzinfo=timezone(timedelta(hours=9)))
        item = {"date":"2026-12-06","track":"中京","race":11,"time":"15:40",
                "first":[11,5],"second":[11,5,12,10,13],"third":[11,5,12,10,13,7,4]}
        other = {**item,"track":"阪神","race":12}
        old = {**item,"date":"2026-12-05","track":"中山"}
        page = with_current_chat_references(HTML,json.dumps([item,other,old]),now=now)
        self.assertIn("登録済み 2R",page)
        self.assertIn("中京11R｜チャット分析",page)
        self.assertIn("阪神12R｜チャット分析",page)
        self.assertNotIn("中山11R｜チャット分析",page)
        self.assertEqual(page.count('id="fpChatReference"'),1)
        self.assertEqual(page.count("参考組合せ 40点"),2)
        self.assertIn("発走予定時刻を経過",page)
        self.assertIn("登録済み 1R",with_current_chat_references(HTML,json.dumps(item),now=now))
        for invalid in ([item,item],[item,{**old,"race":13}],[item,{**other,"date":"2026-12-07"}]):
            self.assertEqual(with_current_chat_references(HTML,json.dumps(invalid),now=now),HTML)
        self.assertEqual(with_current_chat_references(HTML,json.dumps(old),now=now),HTML)

    def test_stale_races_hidden_before_any_cards_are_rendered(self):
        self.assertIn("function todayJst()", JS)
        self.assertIn("timeZone:'Asia/Tokyo'", JS)
        self.assertIn("if(current.date<todayJst()&&!requestedDay)", JS)
        self.assertIn("requestedDay?current.date===requestedDay:current.date>=todayJst()", JS)
        self.assertIn("古い暫定予想は非表示", JS)
        self.assertLess(JS.index("if(current.date<todayJst()&&!requestedDay)"),
                        JS.index("for(const r of rows)"))
        self.assertIn("host.replaceChildren();", JS)
        self.assertIn("if(current&&current.date>safe.date&&(!requestedDay||safe.date!==requestedDay))", JS)

    def test_refreshes_after_ios_webapp_resumes(self):
        self.assertIn("document.addEventListener('visibilitychange',refreshOnReturn)", JS)
        self.assertIn("window.addEventListener('pageshow'", JS)
        self.assertIn("nextAutoCheck=Date.now()+60000", JS)
        self.assertIn("credentials:'same-origin',cache:'no-store'", JS)

    def test_home_opens_private_forecast_first_without_hardcoded_day(self):
        self.assertLess(HOME.index('href="/owner-preday-forecast"'),
                        HOME.index('href="/my-scorecard"'))
        self.assertIn("登録済みなら自動表示", HOME)
        self.assertIn("正式10項目・JRA公式結果照合・自動購入は未完成", HOME)
        self.assertNotIn("④ 11月7日・前日予想36R", HOME)
        self.assertIn("過去の開催日は日付を選んで保存済み記録のみ閲覧", HTML)
        self.assertIn('id="fpDay" type="date"', HTML)
        self.assertIn("location.assign('/owner-preday-forecast?date='", JS)

    def test_race_navigation_not_buried_under_diagnostics(self):
        nav = HTML.index('id="fpVenueTabs"')
        races = HTML.index('id="fpRaces"')
        save = HTML.index('id="fpFreezeAll"')
        admin = HTML.index('<details class="arc-admin" id="arcResearchSettings">')
        start = HTML.index('<details class="forecast-tools" id="fpTools">')
        self.assertLess(nav, races)
        self.assertLess(races, save)
        self.assertLess(save, admin)
        self.assertLess(admin, HTML.index('id="arcArchiveFallback"'))
        self.assertLess(HTML.index('id="arcArchiveFallback"'), start)
        self.assertLess(admin, start)
        self.assertLess(start, HTML.index('id="fpJraAdvance"'))
        self.assertLess(admin, HTML.index('id="fpRefresh"'))
        self.assertNotIn('<details class="arc-admin" open', HTML)
        self.assertIn('ARC RACE｜本人用の前日予想', HTML)


if __name__ == "__main__":
    unittest.main()
