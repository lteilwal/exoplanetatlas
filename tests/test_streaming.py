# Service pipeline and HTTP streaming: event order, errors, cancellation, relevance filter, tool round, usage records.
import asyncio
import json
from contextlib import aclosing, asynccontextmanager

import pytest
from fastapi.testclient import TestClient

from src.ai import providers, service
from src.ai.providers import LLMResult, ProviderError, StreamEvent, ToolCall, Usage
from src.config import settings

PLANET = {"found": True, "name": "TRAPPIST-1 e", "orbital_period_days": 6.1, "star": {"name": "TRAPPIST-1"}}
USAGE = Usage(100, 20, 120)


def run(coro):
    return asyncio.run(coro)


class Session:
    def __init__(self, planet=PLANET):
        self.planet, self.calls = planet, []

    async def call(self, name, args):
        self.calls.append((name, args))
        if name == "get_planet":
            if isinstance(self.planet, Exception):
                raise self.planet
            return self.planet
        return {"tool": name, "args": args}

    async def list_tools(self):
        return [{"name": "compare_planets", "description": "Compare", "input_schema": {
            "type": "object", "properties": {"planet_names": {"type": "array", "items": {"type": "string"}}},
            "required": ["planet_names"]}}]


class Fake:
    # Replaces the MCP session and the provider calls; records everything the service does.
    def __init__(self, monkeypatch, *, planet=PLANET, deltas=("The period ", "is 6.1 days."), fail_after=None,
                 generate=None, usage=USAGE):
        self.session = Session(planet)
        self.generate_calls, self.stream_calls = [], []
        self.deltas, self.fail_after, self.usage = deltas, fail_after, usage
        self.generate_results = list(generate or [])
        fake = self

        @asynccontextmanager
        async def open_session():
            yield fake.session

        async def fake_generate(messages, provider=None, **kwargs):
            fake.generate_calls.append((messages, kwargs))
            item = fake.generate_results.pop(0) if fake.generate_results else LLMResult(text="".join(fake.deltas), usage=fake.usage, model="m", latency_ms=5.0)
            if isinstance(item, Exception):
                raise item
            return item

        async def fake_stream(messages, provider=None, **kwargs):
            fake.stream_calls.append((messages, kwargs))
            for i, text in enumerate(fake.deltas):
                if fake.fail_after is not None and i == fake.fail_after:
                    raise ProviderError("Cloud AI stream was interrupted.")
                yield StreamEvent("delta", text=text)
            yield StreamEvent("final", result=LLMResult(text="".join(fake.deltas), usage=fake.usage, model="m", latency_ms=9.0, ttft_ms=3.0))

        monkeypatch.setattr(service, "open_session", open_session)
        monkeypatch.setattr(service.providers, "generate", fake_generate)
        monkeypatch.setattr(service.providers, "stream", fake_stream)


@pytest.fixture
def usage_log(monkeypatch, tmp_path):
    path = tmp_path / "usage.jsonl"
    monkeypatch.setattr(settings, "LLM_USAGE_LOG_FILE", str(path))

    def records():
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []

    return records


@pytest.fixture(autouse=True)
def cloud(monkeypatch):
    from pydantic import SecretStr

    for key, value in dict(LLM_PROVIDER="cloud", LLM_API_KEY=SecretStr("k"), LLM_MODEL="cloud-model").items():
        monkeypatch.setattr(settings, key, value)


async def events_of(message="What is the period?", provider="cloud"):
    return [e async for e in service.stream_planet_answer(message, "TRAPPIST-1 e", provider)]


def names(events):
    return [e["event"] for e in events]


# ---- stream order and content
def test_stream_is_start_deltas_done(monkeypatch, usage_log):
    Fake(monkeypatch)
    events = run(events_of())
    assert names(events) == ["start", "delta", "delta", "done"]
    assert events[0]["data"]["provider"] == "cloud" and events[0]["data"]["model"] == "cloud-model"
    done = events[-1]["data"]
    assert done["response"] == "The period is 6.1 days." and done["kind"] == "answer" and done["filtered"] is False
    assert done["usage"]["input_tokens"] == 100 and done["ttft_ms"] == 3.0 and done["latency_ms"] >= 0
    assert [(r["kind"], r["status"], r["streamed"]) for r in usage_log()] == [("answer", "ok", True)]


