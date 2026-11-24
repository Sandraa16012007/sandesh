"""Service authentication and security tests."""
from fastapi import status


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
