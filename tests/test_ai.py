# AI orchestration and LLM providers. No test calls a real model or network.
import asyncio
import json

import httpx
import pytest

from src.ai import providers, service
from src.ai.mcp.client import MCPToolError
from src.ai.providers import ProviderError, ollama, openai_compatible
from src.config import settings

PLANET = {
    "found": True,
    "name": "TRAPPIST-1 e",
    "orbital_period_days": 6.1,
    "star": {"name": "TRAPPIST-1", "effective_temp_k": 2566.0},
    "system": {"name": "TRAPPIST-1", "distance_pc": 12.43},
    "discovery": {"discovery_method": "Transit"},
}
BACKSLASH_N = chr(92) + "n"


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def llm(monkeypatch):
    # Provider settings for tests (the developer's .env must never decide test behaviour).
    values = dict(LLM_PROVIDER="cloud", LLM_API_KEY="test-key", LLM_MODEL="test-model",
                  LLM_BASE_URL="https://llm.example/v1", OLLAMA_MODEL="qwen3:8b", OLLAMA_HOST="")
    for key, value in values.items():
        monkeypatch.setattr(settings, key, value)


# Orchestration
def test_definitions_cover_planet_and_nested_objects():
    out = service._definitions(PLANET)
    assert "orbital_period_days:" in out
    assert "star.effective_temp_k:" in out and "system.distance_pc:" in out and "discovery.discovery_method:" in out
    assert "found:" not in out  # undocumented keys are skipped


def _patch(monkeypatch, planet=PLANET, answer="It orbits every 6.1 days.", seen=None):
    async def fake_call(name, args):
        assert (name, args) == ("get_planet", {"name": "TRAPPIST-1 e"})
        if isinstance(planet, Exception):
            raise planet
        return planet

    async def fake_chat(messages):
        if seen is not None:
            seen.extend(messages)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(service, "call_tool", fake_call)
    monkeypatch.setattr(service.providers, "chat", fake_chat)


def test_answer_uses_record_and_question(monkeypatch):
    seen = []
    _patch(monkeypatch, seen=seen)
    assert run(service.answer_planet_question(" What is the period? ", "TRAPPIST-1 e")) == "It orbits every 6.1 days."
    system, user = seen
    assert system["role"] == "system" and "orbital_period_days:" in system["content"]
    assert BACKSLASH_N not in system["content"]  # definitions are real lines
    assert '"orbital_period_days": 6.1' in user["content"] and user["content"].endswith("Question: What is the period?")


@pytest.mark.parametrize("planet, expected", [
    ({"found": False}, "Exoplanet 'TRAPPIST-1 e' was not found in the database."),
    (MCPToolError("x"), "Archival record for exoplanet 'TRAPPIST-1 e' could not be retrieved."),
    (RuntimeError("boom"), "Failed to query the database via MCP service."),
])
def test_data_failures_return_text(monkeypatch, planet, expected):
    _patch(monkeypatch, planet=planet)
    assert run(service.answer_planet_question("q", "TRAPPIST-1 e")) == expected


@pytest.mark.parametrize("answer, expected", [
    (ProviderError("Local AI model (Qwen via Ollama) is currently unavailable."), "Local AI model (Qwen via Ollama) is currently unavailable."),
    (RuntimeError("boom"), "AI model is currently unavailable."),
    ("", "No answer generated."),
])
def test_model_failures_return_text(monkeypatch, answer, expected):
    _patch(monkeypatch, answer=answer)
    assert run(service.answer_planet_question("q", "TRAPPIST-1 e")) == expected


# Provider selection
def test_unknown_provider_is_reported(llm, monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "bogus")
    with pytest.raises(ProviderError, match="Unknown LLM_PROVIDER 'bogus'"):
        run(providers.chat([]))


@pytest.mark.parametrize("name, module", [("ollama", ollama), ("CLOUD", openai_compatible)])
def test_provider_is_selected_by_setting(llm, monkeypatch, name, module):
    async def fake(messages):
        return module.__name__

    monkeypatch.setattr(module, "chat", fake)
    monkeypatch.setattr(settings, "LLM_PROVIDER", name)
    assert run(providers.chat([])) == module.__name__


