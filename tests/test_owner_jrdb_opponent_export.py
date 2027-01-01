"""Explicit owner-local export must never overwrite or contact a provider."""
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
from contextlib import redirect_stdout,redirect_stderr
import io
import json
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_jrdb_opponent_shadow import main,AuditError

class OwnerExportTests(unittest.TestCase):
    def test_explicit_export_and_refuse_overwrite(self):
        safe={"schema":"arc-owner-opponent-shadow-v1","research_only":True}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"shadow.json"
            args=["--folder",d,"--date","2024-01-01","--output",str(p)]
            with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()),patch(
                 "owner_jrdb_opponent_shadow.local_report",return_value=safe):
                self.assertEqual(main(args),0)
                self.assertEqual(json.loads(p.read_text()),safe)
                p.write_text("keep this")
                self.assertEqual(main(args),2)
                self.assertEqual(p.read_text(),"keep this")
                bad=Path(d)/"not-json.txt"
                self.assertEqual(main(args[:-1]+[str(bad)]),2)
                self.assertFalse(bad.exists())
            missing=Path(d)/"missing.json"
            with redirect_stderr(io.StringIO()),patch("owner_jrdb_opponent_shadow.local_report",side_effect=AuditError("no data")):
                self.assertEqual(main(args[:-1]+[str(missing)]),2)
            self.assertFalse(missing.exists())

if __name__=="__main__":unittest.main()
