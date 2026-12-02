# LLM providers. Each provider module exposes `async def chat(messages) -> str`.
# The default provider is LLM_PROVIDER ("ollama" local, "cloud" OpenAI-compatible such as Groq);
# a request can choose one explicitly with the UI ids "local" / "cloud".
from __future__ import annotations

import importlib
import importlib.util
from typing import Dict, List, Optional

from src.config import settings

Messages = List[Dict[str, str]]  # [{"role": "system" | "user" | "assistant", "content": "..."}]

PROVIDERS = {
    "ollama": "src.ai.providers.ollama",
    "cloud": "src.ai.providers.openai_compatible",
}


UI_IDS = {"cloud": "cloud", "local": "ollama"}  # id used by the API/frontend -> provider name
LABELS = {"cloud": "Cloud", "local": "Local"}


class ProviderError(RuntimeError):
    """A provider failed. The message is safe to show to the user (never contains secrets)."""


def _name() -> str:
    return settings.LLM_PROVIDER.strip().lower()


def resolve(provider: Optional[str] = None) -> str:
    # Provider name for a request: explicit UI id ("local"/"cloud"), else the server default.
    if provider is None:
        return _name()
    return UI_IDS.get(provider.strip().lower(), provider.strip().lower())


def describe(provider: Optional[str] = None) -> dict:
    # Provider (default: the server's), its model and whether it is fully configured. No secrets.
    name = resolve(provider)
    if name == "cloud":
        model = settings.LLM_MODEL
        configured = bool(model and settings.LLM_API_KEY.get_secret_value())
    elif name == "ollama":
        model, configured = settings.OLLAMA_MODEL, True
    else:
        model, configured = "", False
    return {"provider": name, "model": model, "configured": configured}


def list_providers() -> dict:
    # What the UI can offer: each provider's model and whether it can be used (static check, no network).
    default = _name()
    providers = []
    for ui_id, name in UI_IDS.items():
        info = describe(name)
        available = info["configured"]
        if name == "ollama":
            available = importlib.util.find_spec("ollama") is not None
        providers.append({"id": ui_id, "label": LABELS[ui_id], "model": info["model"], "available": available})
    default_id = next((ui_id for ui_id, name in UI_IDS.items() if name == default), None)
    return {"default": default_id, "providers": providers}


async def chat(messages: Messages, provider: Optional[str] = None) -> str:
    name = resolve(provider)
    if name not in PROVIDERS:
        raise ProviderError(f"Unknown LLM_PROVIDER '{provider or settings.LLM_PROVIDER}'. Use one of: {', '.join(PROVIDERS)}.")
    try:
        module = importlib.import_module(PROVIDERS[name])
    except ModuleNotFoundError as exc:
        if exc.name == "ollama":  # the optional local-provider dependency
            raise ProviderError("The local provider needs the 'ollama' package: pip install \".[ollama]\"") from exc
        raise
    return await module.chat(messages)
