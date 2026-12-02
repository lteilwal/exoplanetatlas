# AI orchestration: planet record via MCP -> relevance check -> grounded prompt -> LLM provider.
# One event pipeline serves both the streaming and the non-streaming endpoint. Failures become text or `error`
# events (never exceptions); every model call is recorded in the usage log.
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import uuid
from contextlib import AsyncExitStack, aclosing
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, ValidationError

from src.ai import providers, tools, usage
from src.ai.mcp.client import MCPToolError, open_session
from src.config import settings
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

TOOL_HINT = (
    "\nOnly if the record cannot answer the question (for example it needs another planet, star or system), "
    "you may call one of the provided tools; otherwise answer directly."
)

RELEVANCE_RULES = (
    "You screen questions for an exoplanet and astronomy assistant. Decide whether the question is about "
    "exoplanets, the planet in view, its host star, its planetary system, how it was discovered, or astronomy and "
    "astrophysics in general (including units and measurements used there). Anything else (cooking, programming, "
    "politics, personal advice, small talk, ...) is not relevant.\n"
    'Respond with JSON only: {"relevant": true or false, "reason": "<a few words>"}'
)

REFUSAL = (
    "I can only answer questions about exoplanets and astronomy. "
    "Ask me about this planet, its host star, its system, or how it was discovered."
)


class Relevance(BaseModel):
    model_config = ConfigDict(extra="forbid")
    relevant: bool
    reason: str


@dataclass
class AnswerResult:
    text: str
    provider: Optional[str] = None
    model: Optional[str] = None
    usage: Optional[Dict[str, Any]] = None
    latency_ms: Optional[float] = None
    kind: str = "answer"


@dataclass
class _Ctx:
    # Per-request bookkeeping: which provider answers and the usage records of its model calls.
    request_id: str
    provider: Optional[str]  # as requested ("local"/"cloud"/None = server default)
    name: str  # resolved provider name ("ollama"/"cloud")
    model: str
    records: List[Dict[str, Any]] = field(default_factory=list)

    def record(self, kind: str, status: str, **kw: Any) -> Dict[str, Any]:
        rec = usage.record_call(request_id=self.request_id, kind=kind, provider=self.name, model=self.model,
                                status=status, **kw)
        self.records.append(rec)
        return rec


@dataclass
class _Prepared:
    messages: Optional[List[Dict[str, Any]]] = None
    early_text: Optional[str] = None  # a complete reply that needs no answer call
    early_kind: str = "answer"  # answer | data_error | not_found | filtered
    direct: Optional[providers.LLMResult] = None  # the model answered instead of calling a tool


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


def _public_id(provider: Optional[str]) -> Optional[str]:
    return provider or providers.list_providers()["default"]


def _parse_relevance(text: str) -> Optional[Relevance]:
    # Validated classifier output, or None if the model did not return usable JSON.
    candidates = [text.strip()]
    found = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if found:
        candidates.append(found.group(0))
    for candidate in candidates:
        try:
            return Relevance.model_validate_json(candidate)
        except (ValidationError, ValueError):
            continue
    return None


async def _generate(ctx: _Ctx, kind: str, messages: List[Dict[str, Any]], **kw: Any) -> providers.LLMResult:
    # One non-streaming model call, recorded in the usage log whatever the outcome.
    start = time.perf_counter()
    try:
        result = await providers.generate(messages, ctx.provider, **kw)
    except asyncio.CancelledError:
        ctx.record(kind, "cancelled", latency_ms=(time.perf_counter() - start) * 1000.0)
        raise
    except Exception as exc:
        ctx.record(kind, "error", latency_ms=(time.perf_counter() - start) * 1000.0, error_type=type(exc).__name__)
        raise
    ctx.record(kind, "ok", result=result, latency_ms=result.latency_ms)
    return result


async def _is_relevant(ctx: _Ctx, message: str, planet_name: str) -> bool:
    # Fail-open: if the classifier errors or returns unusable JSON, the question is answered normally.
    messages = [
        {"role": "system", "content": RELEVANCE_RULES},
        {"role": "user", "content": f"Planet in view: {planet_name}\nQuestion: {message.strip()}"},
    ]
    try:
        result = await _generate(ctx, "relevance", messages, json_schema=Relevance.model_json_schema())
    except Exception as exc:
        logger.warning("Relevance check failed (%s); answering anyway", type(exc).__name__)
        return True
    verdict = _parse_relevance(result.text)
    if verdict is None:
        logger.warning("Relevance check returned unusable output; answering anyway")
        return True
    return verdict.relevant


