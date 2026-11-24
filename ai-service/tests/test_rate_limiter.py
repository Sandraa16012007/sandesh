"""
Rate limiting tests:
Atomic rolling limit of 2 Gemini API attempts per rolling 60 seconds.
Returns 429 with Retry-After header.
No automatic retries.
"""
import time
import fakeredis
from fastapi import status
from app.config import Settings
from app.limiter import RateLimiter, enforce_gemini_rate_limit, get_rate_limiter
from app.main import app
from app.providers.gemini_provider import GeminiProvider


def test_in_memory_rate_limiter_two_attempts():
    """Verify in-memory rate limiter allows exactly 2 attempts, then blocks the 3rd."""
    settings = Settings(
        REDIS_URL="",
        GEMINI_RATE_LIMIT_ATTEMPTS=2,
        GEMINI_RATE_LIMIT_WINDOW_SECONDS=60,
    )
    limiter = RateLimiter(settings=settings)
    limiter.reset_in_memory()

    # 1st attempt -> Allowed
    allowed, remaining, retry_after = limiter.check_and_record_attempt()
    assert allowed is True
    assert remaining == 1
    assert retry_after == 0

    # 2nd attempt -> Allowed
    allowed, remaining, retry_after = limiter.check_and_record_attempt()
    assert allowed is True
    assert remaining == 0
    assert retry_after == 0

    # 3rd attempt -> Blocked (429)
    allowed, remaining, retry_after = limiter.check_and_record_attempt()
    assert allowed is False
    assert remaining == 0
    assert retry_after > 0
    assert retry_after <= 60


def test_redis_lua_sliding_window_rate_limiter():
    """Verify atomic Lua script rolling rate limiter on simulated Redis (fakeredis)."""
    fake_server = fakeredis.FakeServer()
    fake_client = fakeredis.FakeRedis(server=fake_server)

    settings = Settings(
        GEMINI_RATE_LIMIT_ATTEMPTS=2,
        GEMINI_RATE_LIMIT_WINDOW_SECONDS=60,
    )
    limiter = RateLimiter(settings=settings, redis_client=fake_client)

    # 1st attempt -> Allowed
    allowed, remaining, retry_after = limiter.check_and_record_attempt(key="test:ratelimit")
    assert allowed is True
    assert remaining == 1
    assert retry_after == 0

    # 2nd attempt -> Allowed
    allowed, remaining, retry_after = limiter.check_and_record_attempt(key="test:ratelimit")
    assert allowed is True
    assert remaining == 0
    assert retry_after == 0

    # 3rd attempt -> Exhausted (0 remaining, retry_after > 0)
    allowed, remaining, retry_after = limiter.check_and_record_attempt(key="test:ratelimit")
    assert allowed is False
    assert remaining == 0
    assert retry_after > 0
    assert retry_after <= 60


def test_rate_limit_http_429_with_retry_after(client, auth_headers):
    """
    Test that when Gemini provider is configured and 2 attempts have occurred,
    the 3rd attempt returns 429 Too Many Requests with 'Retry-After' header.
    """
    # Configure Gemini provider with dummy key and isolated limiter
    gemini_settings = Settings(
        AI_SERVICE_TOKEN="test-token",
        AI_PROVIDER="gemini",
        GEMINI_API_KEY="dummy-test-key",
        GEMINI_MODEL="gemini-2.5-flash",
        GEMINI_RATE_LIMIT_ATTEMPTS=2,
        GEMINI_RATE_LIMIT_WINDOW_SECONDS=60,
        APP_ENV="test",
    )

    limiter = RateLimiter(settings=gemini_settings)
    limiter.reset_in_memory()

    # Pre-consume 2 attempts in limiter
    limiter.check_and_record_attempt()
    limiter.check_and_record_attempt()

    # Verify the 3rd attempt via API triggers HTTP 429
    app.dependency_overrides[get_rate_limiter] = lambda: limiter

    try:
        from fastapi import HTTPException
        import pytest
        with pytest.raises(HTTPException) as exc_info:
            enforce_gemini_rate_limit(limiter)

        assert exc_info.value.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert "Retry-After" in exc_info.value.headers
        retry_val = int(exc_info.value.headers["Retry-After"])
        assert retry_val > 0 and retry_val <= 60
    finally:
        app.dependency_overrides.pop(get_rate_limiter, None)
