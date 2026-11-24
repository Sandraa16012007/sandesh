"""Health check endpoint tests."""
from fastapi import status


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
