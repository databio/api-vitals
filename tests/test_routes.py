"""The status codes and bodies the platforms act on."""

import asyncio
import threading
import time

import pytest

pytest.importorskip("fastapi")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from vitals.routes import Health  # noqa: E402

UP_EMPTY = {"status": "UP", "checks": []}


@pytest.fixture(scope="module")
def app_health() -> tuple[Health, TestClient]:
    """Build one app for the module.

    Returns:
        The app's ``Health`` and a TestClient. Every test adds its checks after
        the router is built.
    """
    health = Health()
    app = FastAPI()
    app.include_router(health.router())
    return health, TestClient(app)


@pytest.fixture
def health(app_health) -> Health:
    app_health[0].live.clear()
    app_health[0].ready.clear()
    return app_health[0]


@pytest.fixture
def client(app_health) -> TestClient:
    return app_health[1]


def down_body(*checks: tuple[str, str]) -> dict:
    return {"status": "DOWN", "checks": [{"name": n, "status": s} for n, s in checks]}


class TestBothRoutes:
    @pytest.mark.parametrize("path", ["/health/live", "/health/ready"])
    def test_no_checks_is_up_and_not_cached(self, health, client, path):
        r = client.get(path)
        assert (r.status_code, r.json(), r.headers["cache-control"]) == (200, UP_EMPTY, "no-store")

    @pytest.mark.parametrize(
        "add, path", [("add_live", "/health/live"), ("add_ready", "/health/ready")]
    )
    def test_sync_check_returning_a_coroutine_is_awaited(self, health, client, add, path):
        async def down():
            return False

        getattr(health, add)("database", lambda: down())
        r = client.get(path)
        assert (r.status_code, r.json()) == (503, down_body(("database", "DOWN")))


class TestReady:
    def test_lists_each_check_and_is_down_if_any_is(self, health, client):
        health.add_ready("database", lambda: True)
        health.add_ready("scheduler", lambda: False)
        r = client.get("/health/ready")
        assert (r.status_code, r.json()) == (
            503,
            down_body(("database", "UP"), ("scheduler", "DOWN")),
        )

    def test_live_ignores_ready_checks(self, health, client):
        health.add_ready("database", lambda: False)
        r = client.get("/health/live")
        assert (r.status_code, r.json()) == (200, UP_EMPTY)

    def test_error_text_never_reaches_the_reply(self, health, client):
        def boom():
            raise RuntimeError("postgresql://user:secret@db.internal/app")

        health.add_ready("database", boom)
        r = client.get("/health/ready")
        assert (r.status_code, r.text) == (
            503,
            '{"status":"DOWN","checks":[{"name":"database","status":"DOWN"}]}',
        )

    def test_checks_past_their_timeout_are_down(self, health, client):
        release = threading.Event()

        async def stuck():
            await asyncio.Event().wait()

        health.add_ready("sync", release.wait, timeout=0.05)
        health.add_ready("async", stuck, timeout=0.05)
        start = time.monotonic()
        try:
            r = client.get("/health/ready")
        finally:
            release.set()
        assert time.monotonic() - start < 1  # each check's own timeout, not the 2 s default
        assert (r.status_code, r.json()) == (503, down_body(("sync", "DOWN"), ("async", "DOWN")))

    def test_fault_outside_any_check_is_500(self, health, client):
        health.add_ready("database", lambda: True, timeout="2")  # not a number: _run itself fails
        r = client.get("/health/ready")
        assert (r.status_code, r.json()) == (500, {"status": "DOWN", "checks": []})
