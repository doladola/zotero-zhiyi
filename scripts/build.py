"""Assemble the Zotero entry point and reproducible installation archives."""
import hashlib
import json
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from updates import load_json, validate_manifest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
OUT = ROOT / "dist"
MODULES = json.loads((ROOT / "scripts/modules.json").read_text("utf-8"))
ASSETS = ["icon.svg", "manifest.json", "settings.js", "settings.xhtml",
          "locale/en-US/zhiyi.ftl"]
# Re-review the licensing terms before accepting a changed notice.
LICENSE_SHA256 = "d72a201dd27406bdaf4a02e4e5803c2a8b67e45a01c724f1e84165d369d0db7b"


def payload():
    names = ASSETS + MODULES
    actual = {p.relative_to(SRC).as_posix() for p in SRC.rglob("*") if p.is_file()}
    if len(set(names)) != len(names) or actual != set(names):
        raise ValueError("Unexpected, missing or duplicate source")
    bundle = "\n;\n".join((SRC / name).read_text("utf-8") for name in MODULES)
    notice = ROOT / "LICENSE"
    if notice.is_symlink() or not notice.is_file():
        raise ValueError("Missing or linked license")
    license_bytes = notice.read_bytes()
    if hashlib.sha256(license_bytes).hexdigest() != LICENSE_SHA256:
        raise ValueError("Review the changed MIT notice before packaging")
    return {"bootstrap.js": bundle.encode(), "LICENSE": license_bytes,
            **{k: (SRC / k).read_bytes() for k in ASSETS}}


def archive(entries):
    data = BytesIO()
    with ZipFile(data, "w") as target:
        for name, content in entries.items():
            info = ZipInfo(name)
            info.create_system = 3
            target.writestr(info, content, compress_type=ZIP_DEFLATED)
    return data.getvalue()


def build(out=OUT):
    from verify import verify

    entries = payload()
    version = validate_manifest(load_json(entries["manifest.json"]))
    out.mkdir(exist_ok=True, parents=True)
    package = out / f"ZhiYi-{version}.xpi"
    package.write_bytes(archive(entries))
    package.with_suffix(".js").write_bytes(entries["bootstrap.js"])
    package.with_name(package.stem + "-install.zip").write_bytes(
        archive({package.name: package.read_bytes()}))
    verify(out)
    return package


if __name__ == "__main__":
    print(build().name)
