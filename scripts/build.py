"""Build the plugin from source using only Python's standard library."""
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
src = root / "src"
out = root / "dist"
out.mkdir(exist_ok=True)
version = json.loads((src / "manifest.json").read_text(encoding="utf-8"))["version"]
package = out / f"ZhiYi-{version}.xpi"
files = ["bootstrap.js", "icon.svg", "manifest.json", "settings.js",
         "settings.xhtml", "locale/en-US/zhiyi.ftl"]
with ZipFile(package, "w") as archive:
    for name in files:
        archive.writestr(ZipInfo(name), (src / name).read_bytes(), compress_type=ZIP_DEFLATED)
with ZipFile(package) as archive:
    if archive.testzip() or set(archive.namelist()) != set(files):
        raise ValueError("Invalid XPI")
with ZipFile(package.with_name(package.stem + "-install.zip"), "w") as archive:
    archive.writestr(ZipInfo(package.name), package.read_bytes())
print(package)
