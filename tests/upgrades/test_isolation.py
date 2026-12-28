import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import build
from updates import load_json, validate_manifest

from .fixtures import environment
from .native import PROBE_ID, prepare


class Isolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = build.payload()
        cls.lab = cls.enterClassContext(environment())

    def test_native_probe_is_isolated(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            profile = prepare(root, self.lab)
            prefs = (profile / "user.js").read_text("ascii")
            self.assertIn('"extensions.zotero.sync.autoSync", false', prefs)
            self.assertIn('"extensions.zotero.httpServer.enabled", false', prefs)
            self.assertIn('"extensions.zotero.useDataDir", true', prefs)
            self.assertTrue((root / "data").is_dir())
            probe = profile / "extensions" / f"{PROBE_ID}.xpi"
            with ZipFile(probe) as archive:
                self.assertEqual(set(archive.namelist()), {"manifest.json", "bootstrap.js"})
                self.assertNotIn(b"PRIVATE KEY", archive.read("bootstrap.js"))
            self.assertEqual(self.original, build.payload())
            with self.assertRaises(FileExistsError):
                prepare(root, self.lab)

    def test_only_loopback(self):
        for server in (self.lab.origin, self.lab.assets):
            self.assertEqual(server.server_address[0], "127.0.0.1")
        self.assertNotEqual(self.lab.origin.server_port, self.lab.assets.server_port)

    def test_source_unchanged(self):
        self.lab.download()
        self.assertEqual(self.original, build.payload())

    def test_test_packages_are_not_releasable(self):
        for raw, version in [(self.lab.old, "1.0.2"), (self.lab.new, "1.0.3")]:
            with ZipFile(BytesIO(raw)) as archive:
                self.assertEqual(archive.namelist(), list(self.original))
                manifest = load_json(archive.read("manifest.json"))
                self.assertEqual(manifest["version"], version)
                self.assertEqual(manifest["applications"]["zotero"]["update_url"], self.lab.url)
                with self.assertRaises(ValueError):
                    validate_manifest(manifest, "v" + version)

    def test_production_excludes_fixtures(self):
        for name, data in build.payload().items():
            self.assertFalse(name.endswith((".pem", ".key", ".py")))
            self.assertNotIn(self.lab.origin.base.encode(), data)
            self.assertNotIn(self.lab.assets.base.encode(), data)

    def test_aborted_download(self):
        with self.assertRaisesRegex(RuntimeError, "abort"):
            with environment() as lab:
                self.assertFalse(list(lab.folder.glob("*.xpi")))
                raise RuntimeError("abort")
        self.assertFalse(lab.folder.exists())
        for server in (lab.origin, lab.assets):
            self.assertEqual(server.socket.fileno(), -1)

    def test_cleanup_after_success(self):
        with environment() as lab:
            lab.download()
            self.assertTrue((lab.folder / "ca.pem").exists())
        self.assertFalse(lab.folder.exists())
