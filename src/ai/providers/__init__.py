# LLM providers. Each provider module exposes:
#   async def generate(messages, *, tools=None, json_schema=None, max_tokens=None) -> LLMResult
#   async def stream(messages, *, tools=None, max_tokens=None) -> AsyncIterator[StreamEvent]
#   async def chat(messages) -> str            (plain text, kept for compatibility)
# The default provider is LLM_PROVIDER ("ollama" local, "cloud" OpenAI-compatible such as Groq);
# a request can choose one explicitly with the UI ids "local" / "cloud".
# Provider-specific wire formats stay inside the provider modules; everything below is provider-neutral.
from __future__ import annotations

import importlib
import importlib.util
import time
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Dict, List, Optional

from src.config import settings

# Neutral message format: {"role": "system"|"user"|"assistant"|"tool", "content": str}; an assistant message may
# also carry "tool_calls": [{"id", "name", "arguments": dict}] and a tool message "tool_call_id" and "name".
Messages = List[Dict[str, Any]]

PROVIDERS = {
    "ollama": "src.ai.providers.ollama",
    "cloud": "src.ai.providers.openai_compatible",
}


UI_IDS = {"cloud": "cloud", "local": "ollama"}  # id used by the API/frontend -> provider name
LABELS = {"cloud": "Cloud", "local": "Local"}


class ProviderError(RuntimeError):
    """A provider failed. The message is safe to show to the user (never contains secrets)."""


@dataclass
class Usage:
    # Token counts reported by the provider. None means "not reported" (never the same as 0).
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    total_tokens: Optional[int] = None

    @property
    def available(self) -> bool:
        return any(v is not None for v in (self.input_tokens, self.output_tokens, self.total_tokens))


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: Dict[str, Any]  # JSON Schema of the arguments (from the MCP tool definition)


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: Optional[Dict[str, Any]]  # None when the model sent arguments that are not a JSON object
    raw_arguments: str = ""


@dataclass
class LLMResult:
    text: str = ""
    tool_calls: List[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    model: str = ""
    finish_reason: Optional[str] = None
    latency_ms: Optional[float] = None
    ttft_ms: Optional[float] = None  # streaming only: time to first text


@dataclass
class StreamEvent:
    kind: str  # "delta" (text increment) or "final" (the complete LLMResult, always last)
    text: str = ""
    result: Optional[LLMResult] = None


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


def _module(provider: Optional[str]):
    name = resolve(provider)
    if name not in PROVIDERS:
        raise ProviderError(f"Unknown LLM_PROVIDER '{provider or settings.LLM_PROVIDER}'. Use one of: {', '.join(PROVIDERS)}.")
    try:
        return importlib.import_module(PROVIDERS[name])
    except ModuleNotFoundError as exc:
        if exc.name == "ollama":  # the optional local-provider dependency
            raise ProviderError("The local provider needs the 'ollama' package: pip install \".[ollama]\"") from exc
        raise


async def chat(messages: Messages, provider: Optional[str] = None) -> str:
    return await _module(provider).chat(messages)


async def generate(
    messages: Messages,
    provider: Optional[str] = None,
    *,
    tools: Optional[List[ToolSpec]] = None,
    json_schema: Optional[Dict[str, Any]] = None,
    max_tokens: Optional[int] = None,
) -> LLMResult:
    # One complete (non-streaming) model call with usage, tool calls and latency.
    module = _module(provider)
    start = time.perf_counter()
    result = await module.generate(
        messages, tools=tools, json_schema=json_schema, max_tokens=max_tokens or settings.LLM_MAX_OUTPUT_TOKENS
    )
    result.latency_ms = (time.perf_counter() - start) * 1000.0
    return result


async def stream(
    messages: Messages,
    provider: Optional[str] = None,
    *,
    tools: Optional[List[ToolSpec]] = None,
    max_tokens: Optional[int] = None,
) -> AsyncIterator[StreamEvent]:
    # Streaming model call: "delta" events, then exactly one "final" event. Raises ProviderError if the
    # stream fails or ends early, so a cut-off generation is never reported as complete.
    module = _module(provider)
    start = time.perf_counter()
    first: Optional[float] = None
    inner = module.stream(messages, tools=tools, max_tokens=max_tokens or settings.LLM_MAX_OUTPUT_TOKENS)
    try:
        async for event in inner:
            if event.kind == "delta" and event.text and first is None:
                first = (time.perf_counter() - start) * 1000.0
            if event.kind == "final" and event.result is not None:
                event.result.latency_ms = (time.perf_counter() - start) * 1000.0
                event.result.ttft_ms = first
            yield event
    finally:
        await inner.aclose()
