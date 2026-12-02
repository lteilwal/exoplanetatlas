# Local Ollama provider (default model qwen3:8b; set OLLAMA_MODEL / OLLAMA_HOST to change).
# Request settings (think=False, num_ctx) are unchanged; tools, JSON schema and streaming are added on top.
from __future__ import annotations

import logging
from typing import Any, AsyncIterator, Dict, List, Optional

from ollama import AsyncClient

from src.ai.providers import LLMResult, Messages, ProviderError, StreamEvent, ToolCall, ToolSpec, Usage
from src.config import settings

logger = logging.getLogger("exoplanet.ai")

UNAVAILABLE = "Local AI model (Qwen via Ollama) is currently unavailable."


def _wire_messages(messages: Messages) -> List[Dict[str, Any]]:
    # Neutral messages -> Ollama wire format (tool-call arguments are dicts, tool results carry the tool name).
    wire: List[Dict[str, Any]] = []
    for m in messages:
        if m["role"] == "assistant" and m.get("tool_calls"):
            wire.append({
                "role": "assistant",
                "content": m.get("content") or "",
                "tool_calls": [{"function": {"name": c["name"], "arguments": c["arguments"]}} for c in m["tool_calls"]],
            })
        elif m["role"] == "tool":
            wire.append({"role": "tool", "tool_name": m["name"], "content": m["content"]})
        else:
            wire.append({"role": m["role"], "content": m["content"]})
    return wire


def _kwargs(messages: Messages, tools: Optional[List[ToolSpec]], json_schema: Optional[Dict[str, Any]],
            max_tokens: Optional[int]) -> Dict[str, Any]:
    options: Dict[str, Any] = {"num_ctx": settings.OLLAMA_NUM_CTX}
    if max_tokens:
        options["num_predict"] = max_tokens
    kwargs: Dict[str, Any] = dict(
        model=settings.OLLAMA_MODEL,
        messages=_wire_messages(messages),
        think=False,
        options=options,
    )
    if tools:
        kwargs["tools"] = [
            {"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.parameters}}
            for t in tools
        ]
    if json_schema:
        kwargs["format"] = json_schema
    return kwargs


def _usage(response: Any) -> Usage:
    # Ollama reports counters on the final response; missing ones stay None.
    prompt = getattr(response, "prompt_eval_count", None)
    output = getattr(response, "eval_count", None)
    total = prompt + output if isinstance(prompt, int) and isinstance(output, int) else None
    return Usage(prompt, output, total)


def _tool_calls(message: Any) -> List[ToolCall]:
    calls = []
    for i, c in enumerate(getattr(message, "tool_calls", None) or []):
        arguments = dict(c.function.arguments) if isinstance(c.function.arguments, dict) else None
        calls.append(ToolCall(id=f"call_{i}", name=c.function.name, arguments=arguments, raw_arguments=str(c.function.arguments)))
    return calls


async def generate(
    messages: Messages,
    *,
    tools: Optional[List[ToolSpec]] = None,
    json_schema: Optional[Dict[str, Any]] = None,
    max_tokens: Optional[int] = None,
) -> LLMResult:
    try:
        client = AsyncClient(host=settings.OLLAMA_HOST or None)
        response = await client.chat(**_kwargs(messages, tools, json_schema, max_tokens))
    except Exception as exc:
        logger.error("Error communicating with local Ollama: %s", exc)
        raise ProviderError(UNAVAILABLE) from exc
    answer = response.message.content
    return LLMResult(
        text=answer.strip() if answer else "",
        tool_calls=_tool_calls(response.message),
        usage=_usage(response),
        model=settings.OLLAMA_MODEL,
        finish_reason=getattr(response, "done_reason", None),
    )


async def chat(messages: Messages) -> str:
    return (await generate(messages)).text


async def stream(
    messages: Messages,
    *,
    tools: Optional[List[ToolSpec]] = None,
    max_tokens: Optional[int] = None,
) -> AsyncIterator[StreamEvent]:
    pieces: List[str] = []
    calls: List[ToolCall] = []
    usage, finish, done = Usage(), None, False
    try:
        client = AsyncClient(host=settings.OLLAMA_HOST or None)
        chunks = await client.chat(stream=True, **_kwargs(messages, tools, None, max_tokens))
        async for chunk in chunks:
            text = chunk.message.content if chunk.message else ""
            if text:
                pieces.append(text)
                yield StreamEvent("delta", text=text)
            calls.extend(_tool_calls(chunk.message) if chunk.message else [])
            if getattr(chunk, "done", False):
                done, usage, finish = True, _usage(chunk), getattr(chunk, "done_reason", None)
    except Exception as exc:
        logger.error("Error communicating with local Ollama: %s", exc)
        raise ProviderError(UNAVAILABLE) from exc

    if not done:
        logger.error("Local Ollama stream ended without a final chunk")
        raise ProviderError("Local AI stream was interrupted.")
    for i, call in enumerate(calls):
        call.id = f"call_{i}"
    text = "".join(pieces).strip()
    yield StreamEvent("final", result=LLMResult(
        text=text, tool_calls=calls, usage=usage, model=settings.OLLAMA_MODEL, finish_reason=finish
    ))
