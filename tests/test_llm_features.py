# Provider-level function calling, structured output, usage and streaming. Fakes only: no network, no real model.
import asyncio
import json

import httpx
import pytest
from pydantic import SecretStr

from src.ai import providers
from src.ai.providers import (
    LLMResult, ProviderError, StreamEvent, ToolSpec, Usage, ollama, openai_compatible,
)
from src.ai.providers.openai_compatible import _ThinkFilter
from src.config import settings

SPEC = ToolSpec("get_planet", "Get a planet", {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]})
MESSAGES = [{"role": "user", "content": "hi"}]


def run(coro):
    return asyncio.run(coro)


async def collect(agen):
    return [event async for event in agen]


@pytest.fixture
def cloud(monkeypatch):
    for key, value in dict(LLM_PROVIDER="cloud", LLM_API_KEY=SecretStr("k"), LLM_MODEL="cloud-model",
                           LLM_BASE_URL="https://llm.example/v1", OLLAMA_MODEL="qwen3:8b", OLLAMA_HOST="").items():
        monkeypatch.setattr(settings, key, value)


def _transport(monkeypatch, handler):
    monkeypatch.setattr(openai_compatible, "_transport", httpx.MockTransport(handler))


def _sse(chunks, done=True):
    body = "".join("data: " + json.dumps(c) + "\n\n" for c in chunks)
    return (body + ("data: [DONE]\n\n" if done else "")).encode()


# ---- cloud: non-streaming
def test_cloud_generate_reports_usage_and_finish_reason(cloud, monkeypatch):
    _transport(monkeypatch, lambda r: httpx.Response(200, json={
        "choices": [{"message": {"content": "<think>x</think> ok"}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 3, "total_tokens": 13}}))
    result = run(providers.generate(MESSAGES, "cloud"))
    assert (result.text, result.finish_reason, result.model) == ("ok", "stop", "cloud-model")
    assert result.usage == Usage(10, 3, 13) and result.latency_ms is not None


def test_cloud_missing_usage_is_unavailable_not_zero(cloud, monkeypatch):
    _transport(monkeypatch, lambda r: httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]}))
    usage = run(providers.generate(MESSAGES, "cloud")).usage
    assert usage == Usage(None, None, None) and not usage.available


