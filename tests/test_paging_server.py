"""Paging routes: reply shapes, clamping, unknown parameters and token walks."""

import pytest

pytest.importorskip("fastapi")

from paging.server import (  # noqa: E402
    PageRequest,
    TokenRequest,
    page_request,
    token_page,
    token_request,
)

ROWS = list(range(25))
CLAMPED = "page_size clamped to 20; walk pages or add a filter"


class TestPageBased:
    def test_reply_has_the_page_s_rows_total_and_total_pages(self, paging_client):
        body = paging_client.get("/pages", params={"page": 2, "page_size": 10}).json()
        assert body == {
            "results": ROWS[20:],
            "pagination": {"page": 2, "page_size": 10, "total": 25, "total_pages": 3},
            "note": None,
        }


class TestTokenBased:
    def test_walk_returns_every_row_once_when_page_size_changes(self, paging_client):
        rows, token = [], None
        while True:
            params = {
                "page_size": 10 if token is None else 5,
                **({"page_token": token} if token else {}),
            }
            body = paging_client.get("/tokens", params=params).json()
            assert set(body["pagination"]) == {"page_size", "next_page_token"}
            rows += body["results"]
            token = body["pagination"]["next_page_token"]
            if token is None:
                break
        assert rows == ROWS

    def test_token_from_other_filters_is_a_400(self, paging_client):
        token = paging_client.get("/tokens", params={"q": "a"}).json()["pagination"][
            "next_page_token"
        ]
        resp = paging_client.get("/tokens", params={"q": "b", "page_token": token})
        assert resp.status_code == 400
        assert resp.json()["detail"]["code"] == "page_token_mismatch"

    def test_route_note_follows_the_clamp_note(self):
        req = token_request(None, 500, maximum=20)
        note = token_page([1], req, None, {}, note="ranked top 1").note
        assert note == "page_size clamped to 20; add a filter; ranked top 1"


class TestClamping:
    @pytest.mark.parametrize("path", ["/pages", "/tokens"])
    def test_oversized_page_size_is_lowered_with_a_note(self, paging_client, path):
        body = paging_client.get(path, params={"page_size": 500}).json()
        assert (body["results"], body["pagination"]["page_size"], body["note"]) == (
            ROWS[:20],
            20,
            CLAMPED,
        )

    def test_requests_built_outside_fastapi_are_lowered_too(self):
        assert page_request(0, 5000, maximum=100) == PageRequest(0, 100, 5000)
        assert token_request(None, 5000, maximum=100) == TokenRequest(None, 100, 5000)


class TestUnknownParameters:
    @pytest.mark.parametrize(
        "path, new, accepts",
        [
            ("/pages", "page", "page, page_size, q"),
            ("/tokens", "page_token", "page_size, page_token, q"),
        ],
    )
    def test_old_name_is_a_400_naming_the_route_s_replacement(
        self, paging_client, path, new, accepts
    ):
        resp = paging_client.get(path, params={"offset": 10})
        assert resp.status_code == 400
        assert resp.json() == {
            "detail": {
                "code": "invalid_argument",
                "message": f"unknown query parameter(s): offset (use {new})",
                "hint": f"This route accepts: {accepts}",
            }
        }
