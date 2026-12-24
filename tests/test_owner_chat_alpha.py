import copy
import json
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_chat_alpha import SCHEMA, PREFIX, load_chat_alpha, ChatAlphaError, configured
from private_service import create_app
from test_private_service import SETTINGS, call

DAY="2026-11-08"
NOW=datetime.fromisoformat("2026-11-08T10:00:00+09:00")
KEY=PREFIX+"20261108"

def fixture():
    return {"schema":SCHEMA,"date":DAY,"races":[{
        "track":"京都","race":1,"time":"12:00","field":9,
        "stage":"preday","observedAt":None,"authoredAt":"2026-11-07T17:00:00+09:00",
        "basis":{"first":[2,4],"second":[2,4,5,1,3,6],"third":[2,4,5,1,3,6],"points":40},
        "promote":5,"demote":4,"factor":"pace","reason":"試験用の展開根拠",
        "reviewThrough":"2026-11-01","lesson":"試験用の過去の反省仮説"}]}

class AlphaTests(unittest.TestCase):
    def settings(self,feed=None):
        return {**SETTINGS,"KEIBA_RENDER_PRIVATE_ONLY":"1",KEY:json.dumps(feed or fixture())}

    def test_same_budget_independent_alternative(self):
        f=fixture()
        v=load_chat_alpha(self.settings(f),DAY,now=NOW)
        r=v["races"][0]
        self.assertEqual(r["basis"]["first"],[2,4])
        self.assertEqual(r["alternative"]["first"],[2,5])
        self.assertEqual(r["alternative"]["points"],40)
        self.assertEqual(r["changedTickets"],20)
        for flag in ("formalScoreReady","resultComparisonReady","pastLessonVerified",
                     "actualPurchase","existingReceiptsChanged","predictionReady"):
            self.assertFalse(v[flag])
        self.assertEqual(f,fixture())

    def test_reject_invalid_or_posthoc_input(self):
        for key,value in (("promote",9),("demote",5),("factor","paddock"),
                          ("reviewThrough",DAY),("reason","人気で加点"),
                          ("authoredAt","2026-11-08T12:01:00+09:00"),("observedAt","09:50")):
            f=fixture()
            f["races"][0][key]=value
            with self.subTest(key=key),self.assertRaises(ChatAlphaError):
                load_chat_alpha(self.settings(f),DAY,now=NOW)
        f=fixture()
        f["races"].append(copy.deepcopy(f["races"][0]))
        with self.assertRaises(ChatAlphaError):
            load_chat_alpha(self.settings(f),DAY,now=NOW)
        f=fixture()
        f["races"][0]["basis"]["points"]=41
        with self.assertRaises(ChatAlphaError):
            load_chat_alpha(self.settings(f),DAY,now=NOW)
        self.assertEqual(load_chat_alpha(self.settings(),DAY,now=datetime.fromisoformat(
            "2026-11-08T12:00:00+09:00"))["raceCount"],0)
        self.assertIsNone(load_chat_alpha(self.settings(),"2026-11-09",now=NOW))

    def test_paddock_requires_observation_before_analysis(self):
        f=fixture()
        r=f["races"][0]
        r.update(stage="paddock",observedAt="11:45",authoredAt="2026-11-08T11:46:00+09:00")
        clock=datetime.fromisoformat("2026-11-08T11:50:00+09:00")
        self.assertEqual(load_chat_alpha(self.settings(f),DAY,now=clock)["raceCount"],1)
        r["authoredAt"]="2026-11-08T11:40:00+09:00"
        with self.assertRaises(ChatAlphaError):
            load_chat_alpha(self.settings(f),DAY,now=clock)

    def test_owner_only_no_write_route(self):
        settings=self.settings()
        self.assertTrue(configured(settings))
        app=create_app(settings)
        q="date="+DAY
        with patch("private_service._now_in_jst",return_value=NOW.isoformat()):
            path="/api/owner-chat-alpha"
            self.assertEqual(call(app,path,auth="",QUERY_STRING=q)["status"],"401 Unauthorized")
            self.assertEqual(call(app,path,HTTP_X_KEIBA_REQUEST="",QUERY_STRING=q)["status"],"403 Forbidden")
            self.assertEqual(call(app,path,method="POST",QUERY_STRING=q)["status"],"404 Not Found")
            result=call(app,path,QUERY_STRING=q)
            self.assertEqual(result["status"],"200 OK")
            self.assertEqual(json.loads(result["body"])["comparison"]["raceCount"],1)
            self.assertTrue(json.loads(call(app,"/api/owner-preday-forecast")["body"])["chatAlphaEnabled"])
            self.assertEqual(call(create_app({**settings,"KEIBA_RENDER_PRIVATE_ONLY":"0"}),
                                  path,QUERY_STRING=q)["status"],"404 Not Found")

if __name__=="__main__":
    unittest.main()
