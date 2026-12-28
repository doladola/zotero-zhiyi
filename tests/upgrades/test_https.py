import ssl
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from .certificates import contexts
from .client import fetch
from .fixtures import environment
from .server import Reply, serve


class Transport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = cls.enterClassContext(environment())

    def setUp(self):
        self.lab.reset()
        self.server = self.lab.origin
        self.server.routes["/ok"] = Reply(b"ok")

    def get(self, path="/ok", **kwargs):
        return fetch(self.server.base + path, [self.server, self.lab.assets],
                     self.lab.context, 1024, **kwargs)

    def test_trusted(self):
        self.assertEqual(self.get(), b"ok")

    def test_tls_policy(self):
        self.assertTrue(self.lab.context.check_hostname)
        self.assertEqual(self.lab.context.verify_mode, ssl.CERT_REQUIRED)
        self.assertEqual(len(self.lab.context.get_ca_certs()), 1)

    def test_unknown_ca(self):
        with self.assertRaises(ssl.SSLCertVerificationError):
            fetch(self.lab.url, [self.server], ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT), 1024)
        self.assertEqual(self.server.requests, [])

    def test_wrong_ip(self):
        with TemporaryDirectory() as root:
            tls, client = contexts(Path(root), address="127.0.0.2")
            with serve(tls) as server, self.assertRaises(ssl.SSLCertVerificationError):
                fetch(server.base, [server], client, 1024)
            self.assertEqual(server.requests, [])

    def test_external_start_never_connects(self):
        with patch("upgrades.client.HTTPSConnection") as conn, self.assertRaises(ValueError):
            fetch("https://example.org", [self.server], self.lab.context, 1024)
        conn.assert_not_called()

    def test_404(self):
        with self.assertRaisesRegex(ValueError, "status"):
            self.get("/missing")

    def test_500(self):
        self.server.routes["/fail"] = Reply(status=500)
        with self.assertRaisesRegex(ValueError, "status"):
            self.get("/fail")

    def test_truncated(self):
        self.server.routes["/short"] = Reply(b"x", length=2)
        with self.assertRaisesRegex(ValueError, "Truncated"):
            self.get("/short")

    def test_timeout(self):
        self.server.routes["/slow"] = Reply(b"ok", delay=0.5)
        with self.assertRaises(TimeoutError):
            self.get("/slow", timeout=0.15)

    def test_empty(self):
        self.server.routes["/empty"] = Reply()
        with self.assertRaisesRegex(ValueError, "size"):
            self.get("/empty")

    def test_cross_origin(self):
        self.lab.assets.routes["/other"] = Reply(b"ok")
        self.server.routes["/start"] = Reply(status=307, location=self.lab.assets.base + "/other")
        self.assertEqual(self.get("/start"), b"ok")
        self.assertEqual(self.lab.assets.requests, ["/other"])

    def test_loop(self):
        self.server.routes["/loop"] = Reply(status=301, location="/loop")
        with self.assertRaisesRegex(ValueError, "loop"):
            self.get("/loop")
        self.assertEqual(self.server.requests, ["/loop"])

    def test_redirect_limit(self):
        for i in range(4):
            self.server.routes[f"/{i}"] = Reply(status=302, location=f"/{i + 1}")
        with self.assertRaisesRegex(ValueError, "Too many"):
            self.get("/0")
        self.assertEqual(len(self.server.requests), 4)

    def test_missing_location(self):
        self.server.routes["/start"] = Reply(status=302)
        with self.assertRaisesRegex(ValueError, "redirect"):
            self.get("/start")

    def blocked(self, target):
        self.server.routes["/start"] = Reply(status=302, location=target)
        with self.assertRaisesRegex(ValueError, "Unapproved"):
            self.get("/start")
        self.assertEqual(self.server.requests, ["/start"])
        self.assertEqual(self.lab.assets.requests, [])

    def test_downgrade(self):
        self.blocked(self.server.base.replace("https:", "http:") + "/ok")

    def test_unknown_port(self):
        self.blocked("https://127.0.0.1:1/")

    def test_external_redirect(self):
        self.blocked("//example.org/asset")

    def test_userinfo(self):
        self.blocked(self.server.base.replace("//", "//user@") + "/ok")