def test_stream_uses_the_streaming_provider_and_non_stream_uses_generate(monkeypatch):
    fake = Fake(monkeypatch)
    run(events_of())
    assert len(fake.stream_calls) == 1 and not fake.generate_calls
    run(service.answer_planet("q", "TRAPPIST-1 e", "cloud"))
    assert len(fake.generate_calls) == 1


def test_provider_failure_mid_stream_is_an_error_never_done(monkeypatch, usage_log):
    Fake(monkeypatch, fail_after=1)
    events = run(events_of())
    assert names(events) == ["start", "delta", "error"]
    assert events[-1]["data"]["partial"] is True and "interrupted" in events[-1]["data"]["message"]
    assert [(r["kind"], r["status"]) for r in usage_log()] == [("answer", "error")]


def test_failure_before_any_text_is_a_non_partial_error(monkeypatch):
    Fake(monkeypatch, fail_after=0)
    events = run(events_of())
    assert names(events) == ["start", "error"] and events[-1]["data"]["partial"] is False


def test_unexpected_errors_get_a_safe_message(monkeypatch):
    fake = Fake(monkeypatch)

    async def boom(*a, **k):
        raise RuntimeError("secret detail")
        yield  # pragma: no cover

    monkeypatch.setattr(service.providers, "stream", boom)
    events = run(events_of())
    assert names(events)[-1] == "error" and "secret" not in json.dumps(events)


def test_stream_that_ends_without_a_final_event_is_not_complete(monkeypatch, usage_log):
    Fake(monkeypatch)

    async def no_final(messages, provider=None, **kwargs):
        yield StreamEvent("delta", text="partial")

    monkeypatch.setattr(service.providers, "stream", no_final)
    events = run(events_of())
    assert names(events) == ["start", "delta", "error"]
    assert usage_log()[0]["status"] == "interrupted"


def test_cancelling_a_stream_records_it_and_closes_the_provider(monkeypatch, usage_log):
    Fake(monkeypatch)
    closed = []

    async def endless(messages, provider=None, **kwargs):
        try:
            yield StreamEvent("delta", text="a")
            await asyncio.sleep(60)
        finally:
            closed.append(True)

    monkeypatch.setattr(service.providers, "stream", endless)

    async def go():
        async with aclosing(service.stream_planet_answer("q", "TRAPPIST-1 e", "cloud")) as gen:
            async for event in gen:
                if event["event"] == "delta":
                    break  # the client goes away after the first text

    run(go())
    assert closed == [True]
    assert [(r["kind"], r["status"]) for r in usage_log()] == [("answer", "cancelled")]


def test_empty_answer_still_shows_text(monkeypatch):
    Fake(monkeypatch, deltas=())
    events = run(events_of())
    assert names(events) == ["start", "delta", "done"] and events[-1]["data"]["response"] == "No answer generated."


# ---- text outcomes that never reach the model
@pytest.mark.parametrize("planet, text, kind", [
    ({"found": False}, "Exoplanet 'TRAPPIST-1 e' was not found in the database.", "not_found"),
    (RuntimeError("down"), "Failed to query the database via MCP service.", "data_error"),
])
def test_data_outcomes_are_answers_without_a_model_call(monkeypatch, planet, text, kind):
    fake = Fake(monkeypatch, planet=planet)
    events = run(events_of())
    assert names(events) == ["start", "delta", "done"] and events[-1]["data"]["kind"] == kind
    assert events[-1]["data"]["response"] == text and not fake.stream_calls and not fake.generate_calls


# ---- relevance filter (structured output)
def relevance(relevant, reason="r"):
    return LLMResult(text=json.dumps({"relevant": relevant, "reason": reason}), usage=Usage(30, 10, 40), model="m", latency_ms=2.0)


