"""Use synthetic commit metadata and mock GitHub. No live requests in tests."""
import re
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import project
import check_privacy as privacy

AUTHOR = b"dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>"
COMMITTER = b"GitHub <noreply@" + b"github.com>"
TRAILER = b"Signed-off-by: dependabot[bot] <support@" + b"github.com>"
BODY = b"Upgrade\n\n" + TRAILER + b"\n"
OID = "a" * 40


class Dependabot(unittest.TestCase):
    def setUp(self):
        self.api = self.enterContext(patch.object(subprocess, "check_output", return_value=b"true\n"))

    def test_signed_bot(self):
        privacy.check_message(OID, AUTHOR, COMMITTER, BODY)
        self.assertIn("repos/doladola/zotero-zhiyi/commits/" + OID, self.api.call_args.args[0])

    def test_spoofed_identities(self):
        for author, committer in [(b"Other", COMMITTER), (AUTHOR, b"Other")]:
            with self.assertRaises(ValueError):
                privacy.check_message(OID, author, committer, BODY)
        self.api.assert_not_called()

    def test_unverified_commit(self):
        self.api.return_value = b"false\n"
        with self.assertRaises(ValueError):
            privacy.check_message(OID, AUTHOR, COMMITTER, BODY)

    def test_verification_unavailable(self):
        for error in [FileNotFoundError(), subprocess.TimeoutExpired("gh", 10),
                      subprocess.CalledProcessError(1, "gh")]:
            self.api.side_effect = error
            with self.assertRaises(ValueError):
                privacy.check_message(OID, AUTHOR, COMMITTER, BODY)

    def test_malformed_or_extra_trailer(self):
        for message in [BODY + b"extra", BODY + BODY, BODY.replace(b"support", b"other"),
                        BODY.replace(b"Signed", b"signed"), b"inline " + TRAILER]:
            with self.assertRaises(ValueError):
                privacy.check_message(OID, AUTHOR, COMMITTER, message)

    def test_private_body_and_files(self):
        for value in [b"test@" + b"mail.test", b"/home" + b"/fixture/path", b"sk-" + b"x" * 20]:
            with self.assertRaises(ValueError):
                privacy.check_message(OID, AUTHOR, COMMITTER, value + BODY)
        with self.assertRaises(ValueError):
            privacy.check(TRAILER)

    def test_sensitive_terms_still_apply(self):
        with patch.dict("os.environ", {"ZHIYI_PRIVATE_TERMS": "support"}), self.assertRaises(ValueError):
            privacy.check_message(OID, AUTHOR, COMMITTER, BODY)

    def test_normal_history_is_offline(self):
        privacy.check_message(OID, AUTHOR, COMMITTER, b"normal message")
        self.api.assert_not_called()


class Workflows(unittest.TestCase):
    def test_actions_use_consistent_full_pins(self):
        workflows = Path(__file__).resolve().parents[2] / ".github/workflows"
        pins = {}
        for path in workflows.glob("*.yml"):
            for action in re.findall(r"^\s*-?\s*uses:\s*([^\s]+)", path.read_text("utf-8"), re.M):
                if action.startswith("./"):
                    continue
                name, _, sha = action.partition("@")
                self.assertRegex(sha, "^[a-f0-9]{40}$")
                self.assertEqual(pins.setdefault(name, sha), sha, name)
        for name in ("checkout", "setup-node", "setup-python", "upload-artifact", "download-artifact"):
            self.assertIn("actions/" + name, pins)

    def test_draft_only_from_public_upstream_tag(self):
        source = (Path(__file__).resolve().parents[2] / ".github/workflows/release.yml").read_text("utf-8")
        draft = source.split("  draft:\n", 1)[1]
        condition = draft.splitlines()[0]
        for guard in ["github.event_name == 'push'", "github.ref_type == 'tag'",
                      "github.repository == 'doladola/zotero-zhiyi'",
                      "github.event.repository.private == false"]:
            self.assertIn(guard, condition)
        self.assertEqual(source.count("contents: write"), 1)
        self.assertNotIn("actions/checkout@", draft)
        self.assertIn("--verify-tag --draft", draft)
        self.assertIn("ref/heads/main", draft)