def test_cloud_zero_usage_stays_zero(cloud, monkeypatch):
    _transport(monkeypatch, lambda r: httpx.Response(200, json={
        "choices": [{"message": {"content": "ok"}}], "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}))
    assert run(providers.generate(MESSAGES, "cloud")).usage == Usage(0, 0, 0)


def test_cloud_sends_tools_schema_and_token_cap(cloud, monkeypatch):
    seen = {}

    def handler(request):
        seen.update(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    _transport(monkeypatch, handler)
    schema = {"type": "object", "properties": {"relevant": {"type": "boolean"}}}
    run(providers.generate(MESSAGES, "cloud", tools=[SPEC], json_schema=schema, max_tokens=50))
    assert seen["tools"] == [{"type": "function", "function": {"name": "get_planet", "description": "Get a planet", "parameters": SPEC.parameters}}]
    assert seen["response_format"]["json_schema"]["schema"] == schema and seen["max_tokens"] == 50
    assert "stream" not in seen


def test_cloud_plain_payload_is_unchanged(cloud, monkeypatch):
    seen = {}
    _transport(monkeypatch, lambda r: (seen.update(json.loads(r.content)), httpx.Response(200, json={"choices": [{"message": {"content": "x"}}]}))[1])
    run(providers.generate(MESSAGES, "cloud"))
    assert seen == {"model": "cloud-model", "messages": MESSAGES}


def test_cloud_tool_calls_are_normalised(cloud, monkeypatch):
    _transport(monkeypatch, lambda r: httpx.Response(200, json={"choices": [{"message": {"content": None, "tool_calls": [
        {"id": "c1", "function": {"name": "get_planet", "arguments": "{\"name\": \"X\"}"}},
        {"function": {"name": "get_planet", "arguments": "not json"}},
        {"function": {"name": "get_planet", "arguments": "[1]"}},
    ]}, "finish_reason": "tool_calls"}]}))
    calls = run(providers.generate(MESSAGES, "cloud", tools=[SPEC])).tool_calls
    assert (calls[0].id, calls[0].name, calls[0].arguments) == ("c1", "get_planet", {"name": "X"})
    assert calls[1].arguments is None and calls[1].id == "call_1"  # invalid JSON is flagged, not guessed
    assert calls[2].arguments is None  # JSON but not an object


def test_cloud_wire_format_for_tool_results(cloud, monkeypatch):
    seen = {}
    _transport(monkeypatch, lambda r: (seen.update(json.loads(r.content)), httpx.Response(200, json={"choices": [{"message": {"content": "x"}}]}))[1])
    messages = MESSAGES + [
        {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "name": "get_planet", "arguments": {"name": "X"}}]},
        {"role": "tool", "tool_call_id": "c1", "name": "get_planet", "content": "{}"},
    ]
    run(providers.generate(messages, "cloud"))
    assert seen["messages"][1]["tool_calls"][0]["function"] == {"name": "get_planet", "arguments": "{\"name\": \"X\"}"}
    assert seen["messages"][2] == {"role": "tool", "tool_call_id": "c1", "content": "{}"}


# ---- cloud: streaming
def test_cloud_stream_deltas_usage_and_ttft(cloud, monkeypatch):
    seen = {}
    chunks = [
        {"choices": [{"delta": {"content": "<thi"}}]},
        {"choices": [{"delta": {"content": "nk>secret</think>\n\nHel"}}]},
        {"choices": [{"delta": {"content": "lo"}, "finish_reason": "stop"}]},
        {"choices": [], "usage": {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7}},
    ]

    def handler(request):
        seen.update(json.loads(request.content))
        return httpx.Response(200, content=_sse(chunks))

    _transport(monkeypatch, handler)
    events = run(collect(providers.stream(MESSAGES, "cloud")))
    assert seen["stream"] is True and seen["stream_options"] == {"include_usage": True}
    assert [e.text for e in events if e.kind == "delta"] == ["Hel", "lo"]  # reasoning never reaches the client
    final = events[-1].result
    assert events[-1].kind == "final" and final.text == "Hello" and final.usage == Usage(5, 2, 7)
    assert final.finish_reason == "stop" and final.ttft_ms is not None and final.latency_ms is not None


def test_cloud_stream_without_usage_keeps_it_unavailable(cloud, monkeypatch):
    _transport(monkeypatch, lambda r: httpx.Response(200, content=_sse([{"choices": [{"delta": {"content": "a"}, "finish_reason": "stop"}]}])))
    final = run(collect(providers.stream(MESSAGES, "cloud")))[-1].result
    assert final.usage == Usage(None, None, None)


def test_cloud_stream_tool_call_fragments_are_joined(cloud, monkeypatch):
    chunks = [
        {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "c1", "function": {"name": "get_planet", "arguments": "{\"na"}}]}}]},
        {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": "me\": \"X\"}"}}]}, "finish_reason": "tool_calls"}]},
    ]
    _transport(monkeypatch, lambda r: httpx.Response(200, content=_sse(chunks)))
    calls = run(collect(providers.stream(MESSAGES, "cloud", tools=[SPEC])))[-1].result.tool_calls
    assert [(c.id, c.name, c.arguments) for c in calls] == [("c1", "get_planet", {"name": "X"})]


def test_cloud_stream_cut_off_is_an_error_not_a_completion(cloud, monkeypatch):
    chunks = [{"choices": [{"delta": {"content": "partial"}}]}]
    _transport(monkeypatch, lambda r: httpx.Response(200, content=_sse(chunks, done=False)))
    seen = []

    async def go():
        async for event in providers.stream(MESSAGES, "cloud"):
            seen.append(event)

    with pytest.raises(ProviderError, match="interrupted"):
        run(go())
    assert [e.kind for e in seen] == ["delta"]  # the partial text was delivered, but no final event


@pytest.mark.parametrize("status, message", [(401, "rejected the API key"), (429, "rate-limiting"), (500, "currently unavailable")])
def test_cloud_stream_http_errors_before_the_stream(cloud, monkeypatch, status, message):
    _transport(monkeypatch, lambda r: httpx.Response(status, text="no"))
    with pytest.raises(ProviderError, match=message):
        run(collect(providers.stream(MESSAGES, "cloud")))


def test_cloud_stream_requires_configuration(cloud, monkeypatch):
    monkeypatch.setattr(settings, "LLM_API_KEY", SecretStr(""))
    with pytest.raises(ProviderError, match="not configured"):
        run(collect(providers.stream(MESSAGES, "cloud")))


@pytest.mark.parametrize("chunks, expected", [
    (["<think>a</think>Hi"], "Hi"),
    (["<th", "ink>a</th", "ink>Hi"], "Hi"),
    (["Hi <", "b>there"], "Hi <b>there"),
    (["\n\nHi"], "Hi"),
    (["<think>unfinished"], ""),
])
def test_think_filter_handles_split_tags(chunks, expected):
    f = _ThinkFilter()
    assert "".join(f.feed(c) for c in chunks) + f.flush() == expected


# ---- local (Ollama) with a fake client
class _Msg:
    def __init__(self, content="", tool_calls=None):
        self.content, self.tool_calls = content, tool_calls


class _Call:
    def __init__(self, name, arguments):
        self.function = type("F", (), {"name": name, "arguments": arguments})()


