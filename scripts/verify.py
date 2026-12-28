"""Verify source parity and compatibility before accepting an archive."""
import argparse
import json
import re
from zipfile import ZipFile

from build import OUT, payload

REPO = "doladola/zotero-zhiyi"
LATEST = f"https://github.com/{REPO}/releases/latest/download/updates.json"
PLUGIN_ID = "zhiyi@local.zotero"


def validate_manifest(manifest, tag=None):
    version = manifest["version"]
    app = manifest["applications"]["zotero"]
    if not re.fullmatch(r"(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}", version):
        raise ValueError("Invalid version")
    if (manifest["manifest_version"] != 2 or app["id"] != PLUGIN_ID
            or app["strict_min_version"] != "11.0" or app["strict_max_version"] != "11.0.*"):
        raise ValueError("Unexpected identity or compatibility")
    if tag is not None and (tag != "v" + version or app["update_url"] != LATEST):
        raise ValueError("Release tag or stable update URL mismatch")
    return version


def check_archive(path, expected):
    with ZipFile(path) as z:
        if z.testzip() or z.namelist() != list(expected):
            raise ValueError("Invalid archive entries")
        for name, data in expected.items():
            if z.read(name) != data:
                raise ValueError("Archive content mismatch")


def verify(out=OUT, tag=None):
    entries = payload()
    version = validate_manifest(json.loads(entries["manifest.json"]), tag)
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
