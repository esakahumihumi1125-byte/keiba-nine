"""No network or real credentials: mock HTTP and synthetic data."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import owner_jrdb_api_probe as probe
from test_owner_jrdb_bulk_audit import fixture


DAY = "2025-01-02"
COMPACT = "20250102"


def envelope(endpoint, data, **kwargs):
    return json.dumps({"result": dict(status=200, endpoint_uri="/v1/" + endpoint,
                                     data=data, result_count=len(data), **kwargs)}).encode()


class ProbeTests(unittest.TestCase):
    def test_four_projected_requests_aggregate_only(self):
        data = fixture()
        with patch.object(probe, "_fetch", side_effect=lambda ep, *_: data[ep]) as fetch, \
                patch.object(probe.time, "sleep") as sleep:
            result = probe.probe(DAY, "fake-api-key", "fake-auth-key")
        self.assertEqual([c.args[0] for c in fetch.call_args_list], list(probe.FIELDS))
        self.assertTrue(all(c.args[1] == COMPACT for c in fetch.call_args_list))
        self.assertEqual(sleep.call_count, 3)
        self.assertEqual(result["coverage"]["matched_normal_candidate"], 1)
        self.assertFalse(result["prestart_snapshot_verified"])
        self.assertNotIn("synthetic", str(result))
        self.assertNotIn("12340", str(result))

    def test_no_retry_or_more_requests_after_failure_or_empty_day(self):
        with patch.object(probe, "_fetch", side_effect=probe.ProbeError("denied")) as fetch:
            with self.assertRaises(probe.ProbeError):
                probe.probe(DAY, "fake-api-key", "fake-auth-key")
            fetch.assert_called_once()
        with patch.object(probe, "_fetch", return_value=[]) as fetch:
            with self.assertRaises(probe.ProbeError):
                probe.probe(DAY, "fake-api-key", "fake-auth-key")
            fetch.assert_called_once()

    def test_invalid_day_or_key_never_connect(self):
        with patch.object(probe, "_fetch") as fetch:
            for day in ("2025-02-30", "2099-01-01", "20250102"):
                with self.assertRaises(probe.ProbeError):
                    probe.probe(day, "fake-api-key", "fake-auth-key")
            with self.assertRaises(probe.ProbeError):
                probe.probe(DAY, "bad\nheader", "fake-auth-key")
            fetch.assert_not_called()

    def test_response_projection_and_bad_envelopes(self):
        data = fixture()["dra"]
        decoded = probe._decode(envelope("dra", [dict(data[0], ignored="private")]), "dra", COMPACT)
        self.assertEqual(decoded, data)
        for edit in [
            lambda r: r.update(status=403),
            lambda r: r.update(endpoint_uri="/v1/dse"),
            lambda r: r.update(result_count=2),
            lambda r: r.update(data=[dict(data[0], racedate="20250103")]),
            lambda r: r.update(data=[{}]),
        ]:
            payload = json.loads(envelope("dra", data))
            edit(payload["result"])
            with self.assertRaises(probe.ProbeError):
                probe._decode(json.dumps(payload).encode(), "dra", COMPACT)

    def test_fixed_tls_host_and_headers_no_redirect(self):
        conn = MagicMock()
        response = conn.getresponse.return_value
        response.status = 200
        response.getheader.return_value = "identity"
        response.read.return_value = envelope("dra", fixture()["dra"])
        with patch.object(probe.http.client, "HTTPSConnection", return_value=conn) as ctor:
            rows = probe._fetch("dra", COMPACT, "fake-api-key", "fake-auth-key")
            self.assertEqual(rows, fixture()["dra"])
            self.assertEqual(ctor.call_args.args, (probe.HOST,))
            args, kwargs = conn.request.call_args
            self.assertEqual(args, ("POST", "/v1/dra?api_key=fake-api-key"))
            self.assertEqual(kwargs["headers"]["x-user-key"], "fake-auth-key")
            self.assertEqual(json.loads(kwargs["body"])["end_racedate"], COMPACT)
            conn.close.assert_called_once()
        for status in (302, 403, 429):
            conn.reset_mock()
            response.status = status
            with patch.object(probe.http.client, "HTTPSConnection", return_value=conn):
                with self.assertRaises(probe.ProbeError):
                    probe._fetch("dra", COMPACT, "fake-api-key", "fake-auth-key")
            conn.request.assert_called_once()
            response.read.assert_not_called()

    def test_oversize_or_truncated_response_rejected(self):
        rows = fixture()["dra"]
        with patch.object(probe, "LIMIT", 1), self.assertRaises(probe.ProbeError):
            probe._decode(envelope("dra", rows), "dra", COMPACT)
        conn = MagicMock()
        response = conn.getresponse.return_value
        response.status = 200
        response.getheader.return_value = "identity"
        response.read.return_value = b"123456789"
        with patch.object(probe, "MAX_BODY", 8), \
             patch.object(probe.http.client, "HTTPSConnection", return_value=conn):
            with self.assertRaises(probe.ProbeError):
                probe._fetch("dra", COMPACT, "fake-api-key", "fake-auth-key")
        response.read.assert_called_once_with(9)

    def test_noninteractive_cli_cannot_request_or_read_keys(self):
        with patch.object(probe.sys.stdin, "isatty", return_value=False), \
             patch.object(probe.getpass, "getpass") as hidden, \
             patch.object(probe, "probe") as request, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(probe.main(["--day", DAY]), 2)
        hidden.assert_not_called()
        request.assert_not_called()


if __name__ == "__main__":
    unittest.main()
