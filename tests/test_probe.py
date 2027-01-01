"""The container check passes only a real UP reply, and says why it fails."""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from vitals.probe import is_up, main

REPLIES = {
    "/up": (200, "application/json", b'{"status": "UP", "checks": []}'),
    "/accepted": (202, "application/json", b'{"status": "UP", "checks": []}'),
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
    """Start a local server with the canned REPLIES.

    Yields:
        The server's base URL.
    """
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


class TestIsUp:
    @pytest.mark.parametrize(
        "path, up",
        [("/up", True), ("/accepted", False), ("/old", False)],
    )
    def test_only_a_200_with_status_up_passes(self, base, path, up):
        assert is_up(base + path) is up


class TestMain:
    @pytest.mark.parametrize(
        "path, reason",
        [
            ("/down", "answered 503"),
            ("/spa", "did not answer JSON"),
            ("/old", "answered status 'ok' where UP was needed"),
            ("/gone", "answered 404"),
        ],
    )
    def test_not_up_exits_1_with_the_reason(self, base, capsys, path, reason):
        assert main([base + path]) == 1
        assert capsys.readouterr().err.startswith(f"DOWN: {base}{path} {reason};")

    def test_up_exits_0_silently(self, base, capsys):
        assert main([base + "/up"]) == 0
        assert capsys.readouterr() == ("", "")

    def test_unreachable_exits_1(self, capsys):
        assert main(["http://127.0.0.1:1/health/live"]) == 1
        assert capsys.readouterr().err.startswith(
            "DOWN: could not reach http://127.0.0.1:1/health/live"
        )

    @pytest.mark.parametrize(
        "argv, problem",
        [
            ([], "expected one URL, got 0 arguments"),
            (["127.0.0.1:8000/health/live"], "is not an http or https URL"),
            (["http://localhost:port/health/live"], "is not a valid URL"),
        ],
    )
    def test_wrong_use_exits_2_saying_what_is_wrong(self, capsys, argv, problem):
        assert main(argv) == 2
        err = capsys.readouterr().err
        assert problem in err.splitlines()[0] and "usage: python -m vitals.probe URL" in err

    def test_help_exits_0_with_usage_and_exit_codes(self, capsys):
        assert main(["--help"]) == 0
        out = capsys.readouterr().out
        assert "usage: python -m vitals.probe URL" in out and "2  it was not called" in out
