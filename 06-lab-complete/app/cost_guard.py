"""Redis-backed daily (or monthly) LLM budget guard."""

import os
from datetime import datetime, timezone

import redis
from fastapi import HTTPException, status

from .config import settings
from .redis_client import r


# Reference USD prices per 1K tokens (gpt-4o-mini).
PRICE_INPUT_PER_1K = 0.00015
PRICE_OUTPUT_PER_1K = 0.0006


def _budget_key_and_limit() -> tuple[str, float, int]:
    now = datetime.now(timezone.utc)
    monthly = os.getenv("DAILY_BUDGET_USD") is None and settings.monthly_budget_usd > 0
    if monthly:
        return (
            f"llm-cost:{now:%Y-%m}",
            settings.monthly_budget_usd,
            32 * 24 * 60 * 60,
        )
    return (
        f"llm-cost:{now:%Y-%m-%d}",
        settings.daily_budget_usd,
        48 * 60 * 60,
    )


def check_budget() -> None:
    """Reject the request when accumulated Redis spend reached its budget."""
    key, budget, _ = _budget_key_and_limit()
    try:
        spent = float(r.get(key) or 0.0)
    except (redis.RedisError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Budget service unavailable",
        ) from exc

    if spent >= budget:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail={"error": "Daily budget exceeded", "used_usd": round(spent, 8),
                    "budget_usd": budget},
        )


def record_cost(input_tokens: int, output_tokens: int) -> float:
    """Accumulate token-based cost in Redis and return this request's cost."""
    input_tokens = max(0, int(input_tokens))
    output_tokens = max(0, int(output_tokens))
    cost = (
        input_tokens / 1000 * PRICE_INPUT_PER_1K
        + output_tokens / 1000 * PRICE_OUTPUT_PER_1K
    )
    key, _, ttl = _budget_key_and_limit()
    try:
        r.incrbyfloat(key, cost)
        r.expire(key, ttl)
    except redis.RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Budget service unavailable",
        ) from exc
    return cost
