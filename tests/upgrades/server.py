"""Loopback-only HTTPS routes with explicit faults and no request logging."""
import json
from contextlib import contextmanager
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from time import sleep


@dataclass(frozen=True)
class Reply:
    body: bytes = b""
    status: int = 200
    location: str | None = None
    length: int | None = None
    delay: float = 0


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        # Only the synthetic Zotero smoke test may submit a translation.
        if (self.path != "/chat/completions" or self.path not in self.server.routes
                or self.headers.get("Authorization") != "Bearer synthetic-test-value"):
            self.send_error(403)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16384:
                raise ValueError()
            data = json.loads(self.rfile.read(size))
            if (data["model"] != "fixture" or data["stream"] is not False
                    or json.loads(data["messages"][-1]["content"]) !=
                    {"title": "Sample article", "abstract": "Sample abstract"}):
                raise ValueError()
        except (KeyError, IndexError, TypeError, ValueError):
            self.send_error(400)
            return
        self.do_GET()

    def do_GET(self):
        self.server.requests.append(self.path)
        reply = self.server.routes.get(self.path, Reply(status=404))
        if reply.delay:
            sleep(reply.delay)
        self.send_response(reply.status)
        if reply.location is not None:
            self.send_header("Location", reply.location)
        size = len(reply.body) if reply.length is None else reply.length
        self.send_header("Content-Length", str(size))
        self.end_headers()
        self.wfile.write(reply.body)


class Server(ThreadingHTTPServer):
    daemon_threads = False

    def finish_request(self, request, address):
        request.settimeout(3)
        try:
            with self.context.wrap_socket(request, server_side=True) as channel:
                super().finish_request(channel, address)
        except OSError:
            # Expected for rejected certificates, timeouts and early client disconnects.
            return


@contextmanager
def serve(context):
    with Server(("127.0.0.1", 0), Handler) as server:
        server.context = context
        server.base = f"https://127.0.0.1:{server.server_port}"
        server.requests = []
        server.routes = {}
        thread = Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()
