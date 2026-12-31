"""The status codes and bodies the platforms act on."""

import asyncio
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from vitals.routes import Health, database_check


def client_for(health: Health) -> TestClient:
    app = FastAPI()
    app.include_router(health.router())
    return TestClient(app)


def test_no_checks_is_up_with_empty_list():
    c = client_for(Health())
    for path in ("/health/live", "/health/ready"):
        r = c.get(path)
        assert r.status_code == 200
        assert r.json() == {"status": "UP", "checks": []}
        assert r.headers["cache-control"] == "no-store"


def test_ready_lists_each_check_and_is_down_if_any_is():
    h = Health()
    h.add_ready("database", lambda: True)
    h.add_ready("scheduler", lambda: False)
    r = client_for(h).get("/health/ready")
    assert r.status_code == 503
    assert r.json() == {
        "status": "DOWN",
        "checks": [
            {"name": "database", "status": "UP"},
            {"name": "scheduler", "status": "DOWN"},
        ],
    }


def test_live_ignores_ready_checks():
    h = Health()
    h.add_ready("database", lambda: False)
    assert client_for(h).get("/health/live").status_code == 200


def test_error_text_never_reaches_the_reply():
    def boom():
        raise RuntimeError("postgresql://user:secret@db.internal/app")

    h = Health()
    h.add_ready("database", boom)
    r = client_for(h).get("/health/ready")
    assert r.status_code == 503
    assert "secret" not in r.text and "internal" not in r.text


def test_slow_checks_time_out_as_down():
    async def slow_async():
        await asyncio.sleep(5)

    h = Health(timeout=0.2)
    h.add_ready("sync", lambda: time.sleep(5))
    h.add_ready("async", slow_async)
    start = time.monotonic()
    r = client_for(h).get("/health/ready")
    assert time.monotonic() - start < 2
    assert r.status_code == 503
    assert [c["status"] for c in r.json()["checks"]] == ["DOWN", "DOWN"]


def test_checks_added_after_the_router_count():
    h = Health()
    c = client_for(h)
    h.add_ready("scheduler", lambda: False)
    assert c.get("/health/ready").status_code == 503


def test_fault_outside_a_check_is_500(monkeypatch):
    import vitals.routes as routes

    async def broken(check, in_thread):
        raise RuntimeError("bug")

    monkeypatch.setattr(routes, "_run", broken)
    h = Health()
    h.add_ready("database", lambda: True)
    r = client_for(h).get("/health/ready")
    assert r.status_code == 500
    assert r.json() == {"status": "DOWN", "checks": []}


@pytest.mark.parametrize(
    "url, up", [("sqlite://", True), ("sqlite:////nonexistent/dir/x.db", False)]
)
def test_database_check(url, up):
    h = Health()
    h.add_ready("database", database_check(create_engine(url)))
    assert client_for(h).get("/health/ready").status_code == (200 if up else 503)
