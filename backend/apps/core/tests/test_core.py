"""
Unit and integration tests for core health check, Celery task, and exception handling.
"""
from unittest.mock import patch
import pytest
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.test import APIClient

from apps.core.exceptions import custom_exception_handler
from apps.core.tasks import test_celery_task


@pytest.mark.django_db
class TestHealthCheck:
    def setup_method(self):
        self.client = APIClient()

    def test_health_check_success(self):
        with patch("redis.from_url") as mock_redis:
            mock_client = mock_redis.return_value
            mock_client.ping.return_value = True

            # Test both with and without trailing slash
            for endpoint in ["/api/v1/health", "/api/v1/health/"]:
                response = self.client.get(endpoint)
                assert response.status_code == status.HTTP_200_OK
                data = response.json()
                assert data["status"] == "ok"
                assert data["database"] == "ok"
                assert data["redis"] == "ok"
                assert data["version"] == "1.0.0"

    def test_health_check_redis_failure(self):
        with patch("redis.from_url") as mock_redis:
            mock_client = mock_redis.return_value
            mock_client.ping.side_effect = Exception("Connection refused")

            response = self.client.get("/api/v1/health/")
            assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
            data = response.json()
            assert data["status"] == "error"
            assert data["redis"] == "error"
            assert "redis" in data["errors"]

    def test_health_check_database_failure(self):
        with patch("django.db.connection.cursor") as mock_cursor:
            mock_cursor.side_effect = Exception("PostgreSQL down")

            with patch("redis.from_url") as mock_redis:
                mock_client = mock_redis.return_value
                mock_client.ping.return_value = True

                response = self.client.get("/api/v1/health/")
                assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
                data = response.json()
                assert data["status"] == "error"
                assert data["database"] == "error"
                assert "database" in data["errors"]


def test_celery_test_task_execution():
    """Verify Celery task executes and returns expected sum."""
    res = test_celery_task.apply(args=[10, 15]).get()
    assert res["status"] == "SUCCESS"
    assert res["result"] == 25
    assert res["x"] == 10
    assert res["y"] == 15


def test_custom_exception_handler_validation_error():
    """Ensure validation errors conform to standard envelope."""
    exc = ValidationError({"email": ["Invalid format."]})
    response = custom_exception_handler(exc, {})
    assert isinstance(response, Response)
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    data = response.data
    assert "error" in data
    assert data["error"]["code"] == "validation_error"
    assert "email" in data["error"]["details"]


def test_custom_exception_handler_permission_denied():
    """Ensure permission denied errors conform to standard envelope."""
    exc = PermissionDenied("Access restricted.")
    response = custom_exception_handler(exc, {})
    assert response.status_code == status.HTTP_403_FORBIDDEN
    data = response.data
    assert data["error"]["code"] == "permission_denied"
    assert data["error"]["message"] == "Access restricted."
