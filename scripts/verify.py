"""Verify source parity and compatibility before accepting an archive."""
import argparse
from zipfile import ZipFile

from build import OUT, payload
from updates import load_json, validate_manifest


def check_archive(path, expected):
    with ZipFile(path) as z:
        if z.testzip() or z.namelist() != list(expected):
            raise ValueError("Invalid archive entries")
        for name, data in expected.items():
            if z.read(name) != data:
                raise ValueError("Archive content mismatch")


def verify(out=OUT, tag=None):
    entries = payload()
    version = validate_manifest(load_json(entries["manifest.json"]), tag)
    package = out / f"ZhiYi-{version}.xpi"
    archives = {p.name for p in out.iterdir() if p.suffix.lower() in {".zip", ".xpi"}}
    if archives != {package.name, package.stem + "-install.zip"}:
        raise ValueError("Unexpected archive set. Use an empty build directory.")
    check_archive(package, entries)
    check_archive(out / f"ZhiYi-{version}-install.zip", {package.name: package.read_bytes()})
    return package


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag")
    print(verify(tag=parser.parse_args().tag).name)
