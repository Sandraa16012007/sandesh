"""Exercise the real Lua script in fake Redis and the mocked Gemini API route."""
from unittest.mock import AsyncMock

import fakeredis

from app.limiter import RateLimiter
from app.providers.gemini_provider import GeminiProvider


PAYLOAD = {"objective": "Notify residents about water service.", "category": "PUBLIC_AWARENESS"}


def test_workers_share_the_same_rolling_window(override_settings):
    server = fakeredis.FakeServer()
    first = fakeredis.FakeRedis(server=server)
    second = fakeredis.FakeRedis(server=server)
    worker_one = RateLimiter(override_settings, first)
    worker_two = RateLimiter(override_settings, second)
    key = "test:ratelimit"

    assert worker_one.check_and_record_attempt(key) == (True, 1, 0)
    assert worker_two.check_and_record_attempt(key) == (True, 0, 0)
    allowed, remaining, retry_after = worker_one.check_and_record_attempt(key)
    assert not allowed and remaining == 0 and 0 < retry_after <= 60

    oldest = first.zrange(key, 0, 0)[0]
    now, _ = first.time()
    first.zadd(key, {oldest: now - 60})
    assert worker_two.check_and_record_attempt(key) == (True, 0, 0)
    assert first.zcard(key) == 2


def test_failed_gemini_attempts_count_and_errors_do_not_retry(client, auth_headers, override_settings, monkeypatch):
    override_settings.AI_PROVIDER = "gemini"
    override_settings.GEMINI_API_KEY = "mock-only"
    provider_call = AsyncMock(side_effect=RuntimeError("mock provider failure"))
    monkeypatch.setattr(GeminiProvider, "generate_campaign", provider_call)

    assert client.post("/v1/generate", json=PAYLOAD).status_code == 401
    assert client.post("/v1/generate", json={**PAYLOAD, "channels": ["SMS", "SMS"]}, headers=auth_headers).status_code == 422
    assert provider_call.await_count == 0
    assert client.post("/v1/generate", json=PAYLOAD, headers=auth_headers).status_code == 503
    assert client.post("/v1/generate", json=PAYLOAD, headers=auth_headers).status_code == 503
    response = client.post("/v1/generate", json=PAYLOAD, headers=auth_headers)
    assert response.status_code == 429
    assert 0 < int(response.headers["Retry-After"]) <= 60
    assert provider_call.await_count == 2


def test_redis_outage_blocks_gemini_but_mock_remains_available(
    client, auth_headers, redis_server, override_settings, monkeypatch
):
    redis_server.connected = False
    override_settings.AI_PROVIDER = "gemini"
    override_settings.GEMINI_API_KEY = "mock-only"
    provider_call = AsyncMock()
    monkeypatch.setattr(GeminiProvider, "generate_campaign", provider_call)

    assert client.post("/v1/generate", json=PAYLOAD, headers=auth_headers).status_code == 503
    provider_call.assert_not_called()
    assert client.get("/health").json()["status"] == "degraded"

    override_settings.AI_PROVIDER = "mock"
    assert client.post("/v1/generate", json=PAYLOAD, headers=auth_headers).status_code == 200
