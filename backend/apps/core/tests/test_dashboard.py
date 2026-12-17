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
        for index in range(6):
            User.objects.create_user(email=f"pending-{index}@example.test", status=UserStatus.PENDING)
        self.client.force_authenticate(user=admin_user)
        response = self.client.get("/api/v1/dashboard/summary/")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "audience" in data
        assert "campaigns" in data
        assert "awaiting_approval" in data
        assert isinstance(data["awaiting_approval"], list)
        assert len(data["awaiting_approval"]) == 5
        assert data["pending_user_approval_count"] == 6

    def test_non_admin_does_not_receive_awaiting_approval(self, comms_user):
        self.client.force_authenticate(user=comms_user)
        response = self.client.get("/api/v1/dashboard/summary/")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "audience" in data
        assert "campaigns" in data
        # Non-admin MUST NOT see awaiting_approval
        assert "awaiting_approval" not in data
        assert "pending_user_approval_count" not in data

    def test_dashboard_metrics_reflect_database_records(self, admin_user):
        from apps.audience.models import AudienceMember, Gender
        from apps.campaigns.models import Campaign, CampaignCategory
        from apps.masters.models import Language, State
        from apps.templates.models import MessageTemplate, TemplateCategory
        from django.utils import timezone

        lang, _ = Language.objects.get_or_create(code="hi", defaults={"name": "Hindi", "native_name": "हिन्दी"})

        eligible = AudienceMember.objects.create(
            full_name="Test Audience",
            email="aud@test.gov.in",
            gender=Gender.MALE,
            state=State.objects.create(code="IN-MH", name="Maharashtra"),
            preferred_language=lang,
            is_active=True,
            consent_given=True,
            consent_source="Dashboard test",
        )
        AudienceMember.objects.create(
            full_name="Additional Audience", email="extra@example.test", state=eligible.state, preferred_language=lang,
        )

        Campaign.objects.create(
            code="CMP-DASH-01",
            title="Dash Camp",
            category=CampaignCategory.HEALTH_AWARENESS,
            status="APPROVED",
            created_by=admin_user,
            start_at=timezone.now() + timezone.timedelta(days=1),
            end_at=timezone.now() + timezone.timedelta(days=2),
        )

        MessageTemplate.objects.create(
            name="Dash Template",
            language=lang,
            category=TemplateCategory.HEALTH_AWARENESS,
            content="Hello {{recipient_name}}",
            is_active=True,
        )

        self.client.force_authenticate(user=admin_user)
        response = self.client.get("/api/v1/dashboard/summary/")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["audience"]["total"] >= 1
        assert data["audience"]["eligible"] == 1
        assert data["audience_by_language"][0]["language"] == "Hindi"
        assert data["audience_by_language"][0]["count"] == 2
        assert data["audience_by_state"][0]["state"] == "Maharashtra"
        assert data["audience_by_state"][0]["count"] == 2
        assert len(data["audience_growth"]) == 6
        assert data["audience_growth"][-1]["count"] == 2
        assert data["campaigns"]["total"] >= 1
        assert data["campaigns"]["by_status"]["APPROVED"] >= 1
        assert data["templates"]["total"] >= 1
        assert data["templates"]["active"] >= 1
        assert len(data["recent_campaigns"]) >= 1

