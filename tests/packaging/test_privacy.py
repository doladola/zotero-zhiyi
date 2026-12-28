import unittest

import project  # Configure script imports for discovery.
from check_privacy import check


class Privacy(unittest.TestCase):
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
        from unittest.mock import patch
        with patch.dict("os.environ", {"ZHIYI_PRIVATE_TERMS": "fixture-host\nfictional-name"}):
            with self.assertRaises(ValueError):
                check(b"test FIXTURE-HOST")

    def test_identity(self):
        from check_privacy import identity
        identity(b"ZhiYi <fixture@users.noreply.github.com>")
        with self.assertRaises(ValueError):
            identity(b"Mock Name <fixture@users.noreply.github.com>")
