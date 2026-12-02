# LLM usage, latency and cost records: one structured log line (and JSONL line) per model call.
# Token counts come only from the provider (None = not reported, never guessed); prices only from LLM_PRICING.
# Prompts, answers and keys are never recorded.
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from src.ai.providers import LLMResult, Usage
from src.config import PROJECT_ROOT, settings

logger = logging.getLogger("exoplanet.usage")

# cost_basis values
PRICED = "priced"
NO_PRICING = "no_pricing_configured"
USAGE_UNAVAILABLE = "usage_unavailable"
LOCAL = "local"  # no API fee, so no cost is reported


def cost_for(provider: str, model: str, usage: Usage) -> tuple[Optional[float], str]:
    # Estimated API cost in USD and why it is (or is not) available.
    if provider == "ollama":
        return None, LOCAL
    price = settings.LLM_PRICING.get(model)
    if usage.input_tokens is None or usage.output_tokens is None:
        return None, USAGE_UNAVAILABLE
    if not price or "input_per_mtok" not in price or "output_per_mtok" not in price:
        return None, NO_PRICING
    cost = (usage.input_tokens * price["input_per_mtok"] + usage.output_tokens * price["output_per_mtok"]) / 1_000_000
    return round(cost, 8), PRICED


def combine(records: Iterable[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    # Request-level totals over the successful calls of one question. A figure is a sum only if every call
    # reported it; otherwise it stays None so a partial sum is never presented as the total.
    records = [r for r in records if r["status"] == "ok"]
    if not records:
        return None

    def total(key: str) -> Optional[float]:
        values = [r[key] for r in records]
        return None if any(v is None for v in values) else sum(values)

    bases = {r["cost_basis"] for r in records}
    cost = total("cost_usd")
    basis = PRICED if cost is not None else (LOCAL if bases == {LOCAL} else next(iter(bases - {PRICED}), USAGE_UNAVAILABLE))
    return {
        "input_tokens": total("input_tokens"),
        "output_tokens": total("output_tokens"),
        "total_tokens": total("total_tokens"),
        "cost_usd": cost,
        "cost_basis": basis,
    }


def record_call(
    *,
    request_id: str,
    kind: str,  # "answer" | "relevance" | "tool_select"
    provider: str,
    model: str,
    status: str,  # "ok" | "error" | "cancelled" | "interrupted"
    result: Optional[LLMResult] = None,
    latency_ms: Optional[float] = None,
    streamed: bool = False,
    error_type: Optional[str] = None,
) -> Dict[str, Any]:
    usage = result.usage if result else Usage()
    cost, basis = cost_for(provider, model, usage)
    record = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "request_id": request_id,
        "kind": kind,
        "provider": provider,
        "model": model,
        "status": status,
        "streamed": streamed,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "total_tokens": usage.total_tokens,
        "latency_ms": None if latency_ms is None else round(latency_ms, 1),
        "ttft_ms": None if not result or result.ttft_ms is None else round(result.ttft_ms, 1),
        "cost_usd": cost,
        "cost_basis": basis,
        "error_type": error_type,
    }
    line = json.dumps(record)
    logger.info(line)
    if settings.LLM_USAGE_LOG_FILE:
        try:
            path = Path(settings.LLM_USAGE_LOG_FILE)
            path = path if path.is_absolute() else PROJECT_ROOT / path
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError as exc:  # tracking must never break a request
            logger.warning("Could not write the usage log: %s", exc)
    return record
