# MCP client: starts the stdio server (python -m src.ai.mcp.server) and calls tools on it.
from __future__ import annotations

import json
import sys
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Dict, List

from mcp import Client
from mcp.client.stdio import StdioServerParameters

from src.config import PROJECT_ROOT


class MCPToolError(RuntimeError):
    """The tool call failed or returned nothing."""


class MCPSession:
    # One running MCP server: list tools and call them without starting a new process each time.
    def __init__(self, client: Client) -> None:
        self._client = client

    async def list_tools(self) -> List[Dict[str, Any]]:
        # [{"name", "description", "input_schema"}] as defined by the MCP server.
        tools = (await self._client.list_tools()).tools
        return [{"name": t.name, "description": t.description or "", "input_schema": t.input_schema} for t in tools]

    async def call(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        result = await self._client.call_tool(name, arguments)
        if result.is_error or not result.content:
            raise MCPToolError(f"MCP tool '{name}' returned an error")
        text = "\n".join(item.text for item in result.content if hasattr(item, "text"))
        try:
            return json.loads(text)
        except ValueError:
            return {"raw": text}


@asynccontextmanager
async def open_session() -> AsyncIterator[MCPSession]:
    params = StdioServerParameters(command=sys.executable, args=["-m", "src.ai.mcp.server"], cwd=str(PROJECT_ROOT))
    async with Client(params) as client:
        yield MCPSession(client)


async def call_tool(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    # Single call in its own server process (kept for simple one-off use).
    async with open_session() as session:
        return await session.call(name, arguments)
