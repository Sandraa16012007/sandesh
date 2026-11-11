"""
Unit and integration tests for Dashboard summary endpoint.
PRD Section 6.3, 6.4, 10.6.
"""
import pytest
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole, UserStatus


@pytest.fixture
def admin_user(db):
    return User.objects.create_user(
        email="admin_dash@example.gov.in",
        password="TestPassword123!",
        full_name="Admin Dash",
        role=UserRole.ADMIN,
        status=UserStatus.ACTIVE,
    )


@pytest.fixture
def comms_user(db):
    return User.objects.create_user(
        email="comms_dash@example.gov.in",
        password="TestPassword123!",
        full_name="Comms Dash",
        role=UserRole.COMMUNICATION_TEAM,
        status=UserStatus.ACTIVE,
    )


@pytest.mark.django_db
class TestDashboardSummary:
    def setup_method(self):
        self.client = APIClient()

    def test_anonymous_access_denied(self):
        response = self.client.get("/api/v1/dashboard/summary/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_admin_receives_awaiting_approval(self, admin_user):
        self.client.force_authenticate(user=admin_user)
        response = self.client.get("/api/v1/dashboard/summary/")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "audience" in data
        assert "campaigns" in data
        assert "awaiting_approval" in data
        assert isinstance(data["awaiting_approval"], list)

    def test_non_admin_does_not_receive_awaiting_approval(self, comms_user):
        self.client.force_authenticate(user=comms_user)
        response = self.client.get("/api/v1/dashboard/summary/")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "audience" in data
        assert "campaigns" in data
        # Non-admin MUST NOT see awaiting_approval
        assert "awaiting_approval" not in data