def test_unrelated_question_gets_the_fixed_reply_and_no_answer_call(monkeypatch, usage_log):
    monkeypatch.setattr(settings, "AI_RELEVANCE_CHECK", True)
    fake = Fake(monkeypatch, generate=[relevance(False)])
    events = run(events_of("What is a good pasta recipe?"))
    assert names(events) == ["start", "delta", "done"]
    assert events[-1]["data"]["response"] == service.REFUSAL and events[-1]["data"]["filtered"] is True
    assert not fake.stream_calls and len(fake.generate_calls) == 1
    assert fake.generate_calls[0][1]["json_schema"]["properties"].keys() >= {"relevant", "reason"}
    assert [(r["kind"], r["status"]) for r in usage_log()] == [("relevance", "ok")]
    assert events[-1]["data"]["usage"]["input_tokens"] == 30  # the classifier call is accounted for


def test_related_question_is_answered_and_both_calls_are_tracked(monkeypatch, usage_log):
    monkeypatch.setattr(settings, "AI_RELEVANCE_CHECK", True)
    fake = Fake(monkeypatch, generate=[relevance(True)])
    events = run(events_of())
    assert names(events)[-1] == "done" and len(fake.stream_calls) == 1
    assert [r["kind"] for r in usage_log()] == ["relevance", "answer"]
    assert events[-1]["data"]["usage"]["input_tokens"] == 130  # 30 (classifier) + 100 (answer)


@pytest.mark.parametrize("verdict", [
    ProviderError("down"),
    RuntimeError("boom"),
    LLMResult(text="not json at all", model="m"),
    LLMResult(text='{"relevant": "maybe"}', model="m"),
    LLMResult(text="", model="m"),
])
def test_classifier_problems_fail_open(monkeypatch, verdict):
    monkeypatch.setattr(settings, "AI_RELEVANCE_CHECK", True)
    fake = Fake(monkeypatch, generate=[verdict])
    events = run(events_of())
    assert names(events)[-1] == "done" and events[-1]["data"]["filtered"] is False and len(fake.stream_calls) == 1


def test_classifier_json_wrapped_in_text_is_accepted(monkeypatch):
    monkeypatch.setattr(settings, "AI_RELEVANCE_CHECK", True)
    wrapped = LLMResult(text='Sure! {"relevant": false, "reason": "cooking"} done', model="m")
    Fake(monkeypatch, generate=[wrapped])
    assert run(events_of())[-1]["data"]["filtered"] is True


def test_relevance_check_can_be_disabled(monkeypatch):
    fake = Fake(monkeypatch)  # AI_RELEVANCE_CHECK is off by default in tests
    run(events_of())
    assert not fake.generate_calls


# ---- optional single tool round
def tool_result(*calls, text=""):
    return LLMResult(text=text, tool_calls=list(calls), usage=Usage(50, 5, 55), model="m", latency_ms=1.0)


def test_tools_are_off_by_default(monkeypatch):
    fake = Fake(monkeypatch)
    run(events_of())
    assert not fake.generate_calls and "tools" not in fake.stream_calls[0][1]


def test_valid_tool_call_runs_once_through_mcp_and_answer_is_generated_without_tools(monkeypatch, usage_log):
    monkeypatch.setattr(settings, "AI_TOOLS_ENABLED", True)
    call = ToolCall("c1", "compare_planets", {"planet_names": ["A", "B"]})
    fake = Fake(monkeypatch, generate=[tool_result(call)])
    events = run(events_of("Compare it with Kepler-22 b."))
    assert fake.session.calls[-1] == ("compare_planets", {"planet_names": ["A", "B"]})
    assert sum(1 for c in fake.session.calls if c[0] == "compare_planets") == 1
    assert [s.name for s in fake.generate_calls[0][1]["tools"]] == ["compare_planets"]  # tool-selection call offers tools
    messages, kwargs = fake.stream_calls[0]  # the answer call: sees the tool result, offers no tools
    assert "tools" not in kwargs and messages[-2]["tool_calls"][0]["name"] == "compare_planets" and messages[-1]["role"] == "tool"
    assert names(events)[-1] == "done"
    assert [r["kind"] for r in usage_log()] == ["tool_select", "answer"]


