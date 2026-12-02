# Usage, latency and cost records. Counts come from the provider only; prices only from LLM_PRICING.
import json

import pytest

from src.ai import usage
from src.ai.providers import LLMResult, Usage
from src.config import settings

PRICING = {"cloud-model": {"input_per_mtok": 0.5, "output_per_mtok": 2.0}}


def test_cost_is_computed_only_from_configured_prices_and_reported_tokens(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PRICING", PRICING)
    cost, basis = usage.cost_for("cloud", "cloud-model", Usage(1_000_000, 500_000, 1_500_000))
    assert (cost, basis) == (pytest.approx(1.5), "priced")  # 0.5 + 0.5 * 2.0


def test_no_price_means_no_cost(monkeypatch):
    assert usage.cost_for("cloud", "cloud-model", Usage(10, 5, 15)) == (None, "no_pricing_configured")
    monkeypatch.setattr(settings, "LLM_PRICING", {"cloud-model": {"input_per_mtok": 1.0}})  # incomplete price
    assert usage.cost_for("cloud", "cloud-model", Usage(10, 5, 15)) == (None, "no_pricing_configured")


def test_unreported_usage_means_no_cost_even_with_a_price(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PRICING", PRICING)
    assert usage.cost_for("cloud", "cloud-model", Usage()) == (None, "usage_unavailable")


def test_zero_tokens_are_a_real_value(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PRICING", PRICING)
    assert usage.cost_for("cloud", "cloud-model", Usage(0, 0, 0)) == (0.0, "priced")


def test_local_models_have_no_api_cost_but_are_not_free_by_claim(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PRICING", {"qwen3:8b": {"input_per_mtok": 9, "output_per_mtok": 9}})
    assert usage.cost_for("ollama", "qwen3:8b", Usage(100, 100, 200)) == (None, "local")


def _record(**kw):
    base = dict(request_id="r1", kind="answer", provider="cloud", model="cloud-model", status="ok")
    return usage.record_call(**{**base, **kw})


def test_record_has_the_agreed_fields_and_no_content():
    result = LLMResult(text="SECRET ANSWER", usage=Usage(10, 5, 15), model="cloud-model", ttft_ms=12.34)
    record = _record(result=result, latency_ms=100.06, streamed=True)
    assert record["input_tokens"] == 10 and record["total_tokens"] == 15 and record["latency_ms"] == 100.1
    assert record["ttft_ms"] == 12.3 and record["streamed"] is True and record["status"] == "ok"
    assert "SECRET ANSWER" not in json.dumps(record)
    assert set(record) == {"ts", "request_id", "kind", "provider", "model", "status", "streamed", "input_tokens",
                           "output_tokens", "total_tokens", "latency_ms", "ttft_ms", "cost_usd", "cost_basis", "error_type"}


def test_failed_and_cancelled_calls_keep_tokens_unknown():
    for status in ("error", "cancelled", "interrupted"):
        record = _record(status=status, latency_ms=5.0, error_type="ProviderError")
        assert (record["input_tokens"], record["output_tokens"], record["total_tokens"]) == (None, None, None)
        assert record["cost_basis"] == "usage_unavailable" and record["status"] == status


def test_records_are_appended_as_json_lines(monkeypatch, tmp_path):
    target = tmp_path / "logs" / "usage.jsonl"
    monkeypatch.setattr(settings, "LLM_USAGE_LOG_FILE", str(target))
    _record(request_id="a")
    _record(request_id="b", status="error", error_type="ProviderError")
    lines = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]
    assert [(r["request_id"], r["status"]) for r in lines] == [("a", "ok"), ("b", "error")]


def test_an_unwritable_log_never_breaks_the_request(monkeypatch, tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    monkeypatch.setattr(settings, "LLM_USAGE_LOG_FILE", str(blocker / "sub" / "usage.jsonl"))  # parent is a file
    assert _record()["status"] == "ok"


def test_log_line_is_emitted(caplog):
    import logging

    with caplog.at_level(logging.INFO, logger="exoplanet.usage"):
        _record(request_id="zzz")
    assert "zzz" in caplog.text


def test_combine_sums_only_when_every_call_reported():
    a = {"status": "ok", "input_tokens": 10, "output_tokens": 5, "total_tokens": 15, "cost_usd": 0.001, "cost_basis": "priced"}
    b = {"status": "ok", "input_tokens": 20, "output_tokens": 1, "total_tokens": 21, "cost_usd": 0.002, "cost_basis": "priced"}
    assert usage.combine([a, b]) == {"input_tokens": 30, "output_tokens": 6, "total_tokens": 36,
                                     "cost_usd": pytest.approx(0.003), "cost_basis": "priced"}
    c = {**b, "output_tokens": None, "total_tokens": None, "cost_usd": None, "cost_basis": "usage_unavailable"}
    combined = usage.combine([a, c])
    assert combined["input_tokens"] == 30 and combined["output_tokens"] is None and combined["cost_usd"] is None
    assert combined["cost_basis"] == "usage_unavailable"


def test_combine_ignores_failed_calls_and_handles_nothing():
    failed = {"status": "error", "input_tokens": None, "output_tokens": None, "total_tokens": None, "cost_usd": None, "cost_basis": "usage_unavailable"}
    assert usage.combine([failed]) is None and usage.combine([]) is None


def test_combine_marks_local_only_requests():
    local = {"status": "ok", "input_tokens": 5, "output_tokens": 2, "total_tokens": 7, "cost_usd": None, "cost_basis": "local"}
    assert usage.combine([local, local])["cost_basis"] == "local"
