"""Redis-backed per-API-key sliding-window rate limiter."""

import hashlib
import math
import secrets
import time

import redis
from fastapi import HTTPException, status

from .config import settings
from .redis_client import r


_SLIDING_WINDOW = """
local now_ms = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
local member = ARGV[3]
local window_ms = 60000
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now_ms - window_ms)
local count = redis.call('ZCARD', KEYS[1])
if count >= limit then
  local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
  local wait_ms = tonumber(oldest[2]) + window_ms - now_ms
  return {0, math.max(1, wait_ms)}
end
redis.call('ZADD', KEYS[1], now_ms, member)
redis.call('EXPIRE', KEYS[1], 120)
return {1, 0}
"""


def check_rate_limit(key: str) -> None:
    """Record one request or raise 429 when the 60-second window is full."""
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    redis_key = f"rate-limit:{digest}"
    now_ms = time.time_ns() // 1_000_000
    member = f"{now_ms}:{secrets.token_hex(8)}"

    try:
        allowed, wait_ms = r.eval(
            _SLIDING_WINDOW,
            1,
            redis_key,
            now_ms,
            settings.rate_limit_per_minute,
            member,
        )
    except redis.RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Rate limit service unavailable",
        ) from exc

    if int(allowed) == 0:
        retry_after = max(1, math.ceil(int(wait_ms) / 1000))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={
                "Retry-After": str(retry_after),
                "X-RateLimit-Limit": str(settings.rate_limit_per_minute),
                "X-RateLimit-Remaining": "0",
            },
        )
