"""The container check passes only a real UP reply."""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from vitals.probe import is_up, main

REPLIES = {
    "/up": (200, "application/json", b'{"status": "UP", "checks": []}'),
    "/down": (503, "application/json", b'{"status": "DOWN", "checks": []}'),
    "/spa": (200, "text/html", b"<!doctype html><html></html>"),
    "/old": (200, "application/json", b'{"status": "ok"}'),
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        code, ctype, body = REPLIES.get(self.path, (404, "text/plain", b"no"))
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def base():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


@pytest.mark.parametrize(
    "path, up",
    [("/up", True), ("/down", False), ("/spa", False), ("/old", False), ("/gone", False)],
)
def test_is_up(base, path, up):
    assert is_up(base + path) is up


def test_exit_codes(base):
    assert main([base + "/up"]) == 0
    assert main([base + "/spa"]) == 1
    assert main(["http://127.0.0.1:1/health/live"]) == 1
    assert main([]) == 2
