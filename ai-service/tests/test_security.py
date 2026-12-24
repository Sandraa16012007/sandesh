"""Service authentication and security tests."""
import pytest
from fastapi import status
from pydantic import ValidationError

from app.config import Settings


def test_production_rejects_development_token_without_printing_secrets():
    with pytest.raises(ValidationError) as error:
        Settings(APP_ENV="production", AI_SERVICE_TOKEN="short-test-token", GEMINI_API_KEY="sample-sensitive-input")
    assert "dedicated AI_SERVICE_TOKEN" in str(error.value)
    assert "short-test-token" not in str(error.value)
    assert "sample-sensitive-input" not in str(error.value)


def test_generate_without_token_returns_401(client):
    """Missing service token must return 401 Unauthorized."""
    payload = {
        "objective": "Notify citizens about voter ID registration camps",
        "category": "PUBLIC_AWARENESS",
    }
    response = client.post("/v1/generate", json=payload)
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert "detail" in response.json()


def test_generate_with_invalid_token_returns_401(client):
    """Invalid service token must return 401 Unauthorized."""
    payload = {
        "objective": "Notify citizens about voter ID registration camps",
        "category": "PUBLIC_AWARENESS",
    }
    headers = {"X-Service-Token": "invalid-token-xyz"}
    response = client.post("/v1/generate", json=payload, headers=headers)
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_generate_with_valid_x_service_token(client, auth_headers):
    """Valid X-Service-Token must be accepted."""
    payload = {
        "objective": "Notify citizens about voter ID registration camps",
        "category": "PUBLIC_AWARENESS",
    }
    response = client.post("/v1/generate", json=payload, headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK


def test_generate_with_valid_bearer_token(client, bearer_headers):
    """Valid Bearer token must also be accepted."""
    payload = {
        "objective": "Notify citizens about voter ID registration camps",
        "category": "PUBLIC_AWARENESS",
    }
    response = client.post("/v1/generate", json=payload, headers=bearer_headers)
    assert response.status_code == status.HTTP_200_OK


def test_health_check_returns_200(client):
    """Verify GET /health returns 200 without requiring auth."""
    response = client.get("/health")
    assert response.status_code == status.HTTP_200_OK

    data = response.json()
    assert "status" in data
    assert data["service"] == "sandesh-ai-service"
    assert data["provider"] in ("mock", "gemini")
    assert "redis" in data
    assert data["version"] == "1.0.0"


def test_health_check_open_without_token(client):
    """Verify health endpoint does not reject unauthenticated probes (Docker healthcheck)."""
    response = client.get("/health")
    assert response.status_code == status.HTTP_200_OK
