# Function calling support: tool definitions from MCP, validation before execution, one bounded round.
import asyncio
import importlib

import pytest
from mcp import Client

from src.ai import tools
from src.ai.mcp.client import MCPSession, MCPToolError
from src.ai.providers import ToolCall, ToolSpec

SPECS = [
    ToolSpec("get_planet", "Get a planet", {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}),
    ToolSpec("search_planets", "Search", {"type": "object", "properties": {
        "query": {"type": "string", "default": ""}, "limit": {"type": "integer", "default": 10}}}),
]


def run(coro):
    return asyncio.run(coro)


def call(name, arguments, id="c1"):
    return ToolCall(id=id, name=name, arguments=arguments)


# ---- validation (nothing is executed here)
@pytest.mark.parametrize("tool_call, fragment", [
    (call("drop_tables", {}), "Unknown tool"),
    (call("get_planet", None), "not a JSON object"),
    (call("get_planet", {}), "Invalid arguments"),  # missing required "name"
    (call("get_planet", {"name": 5}), "Invalid arguments"),  # wrong type
    (call("get_planet", {"name": "X", "extra": 1}), "Unexpected argument"),
    (call("search_planets", {"limit": "ten"}), "Invalid arguments"),
])
def test_invalid_calls_are_rejected(tool_call, fragment):
    assert fragment in tools.validate_call(tool_call, SPECS)


@pytest.mark.parametrize("tool_call", [call("get_planet", {"name": "TRAPPIST-1 e"}), call("search_planets", {}), call("search_planets", {"query": "k", "limit": 3})])
def test_valid_calls_pass(tool_call):
    assert tools.validate_call(tool_call, SPECS) is None


# ---- one round
class RecordingSession:
    def __init__(self, fail=False):
        self.calls, self.fail = [], fail

    async def call(self, name, args):
        self.calls.append((name, args))
        if self.fail:
            raise MCPToolError("boom")
        return {"ok": name}


def test_only_valid_calls_are_executed():
    session = RecordingSession()
    outcomes = run(tools.run_round(session, [call("get_planet", {"name": "X"}, "a"), call("nope", {}, "b"), call("get_planet", {}, "c")], SPECS))
    assert session.calls == [("get_planet", {"name": "X"})]
    assert [(o.call.id, o.ok) for o in outcomes] == [("a", True), ("b", False), ("c", False)]
    assert outcomes[1].content.startswith("Unknown tool")


def test_calls_per_round_are_capped():
    session = RecordingSession()
    calls = [call("get_planet", {"name": str(i)}, str(i)) for i in range(tools.MAX_CALLS_PER_ROUND + 2)]
    outcomes = run(tools.run_round(session, calls, SPECS))
    assert len(outcomes) == tools.MAX_CALLS_PER_ROUND == len(session.calls)


def test_tool_failures_become_error_results_not_exceptions():
    outcomes = run(tools.run_round(RecordingSession(fail=True), [call("get_planet", {"name": "X"})], SPECS))
    assert outcomes[0].ok is False and "boom" in outcomes[0].content


def test_large_results_are_truncated():
    class Big:
        async def call(self, name, args):
            return {"blob": "x" * (tools.MAX_RESULT_CHARS * 2)}

    outcome = run(tools.run_round(Big(), [call("get_planet", {"name": "X"})], SPECS))[0]
    assert outcome.ok and len(outcome.content) < tools.MAX_RESULT_CHARS + 50 and outcome.content.endswith("[truncated]")


def test_messages_record_calls_and_results_in_neutral_form():
    outcomes = run(tools.run_round(RecordingSession(), [call("get_planet", {"name": "X"}, "a")], SPECS))
    assistant, result = tools.to_messages(outcomes)
    assert assistant == {"role": "assistant", "content": "", "tool_calls": [{"id": "a", "name": "get_planet", "arguments": {"name": "X"}}]}
    assert result["role"] == "tool" and result["tool_call_id"] == "a" and result["name"] == "get_planet"
    assert tools.to_messages([]) == []


# ---- definitions come from the real MCP server, not from a copy
def test_specs_are_loaded_from_the_mcp_server(loaded_db, monkeypatch):
    server = importlib.import_module("src.ai.mcp.server")
    monkeypatch.setattr(server.db_session, "SessionLocal", lambda: loaded_db)

    async def go():
        async with Client(server.mcp_server) as client:
            session = MCPSession(client)
            specs = await tools.load_specs(session)
            result = await session.call("get_planet", {"name": "TRAPPIST-1 e"})
            return specs, result

    specs, result = run(go())
    assert {s.name for s in specs} == {"get_planet", "get_system", "get_star", "search_planets", "compare_planets"}
    get_planet = next(s for s in specs if s.name == "get_planet")
    assert get_planet.parameters["required"] == ["name"] and get_planet.description
    assert result["found"] is True and result["name"] == "TRAPPIST-1 e"
    # a call the model might produce is validated against the same schema
    assert tools.validate_call(call("get_planet", {"name": "TRAPPIST-1 e"}), specs) is None
    assert tools.validate_call(call("compare_planets", {"planet_names": "not a list"}), specs) is not None
