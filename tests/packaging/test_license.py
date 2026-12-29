import json
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import project
import build
from dependency_licenses import inventory
import verify


class License(unittest.TestCase):
    def test_installed_and_nested_license(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            package = build.build(root)
            with ZipFile(root / (package.stem + "-install.zip")) as z:
                nested = z.read(package.name)
            for raw in [package.read_bytes(), nested]:
                with ZipFile(BytesIO(raw)) as z:
                    self.assertEqual(z.namelist().count("LICENSE"), 1)
                    self.assertEqual(z.read("LICENSE"), (build.ROOT / "LICENSE").read_bytes())

    def test_missing_or_wrong_license_even_with_repacked_zip(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            package = build.build(root)
            for content in [None, b"wrong"]:
                entries = build.payload()
                if content is None:
                    entries.pop("LICENSE", None)
                else:
                    entries["LICENSE"] = content
                package.write_bytes(build.archive(entries))
                (root / (package.stem + "-install.zip")).write_bytes(
                    build.archive({package.name: package.read_bytes()}))
                with self.assertRaises(ValueError):
                    verify.verify(root)

    def test_invalid_license_source_fails_build(self):
        with TemporaryDirectory() as folder, patch.object(build, "ROOT", Path(folder)):
            for raw in [b"", b"MIT License", b"unrelated"]:
                (Path(folder) / "LICENSE").write_bytes(raw)
                with self.assertRaises(ValueError):
                    build.payload()

    def test_license_source_missing(self):
        with TemporaryDirectory() as folder, patch.object(build, "ROOT", Path(folder)):
            with self.assertRaises(ValueError):
                build.payload()

    def test_development_dependency_licenses(self):
        lock = json.loads((build.ROOT / "package-lock.json").read_text("utf-8"))
        self.assertEqual(len(inventory(lock)), len(lock["packages"]) - 1)

    def test_dependency_changes_require_review(self):
        package = {"dev": True, "integrity": "fixture", "license": "MIT", "version": "1.0.0"}
        for key, value in [("dev", False), ("integrity", ""), ("license", "unknown")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                inventory({"packages": {"node_modules/example": {**package, key: value}}})
