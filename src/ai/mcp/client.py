# MCP client: starts the stdio server (python -m src.ai.mcp.server) and calls one tool.
from __future__ import annotations

import json
import sys
from typing import Any, Dict

from mcp import Client
from mcp.client.stdio import StdioServerParameters

from src.config import PROJECT_ROOT


class MCPToolError(RuntimeError):
    """The tool call failed or returned nothing."""


async def call_tool(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    params = StdioServerParameters(command=sys.executable, args=["-m", "src.ai.mcp.server"], cwd=str(PROJECT_ROOT))
    async with Client(params) as client:
        result = await client.call_tool(name, arguments)
    if result.is_error or not result.content:
        raise MCPToolError(f"MCP tool '{name}' returned an error")
    text = "\n".join(item.text for item in result.content if hasattr(item, "text"))
    try:
        return json.loads(text)
    except ValueError:
        return {"raw": text}
