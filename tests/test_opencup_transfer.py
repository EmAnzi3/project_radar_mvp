"""Offline OpenCUP transfer regression tests."""
import hashlib
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import opencup_transfer as m


class TestOpenCupTransfer(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.original = self.root / "original.zip"
        with zipfile.ZipFile(self.original, "w") as archive:
            archive.writestr("Opendata0.csv", "CUP;value\nX;1\n" * 50)
        self.assets = self.root / "assets"
        self.assets.mkdir()
        self.manifest = m.split_archive(self.original, self.assets, part_size=200)
        self.url = m.BASE + "opencup-raw-20261222T100000Z/manifest.json"
        self.target = self.root / "target.zip"

    def fake_fetch(self, url, dest, **kwargs):
        dest.write_bytes((self.assets / url.rsplit("/", 1)[1]).read_bytes())

    def test_roundtrip(self):
        self.assertGreater(len(self.manifest["parts"]), 1)
        self.assertEqual(self.manifest["sha256"], hashlib.sha256(self.original.read_bytes()).hexdigest())
        with patch.object(m, "fetch", self.fake_fetch):
            self.assertEqual(m.download_opencup(self.url, self.target).read_bytes(), self.original.read_bytes())

    def test_corruption_does_not_replace_existing_file(self):
        first = self.assets / self.manifest["parts"][0]
        first.write_bytes(b"X" + first.read_bytes()[1:])
        self.target.write_bytes(b"previous")
        with patch.object(m, "fetch", self.fake_fetch):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                m.download_opencup(self.url, self.target)
        self.assertEqual(self.target.read_bytes(), b"previous")

    def test_direct_fallback(self):
        def direct(url, dest, *, ipv4=False):
            if ipv4:
                raise subprocess.CalledProcessError(28, "curl")
            dest.write_bytes(self.original.read_bytes())
        with patch.object(m, "fetch", direct):
            self.assertEqual(m.download_opencup(m.SOURCE_URL, self.target).read_bytes(), self.original.read_bytes())


if __name__ == "__main__":
    unittest.main()
