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

    def test_preoff_final_archive_fallback_preserves_original_and_index(self):
        from owner_mail_bridge import BRIDGE_URL,BRIDGE_TOKEN
        settings={**SETTINGS,"KEIBA_RENDER_PRIVATE_ONLY":"1",BRIDGE_URL:
            "https://script.google.com/macros/s/AKfycABCDEFGHIJKLMNOPQRSTUVWXYabcdefghijklmno/exec",
            BRIDGE_TOKEN:"synthetic-token-0123456789ABCDEFG"}
        early=sample();early["final"]=[]
        settings[KEY]=json.dumps(early)
        f={"first":[4,3],"second":[4,3,2,1,5,6],"third":[4,3,2,1,5,6],"points":40}
        snap={"version":"arc-mail-reference-receipt-v1","date":DAY,"track":"京都","race":1,
              "sourceKind":"jrdb-final-reference-locked","lockedAt":"2026-11-08T02:46:00.000Z",
              "scheduledOffAt":"2026-11-08T03:00:00.000Z","receivedAt":"2026-11-08T02:45:00.000Z",
              "field":9,"formation":f,"paddock":[3,2,4],"referenceOnly":True,
              "formalScoreReady":False,"officialJraVerified":False,"actualPurchase":False,
              "index":{"method":"final-total-midrank-percentile-v1","receivedAt":"2026-11-08T02:45:00.000Z",
                       "horses":[{"number":n,"index":i} for n,i in [(1,50),(2,88),(3,88),(4,100),(5,25),(6,0)]]}}
        archive={"ok":True,"schema":"arc-race-google-archive-v1","kind":"referenceFinal","date":DAY,
                 "receipts":[{"snapshot":snap,"signature":"a"*64}]}
        calls=[]
        class Response:
            def __init__(self,doc):self.doc=doc
            def __enter__(self):return self
            def __exit__(self,*_):pass
            def read(self,n):return json.dumps(self.doc).encode()
        def opener(req,timeout):
            action=json.loads(req.data)["action"];calls.append(action)
            if action=="archive_read":return Response(archive)
            raise TimeoutError("synthetic slow stage")
        # Already sealed current archive must display without the slow Gmail scan.
        checked=fetch_stage_forecasts(settings,DAY,now=NOW,opener=opener)
        self.assertEqual(calls,["archive_read"])
        self.assertEqual(checked["earlyCount"],1)
        self.assertEqual(checked["finalCount"],1)
        self.assertEqual(checked["final"][0]["formation"],f)
        self.assertEqual(checked["final"][0]["finalIndex"]["field"],9)
        self.assertNotIn("signature",json.dumps(checked))
        # Without a cached early report the archive still rescues a timeout.
        calls.clear()
        checked=fetch_stage_forecasts({k:v for k,v in settings.items() if k!=KEY},DAY,now=NOW,opener=opener)
        self.assertEqual(calls,["stage_forecasts","archive_read"])
        self.assertEqual(checked["finalCount"],1)
        # Never show a fixed past-start final as a current prediction.
        checked=fetch_stage_forecasts(settings,DAY,now=datetime.fromisoformat(
            DAY+"T12:00:00+09:00"),opener=opener)
        self.assertEqual(checked["finalCount"],0)
        snap["formation"]["points"]=41
        checked=fetch_stage_forecasts(settings,DAY,now=NOW,opener=opener)
        self.assertEqual(checked["finalCount"],0)

    def test_partial_archive_does_not_hide_new_final_mail(self):
        from owner_mail_bridge import BRIDGE_URL, BRIDGE_TOKEN
        early=sample();early["final"]=[]
        early["early"].append({**early["early"][0],"race":2,"time":"12:15"})
        settings={**SETTINGS,"KEIBA_RENDER_PRIVATE_ONLY":"1",KEY:json.dumps(early),
                  BRIDGE_URL:"https://script.google.com/macros/s/AKfycABCDEFGHIJKLMNOPQRSTUVWXYabcdefghijklmno/exec",
                  BRIDGE_TOKEN:"synthetic-token-0123456789ABCDEFG"}
        feed=sample()
        first=validate_stage_feed(feed,DAY,now=NOW)["final"][0]
        archived={**first,"finalIndex":{"method":"final-total-midrank-percentile-v1",
            "field":9,"receivedAt":first["receivedAt"],"horses":[
                {"number":n,"index":v} for n,v in [(1,50),(2,88),(3,88),(4,100),(5,25),(6,0)]]}}
        feed["early"]=early["early"]
        feed["final"]=[{**feed["final"][0],"race":2,"time":"12:15",
                        "receivedAt":"2026-11-08T02:49:00.000Z"}]
        calls=[]
        class Response:
            def __enter__(self):return self
            def __exit__(self,*_):pass
            def read(self,n):return json.dumps(feed).encode()
        def opener(req,timeout):
            calls.append(json.loads(req.data)["action"])
            return Response()
        with patch("owner_stage_forecast._archived_final_report",return_value=[archived]):
            checked=fetch_stage_forecasts(settings,DAY,now=NOW,opener=opener)
        self.assertEqual(calls,["stage_forecasts"])
        self.assertEqual(checked["finalCount"],2)
        actual={r["race"]:r for r in checked["final"]}
        self.assertEqual(actual[1],archived)
        self.assertEqual(actual[2]["observedAt"],"11:49")
        self.assertEqual(checked["earlyCount"],2)
        self.assertFalse(checked["formalScoreReady"])
        self.assertEqual(checked["newJrdbApiRequests"],0)

    def test_fast_path_requires_matching_imminent_coordinates(self):
        from owner_stage_forecast import _can_use_archive_without_live_mail
        stored=validate_stage_feed(sample(),DAY,now=NOW)
        a={**stored["final"][0],"finalIndex":{}}
        self.assertTrue(_can_use_archive_without_live_mail(stored,[a],DAY,NOW))
        self.assertFalse(_can_use_archive_without_live_mail(stored,[],DAY,NOW))
        self.assertFalse(_can_use_archive_without_live_mail(stored,[{**a,"time":"12:10"}],DAY,NOW))
        self.assertFalse(_can_use_archive_without_live_mail(stored,[{**a,"race":2}],DAY,NOW))
        self.assertFalse(_can_use_archive_without_live_mail(
            stored,[a],DAY,datetime.fromisoformat(DAY+"T11:25:00+09:00")))

    def test_schedule_conflict_withholds_final_not_other_races(self):
        from owner_stage_forecast import _with_archived_final
        report=validate_stage_feed(sample(),DAY,now=NOW)
        fixed={**report["final"][0],"time":"12:10"}
        untouched={**report["final"][0],"race":2}
        report["final"].append(untouched);report["finalCount"]=2
        checked=_with_archived_final(report,[fixed])
        self.assertEqual(checked["final"],[untouched])
        self.assertEqual(checked["finalCount"],1)
        self.assertEqual(report["finalCount"],2)
        self.assertEqual(fixed["time"],"12:10")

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

