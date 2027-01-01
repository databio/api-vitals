"""The paging test app, built once per test session."""

import pytest


@pytest.fixture(scope="session")
def paging_client():
    """Build the app that the paging tests call.

    Returns:
        A TestClient on ``/pages`` (page-based), ``/tokens`` (token-based) and
        ``/private`` (always 401). Both lists hold ``range(25)``, take the
        filter ``q``, and allow at most 20 rows.
    """
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi import Depends, FastAPI, HTTPException
    from fastapi.testclient import TestClient

    from paging.server import (
        PageRequest,
        TokenRequest,
        page_params,
        paginate,
        token_page,
        token_params,
        token_position,
    )

    rows = list(range(25))
    app = FastAPI()

    @app.get("/pages")
    def pages(
        paging: PageRequest = Depends(page_params(10, 20, filters={"q"})), q: str | None = None
    ) -> dict:
        return paginate(rows, paging).model_dump()

    @app.get("/tokens")
    def tokens(
        paging: TokenRequest = Depends(token_params(10, 20, filters={"q"})), q: str | None = None
    ) -> dict:
        start = (token_position(paging, {"q": q}) or {}).get("o", 0)
        end = min(start + paging.page_size, len(rows))
        nxt = {"o": end} if end < len(rows) else None
        return token_page(rows[start:end], paging, nxt, {"q": q}).model_dump()

    @app.get("/private")
    def private() -> None:
        raise HTTPException(401, "sign in")

    return TestClient(app)
