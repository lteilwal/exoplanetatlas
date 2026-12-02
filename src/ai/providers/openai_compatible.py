# Cloud provider for any OpenAI-compatible chat API (Groq by default): POST {LLM_BASE_URL}/chat/completions.
# Handles plain, tool-calling, JSON-schema and streaming (SSE) requests and normalises the results.
from __future__ import annotations

import json
import logging
import re
from typing import Any, AsyncIterator, Dict, List, Optional

import httpx

from src.ai.providers import LLMResult, Messages, ProviderError, StreamEvent, ToolCall, ToolSpec, Usage
from src.config import settings

logger = logging.getLogger("exoplanet.ai")

_transport: httpx.AsyncBaseTransport | None = None  # tests inject httpx.MockTransport here


def _strip_reasoning(text: str) -> str:
    # Some models return their reasoning in <think> blocks; the answer is what follows.
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


class _ThinkFilter:
    # Incremental version of _strip_reasoning for streamed text (tags may be split across chunks).
    OPEN, CLOSE = "<think>", "</think>"

    def __init__(self) -> None:
        self.buffer = ""
        self.inside = False
        self.started = False  # leading whitespace is dropped until the first visible character

    def feed(self, text: str) -> str:
        self.buffer += text
        out = ""
        while True:
            if self.inside:
                end = self.buffer.find(self.CLOSE)
                if end == -1:
                    self.buffer = self.buffer[-(len(self.CLOSE) - 1):]  # keep a possible partial closing tag
                    break
                self.buffer = self.buffer[end + len(self.CLOSE):]
                self.inside = False
                continue
            start = self.buffer.find(self.OPEN)
            if start != -1:
                out += self.buffer[:start]
                self.buffer = self.buffer[start + len(self.OPEN):]
                self.inside = True
                continue
            keep = 0  # hold back a trailing partial "<think>"
            for n in range(min(len(self.OPEN) - 1, len(self.buffer)), 0, -1):
                if self.OPEN.startswith(self.buffer[-n:]):
                    keep = n
                    break
            out += self.buffer[: len(self.buffer) - keep]
            self.buffer = self.buffer[len(self.buffer) - keep:]
            break
        if not self.started:
            out = out.lstrip()
            self.started = bool(out)
        return out

    def flush(self) -> str:
        rest = "" if self.inside else self.buffer
        self.buffer = ""
        return rest.rstrip() if rest.strip() else ""


def _wire_messages(messages: Messages) -> List[Dict[str, Any]]:
    # Neutral messages -> OpenAI wire format (tool-call arguments are JSON strings).
    wire: List[Dict[str, Any]] = []
    for m in messages:
        if m["role"] == "assistant" and m.get("tool_calls"):
            wire.append({
                "role": "assistant",
                "content": m.get("content") or None,
                "tool_calls": [
                    {"id": c["id"], "type": "function",
                     "function": {"name": c["name"], "arguments": json.dumps(c["arguments"])}}
                    for c in m["tool_calls"]
                ],
            })
        elif m["role"] == "tool":
            wire.append({"role": "tool", "tool_call_id": m["tool_call_id"], "content": m["content"]})
        else:
            wire.append({"role": m["role"], "content": m["content"]})
    return wire


