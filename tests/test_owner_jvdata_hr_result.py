"""Synthetic 719-byte HR fixtures only; no JV-Link or JRA network access."""
import copy
from datetime import datetime, timedelta
from itertools import permutations
import json
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from owner_jvdata_hr_result import (
    parse_hr_record, normalize_hr_day, compare_research79_with_hr,
    compare_research79_with_sanitized_hr, HrResultError,
)
from owner_research6_draft_receipts import issue_research6_draft_receipts, _sign
from test_owner_research6_draft_receipts import setup, DAY, NOW, SECRET

AFTER_RACING = NOW + timedelta(hours=10)


def hr(*, day=DAY, track="05", race=1, division="1", payouts=((1, 2, 3, 12340),),
       refunds=(), unestablished="0", special="0"):
    raw = bytearray(b" " * 719)
    raw[:2] = b"HR"; raw[2:3] = division.encode()
    raw[3:11] = day.encode(); raw[11:15] = day[:4].encode()
    raw[15:19] = day[4:].encode(); raw[19:21] = track.encode()
    raw[21:25] = b"0101"; raw[25:27] = f"{race:02d}".encode()
    raw[27:29] = b"18"; raw[29:31] = b"18"
    raw[31:39] = b"0" * 8; raw[39:40] = unestablished.encode()
    raw[40:48] = b"0" * 8; raw[48:49] = special.encode()
    raw[49:57] = b"0" * 8; raw[57:58] = (b"1" if refunds else b"0")
    raw[58:86] = bytes("".join("1" if n in refunds else "0" for n in range(1, 29)), "ascii")
    for index, (a, b, c, yen) in enumerate(payouts):
        start = 603 + index * 19
        raw[start:start+19] = f"{a:02d}{b:02d}{c:02d}{yen:9d}{index+1:4d}".encode()
    raw[-2:] = b"\r\n"
    return bytes(raw)


