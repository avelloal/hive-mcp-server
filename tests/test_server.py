import asyncio

import hive_mcp_server.server as srv


def test_server_exposes_both_tools():
    # FastMCP 3.x public API: list_tools() is an async coroutine returning
    # a list of FunctionTool objects, each with a .name attribute.
    # (FastMCP 3.4.7 has no _tool_manager._tools private attribute.)
    tools = asyncio.run(srv.mcp.list_tools())
    names = {t.name for t in tools}
    assert "execute_query" in names
    assert "get_schema" in names


def test_main_defaults_to_stdio(monkeypatch):
    monkeypatch.delenv("MCP_TRANSPORT", raising=False)
    called = {}
    monkeypatch.setattr(srv.mcp, "run", lambda transport: called.setdefault("t", transport))
    srv.main()
    assert called["t"] == "stdio"
