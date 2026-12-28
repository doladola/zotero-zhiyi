import hashlib
import json
import unittest
from copy import deepcopy

from .fixtures import environment
from .server import Reply


class Download(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = cls.enterClassContext(environment())

    def setUp(self):
        self.lab.reset()
        self.feed = deepcopy(self.lab.feed)
        self.entry = self.feed["addons"]["zhiyi@local.zotero"]["updates"][0]

    def reject(self):
        self.lab.origin.routes[self.lab.feed_path] = Reply(json.dumps(self.feed).encode())
        with self.assertRaises(ValueError):
            self.lab.download()
        self.assertEqual(self.lab.assets.requests, [])

    def test_upgrade(self):
        self.assertEqual(self.lab.download(), self.lab.new)
        self.assertEqual(self.lab.origin.requests, [self.lab.latest, self.lab.feed_path])
        self.assertEqual(self.lab.assets.requests, [self.lab.xpi_path])

    def test_repeat(self):
        self.lab.download()
        self.assertEqual(self.lab.download(), self.lab.new)

    def test_empty(self):
        self.entry.clear()
        self.reject()

    def test_duplicate_candidate(self):
        self.feed["addons"]["zhiyi@local.zotero"]["updates"].append(self.entry)
        self.reject()

    def test_other_id(self):
        self.feed["addons"]["wrong"] = self.feed["addons"].pop("zhiyi@local.zotero")
        self.reject()

    def test_downgrade(self):
        self.entry["version"] = "1.0.1"
        self.reject()

    def test_same(self):
        self.entry["version"] = "1.0.2"
        self.reject()

    def test_prerelease(self):
        self.entry["version"] = "1.0.3-beta"
        self.reject()

    def test_incompatible(self):
        self.entry["applications"]["zotero"]["strict_min_version"] = "12.0"
        self.reject()

    def test_external_attachment(self):
        self.entry["update_link"] = "https://example.org/asset"
        self.reject()

    def test_bad_algorithm(self):
        self.entry["update_hash"] = "sha1:abc"
        self.reject()

    def test_duplicate_keys(self):
        raw = b'{"addons":{},' + json.dumps(self.feed).encode()[1:]
        self.lab.origin.routes[self.lab.feed_path] = Reply(raw)
        with self.assertRaises(ValueError):
            self.lab.download()
        self.assertEqual(self.lab.assets.requests, [])

    def test_wrong_hash(self):
        self.entry["update_hash"] = "sha256:" + "0" * 64
        self.lab.origin.routes[self.lab.feed_path] = Reply(json.dumps(self.feed).encode())
        with self.assertRaisesRegex(ValueError, "digest"):
            self.lab.download()

    def test_corrupt(self):
        self.lab.assets.routes[self.lab.xpi_path] = Reply(b"corrupt")
        with self.assertRaisesRegex(ValueError, "digest"):
            self.lab.download()

    def test_rehashed_old_package(self):
        self.lab.assets.routes[self.lab.xpi_path] = Reply(self.lab.old)
        self.entry["update_hash"] = "sha256:" + hashlib.sha256(self.lab.old).hexdigest()
        self.lab.origin.routes[self.lab.feed_path] = Reply(json.dumps(self.feed).encode())
        with self.assertRaisesRegex(ValueError, "package"):
            self.lab.download()

    def test_oversized_feed(self):
        self.lab.origin.routes[self.lab.feed_path] = Reply(b"", length=65537)
        with self.assertRaisesRegex(ValueError, "size"):
            self.lab.download()
        self.assertEqual(self.lab.assets.requests, [])

    def test_malformed_json(self):
        self.lab.origin.routes[self.lab.feed_path] = Reply(b"{")
        with self.assertRaises(ValueError):
            self.lab.download()
        self.assertEqual(self.lab.assets.requests, [])

    def test_interrupted_package(self):
        before = set(self.lab.folder.iterdir())
        self.lab.assets.routes[self.lab.xpi_path] = Reply(self.lab.new[:100], length=len(self.lab.new))
        with self.assertRaisesRegex(ValueError, "Truncated"):
            self.lab.download()
        self.assertEqual(set(self.lab.folder.iterdir()), before)

    def test_oversized_package(self):
        self.lab.assets.routes[self.lab.xpi_path] = Reply(b"", length=100_000_000)
        with self.assertRaisesRegex(ValueError, "size"):
            self.lab.download()
