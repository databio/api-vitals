"""`database_check` makes /health/ready answer 503 when the database cannot answer."""

import pytest

pytest.importorskip("fastapi")
sqlalchemy = pytest.importorskip("sqlalchemy")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from vitals.database import database_check  # noqa: E402
from vitals.routes import Health  # noqa: E402


def ready_status(engine) -> int:
    """Return the status of /health/ready on an app whose one check is the database.

    Args:
        engine: The SQLAlchemy engine to check.

    Returns:
        The HTTP status code of the reply.
    """
    health = Health()
    health.add_ready("database", database_check(engine))
    app = FastAPI()
    app.include_router(health.router())
    return TestClient(app).get("/health/ready").status_code


def test_down_when_the_query_fails():
    engine = sqlalchemy.create_engine("sqlite://")

    def fail(*args):
        raise RuntimeError("query failed")

    sqlalchemy.event.listen(engine, "before_cursor_execute", fail)
    assert ready_status(engine) == 503


@pytest.mark.parametrize(
    "url, status", [("sqlite://", 200), ("sqlite:////nonexistent/dir/x.db", 503)]
)
def test_up_only_when_the_database_opens(url, status):
    assert ready_status(sqlalchemy.create_engine(url)) == status
