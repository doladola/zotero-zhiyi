"""Generate stable release metadata only for a verified build."""
import argparse
import hashlib
import re
import shutil
import tempfile
from pathlib import Path

import build
import json
from zipfile import ZipFile

from build import ROOT, OUT
from verify import verify, PLUGIN_ID, REPO, validate_manifest


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def metadata(package, tag):
    with ZipFile(package) as z:
        manifest = json.loads(z.read("manifest.json"))
    version = validate_manifest(manifest, tag)
    app = manifest["applications"]["zotero"]
    entry = {
        "version": version,
        "update_link": f"https://github.com/{REPO}/releases/download/{tag}/{package.name}",
        "update_hash": "sha256:" + digest(package),
        "applications": {"zotero": {k: app[k] for k in ("strict_min_version", "strict_max_version")}},
    }
    return {"addons": {PLUGIN_ID: {"updates": [entry]}}}


STABLE = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")


def newer(tag, previous):
    match = STABLE.fullmatch(tag)
    if not match:
        raise ValueError("Invalid stable version")
    version = tuple(map(int, match.groups()))
    for existing in previous:
        prior = STABLE.fullmatch(existing)
        if prior and version <= tuple(map(int, prior.groups())):
            raise ValueError("Version must exceed prior stable tags and releases")


def checksums(assets):
    return "".join(f"{digest(p)}  {p.name}\n" for p in assets)


def validate_release(final, tag):
    from check_privacy import check
    package = verify(final, tag)
    updates = final / "updates.json"
    attach = [package, final / (package.stem + "-install.zip"), updates]
    sums = final / "SHA256SUMS.txt"
    if set(final.iterdir()) != {*attach, sums} or any(p.is_symlink() for p in final.iterdir()):
        raise ValueError("Unexpected release contents")
    if json.loads(updates.read_bytes()) != metadata(package, tag):
        raise ValueError("Incorrect update manifest")
    if sums.read_bytes() != checksums(attach).encode():
        raise ValueError("Incorrect checksums")
    # verify() has established byte equality of the nested XPI and the verified XPI.
    with ZipFile(package) as archive:
        for name in archive.namelist():
            check(name.encode())
            check(archive.read(name))
    check(sums.read_bytes())
    check(updates.read_bytes())


def generate(tag, out=OUT):
    package = verify(out, tag)
    if "## " + tag[1:] not in (ROOT / "CHANGELOG.md").read_text("utf-8").splitlines():
        raise ValueError("Missing release notes")
    final = out / "release"
    final.mkdir()
    assets = [final / package.name, final / (package.stem + "-install.zip")]
    for asset in assets:
        shutil.copyfile(out / asset.name, asset)
    updates = final / "updates.json"
    updates.write_text(json.dumps(metadata(package, tag), indent=2) + "\n", "utf-8", newline="\n")
    (final / "SHA256SUMS.txt").write_bytes(checksums([*assets, updates]).encode())
    validate_release(final, tag)


def rehearse():
    # Never change the working manifest or leave an installable rehearsal package.
    from verify import LATEST
    with tempfile.TemporaryDirectory() as directory:
        original = build.SRC
        try:
            build.SRC = shutil.copytree(original, Path(directory) / "src")
            manifest = build.SRC / "manifest.json"
            data = json.loads(manifest.read_bytes())
            data["applications"]["zotero"]["update_url"] = LATEST
            manifest.write_text(json.dumps(data), "utf-8")
            out = Path(directory) / "build"
            build.build(out)
            generate("v" + data["version"], out)
        finally:
            build.SRC = original


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--tag")
    mode.add_argument("--rehearse", action="store_true")
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    if args.rehearse:
        rehearse()
    else:
        if not args.previous:
            parser.error("Provide prior release names and tags")
        newer(args.tag, args.previous.read_text("utf-8").splitlines())
        generate(args.tag)
