"""Synthetic settlements: signed early tickets, multiple 3連単 and refunds.

All source URLs in this test use a fictitious 2099 date. These tests never
fetch JRA, connect JRDB, persist data or claim official verification.
"""
import copy
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from owner_official_settlement_replay import (
    SCHEMA, SettlementReplayError, replay_attested_settlements,
    sign_authenticated_source_record,
)
from owner_prestart_receipt import issue_preview_receipts, _sign
from test_owner_prestart_receipt import DAY, forecast, sample_race
from test_private_service import SETTINGS

RESULT_SECRET = "abcdefghijklmNOPQRSTUVWXYZ0123456789!@#$%^&*()_+=-K9"
PASS = SETTINGS["KEIBA_OWNER_PASSWORD"]
NOW = datetime(2099, 4, 12, 4, 0, tzinfo=timezone.utc)


def receipts():
    original = forecast(sample_race(), sample_race("京都", 2))
    return issue_preview_receipts(
        original, PASS, DAY,
        now=datetime(2099, 4, 11, 9, 0, tzinfo=timezone.utc)
    )["receipts"]


def payload(track="東京", race=1, status="settled"):
    return {
        "schema": SCHEMA,
        "date": DAY, "track": track, "race": race,
        "sourceUrl": "https://www.jra.go.jp/JRADB/accessS.html?"
                     "CNAME=pw01sde0105209901010120990412%2FAB",
        "sourceCollectedAt": "2099-04-12T11:25:00+09:00",
        "finalizedAt": "2099-04-12T11:00:00+09:00",
        "status": status,
        **({"officialOffAt": "2099-04-12T10:15:00+09:00"} if status == "settled" else {}),
        "trifectaPayouts": [
            {"ticket": [1, 2, 3], "payoutYen": 26050},
            {"ticket": [1, 2, 4], "payoutYen": 48920},
        ] if status == "settled" else [],
        "trioPayouts": [] ,
        "trifectaRefunds": [
            {"ticket": [2, 1, 3]}
        ] if status == "settled" else [],
        "trioRefunds": [],
        "sourceVerificationMethod": "server_authenticated_jra_page",
    }


def attest(item):
    return sign_authenticated_source_record(item, RESULT_SECRET)


