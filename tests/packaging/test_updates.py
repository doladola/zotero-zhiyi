"""Offline checks for the stable channel. All packages live in a temporary directory."""
import hashlib
import json
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import project  # Configure script imports for discovery.
import build
import generate_updates as release
import updates
import verify


class Versions(unittest.TestCase):
    def test_public_release_excludes_reserved_versions_even_without_tags(self):
        with patch.object(release, "generate") as generate:
            for tag in ("v1.0.2", "v1.1.0"):
                with self.assertRaises(ValueError):
                    release.generate_public(tag, [])
            generate.assert_not_called()
            release.generate_public("v1.1.1", ["v1.0.2"])
            generate.assert_called_once_with("v1.1.1", previous=["v1.0.2"])

    def test_manifest_and_tag_require_the_same_ascii_version(self):
        manifest = json.loads(build.payload()["manifest.json"])
        for value in ("1.2", "1.02.0", "1.2.3.4", "1.2.3-beta", "1.2.3+build",
                      "1.2.3\n", "1.2.3０", "v1.2.3", "-1.2.3", "", None, 123):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    updates.validate_manifest({**manifest, "version": value})
                with self.assertRaises(ValueError):
                    updates.newer(f"v{value}", [])

    def test_numeric_order_and_unsorted_history(self):
        updates.newer("v0.0.1", [])
        history = ["v1.10.2", "v1.9.99", "v2.0.0-rc.1", "v1.1.0"]
        for tag in ["v1.10.3", "v1.11.0", "v2.0.0"]:
            updates.newer(tag, history)
        for tag in ["v1.10.2", "v1.10.1", "v1.9.100", "1.11.0", "v1.11.0-rc.1"]:
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                updates.newer(tag, history)

    def test_invalid_manifest_objects_are_rejected(self):
        manifest = json.loads(build.payload()["manifest.json"])
        for value in [None, [], {}, {**manifest, "manifest_version": 2.0},
                      {**manifest, "applications": None}, {**manifest, "applications": {}}]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                updates.validate_manifest(value)

    def test_identity_and_compatibility_are_pinned(self):
        manifest = json.loads(build.payload()["manifest.json"])
        app = manifest["applications"]["zotero"]
        for field, invalid in (("id", "other@example.org"), ("strict_min_version", "10.0"),
                               ("strict_max_version", "11.*")):
            with self.subTest(field=field), patch.dict(app):
                app[field] = invalid
                with self.assertRaises(ValueError):
                    updates.validate_manifest(manifest)
                del app[field]
                with self.assertRaises(ValueError):
                    updates.validate_manifest(manifest)

    def test_rehearsal_does_not_hide_a_bad_source_url(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = json.loads(build.payload()["manifest.json"])
            data["applications"]["zotero"]["update_url"] = "https://example.org/stale"
            (root / "manifest.json").write_text(json.dumps(data), "utf-8")
            with patch.object(build, "SRC", root), self.assertRaisesRegex(ValueError, "URL"):
                release.rehearse()

    def test_only_known_update_addresses_are_accepted(self):
        manifest = json.loads(build.payload()["manifest.json"])
        app = manifest["applications"]["zotero"]
        for url in [None, "", "http://example.org/updates.json", updates.LATEST + "?x=1",
                    "https://example.org/updates.json"]:
            app["update_url"] = url
            with self.subTest(url=url), self.assertRaises(ValueError):
                updates.validate_manifest(manifest)
        del app["update_url"]
        with self.assertRaises(ValueError):
            updates.validate_manifest(manifest)

    def test_duplicate_manifest_version_stops_build(self):
        data = build.payload()
        data["manifest.json"] = b'{"version":"0.0.0",' + data["manifest.json"].lstrip()[1:]
        with tempfile.TemporaryDirectory() as folder, patch.object(build, "payload", return_value=data):
            with self.assertRaises(ValueError):
                build.build(Path(folder))
            self.assertEqual(list(Path(folder).iterdir()), [])


class UpdateManifest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        data = build.payload()
        manifest = json.loads(data["manifest.json"])
        self.version = manifest["version"]
        self.tag = "v" + self.version
        manifest["applications"]["zotero"]["update_url"] = updates.LATEST
        data["manifest.json"] = json.dumps(manifest).encode()
        for module in (build, verify):
            self.enterContext(patch.object(module, "payload", return_value=data))
        self.package = build.build(self.out)
        release.generate(self.tag, self.out, previous=())
        self.final = self.out / "release"
        self.path = self.final / "updates.json"
        self.document = json.loads(self.path.read_bytes())
        self.entries = self.document["addons"]["zhiyi@local.zotero"]["updates"]
        self.entry = self.entries[0]

    def rewrite(self, raw):
        # Recompute the outer checksums so only the manifest rules can reject the fixture.
        self.path.write_bytes(raw)
        files = [self.final / self.package.name, self.final / (self.package.stem + "-install.zip"),
                 self.path]
        (self.final / "SHA256SUMS.txt").write_bytes(release.checksums(files).encode())

    def test_exact_stable_entry(self):
        self.assertEqual(len(self.entries), 1)
        self.assertEqual(self.entry, {
            "version": self.version,
            "update_link": f"https://github.com/doladola/zotero-zhiyi/releases/download/{self.tag}/{self.package.name}",
            "update_hash": "sha256:" + hashlib.sha256(self.package.read_bytes()).hexdigest(),
            "applications": {"zotero": {"strict_min_version": "11.0", "strict_max_version": "11.0.*"}},
        })

    def test_renamed_package_cannot_generate_a_link(self):
        renamed = self.out / "wrong.xpi"
        self.package.rename(renamed)
        with self.assertRaises(ValueError):
            release.metadata(renamed, self.tag)

    def test_ambiguous_package_manifest_is_rejected(self):
        original = build.payload()["manifest.json"]
        with warnings.catch_warnings(), ZipFile(self.package, "a") as archive:
            warnings.filterwarnings("ignore", message="Duplicate name")
            archive.writestr("manifest.json", original)
        with self.assertRaises(ValueError):
            release.metadata(self.package, self.tag)

    def test_same_or_older_release_stops_before_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            build.build(out)
            with self.assertRaisesRegex(ValueError, "exceed"):
                release.generate(self.tag, out, previous=[self.tag])
            self.assertFalse((out / "release").exists())

    def test_existing_release_is_preserved(self):
        self.path.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            release.generate(self.tag, self.out, previous=())
        self.assertEqual(self.path.read_bytes(), b"existing")

    def test_bad_generator_output_never_becomes_a_release(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            build.build(out)
            with patch.object(release, "metadata", return_value={}), self.assertRaises(ValueError):
                release.generate(self.tag, out, previous=())
            self.assertFalse((out / "release").exists())

    def test_duplicate_nested_keys_and_invalid_json(self):
        raw = json.dumps(self.document).encode()
        for invalid in [b"{", b"null", b"[]", b"\xff", b'{"addons":NaN}',
                        raw.replace(b'"version":', b'"version":"0.0.0","version":'),
                        raw.replace(b'"addons":', b'"addons":{},"addons":')]:
            self.rewrite(invalid)
            with self.subTest(raw=invalid), self.assertRaises(ValueError):
                release.validate_release(self.final, self.tag)

    def test_validator_does_not_trust_the_generator(self):
        # Simulate the same generator bug during generation and verification.
        bad_values = {
            "version": [None, 1, self.version + "-rc.1", "0.0.0"],
            "update_link": [updates.LATEST, self.entry["update_link"].replace("https:", "http:"),
                            self.entry["update_link"] + "?download=1", "https://example.org/wrong.xpi"],
            "update_hash": ["sha256:" + "0" * 64, "sha512:abc", False],
            "applications": [{"gecko": {}}, {"zotero": {"strict_min_version": "11.0"}},
                             {"zotero": {"strict_min_version": "11.0", "strict_max_version": "12.*"}}],
        }
        for field, values in bad_values.items():
            for value in values:
                with self.subTest(field=field, value=value), patch.dict(self.entry, {field: value}):
                    self.assert_invalid_even_if_generated()
            with self.subTest(missing=field), patch.dict(self.entry):
                del self.entry[field]
                self.assert_invalid_even_if_generated()

    def test_only_one_plugin_and_one_candidate(self):
        addons = self.document["addons"]
        with patch.dict(addons, {"other": addons["zhiyi@local.zotero"]}, clear=True):
            self.assert_invalid_even_if_generated()
        with patch.dict(self.entry, {"unexpected": True}):
            self.assert_invalid_even_if_generated()
        for entries in [[], [self.entry, self.entry], [None], {}, None]:
            with self.subTest(entries=entries), patch.dict(addons["zhiyi@local.zotero"], updates=entries):
                self.assert_invalid_even_if_generated()

    def assert_invalid_even_if_generated(self):
        self.rewrite(json.dumps(self.document).encode())
        with patch.object(release, "metadata", return_value=self.document), self.assertRaises(ValueError):
            release.validate_release(self.final, self.tag)
