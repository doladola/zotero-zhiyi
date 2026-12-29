"""Scan tracked content and staged Git blobs without printing matching data."""
import argparse
import hashlib
import os
import re
import subprocess
from pathlib import Path
from zipfile import ZipFile

PRIVATE = re.compile(
    rb"(?i)(?:(?<![\w])(?:[a-z]:[\\/]|\\\\[\w.-]+\\|/(?:home|users)/[^/\s]+/)"
    rb"|(?:^|[{\s,])[\x22']?(?:computername|hostname|username|device[_-]?id)[\x22']?\s*[:=]\s*[\x22']?[\w.-]+"
    rb"|(?:gh[pousr]_|github_pat_|sk-)[a-z0-9_-]{16,}"
    rb"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    rb"|(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3})"
)
MAIL = re.compile(rb"(?i)[\w.+-]+@([\w-]+(?:\.[\w-]+)+)")
ALLOWED = {b"users.noreply.github.com", b"users.invalid", b"example.org",
           b"example.com", b"local.zotero", b"mozilla.org"}
GIT_IDENTITY = re.compile(rb"([^<>\x00-\x1f]+) <([^<>\s@]+@[^<>\s@.]+(?:\.[^<>\s@.]+)+)>")


def check_sensitive(data):
    hints = os.getenv("ZHIYI_PRIVATE_TERMS", "").splitlines()
    if (any(term.strip().lower().encode() in data.lower() for term in hints if term.strip())
            or PRIVATE.search(data) or b"\0" in data):
        raise ValueError("Potential private data or binary detected. Inspect locally.")


def check(data):
    check_sensitive(data)
    if any(host.lower() not in ALLOWED for host in MAIL.findall(data)):
        raise ValueError("Potential private data or binary detected. Inspect locally.")


def git(*args):
    return subprocess.check_output(["git", *args])


# Only the visually reviewed README screenshot, never a blanket PNG exception.
OVERVIEW = b"docs/assets/overview.png"
OVERVIEW_SHA256 = "a6399fecc4f82c3c262081e2596ed13e40256c8571f0508413704c8c380942cd"


def check_file(name, data):
    if name == OVERVIEW:
        if hashlib.sha256(data).hexdigest() != OVERVIEW_SHA256:
            raise ValueError("Review the README screenshot before updating its digest")
        return
    check(data)


def check_name(raw):
    check(raw)
    path = Path(raw.decode())
    forbidden = {".sqlite", ".xpi", ".log", ".zip", ".pem", ".key", ".har", ".dmp"}
    if (path.suffix.lower() in forbidden or path.name.lower().startswith(".env")
            or any(part.lower() in {"profiles", ".local", "dist"} for part in path.parts)):
        raise ValueError("Private or generated file tracked")


def identity(value):
    """Only the address in Git author/committer metadata may use other domains."""
    match = GIT_IDENTITY.fullmatch(value)
    if not match or not match[1].strip():
        raise ValueError("Malformed Git identity. Check Git name and email locally.")
    name, address = match.groups()
    check(name)
    check_sensitive(address)
    if address.lower().endswith((b".local", b".localdomain", b".localhost", b".home.arpa")):
        raise ValueError("Potential machine-local Git address. Check Git email locally.")


BOT_AUTHOR = b"dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>"
WEB_COMMITTER = b"GitHub <noreply@" + b"github.com>"
BOT_SIGNOFF = b"\n\nSigned-off-by: dependabot[bot] <support@" + b"github.com>"


def check_message(commit, author, committer, message):
    """Only exempt the exact final trailer of a GitHub-verified bot commit."""
    body = message.rstrip(b"\n")
    if author != BOT_AUTHOR or committer != WEB_COMMITTER or not body.endswith(BOT_SIGNOFF):
        check(message)
        return
    check_sensitive(message)
    check(body.removesuffix(BOT_SIGNOFF))
    oid = validate_oid(commit)
    query = (f'.sha == "{oid}" and .author.login == "dependabot[bot]" '
             'and .committer.login == "web-flow" and .commit.verification.verified == true')
    try:
        verified = subprocess.check_output(
            ["gh", "api", "--hostname", "github.com", "repos/doladola/zotero-zhiyi/commits/" + oid,
             "--jq", query], stderr=subprocess.DEVNULL, timeout=15)
    except (OSError, subprocess.SubprocessError):
        raise ValueError("Cannot verify Dependabot commit with GitHub CLI") from None
    if verified.strip() != b"true":
        raise ValueError("Unverified Dependabot signature")


def history_scan(revisions):
    # Include merge resolutions and deleted files, without checking out historic revisions.
    seen = {}
    for commit in git("rev-list", *revisions).decode().splitlines():
        header = git("show", "-s", "--format=%an <%ae>%n%cn <%ce>%n%B", commit)
        author, committer, message = header.split(b"\n", 2)
        identity(author)
        identity(committer)
        check_message(commit, author, committer, message)
        for row in git("ls-tree", "-rz", commit).split(b"\0"):
            if not row:
                continue
            info, name = row.split(b"\t", 1)
            check_name(name)
            mode, kind, oid = info.split()
            if kind != b"blob" or not mode.startswith(b"100"):
                raise ValueError("Unexpected file type in history")
            seen.setdefault(oid, set()).add(name)
    if seen:
        blobs = subprocess.run(["git", "cat-file", "--batch"], input=b"\n".join(seen)+b"\n",
                               stdout=subprocess.PIPE, check=True).stdout
        pos = 0
        for names in seen.values():
            end = blobs.index(b"\n", pos)
            size = int(blobs[pos:end].split()[-1])
            data = blobs[end+1:end+1+size]
            for name in names:
                check_file(name, data)
            pos = end+size+2


def scan(staged=False, history=False, dist=False, pr_merge=False, revision=None):
    if staged:
        for role in ("GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT"):
            identity(git("var", role).split(b">", 1)[0]+b">")
    for name in git("ls-files", "-z").split(b"\0"):
        if not name:
            continue
        check_name(name)
        path = Path(name.decode())
        if path.is_symlink():
            raise ValueError("Unexpected symbolic link")
        check_file(name, git("show", ":" + path.as_posix()) if staged else path.read_bytes())
    if history:
        history_scan(["HEAD^1", "HEAD^2"] if pr_merge else [revision or "HEAD"])
    if dist:
        from verify import verify
        from generate_updates import validate_release
        package = verify()
        final = package.parent / "release"
        if final.exists():
            validate_release(final, "v" + package.stem.removeprefix("ZhiYi-"))
        with ZipFile(package) as z:
            for name in z.namelist():
                check(z.read(name))
        for name in ("updates.json", "SHA256SUMS.txt"):
            file = Path("dist") / name
            if file.exists():
                check(file.read_bytes())


def validate_oid(value):
    if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", value):
        raise ValueError("Invalid revision")
    return value


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for flag in ("staged", "history", "dist", "pr-merge"):
        parser.add_argument("--" + flag, action="store_true")
    parser.add_argument("--revision", type=validate_oid)
    scan(**vars(parser.parse_args()))
