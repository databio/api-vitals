"""`Pagination` sends one paging style's fields, never both."""

import pytest

pytest.importorskip("pydantic")

from paging.models import Paged, Pagination  # noqa: E402

PAGE = {"page": 0, "page_size": 10, "total": 0, "total_pages": 0}


class TestPagination:
    @pytest.mark.parametrize(
        "fields, sent",
        [
            ({**PAGE, "next_page_token": "t"}, PAGE),
            (
                {"page_size": 10, "next_page_token": "t", "total_pages": 3},
                {"page_size": 10, "next_page_token": "t"},
            ),
            ({"page_size": 10, "total": 5}, {"page_size": 10, "next_page_token": None, "total": 5}),
        ],
    )
    def test_sends_only_its_own_style_s_fields(self, fields, sent):
        assert Pagination(**fields).model_dump() == sent

    def test_openapi_schema_keeps_the_fields(self):
        schema = Paged[int].model_json_schema(mode="serialization")["$defs"]["Pagination"]
        assert set(schema["properties"]) == {
            "page",
            "page_size",
            "total",
            "total_pages",
            "next_page_token",
        }
