"""Owner-only frozen hypothetical review tests; all data synthetic."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from owner_100yen_snapshot import decode_frozen_snapshots, FrozenSnapshotError, SCHEMA
from private_service import create_app
from test_private_service import call, SETTINGS


def race(track="東京", number=1):
    return {
        "date": "2026-11-08",
        "track": track,
        "race": number,
        "sourceKind": "prestart-locked",
        "actualPurchase": False,
        "lockedAt": "2026-11-07T18:00:00+09:00",
        "scheduledOffAt": "2026-11-08T10:00:00+09:00",
        "trifectaTickets": [[1, 2, 3], [2, 1, 3]],
        "trioTickets": [[3, 2, 1]],
    }


def settings_for(*rows):
    return {
        **SETTINGS,
        "KEIBA_RENDER_PRIVATE_ONLY": "1",
        "KEIBA_RENDER_PREVIEW_ONLY": "0",
        "KEIBA_OWNER_FROZEN_PREDICTIONS_JSON":
            json.dumps({"schema": SCHEMA, "snapshots": list(rows)},
                       ensure_ascii=False),
        # Pretending to verify results in configuration MUST have no effect.
        "KEIBA_OWNER_OFFICIAL_RESULTS_JSON":
            json.dumps([{"date":"2026-11-08", "track":"東京",
                         "race":1, "officialVerified":True,
                         "finish":[1,2,3],
                         "trifectaPer100Yen":999999999,
                         "trioPer100Yen":888888888}])
    }


def get_day(app, day="2026-11-08", **changes):
    return call(app, "/api/owner-100yen-review",
                QUERY_STRING="date="+day, **changes)


class Owner100YenPageTests(unittest.TestCase):
    def test_private_navigation_and_assets_only(self):
        preview = create_app(SETTINGS)
        private = create_app(settings_for())
        self.assertNotIn("/owner-100yen-review", call(preview, "/")["body"].decode())
        for path in ("/owner-100yen-review",
                     "/owner-100yen-review.js", "/owner-100yen-review.css"):
            self.assertEqual(call(preview, path)["status"], "404 Not Found")
            self.assertEqual(call(private, path)["status"], "200 OK")
            self.assertIn(call(private, path, auth="")["status"].split()[0],
                          ("303", "401"))
        home = call(private, "/")["body"].decode()
        self.assertIn('href="/owner-100yen-review"', home)
        page = call(private, "/owner-100yen-review")["body"].decode()
        js = call(private, "/owner-100yen-review.js")["body"].decode()
        self.assertIn("実購入・実際の払戻ではありません", page)
        self.assertIn('id="arcStageTransitions"', page)
        self.assertIn('id="arcStageTransitionDetails"', page)
        self.assertIn("stageTransitionMetric", js)
        self.assertIn('id="factorWeightPanel"', page)
        self.assertIn("factorGradeAgreement", js)
        self.assertIn("未確定", js)
        self.assertNotIn("innerHTML", js)
        self.assertIn("keiba-nine-owner-server-receipts-v1", js)
        self.assertIn("/api/owner-100yen-verify-receipts", js)
        # Existing predictions and settlement records remain read-only.
        # Existing stores remain unchanged. Only the separate explicit owner-tap
        # signed joint day aggregates get one additional write site.
        self.assertEqual(js.count("localStorage.setItem"), 11)
        self.assertIn('id="factorJointDaySave" type="button" disabled', page)
        self.assertIn("const JOINT_DAY_KEY='arc-owner-factor-joint-days-v1'", js)
        self.assertEqual(js.count("localStorage.setItem(JOINT_DAY_KEY,raw)"), 1)
        joint_handler = js[js.index("function saveJointDayArchive("):js.index("function renderVerifiedJointDays(")]
        self.assertIn("localStorage.setItem(JOINT_DAY_KEY,raw)", joint_handler)
        self.assertNotIn("fetch(", joint_handler)
        self.assertIn("$('factorJointDaySave').onclick=saveJointDayArchive;", js)
        self.assertIn("/api/owner-factor-joint-archive-verify", js)
        self.assertIn('id="arcAllocationArchiveSave" disabled', page)
        self.assertIn("const ALLOCATION_ARCHIVE_KEY='arc-owner-allocation-daily-summary-v1';", js)
        self.assertEqual(js.count("localStorage.setItem(ALLOCATION_ARCHIVE_KEY,next.raw)"), 1)
        handler = js[js.index("$('arcAllocationArchiveSave').onclick="):js.index("function renderMethodAnalysis(")]
        self.assertIn("localStorage.setItem(ALLOCATION_ARCHIVE_KEY,next.raw)", handler)
        self.assertNotIn("fetch(", handler)
        self.assertNotIn("localStorage.setItem(ALLOCATION_ARCHIVE_KEY", js[:js.index("$('arcAllocationArchiveSave').onclick=")])
        self.assertIn('id="factorContributionArchivePanel"', page)
        self.assertIn("const FACTOR_CONTRIBUTION_ARCHIVE_KEY='keiba-nine-owner-factor-contribution-days-v1';", js)
        self.assertEqual(js.count("localStorage.setItem(FACTOR_CONTRIBUTION_ARCHIVE_KEY,raw)"), 1)
        self.assertIn("/api/owner-factor-contribution-archive-verify", js)
        self.assertIn("localStorage.setItem(JRA_FACTOR_REF_KEY,raw)", js)
        self.assertIn("localStorage.setItem(ROTATION_RESULT_KEY,raw)", js)
        self.assertNotIn("localStorage.setItem(ROTATION_LOCK_KEY", js)
        self.assertIn("localStorage.setItem(STAFF_COHORT_RESULT_KEY,raw)", js)
        self.assertNotIn("localStorage.setItem(STAFF_COHORT_LOCK_KEY", js)
        self.assertIn("localStorage.setItem(PEDIGREE_RESULT_KEY,raw)", js)
        self.assertNotIn("localStorage.setItem(PEDIGREE_LOCK_KEY", js)
        self.assertIn("localStorage.setItem(PADDOCK_RESULT_KEY,raw)", js)
        self.assertIn("const PADDOCK_RESULT_KEY='keiba-nine-owner-paddock-study-outcomes-v1';", js)
        self.assertIn("localStorage.setItem(BODY_RESULT_KEY,raw)", js)
        self.assertIn("const BODY_RESULT_KEY=\'keiba-nine-owner-body-study-outcomes-v1\';", js)
        self.assertIn("localStorage.setItem(DRAW_RESULT_KEY,raw)", js)
        self.assertIn("const DRAW_RESULT_KEY='keiba-nine-owner-draw-weight-outcomes-v1';", js)
        self.assertIn("localStorage.setItem(FACTOR_OUTCOME_KEY,raw)", js)
        self.assertIn("const FACTOR_OUTCOME_KEY='keiba-nine-owner-factor-outcomes-v1';", js)
        self.assertNotIn("localStorage.removeItem", js)
        self.assertNotIn("localStorage.clear", js)
        self.assertIn("fromForecast", js)
        self.assertIn("if(document.visibilityState!=='hidden')$('load').onclick();", js)
        from owner_auto_forecast_ui import JS as forecast_js
        self.assertIn("autoReviewLink", forecast_js)
        self.assertIn("updateReviewLink", forecast_js)

    def test_mail_reference_review_is_private_read_only_and_bounded(self):
        from owner_mail_reference_review import MailReferenceUnavailable
        from owner_research79_archive_reference import ArchiveReviewChanged
        app = create_app(settings_for())
        preview = create_app(SETTINGS)
        route = "/api/owner-mail-reference-review"
        query = "date=2026-11-08&offset=0"
        with patch("private_service.review_mail_reference_batch") as review:
            review.return_value = {"version":"arc-mail-reference-review-batch-v1",
                                   "researchOnly":True,"officialJraVerified":False}
            self.assertEqual(call(preview,route,QUERY_STRING=query)["status"],"404 Not Found")
            self.assertEqual(call(app,route,auth="",QUERY_STRING=query)["status"],"401 Unauthorized")
            self.assertEqual(call(app,route,HTTP_X_KEIBA_REQUEST="",QUERY_STRING=query)["status"],"403 Forbidden")
            for bad in ("date=2026-11-08","date=2026-11-08&offset=4",
                        query+"&offset=0",query+"&receipt=foo",query+"&revision=unsafe"):
                self.assertEqual(call(app,route,QUERY_STRING=bad)["status"],"400 Bad Request")
            review.assert_not_called()
            self.assertEqual(call(app,route,QUERY_STRING=query)["status"],"200 OK")
            review.assert_called_once()
            review.side_effect = MailReferenceUnavailable("not deployed")
            self.assertEqual(call(app,route,QUERY_STRING=query)["status"],"503 Service Unavailable")
            review.side_effect = ArchiveReviewChanged("changed")
            self.assertEqual(call(app,route,QUERY_STRING=query)["status"],"409 Conflict")

    def test_jra_result_probe_is_owner_only_readonly_and_unattested(self):
        """Exactly one user-provided official URL read; no signed result feed."""
        from jra_official_result_probe import parse_public_result_candidate
        from test_jra_official_result_probe import DAY, URL, source
        app = create_app(settings_for())
        preview = create_app(SETTINGS)
        params = urlencode({"date": DAY, "track": "京都", "race": 8,
                            "url": URL})
        route = "/api/jra/result-candidate"
        with patch("private_service.probe_official_result_page") as read:
            report = parse_public_result_candidate(source(), URL, DAY, "京都", 8)
            report["sourceReadCount"] = 1
            read.return_value = report
            self.assertEqual(call(preview, route,
                                  QUERY_STRING=params)["status"], "404 Not Found")
            self.assertEqual(call(app, route, auth="",
                                  QUERY_STRING=params)["status"], "401 Unauthorized")
            self.assertEqual(call(app, route, HTTP_X_KEIBA_REQUEST="",
                                  QUERY_STRING=params)["status"], "403 Forbidden")
            self.assertEqual(call(app, route,
                HTTP_SEC_FETCH_SITE="cross-site",
                QUERY_STRING=params)["status"], "403 Forbidden")
            read.assert_not_called()
            response = call(app, route, QUERY_STRING=params)
            self.assertEqual(response["status"], "200 OK")
            record = json.loads(response["body"])
            self.assertFalse(record["officialJraVerified"])
            self.assertFalse(record["sourceAuthenticityAttested"])
            self.assertFalse(record["finalityVerified"])
            self.assertFalse(record["settlementReady"])
            self.assertFalse(record["changesExistingReceipts"])
            self.assertFalse(record["changesExistingRoi"])
            self.assertEqual(record["sourceReadCount"], 1)
            self.assertEqual(record["trifectaCandidates"][0]["ticket"], [7, 8, 2])
            self.assertNotIn("signed", record)
            self.assertNotIn("receipt", record)
            read.assert_called_once_with(URL, DAY, "京都", 8)
            self.assertIn("no-store", response["headers"]["Cache-Control"])

    def test_jra_result_bad_date_venue_url_and_failure_do_not_fetch_paid_data(self):
        from jra_official_result_probe import JraPublicProbeError
        from test_jra_official_result_probe import DAY
        from test_jra_official_result_probe import URL
        app = create_app(settings_for())
        route = "/api/jra/result-candidate"
        good={"date":DAY,"track":"京都","race":8,"url":URL}
        cases=[
            {**good,"race":9},
            {**good,"track":"東京"},
            {**good,"url":URL.replace("www.jra.go.jp","evil.test")},
            {**good,"url":URL.replace("https:","http:")},
            {**good,"url":URL+"#fragment"},
            {**good,"date":"2026-11-09"},
            {**good,"race":"08"},
        ]
        with patch("private_service.probe_official_result_page") as read:
            for case in cases:
                with self.subTest(case=case):
                    r=call(app,route,QUERY_STRING=urlencode(case))
                    self.assertEqual(r["status"],"400 Bad Request")
            for raw in ("","date=2026-11-08",
                        urlencode(good)+"&race=9",
                        urlencode(good)+"&extra=1"):
                with self.subTest(query=raw):
                    self.assertEqual(call(app,route,
                        QUERY_STRING=raw)["status"],"400 Bad Request")
            read.assert_not_called()
            read.side_effect=JraPublicProbeError("probe unavailable")
            r=call(app,route,QUERY_STRING=urlencode(good))
            self.assertEqual(r["status"],"502 Bad Gateway")
            self.assertNotIn(b"probe unavailable",r["body"])
            self.assertEqual(read.call_count,1)

    def test_refund_sensitive_result_has_specific_safe_pending_status(self):
        from jra_official_result_probe import JraRefundReviewRequired
        from test_jra_official_result_probe import DAY, URL
        app = create_app(settings_for())
        query = urlencode({"date": DAY, "track": "京都", "race": 8, "url": URL})
        with patch("private_service.probe_official_result_page",
                   side_effect=JraRefundReviewRequired("private source detail", (4,))) as read:
            r = call(app, "/api/jra/result-candidate", QUERY_STRING=query)
            self.assertEqual(r["status"], "409 Conflict")
            obj = json.loads(r["body"])
            self.assertEqual(obj["code"], "refund_review_required")
            self.assertEqual((obj["date"], obj["track"], obj["race"]), (DAY, "京都", 8))
            self.assertEqual(obj["nonstarterNumberCandidates"], [4])
            self.assertFalse(obj["officialJraVerified"])
            self.assertFalse(obj["settlementReady"])
            self.assertNotIn(b"private source detail", r["body"])
            self.assertNotIn("trifectaCandidates", obj)
            read.assert_called_once_with(URL, DAY, "京都", 8)

    def test_official_source_access_denial_is_safe_and_pending(self):
        from jra_official_result_probe import JraSourceAccessDenied
        from test_jra_official_result_probe import DAY, URL
        app = create_app(settings_for())
        query = urlencode({"date": DAY, "track": "京都", "race": 8, "url": URL})
        with patch("private_service.probe_official_result_page",
                   side_effect=JraSourceAccessDenied("private upstream text")):
            response = call(app, "/api/jra/result-candidate", QUERY_STRING=query)
        self.assertEqual(response["status"], "503 Service Unavailable")
        body = json.loads(response["body"])
        self.assertEqual(body["code"], "official_source_access_denied")
        self.assertFalse(body["officialJraVerified"])
        self.assertFalse(body["settlementReady"])
        self.assertNotIn(b"private upstream text", response["body"])

    def test_unconfigured_returns_empty_not_fake_losses(self):
        private = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY":"1",
                              "KEIBA_RENDER_PREVIEW_ONLY":"0"})
        resp = get_day(private)
        self.assertEqual(resp["status"], "200 OK")
        obj = json.loads(resp["body"])
        self.assertFalse(obj["available"])
        self.assertIsNone(obj["review"])
        self.assertFalse(obj["officialFeedConnected"])
        self.assertFalse(obj["captureAuditVerified"])

    def test_snapshots_are_pending_without_an_independent_result_feed(self):
        private = create_app(settings_for(race(), race("京都", 2)))
        resp = get_day(private)
        self.assertEqual(resp["status"], "200 OK")
        data = json.loads(resp["body"])
        self.assertTrue(data["available"])
        self.assertFalse(data["captureAuditVerified"])
        self.assertFalse(data["officialFeedConnected"])
        view = data["review"]
        self.assertEqual(view["reviewedRaces"], 0)
        self.assertEqual(view["pendingRaces"], 2)
        self.assertIsNone(view["roiPercent"])
        self.assertEqual(view["pendingStakeYen"], 600)
        self.assertEqual(view["totalInvestedYen"], 0)
        self.assertFalse(view["actualPurchase"])
        self.assertEqual(len(view["venueBreakdown"]), 2)
        self.assertNotIn(b"999999999", resp["body"])
        self.assertNotIn(b"888888888", resp["body"])
        self.assertNotIn(b"lockedAt", resp["body"])

    def test_mismatch_date_shows_no_races(self):
        private = create_app(settings_for(race()))
        out = get_day(private, day="2026-11-07")
        self.assertEqual(out["status"], "200 OK")
        self.assertFalse(json.loads(out["body"])["available"])

    def test_access_controls_and_query_rejection(self):
        private = create_app(settings_for(race()))
        self.assertEqual(get_day(private, auth="")["status"], "401 Unauthorized")
        self.assertEqual(get_day(private, HTTP_X_KEIBA_REQUEST="")["status"],
                         "403 Forbidden")
        self.assertEqual(get_day(private, HTTP_SEC_FETCH_SITE="cross-site")["status"],
                         "403 Forbidden")
        for query in ("", "date=2026-11-08&date=2026-11-07",
                      "date=2026-11-31", "date=../../secret",
                      "date=2026-11-08&foo=1"):
            with self.subTest(query=query):
                out=call(private, "/api/owner-100yen-review", QUERY_STRING=query)
                self.assertEqual(out["status"], "400 Bad Request")

    def test_invalid_source_or_postrace_lock_fails_closed(self):
        late = race()
        late["lockedAt"] = late["scheduledOffAt"]
        data = settings_for(late)
        for bad in (
            data["KEIBA_OWNER_FROZEN_PREDICTIONS_JSON"],
            "{invalid",
            json.dumps({"schema":SCHEMA, "snapshots":[{
                **race(), "privateSecret": "must_not_leak"}]}),
        ):
            with self.subTest(payload=bad[:20]):
                config = {**data,"KEIBA_OWNER_FROZEN_PREDICTIONS_JSON":bad}
                out=get_day(create_app(config))
                self.assertEqual(out["status"], "503 Service Unavailable")
                self.assertNotIn(b"privateSecret", out["body"])
                self.assertNotIn(b"must_not_leak", out["body"])

    def test_snapshot_strict_shape_and_day_validation(self):
        s = json.dumps({"schema":SCHEMA,"snapshots":[race()]})
        self.assertEqual(len(decode_frozen_snapshots(s,"2026-11-08")),1)
        with self.assertRaises(FrozenSnapshotError):
            decode_frozen_snapshots(s,"2026-99-88")
        with self.assertRaises(FrozenSnapshotError):
            decode_frozen_snapshots(json.dumps({
                "schema":SCHEMA,"snapshots":[race()],
                "officialResults":[]}),"2026-11-08")



class DrawCalibrationPrivateTests(unittest.TestCase):
    def test_owner_only_no_provider_reads(self):
        from test_owner_draw_weight_study import example, rows, DAY, BEFORE, AFTER
        from owner_draw_weight_study import issue_draw_locks, issue_draw_outcomes
        secret=SETTINGS["KEIBA_OWNER_PASSWORD"]
        locks=issue_draw_locks(*example(),secret,BEFORE)
        out=issue_draw_outcomes(locks,rows(),secret,DAY,now=AFTER,source_read_count=1)["receipts"]
        body={"records":[dict(prestart=locks[0],outcome=out[0])]}
        app=create_app({**SETTINGS,"KEIBA_RENDER_PRIVATE_ONLY":"1","KEIBA_RENDER_PREVIEW_ONLY":"0"})
        path="/api/owner-draw-weight-calibration"
        with patch("private_service.fetch_finished_race_results",side_effect=AssertionError("No JRDB read")), \
             patch("private_service.probe_official_result_page",side_effect=AssertionError("No JRA read")):
            self.assertIn(call(app,path,method="POST",auth="",data=body)["status"].split()[0],("303","401"))
            self.assertEqual(call(app,path,method="POST",data=body,HTTP_SEC_FETCH_SITE="cross-site")["status"],"403 Forbidden")
            self.assertEqual(call(app,path,method="POST",data={**body,"result":{}})["status"],"400 Bad Request")
            response=call(app,path,method="POST",data=body)
            self.assertEqual(response["status"],"200 OK")
            report=json.loads(response["body"])
            self.assertEqual(report["verified"],1)
            self.assertEqual(report["additionalProviderReads"],0)
            self.assertFalse(report["formalScoreReady"])
            self.assertEqual(len(report["comparisons"]),4)
            self.assertEqual(report["comparisons"][0]["historyHold"],1)
            self.assertEqual(report["comparisons"][1]["unknownGoing"],1)
            self.assertIsNone(report["comparisons"][0]["winLoss"])
            self.assertNotIn("runners",repr(report))


class OwnerFactorContributionArchivePrivateTests(unittest.TestCase):
    def test_verify_only_authenticated_no_provider_reads(self):
        from test_owner_factor_outcomes import results, AFTER, DAY
        from test_owner_factor_observations import BEFORE
        from test_owner_seven_factor_coverage import example
        from owner_factor_observation_receipts import issue_factor_captures
        from owner_factor_outcome_review import issue_factor_outcomes
        secret=SETTINGS["KEIBA_OWNER_PASSWORD"]
        report=example()
        report["raceCount"]=len(report["races"])
        pre=issue_factor_captures(report,secret,BEFORE)
        receipt=issue_factor_outcomes(pre,results(),secret,DAY,now=AFTER,
                                      source_read_count=1)["factorContributionDayReceipt"]
        self.assertIsNotNone(receipt)
        body={"records":[receipt]}
        app=create_app({**SETTINGS,"KEIBA_RENDER_PRIVATE_ONLY":"1","KEIBA_RENDER_PREVIEW_ONLY":"0"})
        path="/api/owner-factor-contribution-archive-verify"
        with patch("private_service.fetch_finished_race_results",side_effect=AssertionError("No JRDB read")), \
             patch("private_service.probe_official_result_page",side_effect=AssertionError("No JRA read")):
            self.assertIn(call(app,path,method="POST",auth="",data=body)["status"].split()[0],("303","401"))
            self.assertEqual(call(app,path,method="POST",data=body,
                                  HTTP_SEC_FETCH_SITE="cross-site")["status"],"403 Forbidden")
            self.assertEqual(call(app,path,method="POST",data={"records":[receipt,receipt]})["status"],"400 Bad Request")
            self.assertEqual(call(app,path,method="POST",data={"records":[{**receipt,"signature":"f"*64}]})["status"],"400 Bad Request")
            response=call(app,path,method="POST",data=body)
            self.assertEqual(response["status"],"200 OK")
            summary=json.loads(response["body"])
            self.assertEqual(summary["verifiedDayCount"],1)
            self.assertEqual(summary["providerCalls"],0)
            self.assertFalse(summary["scopeResults"][0]["ratesShown"])
            self.assertFalse(summary["officialJraVerified"])
            self.assertFalse(summary["changesExistingReceipts"])
            self.assertNotIn("signature",repr(summary))


class OwnerJraFactorReferencePrivateTests(unittest.TestCase):
    def test_existing_jra_read_only_and_signed_classification(self):
        from test_owner_jra_factor_signed import candidate, DATE, NOW
        from test_owner_factor_outcomes import results, AFTER, DAY
        from test_owner_factor_observations import BEFORE
        from test_owner_seven_factor_coverage import example
        from owner_factor_observation_receipts import issue_factor_captures
        from owner_factor_outcome_review import issue_factor_outcomes
        from owner_jra_factor_reference import verify_jra_factor_reference
        secret=SETTINGS["KEIBA_OWNER_PASSWORD"]
        report=example()
        report["raceCount"]=len(report["races"])
        pre=issue_factor_captures(report,secret,BEFORE)
        out=issue_factor_outcomes(pre,results(),secret,DAY,now=AFTER,source_read_count=1)["receipts"]
        body=dict(date=DATE,track="東京",race=1,
                  url="https://www.jra.go.jp/JRADB/accessS.html?CNAME=pw01sde0105209901010120990101%2FA0",
                  factorReceipt=pre[0],factorOutcome=out[0])
        app=create_app({**SETTINGS,"KEIBA_RENDER_PRIVATE_ONLY":"1","KEIBA_RENDER_PREVIEW_ONLY":"0"})
        path="/api/jra/result-factor-candidate"
        with patch("private_service.probe_official_result_page",return_value=candidate()) as probe, \
             patch("private_service._now_in_jst",return_value=NOW.isoformat()), \
             patch("private_service.fetch_finished_race_results",side_effect=AssertionError("No JRDB read")):
            denied=call(app,path,method="POST",auth="",data=body)
            self.assertIn(denied["status"].split()[0],("303","401"))
            cross=call(app,path,method="POST",data=body,HTTP_SEC_FETCH_SITE="cross-site")
            self.assertEqual(cross["status"],"403 Forbidden")
            malformed=call(app,path,method="POST",data={**body,"candidate":candidate()})
            self.assertEqual(malformed["status"],"400 Bad Request")
            probe.assert_not_called()
            response=call(app,path,method="POST",data=body)
            self.assertEqual(response["status"],"200 OK")
            probe.assert_called_once_with(body["url"],DATE,"東京",1)
            public=json.loads(response["body"])
            ref=public["factorReferenceReview"]
            self.assertEqual(ref["status"],"compared")
            self.assertTrue(ref["researchReceiptsVerified"])
            self.assertFalse(ref["officialJraVerified"])
            verify_jra_factor_reference(ref["receipt"],pre[0],out[0],secret,DATE,"東京",1)
            recheck="/api/owner-verify-jra-factor-study"
            study={"records":[dict(prestart=pre[0],outcome=out[0],reference=ref["receipt"])]}
            self.assertIn(call(app,recheck,method="POST",auth="",data=study)["status"].split()[0],("303","401"))
            self.assertEqual(call(app,recheck,method="POST",data=study,HTTP_SEC_FETCH_SITE="cross-site")["status"],"403 Forbidden")
            self.assertEqual(call(app,recheck,method="POST",data={**study,"candidate":candidate()})["status"],"400 Bad Request")
            checked=call(app,recheck,method="POST",data=study)
            self.assertEqual(checked["status"],"200 OK")
            v=json.loads(checked["body"])
            self.assertEqual(v["additionalProviderReads"],0)
            self.assertTrue(v["records"][0]["pairVerified"])
            self.assertEqual(v["records"][0]["referenceStatus"],"verified")
            self.assertEqual(v["records"][0]["categories"],ref["receipt"]["snapshot"]["categories"])
            from test_owner_jra_factor_signed import course_lock
            context_study={"records":[{**study["records"][0],"courseContext":course_lock(secret)}]}
            response=call(app,recheck,method="POST",data=context_study)
            self.assertEqual(response["status"],"200 OK")
            context_checked=json.loads(response["body"])["records"][0]
            self.assertEqual(context_checked["courseContextStatus"],"verified")
            self.assertEqual(context_checked["courseContext"],{"surface":"芝","distanceM":1600,"turn":"左"})
            self.assertNotIn("runners",repr(context_checked))
            ground_study={"records":[{**study["records"][0],"courseContext":course_lock(secret,going="稍重"),
                                      "includeGoing":True}]}
            ground_response=call(app,recheck,method="POST",data=ground_study)
            self.assertEqual(ground_response["status"],"200 OK")
            ground_report=json.loads(ground_response["body"])
            self.assertEqual(ground_report["additionalProviderReads"],0)
            self.assertEqual(ground_report["records"][0]["courseContext"],
                             {"surface":"芝","distanceM":1600,"turn":"左","going":"稍重"})
            self.assertNotIn("runners",repr(ground_report))

            probe.assert_called_once()

            self.assertNotIn("horses",repr(ref))
            modified={**body,"factorOutcome":{**body["factorOutcome"],"signature":"0"*64}}
            other=call(app,path,method="POST",data=modified)
            self.assertEqual(other["status"],"200 OK")
            self.assertEqual(probe.call_count,2)
            self.assertEqual(json.loads(other["body"])["factorReferenceReview"]["status"],"record_unverified")
            self.assertIsNone(json.loads(other["body"])["factorReferenceReview"]["receipt"])


if __name__ == "__main__":
    unittest.main()
