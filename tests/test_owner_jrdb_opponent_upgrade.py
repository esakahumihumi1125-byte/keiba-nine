from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import owner_jrdb_opponent_upgrade as u

class UpgradeTests(unittest.TestCase):
    def test_upgrade_keeps_existing_key_settings_and_backup(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"root"; source=Path(d)/"source"
            root.mkdir();source.mkdir()
            cfg=b'{"enabled":true,"archive_dir":"local","report_dir":"local2"}'
            (root/"config.json").write_bytes(cfg)
            (root/"keys.dpapi").write_bytes(b"opaque")
            (root/u.MAIN).write_bytes(b"old")
            (source/u.MAIN).write_bytes(b"new")
            (source/u.MODULE).write_bytes(b"module")
            with patch.object(u,"OLD",u.digest(b"old")):
                self.assertTrue(u.upgrade_locked(root,source))
                self.assertFalse(u.upgrade_locked(root,source))
            self.assertEqual((root/"config.json").read_bytes(),cfg)
            self.assertEqual((root/"keys.dpapi").read_bytes(),b"opaque")
            self.assertEqual((root/(u.MAIN+".preprospective.bak")).read_bytes(),b"old")
            self.assertEqual((root/u.MAIN).read_bytes(),b"new")
            self.assertEqual((root/u.MODULE).read_bytes(),b"module")
    def test_unknown_version_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"root";source=Path(d)/"source"
            root.mkdir();source.mkdir()
            (root/"config.json").write_text('{"enabled":true,"archive_dir":"a","report_dir":"b"}')
            (root/"keys.dpapi").write_bytes(b"opaque");(root/u.MAIN).write_bytes(b"unknown")
            (source/u.MAIN).write_bytes(b"new");(source/u.MODULE).write_bytes(b"module")
            with self.assertRaises(ValueError):u.upgrade_locked(root,source)
            self.assertEqual((root/u.MAIN).read_bytes(),b"unknown")
            self.assertFalse((root/u.MODULE).exists())
if __name__=="__main__":unittest.main()
