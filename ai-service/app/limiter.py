"""
Atomic Redis-backed rolling rate limiter for SANDESH AI Service.
Enforces global limit of 2 Gemini API attempts per rolling 60 seconds across all workers.
Returns 429 Too Many Requests with Retry-After header when exhausted.
No automatic retries.
"""
from __future__ import annotations

import logging
import uuid
from typing import Optional, Tuple

import redis
from fastapi import HTTPException, status

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

# Atomic sliding window Lua script
# KEYS[1]: Rate limit key
# ARGV[1]: Window size in seconds
# ARGV[2]: Maximum allowed attempts
# ARGV[3]: Unique member identifier for this attempt
LUA_SLIDING_WINDOW = """
local key = KEYS[1]
local clock = redis.call('TIME')
local now = tonumber(clock[1]) + tonumber(clock[2]) / 1000000
local window = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
local member_id = ARGV[3]

local clear_before = now - window

-- 1. Purge timestamps older than current rolling window
redis.call('ZREMRANGEBYSCORE', key, '-inf', clear_before)

-- 2. Count attempts remaining within the active window
local current_count = redis.call('ZCARD', key)

if current_count < limit then
    -- Under limit: record this attempt
    redis.call('ZADD', key, now, member_id)
    -- Extend TTL to cover the rolling window
    redis.call('EXPIRE', key, math.ceil(window) + 5)
    local remaining = limit - current_count - 1
    return {1, remaining, 0}
else
    -- Limit exhausted: compute time until oldest attempt falls outside window
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local retry_after = math.ceil(window)
    if oldest and #oldest >= 2 then
        local oldest_ts = tonumber(oldest[2])
        local calculated = oldest_ts + window - now
        if calculated > 0 then
            retry_after = math.ceil(calculated)
        else
            retry_after = 1
        end
    end
    return {0, 0, retry_after}
end
"""


class RateLimiter:
    """Atomic Redis-backed rolling rate limiter."""

    def __init__(self, settings: Optional[Settings] = None, redis_client: Optional[redis.Redis] = None):
        self.settings = settings or get_settings()
        self._redis: Optional[redis.Redis] = redis_client

    @property
    def redis_client(self) -> Optional[redis.Redis]:
        """Lazy Redis client initialization."""
        if self._redis is None and self.settings.REDIS_URL:
            try:
                self._redis = redis.from_url(
                    self.settings.REDIS_URL,
                    decode_responses=False,
                    socket_connect_timeout=2.0,
                    socket_timeout=2.0,
                )
            except Exception as exc:
                logger.warning("Could not initialize Redis client: %s", exc)
                self._redis = None
        return self._redis

    def ping_redis(self) -> bool:
        """Check if Redis is accessible."""
        client = self.redis_client
        if client is None:
            return False
        try:
            return bool(client.ping())
        except Exception:
            return False

    def check_and_record_attempt(
        self,
        key: str = "sandesh:ai:ratelimit:gemini",
    ) -> Tuple[bool, int, int]:
        """
        Atomically check and record an attempt within the rolling window.
        Returns:
            Tuple[allowed (bool), remaining (int), retry_after_seconds (int)]
        """
        client = self.redis_client
        if client is None:
            raise redis.ConnectionError("Redis is not configured for Gemini rate limiting.")
        result = client.eval(
            LUA_SLIDING_WINDOW,
            1,
            key,
            str(self.settings.GEMINI_RATE_LIMIT_WINDOW_SECONDS),
            str(self.settings.GEMINI_RATE_LIMIT_ATTEMPTS),
            uuid.uuid4().hex,
        )
        return bool(result[0]), int(result[1]), int(result[2])


_global_limiter: Optional[RateLimiter] = None


def get_rate_limiter() -> RateLimiter:
    """Dependency injection helper for RateLimiter."""
    global _global_limiter
    if _global_limiter is None:
        _global_limiter = RateLimiter()
    return _global_limiter


def enforce_gemini_rate_limit(limiter: RateLimiter = None) -> None:
    """
    FastAPI dependency / enforcement function.
    Checks and consumes a rate limit token for Gemini API.
    Raises HTTP 429 Too Many Requests with 'Retry-After' header if exhausted.
    """
    if limiter is None:
        limiter = get_rate_limiter()

    try:
        allowed, _, retry_after = limiter.check_and_record_attempt()
    except redis.RedisError as exc:
        logger.warning("Gemini rate limiter unavailable (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Gemini rate limiting is temporarily unavailable.",
        ) from exc
    if not allowed:
        logger.warning("Gemini API rate limit exceeded. Retry after %d seconds.", retry_after)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Gemini API rate limit exceeded: maximum {limiter.settings.GEMINI_RATE_LIMIT_ATTEMPTS} attempts "
                f"per rolling {limiter.settings.GEMINI_RATE_LIMIT_WINDOW_SECONDS} seconds. "
                "Automatic retries are disabled."
            ),
            headers={
                "Retry-After": str(retry_after),
                "X-RateLimit-Limit": str(limiter.settings.GEMINI_RATE_LIMIT_ATTEMPTS),
                "X-RateLimit-Remaining": "0",
            },
        )
