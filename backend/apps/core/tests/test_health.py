"""
Unit and integration tests for core health check endpoint.
"""
from unittest.mock import patch
import pytest
from rest_framework import status
from rest_framework.test import APIClient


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

