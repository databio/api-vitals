"""`walk_pages` reads every row and refuses replies it cannot follow; `iter_results` reads a real app."""

import pytest

from paging.client import PagingReplyError, iter_results, walk_pages

ROWS = list(range(7))


def page_server(query):
    page, size = query.get("page", 0), query["page_size"]
    pagination = {"page": page, "page_size": size, "total": 7, "total_pages": -(-7 // size)}
    return {"results": ROWS[page * size : (page + 1) * size], "pagination": pagination}


def token_server(query):
    start, size = int(query.get("page_token") or 0), query["page_size"]
    nxt = str(start + size) if start + size < 7 else None
    return {
        "results": ROWS[start : start + size],
        "pagination": {"page_size": size, "next_page_token": nxt},
    }


def without(*keys):
    def fetch(query):
        body = page_server(query)
        for key in keys:
            body["pagination"].pop(key)
        return body

    return fetch


class TestWalkPages:
    @pytest.mark.parametrize("server", [page_server, token_server])
    def test_reads_every_row(self, server):
        assert list(walk_pages(server, page_size=3)) == ROWS

    @pytest.mark.parametrize(
        "server, match",
        [
            (lambda q: {"items": ROWS, "next_cursor": None}, r"got \['items', 'next_cursor'\]"),
            (lambda q: page_server({"page_size": 3}), "asked for page 1, got page 0"),
            (lambda q: token_server({"page_size": 3}), "sent page_token '3' twice"),
            (without("total_pages"), "page 0 has no total_pages"),
            (without("page"), "total_pages=3 but no page"),
        ],
    )
    def test_reply_that_would_end_early_or_loop_is_an_error(self, server, match):
        with pytest.raises(PagingReplyError, match=match):
            list(walk_pages(server, page_size=3))


class TestIterResults:
    @pytest.mark.parametrize("path", ["/pages", "/tokens"])
    def test_reads_every_row_of_a_real_paging_app(self, paging_client, path):
        assert list(iter_results(paging_client, path, {"q": "x"}, page_size=7)) == list(range(25))

    def test_401_is_a_permission_error(self, paging_client):
        with pytest.raises(PermissionError, match="401 from /private"):
            list(iter_results(paging_client, "/private"))
