# Local Ollama provider (default model qwen3:8b; set OLLAMA_MODEL / OLLAMA_HOST to change).
from __future__ import annotations

import logging

from ollama import AsyncClient

from src.ai.providers import Messages, ProviderError
from src.config import settings

logger = logging.getLogger("exoplanet.ai")


async def chat(messages: Messages) -> str:
    try:
        client = AsyncClient(host=settings.OLLAMA_HOST or None)
        response = await client.chat(
            model=settings.OLLAMA_MODEL,
            messages=messages,
            think=False,
            options={"num_ctx": settings.OLLAMA_NUM_CTX},
        )
    except Exception as exc:
        logger.error("Error communicating with local Ollama: %s", exc)
        raise ProviderError("Local AI model (Qwen via Ollama) is currently unavailable.") from exc
    answer = response.message.content
    return answer.strip() if answer else ""
