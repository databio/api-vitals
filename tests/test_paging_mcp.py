"""MCP tools refuse undeclared arguments, and keep the text of a `PagingError`."""

import asyncio
import json
import re

import pytest

pytest.importorskip("mcp")

from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402

from paging.mcp import refuse_unknown_arguments  # noqa: E402
from paging.server import token_request  # noqa: E402

CALLS: list[dict] = []


@pytest.fixture(scope="module")
def server() -> MCPServer:
    server = MCPServer("t")

    @server.tool()
    def search(q: str, page_size: int = 20, page_token: str | None = None) -> dict:
        req = token_request(page_token, page_size)
        CALLS.append({"page_size": req.page_size, "page_token": req.page_token})
        return CALLS[-1]

    refuse_unknown_arguments(server)
    return server


class TestRefuseUnknownArguments:
    def test_old_arguments_are_a_tool_error_and_the_tool_never_runs(self, server):
        CALLS.clear()
        message = (
            "400: unknown argument(s): cursor (use page_token), limit (use page_size). "
            "This tool takes: page_size, page_token, q (invalid_argument)"
        )
        with pytest.raises(ToolError, match=re.escape(message)):
            asyncio.run(server.call_tool("search", {"q": "x", "limit": 200, "cursor": "c"}))
        assert CALLS == []

    def test_declared_arguments_reach_the_tool(self, server):
        result = asyncio.run(
            server.call_tool("search", {"q": "x", "page_size": 5, "page_token": "t"})
        )
        assert json.loads(result.content[0].text) == {"page_size": 5, "page_token": "t"}

    def test_paging_error_in_a_tool_keeps_its_code(self, server):
        with pytest.raises(ToolError) as e:
            asyncio.run(server.call_tool("search", {"q": "x", "page_size": 0}))
        assert str(e.value) == (
            "400: page_size must be 1 or more, got 0. Ask for 1 to 200 (invalid_argument)"
        )
