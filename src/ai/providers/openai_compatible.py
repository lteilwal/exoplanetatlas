# Cloud provider for any OpenAI-compatible chat API (Groq by default): POST {LLM_BASE_URL}/chat/completions.
from __future__ import annotations

import logging
import re

import httpx

from src.ai.providers import Messages, ProviderError
from src.config import settings

logger = logging.getLogger("exoplanet.ai")

_transport: httpx.AsyncBaseTransport | None = None  # tests inject httpx.MockTransport here


def _strip_reasoning(text: str) -> str:
    # Some models return their reasoning in <think> blocks; the answer is what follows.
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


async def chat(messages: Messages) -> str:
    api_key = settings.LLM_API_KEY.get_secret_value()
    if not api_key or not settings.LLM_MODEL:
        raise ProviderError("Cloud AI provider is not configured (set LLM_API_KEY and LLM_MODEL).")

    url = settings.LLM_BASE_URL.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}"}  # never logged
    payload = {"model": settings.LLM_MODEL, "messages": messages}
    try:
        async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECONDS, transport=_transport) as client:
            response = await client.post(url, headers=headers, json=payload)
    except httpx.HTTPError as exc:
        logger.error("Cloud LLM request failed: %s", type(exc).__name__)
        raise ProviderError("Cloud AI model is currently unavailable.") from exc

    if response.status_code in (401, 403):
        logger.error("Cloud LLM rejected the credentials (HTTP %s)", response.status_code)
        raise ProviderError("Cloud AI provider rejected the API key.")
    if response.status_code == 429:
        logger.warning("Cloud LLM rate limit reached (HTTP 429)")
        raise ProviderError("Cloud AI provider is rate-limiting requests. Please try again shortly.")
    if response.status_code != 200:
        logger.error("Cloud LLM error HTTP %s: %s", response.status_code, response.text[:300])
        raise ProviderError("Cloud AI model is currently unavailable.")

    try:
        content = response.json()["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        logger.error("Unexpected cloud LLM response shape")
        raise ProviderError("Cloud AI model returned an unreadable response.") from exc
    return _strip_reasoning(content or "")
