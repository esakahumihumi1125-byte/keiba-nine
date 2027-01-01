"""Synthetic archive-only tests: no credentials, database or HTTP requests."""
import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import owner_background_prestart_archive as bg
from owner_forecast_delivery import SCHEMA, validate_owner_forecast
from owner_prestart_receipt import issue_preview_receipts
from owner_receipt_archive import ArchiveUnavailable, ArchiveAuthorizationRequired

DAY = "2027-01-03"
NOW = datetime(2027, 1, 3, 9, 0, tzinfo=bg.JST)
KEY = "synthetic-only-archive-signing-key-not-a-real-key-1234567890-!@#"


def race(n, time="12:00", status="買い候補", track="東京"):
    first, second, third = [1,2], [1,2,3], [1,2,3,4]
    return dict(track=track, race=n, time=time, course="芝1600m", field=8,
                rank=[1,2,3,4], first=first, second=second, third=third,
                points=len({(a,b,c) for a in first for b in second for c in third if len({a,b,c})==3}),
                confidence=3, status=status, headNames=[None,None], note="synthetic",
                provisional=True,jraOfficialConfirmed=False,fullFactorVerified=False)


def settings(*races, day=DAY):
    return {"RENDER":"true","RENDER_SERVICE_TYPE":"web","KEIBA_RENDER_PRIVATE_ONLY":"1",
            "KEIBA_OWNER_RECEIPT_ARCHIVE_ENABLED":"1",
            "KEIBA_OWNER_RECEIPT_ARCHIVE_DATABASE_URL":"postgresql://synthetic:fixture@invalid.example:5432/test",
            "KEIBA_OWNER_RECEIPT_SIGNING_SECRET":KEY,
            "KEIBA_OWNER_FORECAST_JSON":json.dumps({"schema":SCHEMA,"date":day,"races":list(races)},ensure_ascii=False)}


def signed(*races, now=NOW):
    doc=validate_owner_forecast({"schema":SCHEMA,"date":DAY,"races":list(races)})
    return issue_preview_receipts(doc,KEY,DAY,now=now)["receipts"]


