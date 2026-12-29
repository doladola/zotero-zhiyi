"""Audit locked development dependencies without installing or loading them."""
import json
from pathlib import Path

REVIEWED = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "BlueOak-1.0.0"}


def inventory(lock):
    records = []
    for path, package in sorted(lock["packages"].items()):
        if not path:
            continue
        if not package.get("dev") or not package.get("integrity") or package.get("license") not in REVIEWED:
            raise ValueError("Review dependency type, integrity and license before updating")
        records.append({"name": path.rsplit("node_modules/", 1)[-1],
                        "version": package["version"], "license": package["license"]})
    if not records:
        raise ValueError("Expected development dependencies")
    return records


if __name__ == "__main__":
    source = Path(__file__).resolve().parents[1] / "package-lock.json"
    print(json.dumps(inventory(json.loads(source.read_text("utf-8"))), indent=2))