class HrResultTests(unittest.TestCase):
    def test_exact_payout_and_refund_without_popularity_or_odds(self):
        row = parse_hr_record(hr(payouts=((1, 2, 3, 12340), (1, 3, 2, 4560)),
                                    refunds=(8,)), DAY)
        self.assertEqual(row["trifectaPayouts"], [
            {"ticket": [1, 2, 3], "payoutYen": 12340},
            {"ticket": [1, 3, 2], "payoutYen": 4560},
        ])
        self.assertEqual(row["trifectaRefundHorseNumbers"], [8])
        self.assertTrue(row["exactTrifectaReferenceReady"])
        self.assertFalse(row["officialJraWebsiteVerified"])
        self.assertFalse(row["settlementReady"])
        self.assertFalse(row["oddsUsed"])
        self.assertFalse(row["popularityUsed"])
        self.assertNotIn("popularityRank", repr(row))

    def test_malformed_wrong_day_and_special_records(self):
        for raw in (b"", hr()[:-1], hr(track="99"), hr(day="20990230"),
                    hr(payouts=((1, 1, 2, 100),))):
            with self.subTest(length=len(raw)), self.assertRaises(HrResultError):
                parse_hr_record(raw, DAY)
        self.assertFalse(parse_hr_record(hr(special="1"), DAY)["exactTrifectaReferenceReady"])
        with self.assertRaises(HrResultError):
            parse_hr_record(hr(refunds=(8,))[:57] + b"0" + hr(refunds=(8,))[58:], DAY)

    def test_monday_revision_wins_and_cancelled_race_is_separate(self):
        rows = normalize_hr_day([
            hr(division="1", payouts=((1, 2, 3, 1000),)),
            hr(division="2", payouts=((1, 2, 3, 1100),)),
            hr(track="06", race=2, division="9", payouts=()),
        ], DAY)
        by_race = {(row["track"], row["race"]): row for row in rows}
        self.assertEqual(by_race[("東京", 1)]["trifectaPayouts"][0]["payoutYen"], 1100)
        self.assertEqual(by_race[("中山", 2)]["status"], "cancelled")
        self.assertFalse(by_race[("中山", 2)]["exactTrifectaReferenceReady"])

    def test_superseded_conflicting_revisions_do_not_depend_on_file_order(self):
        first = hr(payouts=((1, 2, 3, 1000),))
        conflicting = hr(payouts=((1, 2, 3, 1050),))
        newest = hr(division="2", payouts=((1, 2, 3, 1100),))
        for revisions in permutations((first, conflicting, newest)):
            with self.subTest(order=[row[2:3] for row in revisions]):
                self.assertEqual(normalize_hr_day(revisions, DAY),
                                 [parse_hr_record(newest, DAY)])

    def test_conflicting_latest_revisions_leave_only_that_race_pending(self):
        latest = hr(division="2", payouts=((1, 2, 3, 1100),))
        conflict = hr(division="2", payouts=((1, 2, 3, 1150),))
        other = hr(race=2)
        self.assertEqual(normalize_hr_day([latest, conflict], DAY), [])
        for rows in permutations((latest, conflict, other)):
            self.assertEqual(normalize_hr_day([*rows, latest], DAY),
                             [parse_hr_record(other, DAY)])

    def test_same_date_cancellation_and_payout_leave_only_that_race_pending(self):
        paid = hr(division="2")
        cancelled = hr(division="9", payouts=())
        other = hr(race=2)
        for rows in permutations((paid, cancelled, other)):
            self.assertEqual(normalize_hr_day(rows, DAY), [parse_hr_record(other, DAY)])
        later = paid[:3] + b"20990102" + paid[11:]
        self.assertEqual(normalize_hr_day([later, cancelled, paid], DAY),
                         [parse_hr_record(later, DAY)])

    def test_withdrawal_suppresses_only_its_race_until_a_later_revision(self):
        original = hr(division="2")
        deleted = hr(division="0")[:27] + b" " * (719 - 27 - 2) + b"\r\n"
        other = hr(race=2)
        for rows in permutations((original, deleted, other)):
            self.assertEqual(normalize_hr_day(rows, DAY), [parse_hr_record(other, DAY)])
        later = original[:3] + b"20990102" + original[11:]
        self.assertEqual(normalize_hr_day([later, deleted], DAY),
                         [parse_hr_record(later, DAY)])

    def test_signed_research79_reference_roi_never_becomes_official(self):
        programme, history = setup()
        receipts = issue_research6_draft_receipts(
            history, programme, SECRET, DAY, now=NOW)["receipts"]
        snapshot = receipts[0]["snapshot"]
        winner = snapshot["tickets"][0]
        result = compare_research79_with_hr(
            receipts, SECRET, DAY,
            [hr(track="05", race=1,
                payouts=((winner[0], winner[1], winner[2], 25000),))], now=AFTER_RACING)
        self.assertEqual(result["grossStakeYen"], snapshot["amountYen"])
        self.assertEqual(result["referenceReturnedYen"], 25000)
        self.assertEqual(result["referenceRoiPercent"], 625.0)
        self.assertFalse(result["officialJraWebsiteVerified"])
        self.assertFalse(result["settlementReady"])
        self.assertFalse(result["changesExistingReceipts"])
        self.assertFalse(result["changesOfficialRoi"])
        self.assertFalse(result["actualPurchase"])

    def test_ordinary_refunds_and_cancellation_have_separate_totals(self):
        programme, history = setup()
        first, = issue_research6_draft_receipts(
            history, programme, SECRET, DAY, now=NOW)["receipts"]
        second = copy.deepcopy(first)
        second["snapshot"]["race"] = 2
        second["signature"] = _sign(second["snapshot"], SECRET)
        tickets = first["snapshot"]["tickets"]
        winner = tickets[0]
        scratched = next(n for ticket in tickets for n in ticket if n not in winner)
        expected_refund = 100 * sum(scratched in ticket for ticket in tickets)
        result = compare_research79_with_hr(
            [first, second], SECRET, DAY,
            [hr(payouts=((*winner, 25000),), refunds=(scratched,)),
             hr(race=2, division="9", payouts=())], now=AFTER_RACING)
        ordinary, cancelled = result["races"]
        self.assertEqual((ordinary["payoutYen"], ordinary["refundYen"]),
                         (25000, expected_refund))
        stake = second["snapshot"]["amountYen"]
        self.assertEqual((cancelled["payoutYen"], cancelled["refundYen"]), (0, stake))
        self.assertEqual(result["referencePayoutYen"], 25000)
        self.assertEqual(result["referenceRefundYen"], expected_refund + stake)
        self.assertEqual(result["referenceReturnedYen"], 25000 + expected_refund + stake)
        self.assertFalse(result["settlementReady"])

    def test_conflicting_payout_and_refund_hold_only_the_affected_race(self):
        programme, history = setup()
        first, = issue_research6_draft_receipts(
            history, programme, SECRET, DAY, now=NOW)["receipts"]
        second = copy.deepcopy(first)
        second["snapshot"]["race"] = 2
        second["signature"] = _sign(second["snapshot"], SECRET)
        saved = first["snapshot"]
        chosen_ticket = tuple(saved["tickets"][0])
        unchosen_ticket = (16, 17, 18)
        self.assertNotIn(list(unchosen_ticket), saved["tickets"])
        for contradictory in (
            hr(payouts=((*chosen_ticket, 12500),), refunds=(chosen_ticket[0],)),
            hr(payouts=((*unchosen_ticket, 12500),), refunds=(16,)),
            hr(division="9", payouts=((*chosen_ticket, 12500),)),
        ):
            with self.subTest(record=contradictory[2:3]):
                result = compare_research79_with_hr(
                    [first, second], SECRET, DAY,
                    [contradictory, hr(race=2, payouts=((*chosen_ticket, 9000),))],
                    now=AFTER_RACING)
                self.assertEqual(result["reviewedRaces"], 1)
                self.assertEqual(result["pendingStakeYen"], saved["amountYen"])
                self.assertIsNone(result["races"][0]["returnedYen"])
                self.assertEqual(result["races"][1]["returnedYen"], 9000)
                self.assertIsNone(result["referenceRoiPercent"])

    def test_future_revision_and_unstarted_race_cannot_contribute_to_reference_return(self):
        programme, history = setup()
        receipts = issue_research6_draft_receipts(
            history, programme, SECRET, DAY, now=NOW)["receipts"]
        saved = receipts[0]["snapshot"]
        scheduled = datetime.fromisoformat(saved["scheduledOffAt"])
        future_revision = bytearray(hr())
        future_revision[3:11] = (AFTER_RACING + timedelta(days=1)).strftime("%Y%m%d").encode()
        for stamp, record in ((NOW, hr()), (scheduled, hr()),
                              (AFTER_RACING, bytes(future_revision))):
            with self.subTest(stamp=stamp):
                report = compare_research79_with_hr(
                    receipts, SECRET, DAY, [record], now=stamp)
                self.assertEqual(report["reviewedRaces"], 0)
                self.assertEqual(report["pendingStakeYen"], saved["amountYen"])
                self.assertIsNone(report["races"][0]["returnedYen"])
                self.assertIsNone(report["referenceRoiPercent"])

    def test_missing_hr_keeps_full_stake_pending_and_tamper_is_rejected(self):
        programme, history = setup()
        receipts = issue_research6_draft_receipts(
            history, programme, SECRET, DAY, now=NOW)["receipts"]
        pending = compare_research79_with_hr(receipts, SECRET, DAY, [])
        self.assertEqual(pending["pendingStakeYen"], receipts[0]["snapshot"]["amountYen"])
        self.assertIsNone(pending["referenceRoiPercent"])
        tampered = copy.deepcopy(receipts); tampered[0]["signature"] = "0" * 64
        with self.assertRaises(HrResultError):
            compare_research79_with_hr(tampered, SECRET, DAY, [hr()])

    def test_sanitized_local_report_is_strict_and_still_reference_only(self):
        programme, history = setup()
        receipts = issue_research6_draft_receipts(
            history, programme, SECRET, DAY, now=NOW)["receipts"]
        winner = receipts[0]["snapshot"]["tickets"][0]
        rows = normalize_hr_day([hr(payouts=((winner[0], winner[1], winner[2], 9000),))], DAY)
        report = {
            "version": "owner-jvlink-local-hr-day-reference-1", "date": DAY,
            "capturedAt": AFTER_RACING.isoformat(), "raceCount": 1,
            "races": rows, "privateOwnerOnly": True, "localJvLinkRead": True,
            "recordStructureVerified": True,
            "jvDataSourceAuthenticityVerified": False,
            "officialJraWebsiteVerified": False, "settlementReady": False,
            "oddsUsed": False, "popularityUsed": False,
            "actualPurchase": False, "changesExistingReceipts": False,
            "changesOfficialRoi": False,
        }
        result = compare_research79_with_sanitized_hr(
            receipts, SECRET, DAY, report, now=AFTER_RACING)
        self.assertEqual(result["referenceReturnedYen"], 9000)
        self.assertFalse(result["officialJraWebsiteVerified"])
        scheduled = datetime.fromisoformat(receipts[0]["snapshot"]["scheduledOffAt"])
        for stale in (
            {**report, "capturedAt": scheduled.isoformat()},
            {**report, "capturedAt": (NOW - timedelta(days=1)).isoformat()},
        ):
            result = compare_research79_with_sanitized_hr(
                receipts, SECRET, DAY, stale, now=AFTER_RACING)
            self.assertEqual(result["reviewedRaces"], 0)
            self.assertIsNone(result["referenceRoiPercent"])
        for changed in (
                {**report, "capturedAt": (AFTER_RACING + timedelta(seconds=1)).isoformat()},
                {**report, "capturedAt": AFTER_RACING.replace(tzinfo=None).isoformat()},
                {**report, "jvDataSourceAuthenticityVerified": True},
                {**report, "date": "../../bad"},
                {**report, "races": [{**rows[0], "popularityRank": 1}]},
                {**report, "races": [{**rows[0], "exactTrifectaReferenceReady": False}]},
        ):
            with self.subTest(keys=changed.keys()), self.assertRaises(HrResultError):
                compare_research79_with_sanitized_hr(
                    receipts, SECRET, DAY, changed, now=AFTER_RACING)