async def _prepare(ctx: _Ctx, message: str, planet_name: str) -> _Prepared:
    async with AsyncExitStack() as stack:
        # 1. Fetch the planet record through the MCP server
        try:
            session = await stack.enter_async_context(open_session())
            planet = await session.call("get_planet", {"name": planet_name})
        except MCPToolError:
            logger.warning("MCP get_planet returned an error for %s", planet_name)
            return _Prepared(early_text=f"Archival record for exoplanet '{planet_name}' could not be retrieved.",
                             early_kind="data_error")
        except Exception as exc:
            logger.error("Error communicating with MCP server: %s", exc)
            return _Prepared(early_text="Failed to query the database via MCP service.", early_kind="data_error")

        if not planet.get("found", True):
            return _Prepared(early_text=f"Exoplanet '{planet_name}' was not found in the database.",
                             early_kind="not_found")

        # 2. Questions unrelated to exoplanets/astronomy get a fixed reply (no answer call)
        if settings.AI_RELEVANCE_CHECK and not await _is_relevant(ctx, message, planet_name):
            return _Prepared(early_text=REFUSAL, early_kind="filtered")

        # 3. Grounded prompt with only this planet's data
        system_prompt = (
            f"{AI_SCIENCE_RULES}\n\n"
            f"Relevant field definitions:\n{_definitions(planet)}\n\n"
            f"{ANSWER_RULES}" + (TOOL_HINT if settings.AI_TOOLS_ENABLED else "")
        )
        user_content = (
            f"Verified Archive Data for {planet_name}:\n"
            f"{json.dumps(planet, indent=2)}\n\n"
            f"Question: {message.strip()}"
        )
        prepared = _Prepared(messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ])

        # 4. Optional single tool round: validated MCP tool calls, then the answer is generated without tools
        if settings.AI_TOOLS_ENABLED:
            try:
                specs = await tools.load_specs(session)
                result = await _generate(ctx, "tool_select", prepared.messages, tools=specs)
                if result.tool_calls:
                    outcomes = await tools.run_round(session, result.tool_calls, specs)
                    prepared.messages = prepared.messages + tools.to_messages(outcomes)
                else:
                    prepared.direct = result  # answered without tools; use it instead of asking again
            except Exception as exc:
                logger.warning("Tool round skipped (%s)", type(exc).__name__)
        return prepared


def _event(name: str, **data: Any) -> Dict[str, Any]:
    return {"event": name, "data": data}


async def _events(message: str, planet_name: str, provider: Optional[str], streaming: bool) -> AsyncIterator[Dict[str, Any]]:
    # start -> delta* -> done, or start? -> error. `done` is only sent for a normally completed answer.
    began = time.perf_counter()
    info = providers.describe(provider)
    ctx = _Ctx(uuid.uuid4().hex[:12], provider, info["provider"], info["model"])
    who = {"request_id": ctx.request_id, "provider": _public_id(provider), "model": info["model"] or None}

    def done(text: str, kind: str, ttft_ms: Optional[float] = None) -> Dict[str, Any]:
        return _event("done", response=text, kind=kind, filtered=kind == "filtered", ttft_ms=ttft_ms,
                      usage=usage.combine(ctx.records), latency_ms=round((time.perf_counter() - began) * 1000.0, 1), **who)

    prep = await _prepare(ctx, message, planet_name)
    if prep.early_text is not None:
        yield _event("start", **who)
        yield _event("delta", text=prep.early_text)
        yield done(prep.early_text, prep.early_kind)
        return
    if prep.direct is not None:
        text = prep.direct.text or "No answer generated."
        yield _event("start", **who)
        yield _event("delta", text=text)
        yield done(text, "answer")
        return

    yield _event("start", **who)
    emitted = False
    final: Optional[providers.LLMResult] = None
    error: Optional[str] = None
    status, error_type = "interrupted", None
    answer_began = time.perf_counter()
    try:
        if streaming:
            async with aclosing(providers.stream(prep.messages, provider)) as events:
                async for ev in events:
                    if ev.kind == "delta":
                        emitted = True
                        yield _event("delta", text=ev.text)
                    elif ev.result is not None:
                        final = ev.result
        else:
            final = await providers.generate(prep.messages, provider)
        status = "ok" if final is not None else "interrupted"
    except providers.ProviderError as exc:
        status, error, error_type = "error", str(exc), "ProviderError"
    except (asyncio.CancelledError, GeneratorExit):
        status = "cancelled"
        raise
    except Exception as exc:
        logger.error("Unexpected LLM error: %s", exc)
        status, error, error_type = "error", "AI model is currently unavailable.", type(exc).__name__
    finally:
        ctx.record("answer", status, result=final, streamed=streaming, error_type=error_type,
                   latency_ms=(final.latency_ms if final and final.latency_ms else (time.perf_counter() - answer_began) * 1000.0))

    if error is not None or final is None:
        yield _event("error", message=error or "AI response was interrupted.", partial=emitted, **who)
        return
    text = final.text or "No answer generated."
    if not emitted:
        yield _event("delta", text=text)
    yield done(text, "answer", ttft_ms=final.ttft_ms)


def stream_planet_answer(message: str, planet_name: str, provider: Optional[str] = None) -> AsyncIterator[Dict[str, Any]]:
    # Events for the SSE endpoint: {"event": "start"|"delta"|"done"|"error", "data": {...}}
    return _events(message, planet_name, provider, streaming=True)


async def answer_planet(message: str, planet_name: str, provider: Optional[str] = None) -> AnswerResult:
    # Complete answer for the non-streaming endpoint; failures come back as the answer text.
    result = AnswerResult(text="")
    async for ev in _events(message, planet_name, provider, streaming=False):
        data = ev["data"]
        if ev["event"] == "start":
            result.provider, result.model = data["provider"], data["model"]
        elif ev["event"] == "done":
            result = AnswerResult(data["response"], data["provider"], data["model"], data["usage"],
                                  data["latency_ms"], data["kind"])
        elif ev["event"] == "error":
            result.text = data["message"]
            result.kind = "error"
    return result