class BackgroundArchiveTests(unittest.TestCase):
    def test_private_guard_and_existing_archive_only(self):
        cfg=settings(race(1))
        with patch.object(bg,"read_day") as read, patch.object(bg,"save_first_and_read") as save:
            for change in ({"GITHUB_ACTIONS":"true"},{"RENDER":"false"},
                           {"KEIBA_RENDER_PREVIEW_ONLY":"1"},{bg.FLAG:"0"},
                           {"KEIBA_RENDER_PRIVATE_ONLY":"0"},{"KEIBA_ALLOW_LOCAL_HTTP":"1"}):
                self.assertEqual(bg.run_once({**cfg,**change},clock=lambda:NOW).status,"disabled")
            self.assertEqual(bg.run_once({**cfg,"KEIBA_OWNER_RECEIPT_ARCHIVE_ENABLED":"0"},clock=lambda:NOW).status,"archive_disabled")
            self.assertEqual(bg.run_once({**cfg,"KEIBA_OWNER_RECEIPT_SIGNING_SECRET":""},clock=lambda:NOW).status,"archive_unconfigured")
            read.assert_not_called();save.assert_not_called()

    def test_date_and_no_available_forecast_do_not_touch_storage(self):
        with patch.object(bg,"read_day") as read, patch.object(bg,"save_first_and_read") as save:
            self.assertEqual(bg.run_once(settings(race(1),day="2027-01-02"),clock=lambda:NOW).status,"past_day")
            self.assertEqual(bg.run_once(settings(race(1),day="2027-01-06"),clock=lambda:NOW).status,"waiting")
            self.assertEqual(bg.run_once(settings(race(1,"08:59"),race(2,status="見送り")),clock=lambda:NOW).status,"no_eligible")
            cfg=settings(race(1));cfg.pop("KEIBA_OWNER_FORECAST_JSON")
            self.assertEqual(bg.run_once(cfg,clock=lambda:NOW).status,"no_forecast")
            cfg["KEIBA_OWNER_FORECAST_JSON"]="invalid"
            self.assertEqual(bg.run_once(cfg,clock=lambda:NOW).status,"invalid")
            read.assert_not_called();save.assert_not_called()

    def test_new_only_and_preserve_original(self):
        cfg=settings(race(1),race(2),race(3,status="見送り"),race(4,"08:00"))
        original=signed(race(1),now=NOW-timedelta(minutes=5))
        def write(settings,secret,day,submitted):
            self.assertEqual(secret,KEY);self.assertEqual(day,DAY)
            self.assertEqual([x["snapshot"]["race"] for x in submitted],[2])
            return original+submitted
        with patch.object(bg,"read_day",return_value=original) as read, patch.object(bg,"save_first_and_read",side_effect=write) as save:
            self.assertEqual(bg.run_once(cfg,clock=lambda:NOW), bg.Outcome("confirmed",2,1,2))
            read.assert_called_once();save.assert_called_once()
        with patch.object(bg,"read_day",return_value=original+signed(race(2))), patch.object(bg,"save_first_and_read") as save:
            self.assertEqual(bg.run_once(cfg,clock=lambda:NOW),bg.Outcome("confirmed",2,0,2))
            save.assert_not_called()

    def test_storage_read_delay_removes_expired_race(self):
        cfg=settings(race(1,"09:01"),race(2,"12:00"))
        clock=Mock(side_effect=[NOW,NOW+timedelta(minutes=2)])
        def write(settings,secret,day,submitted):
            self.assertEqual([x["snapshot"]["race"] for x in submitted],[2])
            self.assertIn("00:02:00",submitted[0]["snapshot"]["lockedAt"])
            return submitted
        with patch.object(bg,"read_day",return_value=[]),patch.object(bg,"save_first_and_read",side_effect=write):
            self.assertEqual(bg.run_once(cfg,clock=clock),bg.Outcome("confirmed",1,1,1))

    def test_invalid_signature_or_storage_uncertainty_never_claims_saved(self):
        cfg=settings(race(1),race(2))
        broken=signed(race(1));broken[0]["signature"]="0"*64
        with patch.object(bg,"read_day",return_value=broken),patch.object(bg,"save_first_and_read") as save:
            self.assertEqual(bg.run_once(cfg,clock=lambda:NOW).status,"invalid")
            save.assert_not_called()
        with patch.object(bg,"read_day",side_effect=ArchiveAuthorizationRequired()),patch.object(bg,"save_first_and_read") as save:
            self.assertEqual(bg.run_once(cfg,clock=lambda:NOW).status,"archive_authorization_required")
            save.assert_not_called()
        with patch.object(bg,"read_day",return_value=[]),patch.object(bg,"save_first_and_read",return_value=[]):
            self.assertEqual(bg.run_once(cfg,clock=lambda:NOW).status,"retry")
        with patch.object(bg,"read_day",return_value=[]),patch.object(bg,"save_first_and_read",side_effect=ArchiveUnavailable()):
            self.assertEqual(bg.run_once(cfg,clock=lambda:NOW).status,"retry")

    def test_shutdown_and_retry_bound(self):
        stop=Event();stop.set()
        with patch.object(bg,"read_day") as read:
            self.assertEqual(bg.run_once(settings(race(1)),clock=lambda:NOW,stop=stop).status,"stopped")
            read.assert_not_called()
        stop=Mock();stop.is_set.return_value=False;stop.wait.return_value=False
        step=Mock(return_value=bg.Outcome("retry"))
        with patch.object(bg.logging,"warning"):
            bg.run_loop({},stop,step=step)
        self.assertEqual(step.call_count,bg.MAX_FAILURES)
        self.assertEqual(stop.wait.call_count,bg.MAX_FAILURES-1)
        step=Mock(side_effect=[bg.Outcome("waiting"),bg.Outcome("confirmed",1,1,1)])
        with patch.object(bg.logging,"warning"):
            bg.run_loop({},stop,step=step)
        self.assertEqual(step.call_count,2)
        stop.wait.assert_called_with(bg.FUTURE_CHECK_SECONDS)

    def test_private_gunicorn_hook_starts_and_stops_without_blocking_worker(self):
        import os
        import runpy
        from types import SimpleNamespace
        env = {**settings(race(1)), "KEIBA_OWNER_PASSWORD": "Synthetic-Password-For-Startup-Tests-12345",
               "JRDB_PRIVATE_ENABLED":"0","KEIBA_ALLOW_LOCAL_HTTP":"0","RENDER_SERVICE_TYPE":"web"}
        config=Path(__file__).resolve().parents[1]/"deploy"/"render-owner-private.py"
        handle=object()
        with patch.dict(os.environ,env,clear=True):
            hooks=runpy.run_path(str(config))
            worker=SimpleNamespace()
            with patch.object(bg,"start_background_archive",return_value=handle) as start, \
                 patch.object(bg,"stop_background_archive") as stop:
                hooks["post_worker_init"](worker)
                self.assertEqual(worker.owner_prestart_archive_handle,handle)
                start.assert_called_once()
                self.assertEqual(start.call_args.args[0]["KEIBA_RENDER_PRIVATE_ONLY"],"1")
                hooks["worker_exit"](None,worker)
                stop.assert_called_once_with(handle)
            with patch.object(bg,"start_background_archive",side_effect=RuntimeError("synthetic")), \
                 patch("logging.warning"):
                other=SimpleNamespace()
                hooks["post_worker_init"](other)
                hooks["worker_exit"](None,other)

    def test_no_thread_in_preview_or_ci(self):
        with patch.object(bg,"Thread") as factory:
            self.assertIsNone(bg.start_background_archive({"GITHUB_ACTIONS":"true"}))
            factory.assert_not_called()


if __name__=="__main__":
    unittest.main()
