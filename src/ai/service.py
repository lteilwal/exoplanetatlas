# AI orchestration: planet record via MCP -> grounded prompt -> LLM provider. Always returns text.
from __future__ import annotations

import json
import logging
from typing import Any, Dict

from src.ai import providers
from src.ai.mcp.client import MCPToolError, call_tool
from src.fields import AI_SCIENCE_RULES, format_definitions

logger = logging.getLogger("exoplanet.ai")

ANSWER_RULES = (
    "You are an exoplanet science assistant.\n"
    "Answer the question about this exoplanet using ONLY the provided verified archive record.\n"
    "Strict rules:\n"
    "1. Return one concise, direct, factual answer (1 to 3 sentences).\n"
    "2. If the requested parameter is missing, null, or not in the record, explicitly state that it is not available in the archive.\n"
    "3. Never speculate, assume, or invent missing measurements.\n"
    "4. Do NOT include follow-up questions, suggestions, confirmations, or conversational filler."
)


def _definitions(planet: Dict[str, Any]) -> str:
    # Definitions for the fields that have a value in the record (planet plus nested star, system, discovery).
    # Null fields are skipped to keep the prompt small for local models.
    blocks = [format_definitions("planet", [k for k, v in planet.items() if v is not None])]
    for entity in ("star", "system", "discovery"):
        nested = planet.get(entity)
        if isinstance(nested, dict):
            attrs = [k for k, v in nested.items() if v is not None]
            blocks.append(format_definitions(entity, attrs, prefix=f"{entity}."))
    return "\n".join(b for b in blocks if b)


async def answer_planet_question(message: str, planet_name: str, provider: str | None = None) -> str:
    # 1. Fetch the planet record through the MCP server
    try:
        planet = await call_tool("get_planet", {"name": planet_name})
    except MCPToolError:
        logger.warning("MCP get_planet returned an error for %s", planet_name)
        return f"Archival record for exoplanet '{planet_name}' could not be retrieved."
    except Exception as exc:
        logger.error("Error communicating with MCP server: %s", exc)
        return "Failed to query the database via MCP service."

    if not planet.get("found", True):
        return f"Exoplanet '{planet_name}' was not found in the database."

    # 2. Grounded prompt with only this planet's data
    system_prompt = (
        f"{AI_SCIENCE_RULES}\n\n"
        f"Relevant field definitions:\n{_definitions(planet)}\n\n"
        f"{ANSWER_RULES}"
    )
    user_content = (
        f"Verified Archive Data for {planet_name}:\n"
        f"{json.dumps(planet, indent=2)}\n\n"
        f"Question: {message.strip()}"
    )

    # 3. Ask the chosen provider (explicit "local"/"cloud", else the configured default)
    try:
        answer = await providers.chat(
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_content}],
            provider=provider,
        )
    except providers.ProviderError as exc:
        return str(exc)
    except Exception as exc:
        logger.error("Unexpected LLM error: %s", exc)
        return "AI model is currently unavailable."
    return answer or "No answer generated."
