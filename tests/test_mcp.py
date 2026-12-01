# MCP server: import, tool list and tool results, run in-process on the test database.
import asyncio
import importlib
import json

import pytest
from mcp import Client

TOOLS = {"get_planet", "get_system", "get_star", "search_planets", "compare_planets"}


@pytest.fixture
def server(loaded_db, monkeypatch):
    module = importlib.import_module("src.ai.mcp.server")
    monkeypatch.setattr(module.db_session, "SessionLocal", lambda: loaded_db)
    return module


def _call(server, tool, args):
    async def run():
        async with Client(server.mcp_server) as client:
            result = await client.call_tool(tool, args)
            assert not result.is_error
            return json.loads(result.content[0].text)

    return asyncio.run(run())


def test_server_imports():
    importlib.import_module("src.ai.mcp.server")


def test_lists_all_tools(server):
    async def run():
        async with Client(server.mcp_server) as client:
            return {t.name for t in (await client.list_tools()).tools}

    assert asyncio.run(run()) == TOOLS


def test_get_planet(server):
    data = _call(server, "get_planet", {"name": "TRAPPIST-1 e"})
    assert data["found"] is True and data["name"] == "TRAPPIST-1 e"
    assert data["star"]["name"] == "TRAPPIST-1"
    assert data["discovery"]["discovery_year"] == 2017


def test_get_planet_not_found(server):
    data = _call(server, "get_planet", {"name": "nope"})
    assert data["found"] is False and data["name"] == "nope"


def test_search_and_compare(server):
    found = _call(server, "search_planets", {"query": "trappist"})
    assert found["total_matches"] == 2 and found["returned_count"] == 2
    cmp = _call(server, "compare_planets", {"planet_names": ["TRAPPIST-1 b", "missing"]})
    assert [p["found"] for p in cmp["planets"]] == [True, False]


def test_get_system_and_star(server):
    system = _call(server, "get_system", {"name": "TRAPPIST-1"})
    assert system["found"] is True and len(system["planets"]) == 2
    star = _call(server, "get_star", {"name": "Kepler-22"})
    assert star["found"] is True and star["spectral_type"] == "G5V"
