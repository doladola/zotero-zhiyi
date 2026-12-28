"""Temporary test packages and two origins, reusable by isolated Zotero tests."""
import hashlib
import json
import re
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import build
from updates import COMPATIBILITY, PLUGIN_ID, load_json, newer, validate_manifest

from .certificates import contexts
from .client import fetch
from .server import Reply, serve


def package(version, url):
    files = build.payload()
    manifest = load_json(files["manifest.json"])
    validate_manifest(manifest)
    manifest["version"] = version
    manifest["applications"]["zotero"]["update_url"] = url
    files["manifest.json"] = json.dumps(manifest).encode()
    return build.archive(files)


class Lab:
    latest = "/latest/download/updates.json"
    feed_path = "/releases/download/v1.0.3/updates.json"
    xpi_path = "/releases/download/v1.0.3/ZhiYi-1.0.3.xpi"

    def __init__(self, folder, origin, assets, context):
        self.folder = folder
        self.origin = origin
        self.assets = assets
        self.context = context
        self.url = origin.base + self.latest
        self.old = package("1.0.2", self.url)
        self.new = package("1.0.3", self.url)
        entry = {
            "version": "1.0.3",
            "applications": {"zotero": COMPATIBILITY.copy()},
            "update_link": assets.base + self.xpi_path,
            "update_hash": "sha256:" + hashlib.sha256(self.new).hexdigest(),
        }
        self.feed = {"addons": {PLUGIN_ID: {"updates": [entry]}}}
        self.reset()

    def reset(self):
        self.origin.requests.clear()
        self.assets.requests.clear()
        self.origin.routes = {
            self.latest: Reply(status=302, location=self.feed_path),
            self.feed_path: Reply(json.dumps(self.feed).encode()),
        }
        self.assets.routes = {self.xpi_path: Reply(self.new)}

    def download(self):
        servers = (self.origin, self.assets)
        data = load_json(fetch(self.url, servers, self.context, 65536))
        try:
            entry = data["addons"][PLUGIN_ID]["updates"][0]
            digest = entry["update_hash"]
        except (KeyError, IndexError, TypeError):
            raise ValueError("Invalid test feed") from None
        if not isinstance(digest, str) or not re.fullmatch("sha256:[0-9a-f]{64}", digest):
            raise ValueError("Invalid digest format")
        newer("v" + str(entry.get("version")), ["v1.0.2"])
        expected = {
            "version": "1.0.3",
            "update_link": self.assets.base + "/releases/download/v1.0.3/ZhiYi-1.0.3.xpi",
            "update_hash": digest,
            "applications": {"zotero": COMPATIBILITY},
        }
        if data != {"addons": {PLUGIN_ID: {"updates": [expected]}}}:
            raise ValueError("Unexpected test feed")
        raw = fetch(entry["update_link"], servers, self.context, 4 * 1024 * 1024)
        if "sha256:" + hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Incorrect digest")
        if raw != self.new:
            raise ValueError("Unexpected package contents")
        with ZipFile(BytesIO(raw)) as archive:
            manifest = load_json(archive.read("manifest.json"))
        app = manifest["applications"]["zotero"]
        if (manifest["version"] != entry["version"] or app["id"] != PLUGIN_ID
                or app["update_url"] != self.url
                or any(app[key] != value for key, value in COMPATIBILITY.items())):
            raise ValueError("Inconsistent package manifest")
        return raw


@contextmanager
def environment():
    with TemporaryDirectory() as root:
        folder = Path(root)
        server, client = contexts(folder)
        with serve(server) as origin, serve(server) as assets:
            yield Lab(folder, origin, assets, client)