class HrReferenceRouteTests(unittest.TestCase):
    def test_owner_route_is_private_pure_and_rejects_claim_or_tamper(self):
        from private_service import create_app
        from test_private_service import call, SETTINGS
        programme, history = setup()
        receipts = issue_research6_draft_receipts(
            history, programme, SETTINGS["KEIBA_OWNER_PASSWORD"], DAY, now=NOW)["receipts"]
        rows = normalize_hr_day([hr()], DAY)
        report = {
            "version": "owner-jvlink-local-hr-day-reference-1", "date": DAY,
            "capturedAt": AFTER_RACING.isoformat(), "raceCount": 1,
            "races": rows, "privateOwnerOnly": True, "localJvLinkRead": True,
            "recordStructureVerified": True,
            "jvDataSourceAuthenticityVerified": False,
            "officialJraWebsiteVerified": False, "settlementReady": False,
            "oddsUsed": False, "popularityUsed": False, "actualPurchase": False,
            "changesExistingReceipts": False, "changesOfficialRoi": False,
        }
        app = create_app({**SETTINGS, "KEIBA_RENDER_PRIVATE_ONLY": "1",
                          "KEIBA_RENDER_PREVIEW_ONLY": "0"})
        path = "/api/owner-jvdata-hr-reference-review"
        body = {"date": DAY, "receipts": receipts, "hrReport": report}
        self.assertEqual(call(app, path, method="POST", data=body, auth="")["status"],
                         "401 Unauthorized")
        with patch("owner_jvdata_hr_result.datetime", wraps=datetime) as clock:
            clock.now.return_value = AFTER_RACING
            response = call(app, path, method="POST", data=body)
        self.assertEqual(response["status"], "200 OK")
        result = json.loads(response["body"])
        self.assertFalse(result["officialJraWebsiteVerified"])
        self.assertFalse(result["settlementReady"])
        self.assertFalse(result["changesOfficialRoi"])
        self.assertEqual(result["reviewedRaces"], 1)
        for bad in (
            {**body, "receipts": [{**receipts[0], "signature": "0" * 64}]},
            {**body, "hrReport": {**report, "jvDataSourceAuthenticityVerified": True}},
            {**body, "extra": True},
        ):
            self.assertEqual(call(app, path, method="POST", data=bad)["status"],
                             "400 Bad Request")


if __name__ == "__main__":
    unittest.main()
