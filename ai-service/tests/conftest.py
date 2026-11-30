"""Pytest fixtures and configuration for AI Service tests."""
from typing import Generator
import fakeredis
import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.limiter import RateLimiter, get_rate_limiter
from app.main import app

TEST_TOKEN = "test-service-token-12345"


@pytest.fixture(autouse=True)
def override_settings():
    """Ensure safe test settings: provider is mock and deterministic."""
    test_settings = Settings(
        AI_SERVICE_TOKEN=TEST_TOKEN,
        AI_PROVIDER="mock",
        AI_TRANSLATION_PROVIDER="mock",
        GEMINI_API_KEY="",
        GEMINI_MODEL="gemini-2.5-flash",
        REDIS_URL="",
        GEMINI_RATE_LIMIT_ATTEMPTS=2,
        GEMINI_RATE_LIMIT_WINDOW_SECONDS=60,
        APP_ENV="test",
    )
    app.dependency_overrides[get_settings] = lambda: test_settings
    yield test_settings
    app.dependency_overrides.pop(get_settings, None)


@pytest.fixture
def redis_server():
    return fakeredis.FakeServer()


@pytest.fixture
def test_limiter(override_settings, redis_server):
    """Use a fresh fake Redis per test."""
    limiter = RateLimiter(settings=override_settings, redis_client=fakeredis.FakeRedis(server=redis_server))
    app.dependency_overrides[get_rate_limiter] = lambda: limiter
    yield limiter
    app.dependency_overrides.pop(get_rate_limiter, None)


@pytest.fixture
def client(test_limiter, override_settings, monkeypatch) -> Generator[TestClient, None, None]:
    """FastAPI TestClient fixture."""
    monkeypatch.setattr("app.main.get_settings", lambda: override_settings)
    monkeypatch.setattr("app.main.get_rate_limiter", lambda: test_limiter)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_headers() -> dict:
    """Valid service-to-service auth header."""
    return {"X-Service-Token": TEST_TOKEN}


@pytest.fixture
def bearer_headers() -> dict:
    """Valid bearer auth header."""
    return {"Authorization": f"Bearer {TEST_TOKEN}"}
