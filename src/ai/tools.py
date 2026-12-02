# Function calling support: MCP tool definitions for the LLM, validation of the model's tool calls, execution.
# Tools are defined once, by the MCP server; this module only translates and checks. At most ONE round of
# calls is run per question (no agent loop).
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from jsonschema import Draft202012Validator

from src.ai.mcp.client import MCPSession, MCPToolError
from src.ai.providers import ToolCall, ToolSpec

logger = logging.getLogger("exoplanet.ai")

MAX_CALLS_PER_ROUND = 3
MAX_RESULT_CHARS = 8000  # keep tool output within a small local context window


@dataclass
class ToolOutcome:
    call: ToolCall
    content: str  # JSON text of the result, or a short error message
    ok: bool


async def load_specs(session: MCPSession) -> List[ToolSpec]:
    # Tool definitions straight from the MCP server (name, description, JSON Schema of the arguments).
    return [ToolSpec(t["name"], t["description"], t["input_schema"]) for t in await session.list_tools()]


def validate_call(call: ToolCall, specs: List[ToolSpec]) -> Optional[str]:
    # Returns None when the call may be executed, otherwise the reason it must not be.
    spec = next((s for s in specs if s.name == call.name), None)
    if spec is None:
        return f"Unknown tool '{call.name}'."
    if call.arguments is None:
        return f"Arguments for '{call.name}' are not a JSON object."
    unexpected = set(call.arguments) - set(spec.parameters.get("properties", {}))
    if unexpected:
        return f"Unexpected argument(s) for '{call.name}': {', '.join(sorted(unexpected))}."
    errors = sorted(Draft202012Validator(spec.parameters).iter_errors(call.arguments), key=lambda e: list(e.path))
    if errors:
        return f"Invalid arguments for '{call.name}': {errors[0].message}"
    return None


async def run_round(session: MCPSession, calls: List[ToolCall], specs: List[ToolSpec]) -> List[ToolOutcome]:
    # Validate every call first; only valid ones are executed (through MCP), capped per round.
    outcomes: List[ToolOutcome] = []
    for call in calls[:MAX_CALLS_PER_ROUND]:
        problem = validate_call(call, specs)
        if problem:
            logger.warning("Rejected tool call %s: %s", call.name, problem)
            outcomes.append(ToolOutcome(call, problem, ok=False))
            continue
        try:
            result = await session.call(call.name, call.arguments or {})
            text = json.dumps(result)
            if len(text) > MAX_RESULT_CHARS:
                text = text[:MAX_RESULT_CHARS] + " ...[truncated]"
            outcomes.append(ToolOutcome(call, text, ok=True))
        except MCPToolError as exc:
            outcomes.append(ToolOutcome(call, str(exc), ok=False))
    for call in calls[MAX_CALLS_PER_ROUND:]:
        logger.warning("Ignored extra tool call %s (limit %d per round)", call.name, MAX_CALLS_PER_ROUND)
    return outcomes


def to_messages(outcomes: List[ToolOutcome]) -> List[Dict[str, Any]]:
    # Neutral messages that record the calls and their results for the follow-up model call.
    if not outcomes:
        return []
    assistant = {
        "role": "assistant",
        "content": "",
        "tool_calls": [{"id": o.call.id, "name": o.call.name, "arguments": o.call.arguments or {}} for o in outcomes],
    }
    return [assistant] + [
        {"role": "tool", "tool_call_id": o.call.id, "name": o.call.name, "content": o.content} for o in outcomes
    ]