# Ollama (local qwen3:8b), with a fake client
class FakeOllama:
    calls = []
    fail = False
    host = None

    def __init__(self, host=None):
        FakeOllama.host = host

    async def chat(self, **kwargs):
        if FakeOllama.fail:
            raise ConnectionError("refused")
        FakeOllama.calls.append(kwargs)

        class Msg:
            content = "  local answer  "

        class Resp:
            message = Msg()

        return Resp()


@pytest.fixture
def fake_ollama(llm, monkeypatch):
    FakeOllama.calls, FakeOllama.fail = [], False
    monkeypatch.setattr(ollama, "AsyncClient", FakeOllama)
    return FakeOllama


def test_ollama_uses_qwen3_without_thinking(fake_ollama):
    assert run(ollama.chat([{"role": "user", "content": "hi"}])) == "local answer"
    call = fake_ollama.calls[0]
    assert call["model"] == "qwen3:8b" and call["think"] is False and call["options"] == {"num_ctx": 8192}
    assert call["messages"] == [{"role": "user", "content": "hi"}]
    assert fake_ollama.host is None  # default localhost


def test_ollama_host_and_model_come_from_settings(fake_ollama, monkeypatch):
    monkeypatch.setattr(settings, "OLLAMA_HOST", "http://box:11434")
    monkeypatch.setattr(settings, "OLLAMA_MODEL", "qwen3:14b")
    run(ollama.chat([]))
    assert fake_ollama.host == "http://box:11434" and fake_ollama.calls[0]["model"] == "qwen3:14b"


def test_ollama_unavailable_gives_user_message(fake_ollama):
    fake_ollama.fail = True
    with pytest.raises(ProviderError, match="Local AI model"):
        run(ollama.chat([]))


# Cloud (OpenAI-compatible) with httpx.MockTransport
def _cloud(monkeypatch, handler):
    monkeypatch.setattr(openai_compatible, "_transport", httpx.MockTransport(handler))


def test_cloud_request_and_response(llm, monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(url=str(request.url), auth=request.headers["authorization"], body=json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "<think>hmm</think> The answer."}}]})

    _cloud(monkeypatch, handler)
    assert run(openai_compatible.chat([{"role": "user", "content": "hi"}])) == "The answer."
    assert seen["url"] == "https://llm.example/v1/chat/completions" and seen["auth"] == "Bearer test-key"
    assert seen["body"] == {"model": "test-model", "messages": [{"role": "user", "content": "hi"}]}


@pytest.mark.parametrize("status, message", [(401, "rejected the API key"), (500, "currently unavailable"), (429, "currently unavailable")])
def test_cloud_http_errors(llm, monkeypatch, status, message):
    _cloud(monkeypatch, lambda request: httpx.Response(status, text="nope"))
    with pytest.raises(ProviderError, match=message):
        run(openai_compatible.chat([]))


def test_cloud_network_error_and_bad_payload(llm, monkeypatch):
    def boom(request):
        raise httpx.ConnectError("down")

    _cloud(monkeypatch, boom)
    with pytest.raises(ProviderError, match="currently unavailable"):
        run(openai_compatible.chat([]))
    _cloud(monkeypatch, lambda request: httpx.Response(200, json={"unexpected": 1}))
    with pytest.raises(ProviderError, match="unreadable"):
        run(openai_compatible.chat([]))


@pytest.mark.parametrize("key, model", [("", "m"), ("k", "")])
def test_cloud_requires_key_and_model(llm, monkeypatch, key, model):
    monkeypatch.setattr(settings, "LLM_API_KEY", key)
    monkeypatch.setattr(settings, "LLM_MODEL", model)
    _cloud(monkeypatch, lambda request: pytest.fail("no request should be sent"))
    with pytest.raises(ProviderError, match="not configured"):
        run(openai_compatible.chat([]))


def test_api_key_never_appears_in_error_messages(llm, monkeypatch):
    _cloud(monkeypatch, lambda request: httpx.Response(401, text="bad key test-key"))
    with pytest.raises(ProviderError) as exc:
        run(openai_compatible.chat([]))
    assert "test-key" not in str(exc.value)
