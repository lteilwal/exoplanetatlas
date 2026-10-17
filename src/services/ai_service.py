"""
AI Service integrating local Qwen via Ollama with the Exoplanet Atlas MCP server.

Flow: Planet page -> question + planet data -> MCP -> local Qwen via Ollama -> concise answer
Each query is independent, stateless, and grounded strictly on the selected planet's data.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict

from mcp import Client
from mcp.client.stdio import StdioServerParameters
from ollama import AsyncClient
from src.services.field_dictionary import AI_SCIENCE_RULES, format_field_definitions
logger = logging.getLogger("exoplanet.ai")

QWEN_MODEL = "qwen3:8b"


async def answer_planet_question(message: str, planet_name: str) -> str:
    """
    Answer a user's question regarding a specific exoplanet.

    Connects to the Exoplanet Atlas MCP server to fetch verified catalog records
    for the planet (along with its host star, system, and discovery context),
    then prompts local Qwen to produce a single concise, direct answer.
    """
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "src.mcp.server"],
        cwd=str(Path(__file__).resolve().parents[2]),
    )

    # 1. Fetch targeted planet data via MCP
    try:
        async with Client(server_params) as mcp_client:
            mcp_result = await mcp_client.call_tool("get_planet", {"name": planet_name})

            if mcp_result.is_error or not mcp_result.content:
                logger.warning("MCP get_planet returned error for %s", planet_name)
                return f"Archival record for exoplanet '{planet_name}' could not be retrieved."

            raw_text = "\n".join(
                item.text for item in mcp_result.content if hasattr(item, "text")
            )
            try:
                planet_data: Dict[str, Any] = json.loads(raw_text)
            except Exception:
                planet_data = {"raw": raw_text}

            if not planet_data.get("found", True):
                return f"Exoplanet '{planet_name}' was not found in the database."

    except Exception as exc:
        logger.error("Error communicating with MCP server: %s", exc)
        return "Failed to query the database via MCP service."

    field_definitions = format_field_definitions(
        "planet", list(planet_data.keys())
    )

    # 2. Build concise, grounded prompt with ONLY this planet's data
    system_prompt = (
        f"{AI_SCIENCE_RULES}\n\n"
        f"Relevant field definitions:\n{field_definitions}\n\n"
        "You are an exoplanet science assistant.\n"
        "Answer the question about this exoplanet using ONLY the provided verified archive record.\n"
        "Strict rules:\n"
        "1. Return one concise, direct, factual answer (1 to 3 sentences).\n"
        "2. If the requested parameter is missing, null, or not in the record, explicitly state that it is not available in the archive.\n"
        "3. Never speculate, assume, or invent missing measurements.\n"
        "4. Do NOT include follow-up questions, suggestions, confirmations, or conversational filler."
    )

    user_content = (
        f"Verified Archive Data for {planet_name}:\n"
        f"{json.dumps(planet_data, indent=2)}\n\n"
        f"Question: {message.strip()}"
    )

    # 3. Query local Qwen via Ollama
    try:
        ollama_client = AsyncClient()
        response = await ollama_client.chat(
            model=QWEN_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            think=False,
        )
        answer = response.message.content
        return answer.strip() if answer else "No answer generated."

    except Exception as exc:
        logger.error("Error communicating with local Ollama: %s", exc)
        return "Local AI model (Qwen via Ollama) is currently unavailable."


# Backwards compatibility alias
general_chat_ai = answer_planet_question