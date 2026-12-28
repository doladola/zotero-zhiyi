"""Opt-in desktop acceptance. Never use a pre-existing profile or data directory."""
import argparse
import hashlib
import json
import os
import subprocess
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from .fixtures import environment
from .server import Reply
from verify import verify
import build
from updates import PLUGIN_ID, load_json

PROBE_ID = "probe@local.zotero"


def prepare(root, lab):
    profile = root / "profile"
    data = root / "data"
    data.mkdir()
    profile.mkdir()
    extensions = profile / "extensions"
    extensions.mkdir()
    prefs = {
        "extensions.zotero.useDataDir": True,
        "extensions.zotero.dataDir": str(data),
        "extensions.zotero.sync.autoSync": False,
        "extensions.zotero.httpServer.enabled": False,
        "extensions.zotero.firstRun2": False,
        "extensions.zotero.firstRunGuidance": False,
        "extensions.zoteroWinWordIntegration.skipInstallation": True,
        "extensions.zoteroOpenOfficeIntegration.skipInstallation": True,
        "extensions.autoDisableScopes": 0,
        "extensions.startupScanScopes": 15,
        "extensions.enabledScopes": 15,
        "extensions.sideloadScopes": 1,
        "extensions.update.autoUpdateDefault": False,
        "extensions.update.interval": 864000,
        "app.update.auto": False,
        "network.proxy.type": 1,
        "network.proxy.http": "127.0.0.1",
        "network.proxy.http_port": 1,
        "network.proxy.ssl": "127.0.0.1",
        "network.proxy.ssl_port": 1,
        "network.proxy.no_proxies_on": "127.0.0.1",
    }
    (profile / "user.js").write_text("".join(
        f'user_pref({json.dumps(k)}, {json.dumps(v)});\n' for k, v in prefs.items()), "ascii")
    manifest = load_json(build.payload()["manifest.json"])
    app = manifest["applications"]["zotero"]
    app["id"] = PROBE_ID
    app["update_url"] = lab.url + "/probe"
    manifest.pop("icons")
    manifest["name"] = "Temporary acceptance probe"
    js = Path(__file__).with_name("probe.js").read_text("utf-8")
    config = {"profile": str(profile), "data": str(data),
              "version": manifest["version"], "base": lab.origin.base,
              "ca": "".join(line for line in (lab.folder / "ca.pem").read_text("ascii").splitlines()
                            if not line.startswith("---"))}
    probe = ("const cfg = " + json.dumps(config) + ";\n" + js).encode()
    (extensions / f"{PROBE_ID}.xpi").write_bytes(build.archive({
        "manifest.json": json.dumps(manifest).encode(), "bootstrap.js": probe}))
    (extensions / f"{PLUGIN_ID}.xpi").write_bytes(lab.old)
    return profile


def run(executable, root, profile, phase):
    result = profile / "result.txt"
    result.unlink(missing_ok=True)
    (profile / "phase.txt").write_text(phase, "ascii")
    env = {k: v for k, v in os.environ.items()
           if k.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "PROGRAMFILES",
                            "PROGRAMFILES(X86)", "COMSPEC", "PATHEXT", "LANG"}}
    env["MOZ_NO_REMOTE"] = "1"
    for key in ("APPDATA", "LOCALAPPDATA", "HOME", "USERPROFILE", "TEMP", "TMP",
                "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
        env[key] = str(root)
    with subprocess.Popen([str(executable), "-wait-for-browser", "-no-remote", "-profile", str(profile),
                           "-datadir", str(root / "data")], env=env, cwd=root,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          startupinfo=hidden_window()) as proc:
        try:
            proc.wait(timeout=40)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise RuntimeError("Timeout: " + (result.read_text() if result.exists() else "startup")) from None
    if not result.exists() or result.read_text() != "pass" or proc.returncode:
        raise RuntimeError(phase + " failed: " + (result.read_text() if result.exists() else "startup"))
    print(phase, "OK", flush=True)


def hidden_window():
    if os.name == "nt":
        info = subprocess.STARTUPINFO()
        info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        info.wShowWindow = subprocess.SW_HIDE
        return info


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("executable", type=Path)
    parser.add_argument("--baseline", type=Path, help="Original private 1.0.2 build from B2")
    args = parser.parse_args()
    package = verify()
    baseline = args.baseline.read_bytes() if args.baseline else None
    if baseline is not None and hashlib.sha256(baseline).hexdigest() != (
            "baf63501e5a35a18be17a4844a4218801f8fa12d59af4fd30b812df47dccc468"):
        raise ValueError("Unrecognized 1.0.2 baseline")
    with environment() as lab, TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        profile = prepare(root, lab)
        for phase in ("incompatible", "hash", "upgrade", "restart"):
            lab.reset()
            data = deepcopy(lab.feed)
            entry = data["addons"][PLUGIN_ID]["updates"][0]
            if phase == "incompatible":
                entry["applications"]["zotero"]["strict_min_version"] = "12.0"
                entry["applications"]["zotero"]["strict_max_version"] = "12.0.*"
            if phase == "hash":
                entry["update_hash"] = "sha256:" + "0" * 64
            lab.origin.routes[lab.feed_path] = Reply(json.dumps(data).encode())
            run(args.executable.resolve(), root, profile, phase)
            if phase != "restart" and lab.feed_path not in lab.origin.requests:
                raise RuntimeError("Missing native feed request")
            if (phase in ("hash", "upgrade")) != (lab.xpi_path in lab.assets.requests):
                raise RuntimeError("Unexpected native download state")
    with environment() as lab, TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        profile = prepare(root, lab)
        if baseline is not None:
            (profile / "extensions" / f"{PLUGIN_ID}.xpi").write_bytes(baseline)
        (profile / "manual.xpi").write_bytes(package.read_bytes())
        content = json.dumps({"title": "测试标题", "abstract": "测试摘要"})
        response = {"choices": [{"message": {"content": content}}]}
        lab.origin.routes["/chat/completions"] = Reply(json.dumps(response).encode())
        for phase in ("manual", "manual-restart"):
            run(args.executable.resolve(), root, profile, phase)
        if lab.origin.requests.count("/chat/completions") != 1:
            raise RuntimeError("Expected exactly one local translation")


if __name__ == "__main__":
    main()
