"""The local JV-Link reader is bounded, sanitized and create-only."""
import json
from datetime import timedelta
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import windows_jvlink_hr_result_preview as preview
from windows_jvlink_weekly_read import JvLocalCheckError
from test_owner_jvdata_hr_result import hr
from test_owner_research6_draft_receipts import DAY, NOW, SECRET, setup
from owner_jvdata_hr_result import compare_research79_with_sanitized_hr
from owner_research6_draft_receipts import issue_research6_draft_receipts


class FakeJv:
    def __init__(self, rows, *, close_code=0):
        self.rows = iter(rows)
        self.close_code = close_code
        self.open_calls = []
        self.close_calls = 0

    def JVInit(self, key):
        self.init_key = key
        return 0

    def JVOpen(self, *args):
        self.open_calls.append(args)
        return (0, 0, 0)

    def JVGets(self, _record, _size, _filename):
        try:
            raw = next(self.rows)
        except StopIteration:
            return (0, b"", b"")
        if isinstance(raw, int):
            return (raw, b"", b"")
        return (len(raw), raw, b"provider-name-must-not-leak")

    def JVClose(self):
        self.close_calls += 1
        return self.close_code


class HrLocalPreviewTests(unittest.TestCase):
    def read(self, fake):
        with patch.object(preview, "validate_day", return_value=DAY), \
                patch.object(preview.struct, "calcsize", return_value=8):
            return preview.read_hr_day(
                DAY, jv_factory=lambda: fake, sleep=lambda _seconds: None,
                monotonic=lambda: 0,
            )

    def test_one_race_open_skips_other_records_and_exports_sanitized_hr(self):
        unrelated = b"RA2" + b" " * 100
        fake = FakeJv([unrelated, hr(), hr(track="06", race=2), -1])
        report = self.read(fake)
        self.assertEqual(fake.open_calls, [("RACE", DAY + "000000", 2, 0, 0, "")])
        self.assertEqual(fake.close_calls, 1)
        self.assertEqual(report["raceCount"], 2)
        self.assertTrue(report["localJvLinkRead"])
        self.assertFalse(report["jvDataSourceAuthenticityVerified"])
        self.assertFalse(report["officialJraWebsiteVerified"])
        self.assertFalse(report["settlementReady"])
        rendered = json.dumps(report, ensure_ascii=False).lower()
        for forbidden in ("popularityrank", "odds", "provider-name", "rawrecord"):
            if forbidden == "odds":
                self.assertIn('"oddsused": false', rendered)
            else:
                self.assertNotIn(forbidden, rendered)

    def test_missing_hr_and_close_failure_fail_closed(self):
        with self.assertRaisesRegex(JvLocalCheckError, "NO_MATCHING_HR"):
            self.read(FakeJv([b"RA2" + b" " * 100]))
        with self.assertRaisesRegex(JvLocalCheckError, "CLOSE_FAILED"):
            self.read(FakeJv([hr()], close_code=-1))

    def test_withdrawn_races_can_be_exported_without_replacing_the_first_file(self):
        original = self.read(FakeJv([hr()]))
        revised = self.read(FakeJv([hr(), hr(division="0")]))
        self.assertEqual(revised["races"], [])
        self.assertEqual(revised["raceCount"], 0)
        programme, history = setup()
        receipts = issue_research6_draft_receipts(history, programme, SECRET, DAY,
                                                 now=NOW)["receipts"]
        after = NOW + timedelta(hours=10)
        result = compare_research79_with_sanitized_hr(
            receipts, SECRET, DAY, {**revised, "capturedAt": after.isoformat()}, now=after)
        self.assertEqual(result["pendingRaces"], 1)
        self.assertIsNone(result["referenceRoiPercent"])
        with tempfile.TemporaryDirectory() as directory, \
                patch.dict(os.environ, {"LOCALAPPDATA": directory}, clear=False):
            first = preview.save_local(original)
            updated = preview.save_local(revised, revision=True)
            self.assertNotEqual(updated, first)
            self.assertEqual(json.loads(first.read_text(encoding="utf-8")), original)
            self.assertEqual(json.loads(updated.read_text(encoding="utf-8")), revised)
            with self.assertRaisesRegex(JvLocalCheckError, "ALREADY_SAVED"):
                preview.save_local(revised, revision=True)

    def test_save_is_create_only_and_rejects_path_or_authenticity_claim(self):
        report = self.read(FakeJv([hr()]))
        with tempfile.TemporaryDirectory() as directory, \
                patch.dict(os.environ, {"LOCALAPPDATA": directory}, clear=False):
            target = preview.save_local(report)
            self.assertTrue(target.is_file())
            saved = json.loads(target.read_text(encoding="utf-8"))
            self.assertFalse(saved["jvDataSourceAuthenticityVerified"])
            self.assertNotIn("provider-name", target.read_text(encoding="utf-8"))
            with self.assertRaisesRegex(JvLocalCheckError, "ALREADY_SAVED"):
                preview.save_local(report)
            forged = dict(report, date="../escape")
            with self.assertRaisesRegex(JvLocalCheckError, "REPORT_INVALID"):
                preview.save_local(forged)
            forged = dict(report, jvDataSourceAuthenticityVerified=True)
            with self.assertRaisesRegex(JvLocalCheckError, "REPORT_INVALID"):
                preview.save_local(forged)


if __name__ == "__main__":
    unittest.main()
