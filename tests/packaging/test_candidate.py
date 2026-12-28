"""Validate private installation assets independently of public release metadata."""
import tempfile
import unittest
from pathlib import Path

import project
import build
import candidate
from generate_updates import checksums


class Candidate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.package = build.build(self.root)
        self.install = self.root / (self.package.stem + "-install.zip")
        self.package.with_suffix(".js").unlink()
        self.sums = self.root / "SHA256SUMS.txt"

    def test_offline_bundle(self):
        candidate.prepare(self.root)
        candidate.check_download(self.root)
        self.assertEqual(self.sums.read_bytes(), checksums([self.package, self.install]).encode())

    def test_tampered_checksums(self):
        candidate.prepare(self.root)
        self.sums.write_bytes(b"fake")
        with self.assertRaises(ValueError):
            candidate.check_download(self.root)

    def test_rehashed_wrong_install(self):
        self.install.write_bytes(build.archive({self.package.name: b"wrong"}))
        self.sums.write_text(checksums([self.package, self.install]), "ascii", newline="\n")
        with self.assertRaises(ValueError):
            candidate.check_download(self.root)

    def test_extra_metadata(self):
        candidate.prepare(self.root)
        (self.root / "updates.json").write_bytes(b"{}")
        with self.assertRaises(ValueError):
            candidate.check_download(self.root)

    def test_missing_notes(self):
        with self.assertRaises(ValueError):
            candidate.validate_notes("1.1.0", "## 1.0.2")

    def test_notes_order(self):
        for notes in ["## 1.1.0\n## 1.1.0", "## 1.1.0\n## 1.10.0", "## 1.0.1\n## 1.1.0"]:
            with self.subTest(notes=notes), self.assertRaises(ValueError):
                candidate.validate_notes("1.1.0", notes)
