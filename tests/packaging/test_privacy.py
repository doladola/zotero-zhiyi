import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import project  # Configure script imports for discovery.
import check_privacy
from check_privacy import check, identity


EMAIL = b"contributor+git@" + b"mail.test"


class Privacy(unittest.TestCase):
    def test_only_reviewed_overview_at_its_original_path_is_allowed(self):
        name = b"docs/assets/overview.png"
        data = b"synthetic\0image"
        with patch.object(check_privacy, "OVERVIEW_SHA256", hashlib.sha256(data).hexdigest()):
            check_privacy.check_file(name, data)
            with self.assertRaises(ValueError):
                check_privacy.check_file(name, data + b"changed")
            with self.assertRaises(ValueError):
                check_privacy.check_file(b"docs/assets/copy.png", data)
        with self.assertRaises(ValueError):
            check(data)

    def test_private_values(self):
        for value in [b"C:" + b"/Users/fixture", b"/home" + b"/fixture/private",
                      b"mock@" + b"private.test", b"192." + b"168.1.1",
                      b"sk-" + b"x" * 20, bytes(1)]:
            with self.assertRaises(ValueError):
                check(value)

    def test_public_fixtures(self):
        check(b"example@example.org zhiyi@local.zotero 127.0.0.1")

    def test_paths_devices_and_urls(self):
        check(b"https://github.com/users/example/keys")
        for value in [b"D:" + b"/Workspace/mock", b"\\\\" + b"lab\\share",
                      b"COMPUTERNAME" + b"=LAB-PC", b"hostname" + b': "test"',
                      b"f" + b":\\fixture" + b"\\test", b"USER" + b"NAME=example"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                check(value)

    def test_private_local_hints(self):
        with patch.dict("os.environ", {"ZHIYI_PRIVATE_TERMS": "fixture-host\nfictional-name"}):
            with self.assertRaises(ValueError):
                check(b"test FIXTURE-HOST")

    def test_git_identities(self):
        for name, email in [
            (b"ZhiYi", b"fixture@users.noreply.github.com"),
            (b"Mock Name", b"123+mock@users.noreply.github.com"),
            (b"GitHub", b"noreply@" + b"github.com"),
            (b"example-bot[bot]", b"bot@users.noreply.github.com"),
            (b"example-user", EMAIL),
            ("示例 开发者".encode(), EMAIL),
        ]:
            with self.subTest(name=name):
                identity(name + b" <" + email + b">")

    def test_email_exception_is_limited_to_identity_address(self):
        for content in [EMAIL, b"Contact " + EMAIL, b"Signed-off-by: Mock <" + EMAIL + b">"]:
            with self.subTest(content=content), self.assertRaises(ValueError):
                check(content)
        with self.assertRaises(ValueError):
            identity(EMAIL + b" <mock@example.org>")

    def test_sensitive_or_malformed_identities(self):
        secret = b"sk-" + b"x" * 24
        for value in [
            b"Example", b" <" + EMAIL + b">", b"Name <bad>", b"Name <a@@mail.test>",
            b"Name <a@localhost>", b"Name <a@" + b"workstation.local>",
            b"Name <" + EMAIL + b">\nmore",
            b"D:" + b"/workspace/project <" + EMAIL + b">",
            b"hostname" + b"=LAB-PC <" + EMAIL + b">",
            secret + b" <" + EMAIL + b">", b"Mock <" + secret + b"@mail.test>",
            b"Mock <a@" + b"192." + b"168.1.3>",
        ]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                identity(value)

    def test_private_identity_terms(self):
        for term in ("lab-machine", "mail.test"):
            with patch.dict(os.environ, {"ZHIYI_PRIVATE_TERMS": term}):
                with self.assertRaises(ValueError):
                    identity(b"LAB-MACHINE <" + EMAIL + b">")


class GitPrivacy(unittest.TestCase):
    """Exercise the CLI in an isolated Git repository with synthetic identities."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("GIT_", "ZHIYI_"))}
        self.env.update(GIT_CONFIG_GLOBAL=str(self.root / "global.config"),
                        GIT_CONFIG_NOSYSTEM="1")
        self.git("init", "-q")
        self.git("config", "--global", "user.name", "Mock Contributor")
        self.git("config", "--global", "user.email", EMAIL.decode())
        self.file = self.root / "fixture.txt"
        self.file.write_bytes(b"synthetic\n")
        self.git("add", "fixture.txt")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, env=self.env, check=True,
                       capture_output=True)

    def scan(self, flag, *, allowed):
        result = subprocess.run([sys.executable, check_privacy.__file__, flag],
                                cwd=self.root, env=self.env, capture_output=True)
        output = result.stdout + result.stderr
        self.assertNotIn(EMAIL, output)
        self.assertEqual(result.returncode == 0, allowed)
        if not allowed:
            self.assertIn(b"Potential private data", output)

    def test_staged_global_identity_and_github_committer(self):
        self.scan("--staged", allowed=True)
        self.env.update(GIT_COMMITTER_NAME="GitHub",
                        GIT_COMMITTER_EMAIL="noreply@" + "github.com")
        self.git("commit", "-qm", "Synthetic squash")
        self.scan("--history", allowed=True)

    def test_staged_and_replaced_content_stays_private(self):
        self.file.write_bytes(EMAIL)
        self.git("add", "fixture.txt")
        self.file.write_bytes(b"clean")
        self.scan("--staged", allowed=False)
        self.git("commit", "-qm", "Synthetic content")
        self.git("commit", "-qam", "Replace fixture")
        self.scan("--history", allowed=False)

    def test_commit_message_stays_private(self):
        self.git("commit", "-qm", "Contact " + EMAIL.decode())
        self.scan("--history", allowed=False)

    def test_sensitive_committer_rejected_in_staging_and_history(self):
        self.env.update(GIT_COMMITTER_NAME="fixture-device", ZHIYI_PRIVATE_TERMS="fixture-device")
        self.scan("--staged", allowed=False)
        self.git("commit", "-qm", "Synthetic identity")
        self.scan("--history", allowed=False)