class _Resp:
    def __init__(self, content="", done=True, tool_calls=None, prompt=None, output=None):
        self.message = _Msg(content, tool_calls)
        self.done, self.done_reason = done, "stop" if done else None
        self.prompt_eval_count, self.eval_count = prompt, output


class FakeOllama:
    calls: list = []
    responses: list = []
    fail = False

    def __init__(self, host=None):
        pass

    async def chat(self, **kwargs):
        FakeOllama.calls.append(kwargs)
        if FakeOllama.fail:
            raise ConnectionError("down")
        if kwargs.get("stream"):
            async def gen():
                for r in FakeOllama.responses:
                    yield r
            return gen()
        return FakeOllama.responses[0]


@pytest.fixture
def local(cloud, monkeypatch):
    FakeOllama.calls, FakeOllama.responses, FakeOllama.fail = [], [], False
    monkeypatch.setattr(ollama, "AsyncClient", FakeOllama)
    return FakeOllama


def test_local_generate_usage_and_unchanged_request(local):
    local.responses = [_Resp("  ok ", prompt=11, output=4)]
    result = run(providers.generate(MESSAGES, "local"))
    assert (result.text, result.usage, result.model) == ("ok", Usage(11, 4, 15), "qwen3:8b")
    call = local.calls[0]
    assert call["think"] is False and call["options"] == {"num_ctx": settings.OLLAMA_NUM_CTX} and "tools" not in call and "format" not in call


def test_local_missing_counters_are_unavailable(local):
    local.responses = [_Resp("ok")]
    assert run(providers.generate(MESSAGES, "local")).usage == Usage(None, None, None)


def test_local_tools_format_and_token_cap(local):
    local.responses = [_Resp("{}", tool_calls=[_Call("get_planet", {"name": "X"})])]
    schema = {"type": "object"}
    result = run(providers.generate(MESSAGES, "local", tools=[SPEC], json_schema=schema, max_tokens=30))
    call = local.calls[0]
    assert call["format"] == schema and call["options"]["num_predict"] == 30 and call["tools"][0]["function"]["name"] == "get_planet"
    assert [(c.id, c.name, c.arguments) for c in result.tool_calls] == [("call_0", "get_planet", {"name": "X"})]


def test_local_wire_format_for_tool_results(local):
    local.responses = [_Resp("x")]
    run(providers.generate(MESSAGES + [
        {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "name": "get_planet", "arguments": {"name": "X"}}]},
        {"role": "tool", "tool_call_id": "c1", "name": "get_planet", "content": "{}"},
    ], "local"))
    sent = local.calls[0]["messages"]
    assert sent[1]["tool_calls"] == [{"function": {"name": "get_planet", "arguments": {"name": "X"}}}]
    assert sent[2] == {"role": "tool", "tool_name": "get_planet", "content": "{}"}


def test_local_stream_deltas_and_usage(local):
    local.responses = [_Resp("Hel", done=False), _Resp("lo", done=False), _Resp("", done=True, prompt=4, output=6)]
    events = run(collect(providers.stream(MESSAGES, "local")))
    assert local.calls[0]["stream"] is True and local.calls[0]["think"] is False
    assert [e.text for e in events if e.kind == "delta"] == ["Hel", "lo"]
    final = events[-1].result
    assert final.text == "Hello" and final.usage == Usage(4, 6, 10) and final.ttft_ms is not None


def test_local_stream_without_final_chunk_is_an_error(local):
    local.responses = [_Resp("partial", done=False)]
    with pytest.raises(ProviderError, match="interrupted"):
        run(collect(providers.stream(MESSAGES, "local")))


def test_local_stream_failure_gives_the_usual_message(local):
    local.fail = True
    with pytest.raises(ProviderError, match="Local AI model"):
        run(collect(providers.stream(MESSAGES, "local")))


# ---- dispatcher
def test_max_output_tokens_setting_is_passed_down(cloud, monkeypatch):
    seen = {}
    _transport(monkeypatch, lambda r: (seen.update(json.loads(r.content)), httpx.Response(200, json={"choices": [{"message": {"content": "x"}}]}))[1])
    monkeypatch.setattr(settings, "LLM_MAX_OUTPUT_TOKENS", 77)
    run(providers.generate(MESSAGES, "cloud"))
    assert seen["max_tokens"] == 77


def test_stream_dispatcher_closes_the_provider_stream(cloud, monkeypatch):
    closed = []

    async def fake_stream(messages, *, tools=None, max_tokens=None):
        try:
            yield StreamEvent("delta", text="a")
            yield StreamEvent("final", result=LLMResult(text="a"))
        finally:
            closed.append(True)

    monkeypatch.setattr(openai_compatible, "stream", fake_stream)

    async def go():
        agen = providers.stream(MESSAGES, "cloud")
        await agen.__anext__()  # consume one delta, then stop reading
        await agen.aclose()

    run(go())
    assert closed == [True]
