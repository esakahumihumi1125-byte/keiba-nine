"""Synthetic tests of the existing-read-only straight-to-forecast projection."""
from copy import deepcopy
from datetime import datetime, timedelta
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from jrdb_prestart_body import audit_prestart_body
from owner_prestart_material_reference import PrestartMaterialCache, project_prestart_material
from owner_preday_factor_readiness_ui import JS_BLOCK
from owner_preday_forecast_ui import HTML, JS

DAY="20990101"
KEY="0599ab01"
NOW=datetime.fromisoformat("2099-01-01T11:50:00+09:00")


def fixture():
    p=[{"racekey":KEY,"racedate":DAY,"track":"東京","race":1,"headcount":4,
        "surface":"芝","turn":"左","distance_m":1600,"post_time":"12:00"}]
    e=[{"racekey":KEY,"racedate":DAY,"horse_number":f"{n:02d}",
        "withdrawn_flag":"0","horse_id":f"abc{n:09d}"} for n in range(1,5)]
    raw=[{**entry,"horse_weight":w,"weight_cycling":d,"paddock_index":"PRIVATE",
          "win_odds":"NOT-RETAINED","this_horse_body_state":"PRIVATE-CODE"}
         for entry,(w,d) in zip(e,((390,-10),(0,0),(478,None)))]
    return p,e,raw


def project(data, now=NOW):
    return project_prestart_material(*data,audit_prestart_body(*data,DAY),now=now)


class PrestartReferenceTests(unittest.TestCase):
    def test_partial_actual_material_counts_no_raw_values(self):
        data=fixture()
        before=deepcopy(data)
        result=project(data)
        self.assertEqual(data,before)
        self.assertEqual(result["raceCount"],1)
        row=result["races"][0]
        self.assertEqual(row["counts"],{"matchedRows":3,"bodyWeight":2,"weightChange":1,
                                        "paddock":3,"bodyState":3})
        self.assertEqual(set(row),{"track","race","time","field","counts"})
        for field in ("abc000000001","PRIVATE","NOT-RETAINED","horse_weight","weight_cycling"):
            self.assertNotIn(field,json.dumps(result))
        for flag in ("sourceTimestampVerified","officialJraVerified","formalScoreReady","actualPurchase"):
            self.assertFalse(result[flag])
        self.assertEqual(result["newProviderRequests"],0)

    def test_reject_mismatch_withdrawn_and_after_off(self):
        for change in (
            lambda p,e,b:b[0].update(horse_id="abc000000099"),
            lambda p,e,b:b[0].update(withdrawn_flag="1"),
            lambda p,e,b:e[3].update(withdrawn_flag="1"),
        ):
            data=fixture();change(*data)
            self.assertEqual(project(data)["races"],[])
        self.assertEqual(project(fixture(),now=NOW+timedelta(minutes=10))["races"],[])

    def test_cache_expires_and_newer_capture_cannot_be_replaced(self):
        data=fixture()
        cache=PrestartMaterialCache()
        first=NOW-timedelta(minutes=5)
        cache.capture(*data,audit_prestart_body(*data,DAY),now=first)
        value=cache.read(now=NOW)
        self.assertEqual(value["raceCount"],1)
        value["races"][0]["counts"]["bodyWeight"]=99
        self.assertEqual(cache.read(now=NOW)["races"][0]["counts"]["bodyWeight"],2)
        empty=(data[0],data[1],[])
        cache.capture(*empty,audit_prestart_body(*empty,DAY),now=NOW)
        cache.capture(*data,audit_prestart_body(*data,DAY),now=first)
        self.assertEqual(cache.read(now=NOW)["races"][0]["counts"]["matchedRows"],0)
        self.assertIsNone(cache.read(now=NOW+timedelta(minutes=10)))
        cache.capture(*data,audit_prestart_body(*data,DAY),now=NOW)
        self.assertIsNone(cache.read(now=NOW+timedelta(days=1)))
        cache.clear()
        self.assertIsNone(cache.read(now=NOW))

    def test_ui_attachment(self):
        self.assertIn("setPrestartMaterialReport(result?.prestartMaterialReference)",JS)
        self.assertIn("appendPrestartMaterialRace(card,current.date,r,frameField);",JS)
        self.assertIn("appendPrestartMaterialRace(body,day,row,frameField);",JS)
        self.assertIn("prestart-material",JS)
        self.assertIn("materials-prestart",HTML)
        for forbidden in ("fetch(", "localStorage", "sessionStorage", "XMLHttpRequest"):
            self.assertNotIn(forbidden,JS_BLOCK)

    @unittest.skipUnless(shutil.which("node"), "Node.js optional")
    def test_ui_freshness_and_strict_join(self):
        prefix=r"""
const assert=require('node:assert/strict');
const day='2099-01-01',TRACKS=['東京','京都'];
let now=globalThis.Date.parse(day+'T11:50:00+09:00'),markState='fresh';
class DateFixture extends globalThis.Date{static now(){return now}}
const Date=DateFixture;
const todayJst=()=>day;
function markBeforeOff(row,d){return d===day&&now<Date.parse(d+'T'+row.time+':00+09:00')}
const element=(tag,text='')=>({tag,textContent:String(text),children:[],append(...x){this.children.push(...x)}});
const auditTable=(headers,rows)=>({headers,rows});
"""
        check=r"""
const row={track:'東京',race:1,time:'12:00',field:4,counts:{matchedRows:3,bodyWeight:2,weightChange:1,paddock:3,bodyState:3}};
const doc={version:'owner-prestart-material-reference-1',date:day,capturedAt:day+'T11:50:00+09:00',raceCount:1,
 races:[row],researchOnly:true,sourceTimestampVerified:false,officialJraVerified:false,formalScoreReady:false,actualPurchase:false,newProviderRequests:0};
setPrestartMaterialReport(doc);
assert.equal(usablePrestartMaterial(day).length,1);
assert.equal(prestartMaterialSummary(usablePrestartMaterial(day),'bodyWeight'),'0/1R・2/4頭');
assert.equal(usablePrestartMaterial('2099-01-02').length,0);
let host=element('div');
appendPrestartMaterialRace(host,day,row,4);
assert.equal(host.children.length,1);
assert.match(host.children[0].children[0].textContent,/2\/4頭/);
assert.deepEqual(host.children[0].children[2].rows[0],['馬体重','2/4頭']);
appendPrestartMaterialRace(host,day,{...row,time:'12:01'},4);assert.equal(host.children.length,1);
appendPrestartMaterialRace(host,day,row,5);assert.equal(host.children.length,1);
markState='stale';appendPrestartMaterialRace(host,day,row,4);assert.equal(host.children.length,1);
markState='fresh';
for(const changes of [{bodyWeight:5},{weightChange:3},{paddock:4},{bodyWeight:true}]){
 setPrestartMaterialReport({...doc,races:[{...row,counts:{...row.counts,...changes}}]});
 assert.equal(usablePrestartMaterial(day).length,0);
}
setPrestartMaterialReport({...doc,officialJraVerified:true});assert.equal(usablePrestartMaterial(day).length,0);
setPrestartMaterialReport(doc);now+=600000;assert.equal(usablePrestartMaterial(day).length,0);
"""
        result=subprocess.run(["node","-e",prefix+JS_BLOCK+check],capture_output=True,text=True,timeout=15)
        self.assertEqual(result.returncode,0,result.stderr)


if __name__=="__main__":
    unittest.main()
