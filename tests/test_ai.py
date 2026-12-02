# AI orchestration and LLM providers. No test calls a real model or network.
import asyncio
import json
import sys
from contextlib import asynccontextmanager

import builtins

import httpx
import pytest
from pydantic import SecretStr

from src.ai import providers, service
from src.ai.mcp.client import MCPToolError
from src.ai.providers import LLMResult, ProviderError, Usage, ollama, openai_compatible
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
    values = dict(LLM_PROVIDER="cloud", LLM_API_KEY=SecretStr("test-key"), LLM_MODEL="test-model",
                  LLM_BASE_URL="https://llm.example/v1", OLLAMA_MODEL="qwen3:8b", OLLAMA_HOST="")
    for key, value in values.items():
        monkeypatch.setattr(settings, key, value)


# Orchestration
def test_definitions_cover_planet_and_nested_objects():
    out = service._definitions(PLANET)
    assert "orbital_period_days:" in out
    assert "star.effective_temp_k:" in out and "system.distance_pc:" in out and "discovery.discovery_method:" in out
    assert "found:" not in out  # undocumented keys are skipped


class FakeSession:
    # Stands in for the MCP session: get_planet returns the planet (or raises); other tools echo their arguments.
    def __init__(self, planet=PLANET):
        self.planet, self.calls = planet, []

    async def call(self, name, args):
        self.calls.append((name, args))
        if name == "get_planet":
            assert args == {"name": "TRAPPIST-1 e"}
            if isinstance(self.planet, Exception):
                raise self.planet
            return self.planet
        return {"tool": name, "args": args}

    async def list_tools(self):
        return [
            {"name": "get_planet", "description": "Get a planet", "input_schema": {
                "type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}},
            {"name": "compare_planets", "description": "Compare planets", "input_schema": {
                "type": "object", "properties": {"planet_names": {"type": "array", "items": {"type": "string"}}},
                "required": ["planet_names"]}},
        ]


def _patch(monkeypatch, planet=PLANET, answer="It orbits every 6.1 days.", seen=None, session=None):
    session = session or FakeSession(planet)

    @asynccontextmanager
    async def fake_open():
        yield session

    async def fake_generate(messages, provider=None, **kwargs):
        if seen is not None:
            seen.extend(messages)
        if isinstance(answer, Exception):
            raise answer
        return LLMResult(text=answer, usage=Usage(10, 5, 15), model="m")

    monkeypatch.setattr(service, "open_session", fake_open)
    monkeypatch.setattr(service.providers, "generate", fake_generate)
    return session


def test_answer_uses_record_and_question(monkeypatch):
    seen = []
    _patch(monkeypatch, seen=seen)
    assert run(service.answer_planet(" What is the period? ", "TRAPPIST-1 e")).text == "It orbits every 6.1 days."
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
    assert run(service.answer_planet("q", "TRAPPIST-1 e")).text == expected


@pytest.mark.parametrize("answer, expected", [
    (ProviderError("Local AI model (Qwen via Ollama) is currently unavailable."), "Local AI model (Qwen via Ollama) is currently unavailable."),
    (RuntimeError("boom"), "AI model is currently unavailable."),
    ("", "No answer generated."),
])
def test_model_failures_return_text(monkeypatch, answer, expected):
    _patch(monkeypatch, answer=answer)
    assert run(service.answer_planet("q", "TRAPPIST-1 e")).text == expected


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


@pytest.mark.parametrize("status, message", [(401, "rejected the API key"), (500, "currently unavailable"), (429, "rate-limiting requests")])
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
    monkeypatch.setattr(settings, "LLM_API_KEY", SecretStr(key))
    monkeypatch.setattr(settings, "LLM_MODEL", model)
    _cloud(monkeypatch, lambda request: pytest.fail("no request should be sent"))
    with pytest.raises(ProviderError, match="not configured"):
        run(openai_compatible.chat([]))


def test_api_key_never_appears_in_error_messages(llm, monkeypatch):
    _cloud(monkeypatch, lambda request: httpx.Response(401, text="bad key test-key"))
    with pytest.raises(ProviderError) as exc:
        run(openai_compatible.chat([]))
    assert "test-key" not in str(exc.value)


# Phase 1: provider visibility, timeout, rate limit, secret handling, optional ollama package
@pytest.mark.parametrize("name, key, model, expected", [
    ("cloud", "k", "m", {"provider": "cloud", "model": "m", "configured": True}),
    (" CLOUD ", "k", "m", {"provider": "cloud", "model": "m", "configured": True}),
    ("cloud", "", "m", {"provider": "cloud", "model": "m", "configured": False}),
    ("cloud", "k", "", {"provider": "cloud", "model": "", "configured": False}),
    ("ollama", "", "", {"provider": "ollama", "model": "qwen3:8b", "configured": True}),
    ("bogus", "k", "m", {"provider": "bogus", "model": "", "configured": False}),
])
def test_describe_reports_active_provider(llm, monkeypatch, name, key, model, expected):
    monkeypatch.setattr(settings, "LLM_PROVIDER", name)
    monkeypatch.setattr(settings, "LLM_API_KEY", SecretStr(key))
    monkeypatch.setattr(settings, "LLM_MODEL", model)
    assert providers.describe() == expected


def test_describe_never_contains_the_key(llm):
    assert "test-key" not in json.dumps(providers.describe())


def test_cloud_uses_configured_timeout(llm, monkeypatch):
    seen = {}
    real = httpx.AsyncClient

    def spy(*args, **kwargs):
        seen["timeout"] = kwargs.get("timeout")
        return real(*args, **kwargs)

    monkeypatch.setattr(settings, "LLM_TIMEOUT_SECONDS", 7.5)
    monkeypatch.setattr(openai_compatible.httpx, "AsyncClient", spy)
    _cloud(monkeypatch, lambda request: httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]}))
    assert run(openai_compatible.chat([])) == "ok"
    assert seen["timeout"] == 7.5