class MultiWinnerSettlementReplayTests(unittest.TestCase):
    def test_two_distinct_dead_heat_payouts_refund_and_pending_race(self):
        before = receipts()
        official_shape = payload()
        untouched = copy.deepcopy((before, official_shape))
        out = replay_attested_settlements(
            before, PASS, DAY, [attest(official_shape)], RESULT_SECRET, now=NOW)
        self.assertEqual((before, official_shape), untouched)
        self.assertEqual(out["raceCount"], 2)
        self.assertEqual(out["attestedReplayRaces"], 1)
        self.assertEqual(out["pendingRaces"], 1)
        first = next(r for r in out["races"] if r["track"] == "東京")
        self.assertTrue(first["trifectaHit"])
        self.assertEqual(first["ticketCount"], 8)
        self.assertEqual(first["grossStakeYen"], 800)
        self.assertEqual(first["refundedTicketCount"], 1)
        self.assertEqual(first["returnedYen"], 26050+48920+100)
        self.assertEqual(out["returnedYen"], 75070)
        self.assertEqual(out["grossStakeYen"], 800)
        self.assertEqual(out["netYen"], 74270)
        self.assertEqual(out["payoutYen"], 26050 + 48920)
        self.assertEqual(out["refundYen"], 100)
        self.assertEqual(out["returnedYen"], out["payoutYen"] + out["refundYen"])
        self.assertEqual(out["cancelledRaces"], 0)
        self.assertEqual(first["payoutYen"], 74970)
        self.assertEqual(first["refundYen"], 100)
        self.assertFalse(first["raceCancelled"])
        self.assertEqual(first["pendingStakeYen"], 0)
        pending_row = next(r for r in out["races"] if r["status"] == "pending")
        self.assertEqual(out["pendingStakeYen"], pending_row["ticketCount"] * 100)
        self.assertEqual(pending_row["pendingStakeYen"], out["pendingStakeYen"])
        self.assertIsNone(pending_row["payoutYen"])
        self.assertIsNone(pending_row["refundYen"])
        self.assertIsNone(pending_row["raceCancelled"])
        self.assertEqual(out["pendingRaces"], 1)
        self.assertFalse(out["officialJraVerified"])
        self.assertFalse(out["independentJraFeedConnected"])
        self.assertFalse(out["sourceRecordsIndependentlyValidatedHere"])
        self.assertIsNone(out["officialRoiPercent"])
        self.assertFalse(out["actualPurchase"])
        self.assertFalse(out["changesExistingOfficialRoi"])
        for disallowed in ("trifectaTickets", "sourceUrl", "finalizedAt",
                           "20990412", "signature", "JRA_API_KEY"):
            self.assertNotIn(disallowed, repr(out))

    def test_cancelled_race_refunds_exactly_one_hundred_per_saved_ticket(self):
        saved = receipts()
        cancel = payload("東京", 1, "cancelled")
        out = replay_attested_settlements(
            saved, PASS, DAY, [attest(cancel)], RESULT_SECRET, now=NOW)
        race = out["races"][0]
        self.assertEqual(race["grossStakeYen"], 800)
        self.assertEqual(race["returnedYen"], 800)
        self.assertEqual(race["refundedTicketCount"], 8)
        self.assertFalse(race["trifectaHit"])
        self.assertEqual(out["replayRoiPercent"], 100.0)
        self.assertEqual(out["cancelledRaces"], 1)
        self.assertTrue(race["raceCancelled"])
        self.assertEqual(race["payoutYen"], 0)
        self.assertEqual(race["refundYen"], 800)
        self.assertEqual(out["payoutYen"], 0)
        self.assertEqual(out["refundYen"], 800)
        self.assertIsNone(out["officialRoiPercent"])

    def test_pre_off_cancellation_after_lock_refunds_without_waiting_for_off(self):
        saved = receipts()
        cancel = payload(status="cancelled")
        cancel.update(finalizedAt="2099-04-12T08:00:00+09:00",
                      sourceCollectedAt="2099-04-12T08:05:00+09:00")
        out = replay_attested_settlements(
            saved, PASS, DAY, [attest(cancel)], RESULT_SECRET,
            now=datetime(2099, 4, 12, 0, 0, tzinfo=timezone.utc))
        self.assertEqual(out["refundYen"], 800)
        self.assertEqual(out["payoutYen"], 0)
        self.assertEqual(out["cancelledRaces"], 1)
        self.assertFalse(out["officialJraVerified"])
        self.assertIsNone(out["officialRoiPercent"])

    def test_cancellation_at_or_before_forecast_lock_is_rejected(self):
        saved = issue_preview_receipts(
            forecast(sample_race()), PASS, DAY,
            now=datetime(2099, 4, 12, 0, 0, tzinfo=timezone.utc)
        )["receipts"]
        for finalized in ("2099-04-12T08:59:00+09:00",
                          "2099-04-12T09:00:00+09:00"):
            cancel = payload(status="cancelled")
            cancel.update(finalizedAt=finalized,
                          sourceCollectedAt="2099-04-12T09:05:00+09:00")
            with self.subTest(finalized=finalized), self.assertRaises(SettlementReplayError):
                replay_attested_settlements(
                    saved, PASS, DAY, [attest(cancel)], RESULT_SECRET, now=NOW)

    def test_no_authoritative_results_means_pending_not_zero_return(self):
        out = replay_attested_settlements(
            receipts(), PASS, DAY, [], RESULT_SECRET, now=NOW)
        self.assertEqual(out["attestedReplayRaces"], 0)
        self.assertEqual(out["pendingRaces"], 2)
        self.assertEqual(out["grossStakeYen"], 0)
        self.assertEqual(out["returnedYen"], 0)
        self.assertIsNone(out["replayRoiPercent"])
        self.assertTrue(all(r["returnedYen"] is None for r in out["races"]))
        self.assertEqual(out["pendingStakeYen"], sum(r["ticketCount"] * 100 for r in out["races"]))
        self.assertEqual(out["payoutYen"], 0)
        self.assertEqual(out["refundYen"], 0)
        self.assertEqual(out["cancelledRaces"], 0)
        self.assertTrue(all(r["refundYen"] is None and r["payoutYen"] is None for r in out["races"]))

    def test_official_start_is_required_and_early_starts_do_not_count(self):
        saved = receipts()[0]
        snapshot = saved["snapshot"]
        snapshot["lockedAt"] = "2099-04-12T09:30:00+09:00"
        saved["signature"] = _sign(snapshot, PASS)
        legacy = payload()
        del legacy["officialOffAt"]
        for item in (legacy, {**payload(), "officialOffAt": "2099-04-12T09:29:00+09:00"},
                     {**payload(), "officialOffAt": "2099-04-12T09:30:00+09:00"}):
            with self.subTest(item=item):
                result = replay_attested_settlements(
                    [saved], PASS, DAY, [attest(item)], RESULT_SECRET, now=NOW)
                self.assertEqual(result["pendingStakeYen"], 800)
                self.assertIsNone(result["races"][0]["returnedYen"])
        result = replay_attested_settlements(
            [saved], PASS, DAY, [attest(payload())], RESULT_SECRET, now=NOW)
        self.assertEqual(result["attestedReplayRaces"], 1)

    def test_verified_early_start_can_settle_before_original_schedule(self):
        saved = receipts()
        snapshot = saved[0]["snapshot"]
        snapshot["scheduledOffAt"] = "2099-04-12T10:45:00+09:00"
        saved[0]["signature"] = _sign(snapshot, PASS)
        early = payload()
        early.update(finalizedAt="2099-04-12T10:25:00+09:00",
                     sourceCollectedAt="2099-04-12T10:26:00+09:00")
        result = replay_attested_settlements(
            saved, PASS, DAY, [attest(early)], RESULT_SECRET, now=NOW)
        self.assertEqual(result["attestedReplayRaces"], 1)
        self.assertEqual(result["grossStakeYen"], 800)
        self.assertEqual(result["returnedYen"], 75070)

        snapshot["lockedAt"] = early["officialOffAt"]
        saved[0]["signature"] = _sign(snapshot, PASS)
        pending = replay_attested_settlements(
            saved, PASS, DAY, [attest(early)], RESULT_SECRET, now=NOW)
        self.assertEqual(pending["attestedReplayRaces"], 0)
        self.assertIsNone(pending["races"][0]["returnedYen"])

    def test_result_already_final_at_late_lock_does_not_abort_other_races(self):
        saved = receipts()
        late = saved[0]["snapshot"]
        late["scheduledOffAt"] = "2099-04-12T10:45:00+09:00"
        late["lockedAt"] = "2099-04-12T10:30:00+09:00"
        saved[0]["signature"] = _sign(late, PASS)
        early_result = payload()
        early_result.update(finalizedAt="2099-04-12T10:25:00+09:00",
                            sourceCollectedAt="2099-04-12T10:26:00+09:00")
        other_result = payload(track="京都", race=2)
        other_result["sourceUrl"] = (
            "https://www.jra.go.jp/JRADB/accessS.html?"
            "CNAME=pw01sde0108209901010220990412%2FAB")
        result = replay_attested_settlements(
            saved, PASS, DAY, [attest(early_result), attest(other_result)],
            RESULT_SECRET, now=NOW)
        pending = next(row for row in result["races"] if row["track"] == "東京")
        self.assertIsNone(pending["returnedYen"])
        self.assertEqual(pending["pendingStakeYen"], 800)
        self.assertEqual(result["attestedReplayRaces"], 1)
        self.assertEqual(result["grossStakeYen"], 800)
        self.assertEqual(result["returnedYen"], 75070)
        self.assertIsNone(result["officialRoiPercent"])

    def test_legacy_result_without_off_keeps_other_races_reviewable(self):
        saved = receipts()
        first = saved[0]["snapshot"]
        first["scheduledOffAt"] = "2099-04-12T10:45:00+09:00"
        first["lockedAt"] = "2099-04-12T10:30:00+09:00"
        saved[0]["signature"] = _sign(first, PASS)
        legacy = payload()
        del legacy["officialOffAt"]
        legacy.update(finalizedAt="2099-04-12T10:25:00+09:00",
                      sourceCollectedAt="2099-04-12T10:26:00+09:00")
        other = payload(track="京都", race=2)
        other["sourceUrl"] = (
            "https://www.jra.go.jp/JRADB/accessS.html?"
            "CNAME=pw01sde0108209901010220990412%2FAB")

        result = replay_attested_settlements(
            saved, PASS, DAY, [attest(legacy), attest(other)],
            RESULT_SECRET, now=NOW)

        self.assertEqual(result["attestedReplayRaces"], 1)
        self.assertEqual(result["pendingRaces"], 1)
        self.assertEqual(result["pendingStakeYen"], 800)
        self.assertEqual(result["grossStakeYen"], 800)
        self.assertEqual(result["returnedYen"], 75070)
        self.assertIsNone(result["officialRoiPercent"])

    def test_missing_pool_excludes_locked_race_from_roi_until_all_tickets_resolve(self):
        first = receipts()[0]
        snapshot = first["snapshot"]
        snapshot["trioTickets"] = [[1, 2, 4], [1, 2, 5]]
        first["signature"] = _sign(snapshot, PASS)
        source = payload()
        source["trioRefunds"] = [{"ticket": [1, 2, 5]}]
        pending = replay_attested_settlements(
            [first], PASS, DAY, [attest(source)], RESULT_SECRET, now=NOW)
        self.assertEqual(pending["pendingRaces"], 1)
        self.assertEqual(pending["pendingStakeYen"], 1000)
        self.assertEqual(pending["grossStakeYen"], 0)
        self.assertIsNone(pending["replayRoiPercent"])

        for outcome, returned in (
                ({"trioPayouts": [{"ticket": [1, 2, 4], "payoutYen": 2500}]}, 77670),
                ({"trioRefunds": [{"ticket": [1, 2, 4]}, {"ticket": [1, 2, 5]}]}, 75270)):
            with self.subTest(outcome=outcome):
                complete = replay_attested_settlements(
                    [first], PASS, DAY, [attest({**source, **outcome})], RESULT_SECRET, now=NOW)
                self.assertEqual(complete["attestedReplayRaces"], 1)
                self.assertEqual(complete["grossStakeYen"], 1000)
                self.assertEqual(complete["returnedYen"], returned)

    def test_refund_horses_resolve_only_affected_saved_tickets_once(self):
        first = receipts()[0]
        snapshot = first["snapshot"]
        snapshot["trioTickets"] = [[1, 2, 4], [1, 3, 4]]
        first["signature"] = _sign(snapshot, PASS)
        source = payload()
        source["trifectaPayouts"].pop()
        source["trifectaRefunds"] = [{"ticket": [1, 2, 4]}]
        source["trioRefunds"] = [{"ticket": [1, 2, 4]}]
        source["refundHorseNumbers"] = [4]
        result = replay_attested_settlements(
            [first], PASS, DAY, [attest(source)], RESULT_SECRET, now=NOW)
        self.assertEqual(result["attestedReplayRaces"], 1)
        self.assertEqual(result["grossStakeYen"], 1000)
        self.assertEqual(result["refundedTicketCount"], 6)
        self.assertEqual(result["refundYen"], 600)
        self.assertEqual(result["returnedYen"], 26650)

        snapshot["trioTickets"].append([1, 2, 3])
        first["signature"] = _sign(snapshot, PASS)
        pending = replay_attested_settlements(
            [first], PASS, DAY, [attest(source)], RESULT_SECRET, now=NOW)
        self.assertEqual(pending["pendingStakeYen"], 1100)
        self.assertIsNone(pending["races"][0]["returnedYen"])

    def test_invalid_refund_horses_and_payout_conflicts_are_rejected(self):
        for values in ([3], [5, 5], [True], [19], ["5"], None):
            with self.subTest(values=values), self.assertRaises(SettlementReplayError):
                attest({**payload(), "refundHorseNumbers": values})
        with self.assertRaises(SettlementReplayError):
            attest({**payload(status="cancelled"), "refundHorseNumbers": [5]})

    def test_signed_source_and_frozen_ticket_tampering_are_rejected(self):
        original = receipts()
        valid = attest(payload())
        changes = (
            lambda p: p["payload"]["trifectaPayouts"][0].update(payoutYen=10**8),
            lambda p: p["payload"].update(date="2099-04-13"),
            lambda p: p.update(signature="0"*64),
            lambda p: p["payload"]["trifectaRefunds"].append(
                {"ticket": [1, 2, 3]}),
        )
        for change in changes:
            modified = copy.deepcopy(valid)
            change(modified)
            with self.subTest(change=repr(change)), self.assertRaises(SettlementReplayError):
                replay_attested_settlements(
                    original, PASS, DAY, [modified], RESULT_SECRET, now=NOW)
        changed_receipts = copy.deepcopy(original)
        changed_receipts[0]["snapshot"]["trifectaTickets"][0] = [1, 5, 6]
        with self.assertRaises(SettlementReplayError):
            replay_attested_settlements(
                changed_receipts, PASS, DAY, [valid], RESULT_SECRET, now=NOW)
        with self.assertRaises(SettlementReplayError):
            replay_attested_settlements(
                original, PASS, DAY, [valid, valid], RESULT_SECRET, now=NOW)
        with self.assertRaises(SettlementReplayError):
            replay_attested_settlements(
                original, PASS, DAY, [valid], "bad-key", now=NOW)

    def test_invalid_source_or_unconfirmed_outcomes_never_become_settled(self):
        transforms = (
            lambda p: p.update(sourceUrl="https://jra.go.jp.evil.net/JRADB/accessS.html"),
            lambda p: p.update(sourceUrl="http://www.jra.go.jp/JRADB/accessS.html"),
            lambda p: p.update(sourceUrl="https://www.jra.go.jp/JRADB/accessS.html?CNAME=pw01sde20990413"),
            lambda p: p.update(sourceVerificationMethod="operator_transcription"),
            lambda p: p.update(sourceCollectedAt="2099-04-12T10:00:00+09:00"),
            lambda p: p["trifectaPayouts"].append({"ticket": [1, 2, 3], "payoutYen": 40000}),
            lambda p: p["trifectaPayouts"][0].update(payoutYen=99),
            lambda p: p["trifectaRefunds"].append({"ticket": [1, 2, 3]}),
            lambda p: p["trifectaPayouts"].append({"ticket": [1, 2, 2], "payoutYen": 1000}),
            lambda p: p.update(officialVerified=True),
        )
        for change in transforms:
            p = payload()
            change(p)
            with self.subTest(change=repr(change)), self.assertRaises(SettlementReplayError):
                attest(p)
        # A result finalized before the independent start cannot be signed.
        pre_off = payload()
        pre_off["finalizedAt"] = "2099-04-12T09:00:00+09:00"
        with self.assertRaises(SettlementReplayError):
            replay_attested_settlements(
                receipts(), PASS, DAY, [attest(pre_off)], RESULT_SECRET, now=NOW)
        valid = attest(payload())
        with self.assertRaises(SettlementReplayError):
            replay_attested_settlements(
                receipts(), PASS, DAY, [valid], RESULT_SECRET,
                now=datetime(2099, 4, 12, 1, 30, tzinfo=timezone.utc))
        # Mismatched source page is rejected even before result signing.
        with self.assertRaises(SettlementReplayError):
            attest(payload(track="阪神"))
        # A different properly identified race may be signed in isolation,
        # but cannot be replayed against the owner's locked race set.
        other = payload(track="京都", race=3)
        other["sourceUrl"] = (
            "https://www.jra.go.jp/JRADB/accessS.html?"
            "CNAME=pw01sde0108209901010320990412%2FAB")
        another = attest(other)
        with self.assertRaises(SettlementReplayError):
            replay_attested_settlements(
                receipts(), PASS, DAY, [another], RESULT_SECRET, now=NOW)


if __name__ == "__main__":
    unittest.main()