def _payload(messages: Messages, tools: Optional[List[ToolSpec]], json_schema: Optional[Dict[str, Any]],
             max_tokens: Optional[int]) -> Dict[str, Any]:
    payload: Dict[str, Any] = {"model": settings.LLM_MODEL, "messages": _wire_messages(messages)}
    if tools:
        payload["tools"] = [
            {"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.parameters}}
            for t in tools
        ]
    if json_schema:
        payload["response_format"] = {"type": "json_schema", "json_schema": {"name": "result", "schema": json_schema}}
    if max_tokens:
        payload["max_tokens"] = max_tokens
    return payload


def _request_parts() -> tuple[str, Dict[str, str]]:
    api_key = settings.LLM_API_KEY.get_secret_value()
    if not api_key or not settings.LLM_MODEL:
        raise ProviderError("Cloud AI provider is not configured (set LLM_API_KEY and LLM_MODEL).")
    return settings.LLM_BASE_URL.rstrip("/") + "/chat/completions", {"Authorization": f"Bearer {api_key}"}  # never logged


def _check_status(status: int, body: str) -> None:
    # Map HTTP failures to user-safe errors.
    if status in (401, 403):
        logger.error("Cloud LLM rejected the credentials (HTTP %s)", status)
        raise ProviderError("Cloud AI provider rejected the API key.")
    if status == 429:
        logger.warning("Cloud LLM rate limit reached (HTTP 429)")
        raise ProviderError("Cloud AI provider is rate-limiting requests. Please try again shortly.")
    if status != 200:
        logger.error("Cloud LLM error HTTP %s: %s", status, body[:300])
        raise ProviderError("Cloud AI model is currently unavailable.")


def _usage(raw: Any) -> Usage:
    # OpenAI-style usage object; anything missing stays None (unavailable, not zero).
    if not isinstance(raw, dict):
        return Usage()
    return Usage(raw.get("prompt_tokens"), raw.get("completion_tokens"), raw.get("total_tokens"))


def _tool_call(call_id: Optional[str], index: int, name: str, raw_arguments: str) -> ToolCall:
    try:
        arguments = json.loads(raw_arguments) if raw_arguments.strip() else {}
    except ValueError:
        arguments = None
    if not isinstance(arguments, dict):
        arguments = None
    return ToolCall(id=call_id or f"call_{index}", name=name, arguments=arguments, raw_arguments=raw_arguments)


async def generate(
    messages: Messages,
    *,
    tools: Optional[List[ToolSpec]] = None,
    json_schema: Optional[Dict[str, Any]] = None,
    max_tokens: Optional[int] = None,
) -> LLMResult:
    url, headers = _request_parts()
    payload = _payload(messages, tools, json_schema, max_tokens)
    try:
        async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECONDS, transport=_transport) as client:
            response = await client.post(url, headers=headers, json=payload)
    except httpx.HTTPError as exc:
        logger.error("Cloud LLM request failed: %s", type(exc).__name__)
        raise ProviderError("Cloud AI model is currently unavailable.") from exc
    _check_status(response.status_code, response.text)

    try:
        body = response.json()
        choice = body["choices"][0]
        message = choice["message"]
        text = _strip_reasoning(message.get("content") or "")
        calls = [
            _tool_call(c.get("id"), i, c["function"]["name"], c["function"].get("arguments") or "")
            for i, c in enumerate(message.get("tool_calls") or [])
        ]
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
        logger.error("Unexpected cloud LLM response shape")
        raise ProviderError("Cloud AI model returned an unreadable response.") from exc
    return LLMResult(
        text=text,
        tool_calls=calls,
        usage=_usage(body.get("usage") or (body.get("x_groq") or {}).get("usage")),
        model=settings.LLM_MODEL,
        finish_reason=choice.get("finish_reason"),
    )


async def chat(messages: Messages) -> str:
    return (await generate(messages)).text


async def stream(
    messages: Messages,
    *,
    tools: Optional[List[ToolSpec]] = None,
    max_tokens: Optional[int] = None,
) -> AsyncIterator[StreamEvent]:
    url, headers = _request_parts()
    payload = _payload(messages, tools, None, max_tokens)
    payload["stream"] = True
    payload["stream_options"] = {"include_usage": True}

    think = _ThinkFilter()
    pieces: List[str] = []
    partial_calls: Dict[int, Dict[str, str]] = {}
    usage = Usage()
    finish: Optional[str] = None
    finished = False  # saw [DONE] or a finish_reason: the provider ended the stream on purpose

    try:
        async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECONDS, transport=_transport) as client:
            async with client.stream("POST", url, headers=headers, json=payload) as response:
                if response.status_code != 200:
                    body = (await response.aread()).decode("utf-8", "replace")
                    _check_status(response.status_code, body)
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        finished = True
                        break
                    try:
                        chunk = json.loads(data)
                    except ValueError:
                        continue
                    if chunk.get("usage") or (chunk.get("x_groq") or {}).get("usage"):
                        usage = _usage(chunk.get("usage") or chunk["x_groq"]["usage"])
                    for choice in chunk.get("choices") or []:
                        delta = choice.get("delta") or {}
                        text = think.feed(delta.get("content") or "")
                        if text:
                            pieces.append(text)
                            yield StreamEvent("delta", text=text)
                        for c in delta.get("tool_calls") or []:
                            slot = partial_calls.setdefault(c.get("index", 0), {"id": "", "name": "", "arguments": ""})
                            slot["id"] = c.get("id") or slot["id"]
                            fn = c.get("function") or {}
                            slot["name"] += fn.get("name") or ""
                            slot["arguments"] += fn.get("arguments") or ""
                        if choice.get("finish_reason"):
                            finish = choice["finish_reason"]
                            finished = True
    except httpx.HTTPError as exc:
        logger.error("Cloud LLM stream failed: %s", type(exc).__name__)
        raise ProviderError("Cloud AI stream was interrupted.") from exc

    if not finished:
        logger.error("Cloud LLM stream ended without a finish marker")
        raise ProviderError("Cloud AI stream was interrupted.")
    tail = think.flush()
    if tail:
        pieces.append(tail)
        yield StreamEvent("delta", text=tail)
    calls = [_tool_call(s["id"], i, s["name"], s["arguments"]) for i, s in sorted(partial_calls.items())]
    yield StreamEvent("final", result=LLMResult(
        text="".join(pieces), tool_calls=calls, usage=usage, model=settings.LLM_MODEL, finish_reason=finish
    ))
