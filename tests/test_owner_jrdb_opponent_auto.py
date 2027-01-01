"""Synthetic tests: no provider connection, keys, licensed rows or Windows host."""
from datetime import date, datetime
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from xml.etree import ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import owner_jrdb_opponent_auto as a
from test_owner_jrdb_opponent_signal import fixture
from test_owner_jrdb_opponent_shadow import roster


class AutomaticOpponentTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.now=datetime(2025,1,1,19,tzinfo=a.JST)

    def test_atomic_no_replace(self):
        path=self.root/"x.json"
        a.atomic_write(path,b"original",exclusive=True)
        with self.assertRaises(FileExistsError):a.atomic_write(path,b"new",exclusive=True)
        self.assertEqual(path.read_bytes(),b"original")
        self.assertEqual(list(self.root.iterdir()),[path])

    def test_strict_api_projection(self):
        p,_=roster()
        d=date(2025,1,2)
        rows=a.project_rows("tra",[{**p,"post_time":"0950","headcount":"4","irrelevant":"discard"}],d,d)
        self.assertEqual(rows[0]["headcount"],4)
        self.assertNotIn("irrelevant",rows[0])
        for invalid in ([{**p,"racedate":"20250103"}],[{"racedate":"20250102"}]):
            with self.assertRaises(a.Hold):a.project_rows("tra",invalid,d,d)
        with self.assertRaises(a.Hold):a.project_rows("tra",[p],d,d,limit=1)

    def test_api_transport_and_pause(self):
        state=self.root/"budget.json";seen=[]
        p,_=roster()
        d=date(2025,1,2)
        class Opener:
            def open(_,req,timeout):
                seen.append((req.get_method(),req.full_url,req.data,req.get_header("X-user-key")))
                return io.BytesIO(json.dumps({"result":{"status":"success","data":[p]}}).encode())
        api=a.API({"api_key":"synthetic","auth_key":"synthetic-test"},state,clock=lambda:self.now,opener=Opener(),delay=lambda _:None)
        result=api.fetch("tra",d)
        self.assertEqual(result[0]["racekey"],"05250101")
        self.assertEqual(seen[0][0],"POST")
        self.assertTrue(seen[0][1].startswith(a.ENDPOINT+"tra?"))
        self.assertEqual(json.loads(seen[0][2]),{"racedate":"20250102"})
        self.assertEqual(json.loads(state.read_text())["count"],1)
        class Failing:
            def open(_,req,timeout):raise HTTPError(req.full_url,429,"synthetic",{},None)
        api.opener=Failing()
        with self.assertRaisesRegex(a.Hold,"API_AUTH_OR_RATE_LIMIT"):api.fetch("tra",d)
        with self.assertRaisesRegex(a.Hold,"API_PAUSED"):api.fetch("tra",d)
        self.assertEqual(json.loads(state.read_text())["count"],2)
        a.atomic_write(state,a.json_bytes({"date":self.now.date().isoformat(),"count":24,"blocked":False}))
        with self.assertRaisesRegex(a.Hold,"API_DAILY_LIMIT"):api.fetch("tra",d)

    def test_closed_month_cache_and_current_month(self):
        calls=[]
        class API:
            def fetch(_,k,start,end):
                calls.append((k,start,end));return []
        cache=self.root/"history";today=date(2025,3,20)
        a.current_history(API(),cache,2025,date(2025,3,19),today)
        self.assertEqual(len(calls),12)
        self.assertEqual(len(list(cache.glob("*.json"))),2)
        calls.clear()
        a.current_history(API(),cache,2025,date(2025,3,19),today)
        self.assertEqual(len(calls),4)
        self.assertTrue(all(start.month==3 for _,start,_ in calls))

    def test_immutable_success_and_no_missing_archive_calls(self):
        target=date(2025,1,2);reports=self.root/"reports";reports.mkdir()
        p,entries=roster()
        p={**p,"post_time":"0950"}
        past,current=fixture()
        calls=[];logs=[]
        class API:
            def fetch(_,ep,start,end=None):
                calls.append((ep,start,end))
                return [p] if ep=="tra" else entries if ep=="tky" else []
        a.process(API(),self.root,reports,self.root/"cache",self.now,logs.append,clock=lambda:self.now)
        self.assertEqual(calls,[])
        self.assertIn("PREVIOUS_YEAR_ARCHIVE_WAIT",logs[0])
        for k in a.REQUIRED_LOCAL:(self.root/f"{k}_2024.parquet").touch()
        # Stub final established scorer; separately test the actual preview below.
        with patch.object(a,"archive_sources",return_value=past),patch.object(a,"build_report",return_value=b'{"fixture":true}'):
            a.process(API(),self.root,reports,self.root/"cache",self.now,logs.append,clock=lambda:self.now)
        path=a.output_path(reports,target)
        self.assertEqual(path.read_bytes(),b'{"fixture":true}')
        calls.clear()
        a.process(API(),self.root,reports,self.root/"cache",self.now,logs.append,clock=lambda:self.now)
        self.assertEqual(calls,[])
        self.assertTrue(logs[-1].endswith("EXISTS_UNCHANGED"))

    def test_roster_and_time_reject(self):
        p,e=roster();past,current=fixture();target=date(2025,1,2)
        self.assertTrue(a.before_first_start([{**p,"post_time":"0950"}],target,self.now))
        self.assertFalse(a.before_first_start([{**p,"post_time":"0950"}],target,datetime(2025,1,2,10,tzinfo=a.JST)))
        self.assertFalse(a.before_first_start([p],target,self.now))
        with self.assertRaisesRegex(a.Hold,"CURRENT_ROSTER_WAIT"):
            a.build_report(target,[p],e[:-1],{2024:past,2025:current},date(2025,1,1))
        with self.assertRaisesRegex(a.Hold,"FULL_FIELD_HISTORY_WAIT"):
            a.build_report(target,[p],e,{2024:past,2025:current},date(2025,1,1))

    def test_actual_full_history_report_has_no_identifiers(self):
        from owner_jrdb_bulk_audit import PAYOUT,REFUND
        past={k:[] for k in a.REQUIRED_LOCAL}
        p,e=roster()
        for i,day in enumerate(("20241201","20241208","20241215","20241222"),1):
            key=f"0524110{i}"
            past["dra"].append({"racedate":day,"racekey":key,"headcount":4,"track_type":"1","distance":1600})
            for h in e:
                row={**h,"racedate":day,"racekey":key}
                past["dky"].append(row)
                past["dse"].append({**row,"order_of_finish":h["horse_number"],"trouble_classification":"0"})
            past["dhj"].append({"racedate":day,"racekey":key,**dict.fromkeys(PAYOUT+REFUND),
                "trifecta_number_1":"010203","trifecta_payoff_1":12340})
        output=a.build_report(date(2025,1,2),[p],e,{2024:past,2025:{k:[] for k in past}},date(2025,1,1))
        report=json.loads(output)
        self.assertEqual(report["full_field_races"],1)
        self.assertEqual(report["races"][0]["evaluated_horses"],4)
        self.assertNotIn(b"test-only",output)
        self.assertNotIn(b"12340",output)
        self.assertFalse(report["official_forecast_saved"])
        self.assertFalse(report["prestart_snapshot_verified"])
        self.assertTrue(report["automatic_local_reference"])

    def test_task_xml_contains_no_secret_or_elevation(self):
        xml=a.task_xml(self.root,Path("C:/Python/pythonw.exe"),"S-1-5-21-123",date(2025,1,1))
        root=ET.fromstring(xml);ns={"t":"http://schemas.microsoft.com/windows/2004/02/mit/task"}
        self.assertEqual(len(root.findall(".//t:CalendarTrigger",ns)),2)
        self.assertEqual(root.find(".//t:RunLevel",ns).text,"LeastPrivilege")
        self.assertEqual(root.find(".//t:LogonType",ns).text,"InteractiveToken")
        self.assertEqual(root.find(".//t:WakeToRun",ns).text,"false")
        self.assertNotIn("auth_key",xml.decode("utf-16"))


if __name__=="__main__":unittest.main()
