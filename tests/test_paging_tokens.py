"""Page tokens keep their position, and refuse other queries and garbage."""

import pytest

pytest.importorskip("fastapi")  # PagingError is a FastAPI HTTPException

from paging.errors import PagingError  # noqa: E402
from paging.tokens import MAX_TOKEN_LENGTH, decode_token, encode_token  # noqa: E402


class TestTokens:
    def test_round_trip_keeps_the_position(self):
        position = {"k": [2024, "id-9"]}
        assert decode_token(encode_token(position, {"q": "cells"}), {"q": "cells"}) == position

    @pytest.mark.parametrize(
        "token, match",
        [
            (
                encode_token({"o": 10}, {"q": "cells"}),
                "was made for another query or other filters",
            ),
            ("not-a-token!", "'not-a-token!' is not a token this server made"),
        ],
    )
    def test_token_from_another_query_or_garbage_is_a_mismatch(self, token, match):
        with pytest.raises(PagingError, match=rf"{match}.*\(page_token_mismatch\)"):
            decode_token(token, {"q": "bone"})

    @pytest.mark.parametrize("position", [{"q": 1}, {"k": "x" * MAX_TOKEN_LENGTH}])
    def test_position_using_q_or_too_long_is_refused(self, position):
        with pytest.raises(ValueError):
            encode_token(position, {})
