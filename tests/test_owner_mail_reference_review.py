"""Synthetic paired stage archive tests. No real Gmail, Sheets, JRA or JRDB calls."""
import copy
import json
import sys
import unittest
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_mail_reference_review import (
    validate_archive_reply, read_reference_archives, review_mail_reference_batch,
    MailReferenceUnavailable, KINDS, VERSION, _coverage_reason, _pool_coverage,
    read_mail_result_comparison, _allocation_units, _allocation_study, _validate_allocation_study,
    read_allocation_readiness,
)
from owner_mail_bridge import BRIDGE_URL, BRIDGE_TOKEN
from owner_research79_archive_reference import ArchiveReviewChanged
from jra_official_result_probe import (
    JraSourceAccessDenied, JraRefundReviewRequired, parse_public_result_candidate,
)
from test_jra_official_result_probe import DAY, URL, source

NOW = datetime.fromisoformat(DAY+"T15:00:00+09:00")
EARLY = datetime.fromisoformat(DAY+"T09:10:00+09:00")


def receipt(stage, race=8, picks=None):
    final = stage == "final"
    third = picks or ([3,4,5] if final else [7,8,2])
    kind, source_kind = KINDS[stage]
    snapshot = {"version":"arc-mail-reference-receipt-v1","date":DAY,"track":"京都","race":race,
      "sourceKind":source_kind,"lockedAt":DAY+("T04:36:00.000Z" if final else "T00:00:00.000Z"),
      "scheduledOffAt":DAY+"T05:00:00.000Z",
      "receivedAt":DAY+"T04:35:00.000Z" if final else "2026-11-07T09:00:00.000Z",
      "field":None if final else 14,"formation":{"first":third[:2],"second":third[:],
      "third":third[:],"points":4},"referenceOnly":True,"formalScoreReady":False,
      "officialJraVerified":False,"actualPurchase":False}
    if final:
        snapshot["paddock"] = [3,4,5]
    return {"snapshot":snapshot,"signature":("a" if final else "b")*64}


def reply(stage, rows):
    return {"ok":True,"schema":"arc-race-google-archive-v1","kind":KINDS[stage][0],
            "date":DAY,"receipts":rows}


def decoded(preday=None, final=None, now=NOW):
    return {s:validate_archive_reply(reply(s, rows),s,DAY,now=now)
            for s,rows in (("preday",preday or []),("final",final or []))}


def links(day, targets, *, today):
    return {"date":day,"raceCount":len(targets),"indexReadCount":2,"races":[
        {**r,"status":"link_found" if r["race"]==8 else "pending",
         "officialResultUrl":URL if r["race"]==8 else None} for r in targets]}


def candidate(url, day, track, race):
    report=parse_public_result_candidate(source(),url,day,track,race)
    report["sourceReadCount"]=1
    return report


