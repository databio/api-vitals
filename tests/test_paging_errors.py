"""The message for unknown names, and the text of a `PagingError`."""

import pytest

pytest.importorskip("fastapi")

from paging.errors import PagingError, unknown_names_message  # noqa: E402

UNKNOWN = "unknown query parameter(s): "


class TestUnknownNamesMessage:
    @pytest.mark.parametrize(
        "names, allowed, expected",
        [
            (["limit"], {"page_size"}, "limit (use page_size)"),
            (["token"], {"page_token"}, "token (use page_token)"),
            (["cursor"], {"page_token"}, "cursor (use page_token)"),
            (["cursor"], {"page"}, "cursor (use page)"),
            (["offset"], {"page"}, "offset (use page)"),
            (["offset"], {"page_token"}, "offset (use page_token)"),
            (["limit"], {"page"}, "limit"),
            (["zebra", "limit"], {"page_size"}, "limit (use page_size), zebra"),
        ],
    )
    def test_names_each_unknown_with_a_replacement_the_route_has(self, names, allowed, expected):
        assert unknown_names_message(names, allowed, "query parameter") == UNKNOWN + expected

    def test_all_names_allowed_is_none(self):
        assert unknown_names_message(["q", "page"], {"q", "page"}, "query parameter") is None


class TestPagingError:
    def test_text_and_detail_carry_message_hint_and_code(self):
        e = PagingError("page_size must be 1 or more, got 0", hint="Ask for 1 to 200")
        assert (
            str(e) == "400: page_size must be 1 or more, got 0. Ask for 1 to 200 (invalid_argument)"
        )
        assert e.status_code == 400
        assert e.detail == {
            "code": "invalid_argument",
            "message": "page_size must be 1 or more, got 0",
            "hint": "Ask for 1 to 200",
        }
