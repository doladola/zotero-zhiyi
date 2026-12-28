import json
import tempfile
import unittest

import project  # Configure script imports for discovery.
from pathlib import Path
from unittest.mock import patch

import build
import updates
import verify
from generate_updates import metadata
from updates import digest, newer


class Packaging(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.package = build.build(self.out)

    def test_repeatable(self):
        first = self.package.read_bytes()
        self.assertEqual(first, build.build(self.out).read_bytes())

    def test_tampered(self):
        self.package.write_bytes(build.archive({"unexpected": b""}))
        with self.assertRaises(ValueError):
            verify.verify(self.out)

    def test_mismatched_zip(self):
        next(self.out.glob("*.zip")).write_bytes(build.archive({self.package.name: b""}))
        with self.assertRaises(ValueError):
            verify.verify(self.out)

    def test_release(self):
        data = build.payload()
        manifest = json.loads(data["manifest.json"])
        tag = "v" + manifest["version"]
        app = manifest["applications"]["zotero"]
        app["update_url"] = "https://example.invalid"
        with self.assertRaises(ValueError):
            updates.validate_manifest(manifest, tag)
        app["update_url"] = updates.LATEST
        with self.assertRaises(ValueError):
            updates.validate_manifest(manifest, "v0.0.0")
        data["manifest.json"] = json.dumps(manifest).encode()
        self.package.write_bytes(build.archive(data))
        info = metadata(self.package, tag)["addons"][updates.PLUGIN_ID]["updates"][0]
        self.assertEqual(info["update_hash"], "sha256:" + digest(self.package))
        self.assertTrue(info["update_link"].endswith("/" + tag + "/" + self.package.name))

    def test_duplicate_source(self):
        with patch.object(build, "MODULES", build.MODULES * 2):
            with self.assertRaises(ValueError):
                build.payload()

    def test_extra_zip(self):
        (self.out / "stale-install.zip").write_bytes(b"fixture")
        with self.assertRaises(ValueError):
            verify.verify(self.out)

    def test_extra_xpi(self):
        (self.out / "prior.xpi").write_bytes(b"fixture")
        with self.assertRaises(ValueError):
            verify.verify(self.out)

    def test_versions(self):
        newer("v1.10.0", ["v1.9.0", "v1.11.0-rc.1"])
        for tag in ["v1.9.0", "v1.8.9", "v01.2.0", "v1.2.0-beta"]:
            with self.assertRaises(ValueError):
                newer(tag, ["v1.9.0"])

    def test_complete_release(self):
        import generate_updates as release
        data = build.payload()
        manifest = json.loads(data["manifest.json"])
        tag = "v" + manifest["version"]
        manifest["applications"]["zotero"]["update_url"] = updates.LATEST
        data["manifest.json"] = json.dumps(manifest).encode()
        with patch.object(build, "payload", return_value=data), patch.object(verify, "payload", return_value=data):
            build.build(self.out)
            release.generate(tag, self.out, previous=())
            final = self.out / "release"
            self.assertEqual(len(list(final.iterdir())), 4)
            release.validate_release(final, tag)
            extra = final / "unlisted.txt"
            extra.write_text("fixture")
            with self.assertRaises(ValueError):
                release.validate_release(final, tag)
            extra.unlink()
            (final / "updates.json").write_text("{}")
            with self.assertRaises(ValueError):
                release.validate_release(final, tag)