class MailReferenceReviewTests(unittest.TestCase):
    def test_allocation_readiness_is_authenticated_capability_only(self):
        settings={"KEIBA_RENDER_PRIVATE_ONLY":"1",BRIDGE_URL:
            "https://script.google.com/macros/s/AKfycABCDEFGHIJKLMNOPQRSTUVWXYabcdefghijklmno/exec",
            BRIDGE_TOKEN:"synthetic-token-0123456789ABCDEFG"}
        calls=[]
        class Response:
            def __init__(self,data):self.data=data
            def __enter__(self):return self
            def __exit__(self,*_):return False
            def read(self,n):
                self.limit=n
                return json.dumps(self.data).encode()
        def check(data, now=None):
            def open_once(req,timeout):
                calls.append(json.loads(req.data))
                self.assertEqual(timeout,8)
                self.assertEqual(req.full_url,settings[BRIDGE_URL])
                return Response(data)
            return read_allocation_readiness(settings,now=now,opener=open_once)
        self.assertEqual(read_allocation_readiness({},opener=lambda *_:self.fail("no request"))["status"],"not_configured")
        value={"ok":True,"schema":"arc-allocation-readiness-v1",
               "allocationVersion":"arc-same-budget-allocation-1",
               "resultMailEnabled":True,"gmailReads":0,"archiveReads":0,"writes":0}
        ready=check(value)
        self.assertEqual(ready["status"],"ready")
        self.assertTrue(ready["resultMailEnabled"])
        self.assertEqual(ready["bridgeRequests"],1)
        self.assertEqual(calls,[{"action":"allocation_readiness","token":settings[BRIDGE_TOKEN]}])
        self.assertEqual(ready['mailSyncStatus'],'legacy')
        self.assertIsNone(ready['mailLastCheck'])
        self.assertEqual(check({**value,"resultMailEnabled":False})["status"],"review_disabled")
        from datetime import datetime
        from zoneinfo import ZoneInfo
        now=datetime(2027,1,2,13,0,tzinfo=ZoneInfo('Asia/Tokyo'))
        for stamp,status in ((None,'not_observed'),('2027-01-02 12:58','recent'),
                             ('2027-01-02 12:54','stale'),('2027-01-02 13:01','unconfirmed'),
                             ('2027-02-30 12:58','unconfirmed'),('secret-like-value','unconfirmed')):
            checked=check({**value,'mailLastCheck':stamp},now)
            self.assertEqual(checked['status'],'ready')
            self.assertEqual(checked['mailSyncStatus'],status)
            self.assertEqual(checked['mailLastCheck'],stamp if status in ('recent','stale') else None)
        self.assertEqual(check({**value,'mailLastCheck':'2027-01-02 16:59'},now.replace(hour=18))['mailSyncStatus'],'outside_window')
        for bad in ({"ok":False},{**value,"allocationVersion":"unknown"},
                    {**value,"resultMailEnabled":1},{**value,"gmailReads":1},
                    {**value,"archiveReads":False},{**value,"token":"unsafe"}):
            result=check(bad)
            self.assertEqual(result["status"],"unconfirmed")
            self.assertIsNone(result["allocationVersion"])
            self.assertIsNone(result["resultMailEnabled"])
            self.assertIsNone(result["gmailReads"])
            self.assertNotIn(settings[BRIDGE_TOKEN],json.dumps(result))
            self.assertNotIn(settings[BRIDGE_URL],json.dumps(result))

    def test_same_budget_study_uses_only_fixed_order_and_holds_ties(self):
        tickets = {(1,2,3),(1,3,2),(2,1,3),(2,3,1)}
        rank = {1:100,2:80,3:60}
        for count in (2,3):
            for subset in (tickets, tickets-{(2,3,1)}):
                a = _allocation_units(subset,rank,count)
                self.assertEqual(sum(a.values()),len(subset))
                self.assertTrue(all(0<=v<=count for v in a.values()))
        for ticket, expected in [([1,2,3],(24680,37020)),
                                  ([1,3,2],(24680,12340)),
                                  ([2,1,3],(0,0)),([4,5,6],(0,0))]:
            result = [{"ticket":ticket,"payoutYen":12340}]
            a = _allocation_study(tickets,rank,result)
            self.assertEqual(a["status"],"compared")
            values = (a["cap200"]["candidateReturnedYen"],a["cap300"]["candidateReturnedYen"])
            self.assertEqual(values,expected)
            hit=tuple(ticket) in tickets
            plan={"points":4,"status":"candidate_compared","candidateHit":hit,
                  "candidateReturnedYen":12340 if hit else 0,"allocationStudy":a}
            _validate_allocation_study(plan)
            self.assertNotIn("ticket",json.dumps(a))
        self.assertEqual(_allocation_study(tickets,{1:100,2:100,3:100},result)["status"],"rank_tie")
        self.assertEqual(_allocation_study(tickets,None,result)["status"],"missing_index")
        self.assertEqual(_allocation_study(tickets,rank,result*2)["status"],"multiple_results")
        study = _allocation_study(tickets,rank,[{"ticket":[1,2,3],"payoutYen":12340}])
        plan={"points":4,"status":"candidate_compared","candidateHit":True,
              "candidateReturnedYen":12340,"allocationStudy":study}
        for key,value in (("points",3),("candidateReturnedYen",12341),("candidateHit",False)):
            bad=copy.deepcopy(plan);bad["allocationStudy"]["cap200"][key]=value
            with self.assertRaises(MailReferenceUnavailable):
                _validate_allocation_study(bad)
        bad=copy.deepcopy(plan);bad["allocationStudy"]["cap200"].update(candidateHit=False,candidateReturnedYen=0)
        with self.assertRaises(MailReferenceUnavailable):
            _validate_allocation_study(bad)
        if shutil.which("node"):
            from owner_100yen_review_ui import JS
            validator=JS[JS.index("function validAllocationStudy("):JS.index("function checkedMailRow(")]
            metric=JS[JS.index("function allocationStudyMetrics("):JS.index("function renderAllocationStudy(")]
            harness="""
const assert=require('node:assert/strict'),p=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
"""+validator+metric+"""
assert.equal(validAllocationStudy(p),true);
const bad=structuredClone(p);bad.allocationStudy.cap200.candidateReturnedYen=12341;
assert.equal(validAllocationStudy(bad),false);
const old=structuredClone(p);delete old.allocationStudy;
const pending={...old,status:'result_pending',candidateHit:null,candidateReturnedYen:null};
const m=allocationStudyMetrics([{final:p},{final:old},{final:pending},{final:bad}],'final');
assert.equal(m.n,1);assert.equal(m.count.legacy,1);assert.equal(m.count.pending,1);assert.equal(m.count.invalid,1);
assert.deepEqual(m.stats.map(v=>v.stake),[400,400,400]);
assert.deepEqual(m.stats.map(v=>v.returned),[12340,24680,37020]);
"""
            subprocess.run(["node","-e",harness],input=json.dumps(plan),text=True,capture_output=True,check=True)

    def test_same_result_is_read_once_and_separate_reference_returns(self):
        archives=decoded([receipt("preday")],[receipt("final")])
        probe=Mock(side_effect=candidate)
        report=review_mail_reference_batch({},DAY,now=NOW,
                  read=lambda *a,**k:archives,resolve=links,probe=probe)
        self.assertEqual(report["version"],VERSION)
        self.assertEqual(report["savedCounts"],{"preday":1,"final":1})
        self.assertEqual(report["archiveRaceCount"],1)
        self.assertEqual(report["resultReadAttempts"],1)
        probe.assert_called_once_with(URL,DAY,"京都",8)
        pre,final=(report["races"][0][s] for s in ("preday","final"))
        self.assertEqual(pre["points"],4)
        self.assertTrue(pre["candidateHit"])
        self.assertEqual(pre["coverageReason"],"hit")
        self.assertIsNone(pre["podiumCovered"],"dead heat excluded from pool counts")
        self.assertEqual(pre["allocationStudy"]["status"],"multiple_results")
        self.assertIsNone(final["paddockOutsidePodium"])
        self.assertGreater(pre["candidateReturnedYen"],0)
        self.assertFalse(final["candidateHit"])
        self.assertEqual(final["coverageReason"],"candidate_missing")
        self.assertEqual(final["candidateReturnedYen"],0)
        self.assertFalse(report["officialJraVerified"])
        self.assertFalse(report["settlementReady"])
        self.assertFalse(report["changesExistingReceipts"])
        self.assertEqual(report["newJrdbRequests"],0)
        self.assertNotIn("signature",json.dumps(report))
        self.assertNotIn("tickets",json.dumps(report))

    def test_pool_comparison_uses_only_preoff_candidates_and_paddock(self):
        old, late = receipt("preday"), receipt("final")
        late["snapshot"]["paddock"] = [7,3,4]
        archives = decoded([old],[late])
        before = copy.deepcopy(archives)
        def clear_result(url,day,track,race):
            html = source().replace("<tr><td>3</td><td>5</td></tr>","")
            html = html.replace("<tr><th>3連複</th><td>5-7-8</td><td>5,510円</td><td>24番人気</td></tr>","")
            html = html.replace("<tr><th>3連単</th><td>7-8-5</td><td>48,920円</td><td>158番人気</td></tr>","")
            report = parse_public_result_candidate(html,url,day,track,race)
            report["sourceReadCount"] = 1
            return report
        probe = Mock(side_effect=clear_result)
        report = review_mail_reference_batch({},DAY,now=NOW,
            read=lambda *a,**k:archives,resolve=links,probe=probe)
        pre,final=(report["races"][0][s] for s in ("preday","final"))
        self.assertEqual((pre["podiumCovered"],final["podiumCovered"]),(3,0))
        self.assertEqual(pre["allocationStudy"]["status"],"missing_index")
        self.assertIsNone(pre["paddockOutsidePodium"])
        self.assertEqual(final["paddockOutsidePodium"],[7])
        self.assertEqual(archives,before)
        probe.assert_called_once()
        self.assertEqual(_pool_coverage({"trifectaCandidates":[{"ticket":[1,2,3]}]},
            {(1,2,4)},[1,3,5]),(2,[3]))

    def test_coverage_reason_is_exclusive_for_frozen_tickets(self):
        tickets = {(1,2,3),(1,3,2),(2,1,3),(2,3,1)}
        for podium,matched,reason in (
                ([1,2,3],1,"hit"),([1,2,4],0,"candidate_missing"),
                ([3,1,2],0,"winner_missing")):
            with self.subTest(podium=podium):
                self.assertEqual(_coverage_reason(
                    {"trifectaCandidates":[{"ticket":podium}]},tickets,matched),reason)
        narrow = {(1,2,3),(2,1,3)}
        self.assertEqual(_coverage_reason({"trifectaCandidates":[{"ticket":[1,3,2]}]},
                         narrow,0),"order_missing")
        tie = {"trifectaCandidates":[{"ticket":[3,1,2]},{"ticket":[1,3,2]}]}
        self.assertEqual(_coverage_reason(tie,narrow,0),"multiple_results")
        self.assertEqual(_coverage_reason(tie,tickets,1),"hit")

    def test_signed_adaptive_projection_compared_separately_on_same_result(self):
        pre = receipt("preday",picks=[7,8,2,3,4,5])
        s = pre["snapshot"]
        s["formation"]["points"] = 40
        s["index"] = {"method":"preday-rating-midrank-percentile-v1","horses":[
            {"number":n,"index":i} for n,i in [(2,70),(3,65),(4,40),(5,20),(7,100),(8,75)]]}
        s["adaptive"] = {"version":"arc-mail-adaptive-v1","formation":{
            "first":[7],"second":[7,8,2,3,4,5],"third":[7,8,2,3,4,5],"points":20}}
        archives=decoded([pre])
        probe=Mock(side_effect=candidate)
        report=review_mail_reference_batch({},DAY,now=NOW,read=lambda *a,**k:archives,
                                           resolve=links,probe=probe)
        original=report["races"][0]["preday"]
        self.assertEqual(original["points"],40)
        self.assertEqual(original["adaptive"]["points"],20)
        self.assertEqual(original["adaptive"]["status"],"candidate_compared")
        probe.assert_called_once()
        for bad in ("missing-index","out-of-field","wrong-count","split-tier","unchanged","version"):
            broken=copy.deepcopy(pre)
            bs=broken["snapshot"]
            f=bs["adaptive"]["formation"]
            if bad=="missing-index": del bs["index"]
            elif bad=="out-of-field": f["third"][-1]=17
            elif bad=="wrong-count": f["points"]=19
            elif bad=="split-tier": bs["index"]["horses"][-1]["index"]=100
            elif bad=="unchanged": bs["adaptive"]["formation"]=bs["formation"]
            else: bs["adaptive"]["version"]="unrecognized"
            with self.subTest(bad=bad),self.assertRaises(MailReferenceUnavailable):
                decoded([broken])
        earlier=decoded([pre],now=EARLY)
        report=review_mail_reference_batch({},DAY,now=EARLY,read=lambda *a,**k:earlier)
        self.assertEqual(report["races"][0]["preday"]["adaptive"]["status"],"race_not_started")
        self.assertIsNone(report["races"][0]["preday"]["adaptive"]["candidateReturnedYen"])
        self.assertIsNone(report["races"][0]["preday"]["adaptive"]["coverageReason"])

    def test_absent_and_unstarted_are_not_losses_and_no_source_read(self):
        archives=decoded([receipt("preday")],now=EARLY)
        resolve=Mock()
        report=review_mail_reference_batch({},DAY,now=EARLY,
            read=lambda *a,**k:archives,resolve=resolve)
        self.assertEqual(report["races"][0]["preday"]["status"],"race_not_started")
        self.assertIsNone(report["races"][0]["preday"]["candidateReturnedYen"])
        self.assertIsNone(report["races"][0]["preday"]["podiumCovered"])
        self.assertIsNone(report["races"][0]["final"])
        resolve.assert_not_called()
        empty=review_mail_reference_batch({},DAY,now=NOW,read=lambda *a,**k:decoded(),
                                         resolve=resolve)
        self.assertEqual(empty["archiveRaceCount"],0)
        self.assertIsNone(empty["nextOffset"])
        resolve.assert_not_called()

    def test_refunds_source_denial_and_timing_are_pending(self):
        archives=decoded([receipt("preday")],[receipt("final")])
        for exc, state in ((JraRefundReviewRequired("refund"),"refund_pending"),
                           (JraSourceAccessDenied("denied"),"source_access_pending")):
            report=review_mail_reference_batch({},DAY,now=NOW,read=lambda *a,**k:archives,
                     resolve=links,probe=Mock(side_effect=exc))
            for s in ("preday","final"):
                self.assertEqual(report["races"][0][s]["status"],state)
                self.assertIsNone(report["races"][0][s]["candidateReturnedYen"])
                self.assertIsNone(report["races"][0][s]["coverageReason"])
        def earlier(*args):
            c=candidate(*args);c["displayedPostTime"]="13:30";return c
        report=review_mail_reference_batch({},DAY,now=NOW,read=lambda *a,**k:archives,
                resolve=links,probe=earlier)
        self.assertEqual(report["races"][0]["preday"]["status"],"candidate_compared")
        self.assertEqual(report["races"][0]["final"]["status"],"timing_pending")
        self.assertIsNone(report["races"][0]["final"]["candidateHit"])

    def test_validation_rejects_fake_or_changed_shapes(self):
        good=receipt("preday")
        for change in ({"actualPurchase":True},{"formalScoreReady":True},{"officialJraVerified":True},
                       {"lockedAt":DAY+"T05:00:00.000Z"},{"receivedAt":DAY+"T00:00:00.000Z"},
                       {"rawRating":999},{"field":2},{"track":"海外"},{"race":13},
                       {"formation":{**good["snapshot"]["formation"],"points":5}}):
            with self.subTest(change=change),self.assertRaises(MailReferenceUnavailable):
                validate_archive_reply(reply("preday",[{**good,"snapshot":{**good["snapshot"],**change}}]),
                                       "preday",DAY,now=NOW)
        with self.assertRaises(MailReferenceUnavailable):
            validate_archive_reply(reply("preday",[good,good]),"preday",DAY,now=NOW)
        valid=copy.deepcopy(good)
        valid["snapshot"]["index"]={"method":"preday-rating-midrank-percentile-v1",
            "horses":[{"number":n,"index":75} for n in [2,7,8]]}
        self.assertEqual(len(validate_archive_reply(reply("preday",[valid]),"preday",DAY,now=NOW)),1)
        valid["snapshot"]["index"]["horses"][0]["index"]=101
        with self.assertRaises(MailReferenceUnavailable):
            validate_archive_reply(reply("preday",[valid]),"preday",DAY,now=NOW)

    def test_batch_revision_and_duplicate_stage_coordinates(self):
        archives=decoded([receipt("preday",i) for i in range(1,7)],[receipt("final",2)])
        calls=Mock(return_value={"date":DAY,"raceCount":4,"indexReadCount":0,"races":[
            {"track":"京都","race":i,"status":"pending","officialResultUrl":None} for i in range(1,5)]})
        first=review_mail_reference_batch({},DAY,now=NOW,read=lambda *a,**k:archives,resolve=calls)
        self.assertEqual(first["nextOffset"],4)
        self.assertEqual(len(first["races"]),4)
        self.assertEqual(first["savedCounts"],{"preday":6,"final":1})
        with self.assertRaises(ArchiveReviewChanged):
            review_mail_reference_batch({},DAY,4,revision="d"*64,now=NOW,
                 read=lambda *a,**k:archives,resolve=calls)
        calls.assert_called_once()
        second=review_mail_reference_batch({},DAY,4,revision=first["archiveRevision"],now=NOW,
                read=lambda *a,**k:archives,resolve=links)
        self.assertEqual(len(second["races"]),2)
        self.assertIsNone(second["nextOffset"])

    def test_bridge_reads_both_kinds_through_existing_private_token(self):
        settings={"KEIBA_RENDER_PRIVATE_ONLY":"1",BRIDGE_URL:
            "https://script.google.com/macros/s/AKfycABCDEFGHIJKLMNOPQRSTUVWXYabcdefghijklmno/exec",
            BRIDGE_TOKEN:"synthetic-token-0123456789ABCDEFG"}
        calls=[]
        class Response:
            def __init__(self,doc):self.doc=doc
            def __enter__(self):return self
            def __exit__(self,*_):return False
            def read(self,n):return json.dumps(self.doc).encode()
        def opener(req,timeout):
            data=json.loads(req.data);calls.append(data)
            self.assertEqual(data["token"],settings[BRIDGE_TOKEN])
            self.assertNotIn(settings[BRIDGE_TOKEN],req.full_url)
            stage={"referencePreday":"preday","referenceFinal":"final"}[data["kind"]]
            return Response(reply(stage,[receipt(stage)]))
        result=read_reference_archives(settings,DAY,now=NOW,opener=opener)
        self.assertEqual(len(result["preday"]),1)
        self.assertEqual(len(result["final"]),1)
        self.assertEqual([r["action"] for r in calls],["archive_read","archive_read"])
        with self.assertRaises(MailReferenceUnavailable):
            read_reference_archives(settings,DAY,now=NOW,opener=lambda *a,**k:Response({"ok":False}))
        with self.assertRaises(MailReferenceUnavailable):
            read_reference_archives({**settings,"KEIBA_RENDER_PRIVATE_ONLY":"0"},DAY,now=NOW,opener=opener)


    def test_result_mail_projection_is_opt_in_read_only_and_rejects_raw_data(self):
        settings={"KEIBA_RENDER_PRIVATE_ONLY":"1",BRIDGE_URL:
            "https://script.google.com/macros/s/AKfycABCDEFGHIJKLMNOPQRSTUVWXYabcdefghijklmno/exec",
            BRIDGE_TOKEN:"synthetic-token-0123456789ABCDEFG"}
        raw={"ok":True,"schema":"arc-mail-result-comparison-v1","date":DAY,
             "source":"jrdb_result_mail","savedCounts":{"preday":1,"final":0},
             "races":[{"track":"京都","race":8,"preday":{"points":4,
                "status":"candidate_compared","candidateHit":True,"candidateReturnedYen":12340},
                "final":None}]}
        class Response:
            def __init__(self,doc):self.doc=doc
            def __enter__(self):return self
            def __exit__(self,*_):return False
            def read(self,n):return json.dumps(self.doc).encode()
        def check(doc,now=NOW):
            return read_mail_result_comparison(settings,DAY,now=now,
                opener=lambda req,timeout:Response(doc))
        result=check(raw)
        self.assertEqual(result["source"],"jrdb_result_mail")
        self.assertFalse(result["officialJraVerified"])
        self.assertFalse(result["settlementReady"])
        self.assertEqual(result["races"][0]["preday"]["candidateReturnedYen"],12340)
        modern=copy.deepcopy(raw)
        modern["races"][0]["preday"]["allocationStudy"]=_allocation_study(
            {(1,2,3),(1,3,2),(2,1,3),(2,3,1)},{1:100,2:80,3:60},
            [{"ticket":[1,2,3],"payoutYen":12340}])
        self.assertEqual(check(modern)["races"][0]["preday"]["allocationStudy"]["cap300"]["candidateReturnedYen"],37020)
        for field,value in (("rawFinish",[1,2,3]),("status","bogus")):
            bad=copy.deepcopy(modern);bad["races"][0]["preday"]["allocationStudy"][field]=value
            with self.assertRaises(MailReferenceUnavailable):
                check(bad)
        # Old GAS replies remain valid; new replies may add only a coarse label.
        for reason,hit in (("hit",True),("candidate_missing",False),
                           ("winner_missing",False),("order_missing",False)):
            labelled=copy.deepcopy(raw)
            p=labelled["races"][0]["preday"]
            p.update(coverageReason=reason,candidateHit=hit,
                     candidateReturnedYen=12340 if hit else 0)
            self.assertEqual(check(labelled)["races"][0]["preday"]["coverageReason"],reason)
            p["adaptive"]=dict(p)
            self.assertEqual(check(labelled)["races"][0]["preday"]["adaptive"]["coverageReason"],reason)
        for reason in ("candidate_missing","unknown",None,["hit"],{"order":[1,2,3]}):
            bad=copy.deepcopy(raw)
            bad["races"][0]["preday"]["coverageReason"]=reason
            with self.subTest(reason=reason),self.assertRaises(MailReferenceUnavailable):
                check(bad)
        pending=copy.deepcopy(raw)
        p=pending["races"][0]["preday"]
        p.update(status="result_pending",candidateHit=None,candidateReturnedYen=None,coverageReason=None)
        self.assertIsNone(check(pending)["races"][0]["preday"]["coverageReason"])
        p["coverageReason"]="winner_missing"
        with self.assertRaises(MailReferenceUnavailable):
            check(pending)
        old=NOW.replace(month=12)
        self.assertEqual(check(raw,old)["date"],DAY)
        for change in ("source","raw","amount","count","duplicate"):
            bad=copy.deepcopy(raw)
            if change=="source":bad["source"]="official"
            if change=="raw":bad["races"][0]["preday"]["finish"]=[1,2,3]
            if change=="amount":bad["races"][0]["preday"]["candidateReturnedYen"]=0
            if change=="count":bad["savedCounts"]["preday"]=2
            if change=="duplicate":bad["races"].append(bad["races"][0])
            with self.subTest(change=change),self.assertRaises(MailReferenceUnavailable):
                check(bad)
        with self.assertRaises(MailReferenceUnavailable):
            check({"ok":False,"schema":"arc-mail-result-comparison-v1","date":DAY,"code":"disabled"})

if __name__=="__main__":
    unittest.main()
