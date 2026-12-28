"""Offline policy for ZhiYi's single-entry stable Zotero update channel."""
import hashlib
import json
import re
from zipfile import ZipFile

REPO = "doladola/zotero-zhiyi"
RELEASES = f"https://github.com/{REPO}/releases"
LATEST = f"{RELEASES}/latest/download/updates.json"
PLACEHOLDER = "https://zhiyi.invalid/updates.json"
PLUGIN_ID = "zhiyi@local.zotero"
COMPATIBILITY = {"strict_min_version": "11.0", "strict_max_version": "11.0.*"}
VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _invalid_constant(_):
    raise ValueError("Non-finite JSON number")


def load_json(raw):
    """Parse UTF-8 bytes without accepting ambiguous duplicate members."""
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object,
                      parse_constant=_invalid_constant)


def version_key(version):
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        raise ValueError("Expected an ASCII X.Y.Z stable version")
    return tuple(map(int, version.split(".")))


def newer(tag, previous):
    """Only canonical stable tags participate in stable channel ordering."""
    if not isinstance(tag, str) or not tag.startswith("v"):
        raise ValueError("Expected a vX.Y.Z tag")
    target = version_key(tag[1:])
    for prior in previous:
        if prior.startswith("v") and VERSION.fullmatch(prior[1:]):
            if target <= version_key(prior[1:]):
                raise ValueError("Version must exceed prior stable tags and releases")


def validate_manifest(manifest, tag=None):
    if not isinstance(manifest, dict) or type(manifest.get("manifest_version")) is not int:
        raise ValueError("Invalid manifest object or schema version")
    if manifest["manifest_version"] != 2:
        raise ValueError("Expected manifest version 2")
    version = manifest.get("version")
    version_key(version)
    apps = manifest.get("applications")
    app = apps.get("zotero") if isinstance(apps, dict) else None
    if not isinstance(app, dict) or app.get("id") != PLUGIN_ID:
        raise ValueError("Unexpected Zotero plugin identity")
    if any(app.get(key) != value for key, value in COMPATIBILITY.items()):
        raise ValueError("Unexpected Zotero compatibility")
    url = app.get("update_url")
    if url not in (PLACEHOLDER, LATEST):
        raise ValueError("Unknown update URL")
    if tag is not None and (tag != "v" + version or url != LATEST):
        raise ValueError("Release tag or stable update URL mismatch")
    return version


def package_version(package, tag):
    with ZipFile(package) as archive:
        if archive.namelist().count("manifest.json") != 1:
            raise ValueError("Expected one XPI manifest")
        manifest = load_json(archive.read("manifest.json"))
    version = validate_manifest(manifest, tag)
    if tag is None or package.name != f"ZhiYi-{version}.xpi":
        raise ValueError("Expected a tagged, versioned XPI")
    return version


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _exact_keys(obj, keys, section):
    if not isinstance(obj, dict) or set(obj) != keys:
        raise ValueError(f"Unexpected fields in {section}")


def validate_updates(raw, package, tag):
    """Check the serialized feed against the actual XPI, independent of generation."""
    version = package_version(package, tag)
    document = load_json(raw)
    _exact_keys(document, {"addons"}, "update manifest")
    addons = document["addons"]
    _exact_keys(addons, {PLUGIN_ID}, "addons")
    plugin = addons[PLUGIN_ID]
    _exact_keys(plugin, {"updates"}, "plugin")
    entries = plugin["updates"]
    if not isinstance(entries, list) or len(entries) != 1:
        raise ValueError("Expected exactly one stable update")
    entry = entries[0]
    _exact_keys(entry, {"version", "applications", "update_link", "update_hash"}, "update")
    if entry["version"] != version:
        raise ValueError("Update version does not match XPI")
    if entry["applications"] != {"zotero": COMPATIBILITY}:
        raise ValueError("Incorrect update compatibility")
    if entry["update_link"] != f"{RELEASES}/download/v{version}/{package.name}":
        raise ValueError("Incorrect versioned XPI URL")
    if entry["update_hash"] != "sha256:" + digest(package):
        raise ValueError("Update hash does not match XPI")
