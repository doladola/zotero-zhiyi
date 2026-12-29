"""Generate stable release metadata only for a verified build."""
import argparse
import json
import shutil
import tempfile
from pathlib import Path
from zipfile import ZipFile

import build
from build import ROOT, OUT
from updates import (COMPATIBILITY, LATEST, PLUGIN_ID, RELEASES, digest, load_json,
                     newer, package_version, validate_manifest, validate_updates)
from verify import verify


def metadata(package, tag):
    version = package_version(package, tag)
    entry = {
        "version": version,
        "update_link": f"{RELEASES}/download/{tag}/{package.name}",
        "update_hash": "sha256:" + digest(package),
        "applications": {"zotero": COMPATIBILITY.copy()},
    }
    return {"addons": {PLUGIN_ID: {"updates": [entry]}}}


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
    validate_updates(updates.read_bytes(), package, tag)
    if sums.read_bytes() != checksums(attach).encode():
        raise ValueError("Incorrect checksums")
    # verify() has established byte equality of the nested XPI and the verified XPI.
    with ZipFile(package) as archive:
        for name in archive.namelist():
            check(name.encode())
            check(archive.read(name))
    check(sums.read_bytes())
    check(updates.read_bytes())


def generate(tag, out=OUT, *, previous):
    newer(tag, previous)
    package = verify(out, tag)
    if "## " + tag[1:] not in (ROOT / "CHANGELOG.md").read_text("utf-8").splitlines():
        raise ValueError("Missing release notes")
    final = out / "release"
    if final.exists() or final.is_symlink():
        raise FileExistsError("Release directory already exists")
    with tempfile.TemporaryDirectory(dir=out) as folder:
        candidate = Path(folder) / "release"
        candidate.mkdir()
        _write_assets(package, tag, candidate)
        validate_release(candidate, tag)
        candidate.rename(final)


def _write_assets(package, tag, final):
    out = package.parent
    assets = [final / package.name, final / (package.stem + "-install.zip")]
    for asset in assets:
        shutil.copyfile(out / asset.name, asset)
    updates = final / "updates.json"
    updates.write_text(json.dumps(metadata(package, tag), indent=2) + "\n", "utf-8", newline="\n")
    (final / "SHA256SUMS.txt").write_bytes(checksums([*assets, updates]).encode())


def generate_public(tag, previous):
    # The private baseline has no remote tag and must never be reused.
    newer(tag, ("v1.1.0",))
    generate(tag, previous=previous)


def rehearse():
    # Never change the working manifest or leave an installable rehearsal package.
    with tempfile.TemporaryDirectory() as directory:
        original = build.SRC
        try:
            build.SRC = shutil.copytree(original, Path(directory) / "src")
            manifest = build.SRC / "manifest.json"
            data = load_json(manifest.read_bytes())
            validate_manifest(data)
            data["applications"]["zotero"]["update_url"] = LATEST
            manifest.write_text(json.dumps(data), "utf-8")
            out = Path(directory) / "build"
            build.build(out)
            generate("v" + data["version"], out, previous=())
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
        generate_public(args.tag, previous=args.previous.read_text("utf-8").splitlines())
