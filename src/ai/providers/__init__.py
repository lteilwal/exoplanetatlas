# LLM providers. Each provider module exposes `async def chat(messages) -> str`.
# The provider is chosen by LLM_PROVIDER ("ollama" local, "cloud" OpenAI-compatible such as Groq).
from __future__ import annotations

import importlib
from typing import Dict, List

from src.config import settings

Messages = List[Dict[str, str]]  # [{"role": "system" | "user" | "assistant", "content": "..."}]

PROVIDERS = {
    "ollama": "src.ai.providers.ollama",
    "cloud": "src.ai.providers.openai_compatible",
}


class ProviderError(RuntimeError):
    """A provider failed. The message is safe to show to the user (never contains secrets)."""


async def chat(messages: Messages) -> str:
    name = settings.LLM_PROVIDER.strip().lower()
    if name not in PROVIDERS:
        raise ProviderError(f"Unknown LLM_PROVIDER '{settings.LLM_PROVIDER}'. Use one of: {', '.join(PROVIDERS)}.")
    return await importlib.import_module(PROVIDERS[name]).chat(messages)
