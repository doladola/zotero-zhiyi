"""Verify installable assets without invoking tag, release or network operations."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import build
from generate_updates import checksums
from updates import load_json, validate_manifest, version_key
from verify import verify


def validate_notes(version, notes):
    entries = [line[3:] for line in notes.splitlines()
               if line.startswith("## ") and line != "## 未发布"]
    if not entries or entries[0] != version:
        raise ValueError("Expected the current version first in CHANGELOG")
    versions = [version_key(entry) for entry in entries]
    if any(a <= b for a, b in zip(versions, versions[1:])):
        raise ValueError("Expected descending unique changelog versions")


def assets(folder):
    package = verify(folder)
    install = folder / (package.stem + "-install.zip")
    if package.is_symlink() or install.is_symlink():
        raise ValueError("Unexpected candidate symlink")
    return [package, install]


def prepare(folder):
    version = validate_manifest(load_json(build.payload()["manifest.json"]))
    validate_notes(version, (build.ROOT / "CHANGELOG.md").read_text("utf-8"))
    files = assets(folder)
    with TemporaryDirectory() as tmp:
        build.build(Path(tmp))
        for path in files:
            if path.read_bytes() != (Path(tmp) / path.name).read_bytes():
                raise ValueError("Non-reproducible candidate")
    sums = folder / "SHA256SUMS.txt"
    if sums.is_symlink():
        raise ValueError("Unexpected checksum symlink")
    sums.write_bytes(checksums(files).encode())


def check_download(folder):
    files = assets(folder)
    sums = folder / "SHA256SUMS.txt"
    if sums.is_symlink() or set(folder.iterdir()) != {*files, sums}:
        raise ValueError("Unexpected candidate files")
    if sums.read_bytes() != checksums(files).encode():
        raise ValueError("Incorrect candidate checksums")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-download", type=Path)
    args = parser.parse_args()
    if args.check_download:
        check_download(args.check_download)
    else:
        prepare(build.OUT)
