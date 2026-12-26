import json
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_stage_forecast import SCHEMA,PREFIX,validate_stage_feed,fetch_stage_forecasts
from owner_mail_bridge import BridgeUnavailable
from private_service import create_app
from test_private_service import call,SETTINGS

DAY="2026-11-08"
NOW=datetime.fromisoformat("2026-11-08T11:50:00+09:00")
KEY=PREFIX+"20261108"
def sample():
    return {"ok":True,"schema":SCHEMA,"date":DAY,"early":[{
        "track":"京都","race":1,"time":"12:00","field":9,
        "receivedAt":"2026-11-05T12:00:00.000Z",
        "lead":"テストア","next":"テストイ","third":"テストウ",
        "support":["テストエ","テストオ","テストカ"]}],"final":[{
        "track":"京都","race":1,"time":"12:00","receivedAt":"2026-11-08T02:45:00.000Z",
        "lead":4,"next":3,"third":2,"support":[1,5,6],"paddock":[3,2,4]}]}
class StageTests(unittest.TestCase):
    def test_stages_and_cutoff(self):
        feed=sample()
        r=validate_stage_feed(feed,DAY,now=NOW)
        self.assertEqual(r["early"][0]["formation"]["first"],["テストア","テストイ"])
        self.assertEqual(r["final"][0]["formation"]["first"],[4,3])
        self.assertEqual(r["final"][0]["formation"]["points"],40)
        self.assertFalse(r["actualPurchase"])
        self.assertEqual(validate_stage_feed(feed,DAY,now=datetime.fromisoformat(
            "2026-11-08T12:00:00+09:00"))["finalCount"],0)
        for k,v in [("receivedAt","2026-11-08T02:59:00.000Z"),("lead",3),("paddock",[3,3,4])]:
            bad=sample();bad["final"][0][k]=v
            with self.assertRaises(BridgeUnavailable):validate_stage_feed(bad,DAY,now=NOW)

    def test_optional_final_percentile_requires_exact_edition(self):
        feed=sample()
        index={"method":"final-total-midrank-percentile-v1","field":9,
               "receivedAt":"2026-11-08T02:45:02.000Z",
               "horses":[{"number":n,"index":v} for n,v in
                         [(1,50),(2,88),(3,88),(4,100),(5,25),(6,0)]]}
        feed["final"][0]["finalIndex"]=index
        checked=validate_stage_feed(feed,DAY,now=NOW)
        self.assertEqual(checked["final"][0]["finalIndex"],index)
        self.assertEqual(checked["final"][0]["formation"]["points"],40)
        for change in ({"receivedAt":"2026-11-08T02:42:00.000Z"},
                       {"receivedAt":"2026-11-08T02:51:00.000Z"},
                       {"field":5},{"method":"raw"},
                       {"horses":index["horses"][:-1]},
                       {"horses":[{**index["horses"][0],"raw":77}]+index["horses"][1:]},
                       {"horses":[{**index["horses"][0],"index":101}]+index["horses"][1:]}):
            with self.subTest(change=change):
                bad=sample()
                bad["final"][0]["finalIndex"]={**index,**change}
                report=validate_stage_feed(bad,DAY,now=NOW)
                self.assertEqual(report["finalCount"],1)
                self.assertNotIn("finalIndex",report["final"][0])
        self.assertEqual(validate_stage_feed(feed,DAY,now=datetime.fromisoformat(
            "2026-11-08T12:00:00+09:00"))["finalCount"],0)

    def test_private_fallback_only_early_and_3_days(self):
        f=sample();f["final"]=[]
        settings={**SETTINGS,"KEIBA_RENDER_PRIVATE_ONLY":"1",KEY:json.dumps(f)}
        now=datetime.fromisoformat("2026-11-05T22:00:00+09:00")
        self.assertEqual(fetch_stage_forecasts(settings,DAY,now=now)["earlyCount"],1)
        self.assertIsNone(fetch_stage_forecasts({**settings,"KEIBA_RENDER_PRIVATE_ONLY":"0"},DAY,now=now))
        f=sample();settings[KEY]=json.dumps(f)
        self.assertIsNone(fetch_stage_forecasts(settings,DAY,now=NOW))

    def test_authenticated_read_only(self):
        f=sample();f["final"]=[]
        app=create_app({**SETTINGS,"KEIBA_RENDER_PRIVATE_ONLY":"1",KEY:json.dumps(f)})
        with patch("private_service._now_in_jst",return_value=NOW.isoformat()):
            path="/api/owner-stage-forecast";q="date="+DAY
            self.assertEqual(call(app,path,auth="",QUERY_STRING=q)["status"],"401 Unauthorized")
            self.assertEqual(call(app,path,method="POST",QUERY_STRING=q)["status"],"404 Not Found")
            out=call(app,path,QUERY_STRING=q)
            self.assertEqual(out["status"],"200 OK")
            self.assertEqual(json.loads(out["body"])["stage"]["earlyCount"],1)
            self.assertTrue(json.loads(call(app,"/api/owner-preday-forecast")["body"])["stageForecastEnabled"])
if __name__=="__main__":unittest.main()