def test_cloud_rate_limit_has_its_own_message(llm, monkeypatch):
    _cloud(monkeypatch, lambda request: httpx.Response(429, text="slow down"))
    with pytest.raises(ProviderError, match="rate-limiting"):
        run(openai_compatible.chat([]))


def test_api_key_is_not_exposed_by_settings_repr(llm):
    assert "test-key" not in repr(settings) and "test-key" not in str(settings.LLM_API_KEY)


def test_cloud_works_without_the_ollama_package(llm, monkeypatch):
    # Selecting cloud must never import the ollama package.
    real_import = builtins.__import__

    def block(name, *args, **kwargs):
        if name == "ollama" or name == "src.ai.providers.ollama":
            raise AssertionError("cloud provider must not import ollama")
        return real_import(name, *args, **kwargs)

    monkeypatch.delitem(sys.modules, "src.ai.providers.ollama", raising=False)
    monkeypatch.setattr(builtins, "__import__", block)
    _cloud(monkeypatch, lambda request: httpx.Response(200, json={"choices": [{"message": {"content": "cloud ok"}}]}))
    assert run(providers.chat([])) == "cloud ok"


def test_missing_ollama_package_gives_install_hint(llm, monkeypatch):
    real_import_module = providers.importlib.import_module

    def fake(name):
        if name == "src.ai.providers.ollama":
            raise ModuleNotFoundError("No module named 'ollama'", name="ollama")
        return real_import_module(name)

    monkeypatch.setattr(settings, "LLM_PROVIDER", "ollama")
    monkeypatch.setattr(providers.importlib, "import_module", fake)
    with pytest.raises(ProviderError, match=r"pip install"):
        run(providers.chat([]))


def test_startup_logs_provider_without_key(llm, caplog):
    import logging

    from fastapi.testclient import TestClient

    from src.main import app

    with caplog.at_level(logging.INFO, logger="exoplanet_api"):
        with TestClient(app):
            pass
    assert "AI provider: cloud (model=test-model)" in caplog.text
    assert "test-key" not in caplog.text


def test_startup_warns_when_provider_is_not_configured(llm, monkeypatch, caplog):
    import logging

    from fastapi.testclient import TestClient

    from src.main import app

    monkeypatch.setattr(settings, "LLM_API_KEY", SecretStr(""))
    with caplog.at_level(logging.WARNING, logger="exoplanet_api"):
        with TestClient(app):
            pass
    assert "not configured" in caplog.text


# Per-request provider choice (UI switch)
def test_resolve_maps_ui_ids_to_provider_names(llm):
    assert providers.resolve("local") == "ollama" and providers.resolve("cloud") == "cloud"
    assert providers.resolve(None) == "cloud"  # server default (LLM_PROVIDER)


def test_chat_routes_by_explicit_provider(llm, monkeypatch):
    async def fake_ollama(messages):
        return "from ollama"

    async def fake_cloud(messages):
        return "from cloud"

    monkeypatch.setattr(ollama, "chat", fake_ollama)
    monkeypatch.setattr(openai_compatible, "chat", fake_cloud)
    assert run(providers.chat([], "local")) == "from ollama"
    assert run(providers.chat([], "cloud")) == "from cloud"
    assert run(providers.chat([])) == "from cloud"  # default
    monkeypatch.setattr(settings, "LLM_PROVIDER", "ollama")
    assert run(providers.chat([])) == "from ollama"
    assert run(providers.chat([], "cloud")) == "from cloud"  # explicit choice beats the default


def test_service_passes_provider_through(monkeypatch):
    seen = {}

    async def fake_generate(messages, provider=None, **kwargs):
        seen["provider"] = provider
        return LLMResult(text="ok", model="m")

    _patch(monkeypatch)
    monkeypatch.setattr(service.providers, "generate", fake_generate)
    assert run(service.answer_planet("q", "TRAPPIST-1 e", provider="local")).text == "ok"
    assert seen["provider"] == "local"


def test_list_providers_reports_availability(llm, monkeypatch):
    info = providers.list_providers()
    assert info["default"] == "cloud"
    by_id = {p["id"]: p for p in info["providers"]}
    assert by_id["cloud"] == {"id": "cloud", "label": "Cloud", "model": "test-model", "available": True}
    assert by_id["local"]["model"] == "qwen3:8b" and by_id["local"]["label"] == "Local"

    monkeypatch.setattr(settings, "LLM_API_KEY", SecretStr(""))
    assert {p["id"]: p["available"] for p in providers.list_providers()["providers"]}["cloud"] is False

    monkeypatch.setattr(providers.importlib.util, "find_spec", lambda name: None)  # ollama package missing
    assert {p["id"]: p["available"] for p in providers.list_providers()["providers"]}["local"] is False


def test_list_providers_default_follows_setting_and_has_no_secrets(llm, monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "ollama")
    assert providers.list_providers()["default"] == "local"
    monkeypatch.setattr(settings, "LLM_PROVIDER", "bogus")
    assert providers.list_providers()["default"] is None
    assert "test-key" not in json.dumps(providers.list_providers())