def test_invalid_tool_call_is_never_executed(monkeypatch):
    monkeypatch.setattr(settings, "AI_TOOLS_ENABLED", True)
    bad = [ToolCall("a", "drop_tables", {}), ToolCall("b", "compare_planets", {"planet_names": "x"}), ToolCall("c", "compare_planets", None)]
    fake = Fake(monkeypatch, generate=[tool_result(*bad)])
    events = run(events_of())
    assert [c[0] for c in fake.session.calls] == ["get_planet"]  # nothing but the planet fetch
    assert names(events)[-1] == "done"


def test_model_answering_directly_is_used_without_a_second_call(monkeypatch):
    monkeypatch.setattr(settings, "AI_TOOLS_ENABLED", True)
    fake = Fake(monkeypatch, generate=[tool_result(text="Direct answer.")])
    events = run(events_of())
    assert events[-1]["data"]["response"] == "Direct answer." and not fake.stream_calls


def test_tool_round_problems_do_not_block_the_answer(monkeypatch):
    monkeypatch.setattr(settings, "AI_TOOLS_ENABLED", True)
    fake = Fake(monkeypatch, generate=[ProviderError("down")])
    events = run(events_of())
    assert names(events)[-1] == "done" and len(fake.stream_calls) == 1


# ---- HTTP: SSE endpoint and non-streaming compatibility
def sse(response):
    out, event = [], None
    for line in response.iter_lines():
        if line.startswith("event:"):
            event = line[6:].strip()
        elif line.startswith("data:"):
            out.append((event, json.loads(line[5:])))
    return out


@pytest.fixture
def client():
    from src.main import app

    return TestClient(app)


def test_sse_endpoint_streams_events(client, monkeypatch):
    Fake(monkeypatch)
    with client.stream("POST", "/api/v1/ai/chat/stream", json={"message": "What is the period?", "planet_name": "TRAPPIST-1 e", "provider": "cloud"}) as r:
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
        assert r.headers["cache-control"] == "no-cache"
        events = sse(r)
    assert [e for e, _ in events] == ["start", "delta", "delta", "done"]
    assert events[-1][1]["response"] == "The period is 6.1 days." and events[0][1]["provider"] == "cloud"


def test_sse_error_event_has_no_done(client, monkeypatch):
    Fake(monkeypatch, fail_after=1)
    with client.stream("POST", "/api/v1/ai/chat/stream", json={"message": "hello there", "planet_name": "TRAPPIST-1 e"}) as r:
        events = sse(r)
    assert [e for e, _ in events] == ["start", "delta", "error"]


def test_sse_validates_the_request_like_the_json_endpoint(client):
    assert client.post("/api/v1/ai/chat/stream", json={"message": "x", "planet_name": "a"}).status_code == 422
    assert client.post("/api/v1/ai/chat/stream", json={"message": "hello", "planet_name": "a", "provider": "bogus"}).status_code == 422


def test_non_streaming_endpoint_returns_usage_and_latency(client, monkeypatch):
    Fake(monkeypatch)
    body = client.post("/api/v1/ai/chat", json={"message": "What is the period?", "planet_name": "TRAPPIST-1 e", "provider": "cloud"}).json()
    assert body["response"] == "The period is 6.1 days." and body["provider"] == "cloud" and body["model"] == "cloud-model"
    assert body["usage"]["total_tokens"] == 120 and body["latency_ms"] >= 0


def test_non_streaming_provider_failure_stays_http_200_text(client, monkeypatch):
    Fake(monkeypatch, generate=[ProviderError("Cloud AI model is currently unavailable.")])
    r = client.post("/api/v1/ai/chat", json={"message": "What is the period?", "planet_name": "TRAPPIST-1 e"})
    assert r.status_code == 200 and r.json()["response"] == "Cloud AI model is currently unavailable."
    assert r.json()["usage"] is None
