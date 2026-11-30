# MCP server module.
import importlib

import pytest


@pytest.mark.xfail(strict=True, reason="A1/A2: server imports itself and a non-existent 'database' package")
def test_mcp_server_imports():
    importlib.import_module("src.ai.mcp.server")
