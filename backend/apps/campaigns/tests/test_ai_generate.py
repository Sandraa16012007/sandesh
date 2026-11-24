"""
Tests for Campaign AI Content Generation endpoint (Milestone 2 Phase 2).
POST /api/v1/campaigns/{id}/generate
"""
import io
import json
import urllib.error
from unittest.mock import MagicMock, patch
import pytest
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole, UserStatus
from apps.audit_logs.constants import AuditAction
from apps.audit_logs.models import AuditLog
from apps.campaigns.models import Campaign, CampaignCategory, CampaignStatus

MOCK_AI_SERVICE_RESPONSE = {
    "campaign_title": "Polio Immunization Drive 2026",
    "subject": "Protect your child: Free Polio Camp this Sunday",
    "content": "Dear {{recipient_name}}, the {{department}} invites all residents of {{district}} to the free Polio Camp.",
    "estimated_reading_time_seconds": 20,
    "variants": [
        {
            "channel": "SMS",
            "subject": None,
            "content": "SANDESH Alert: Polio drops camp this Sunday in {{district}}. Protect your child! -{{department}}",
            "char_count": 92,
        },
        {
            "channel": "WHATSAPP",
            "subject": None,
            "content": "📢 *Polio Camp Announcement*\n\nHello {{recipient_name}},\n\nFree vaccination camp this Sunday in {{district}}.",
            "char_count": 105,
        },
        {
            "channel": "EMAIL",
            "subject": "Important Health Notice: Free Polio Camp",
            "content": "Dear {{recipient_name}},\n\nEnsure your child receives polio drops this Sunday in {{district}}.",
            "char_count": 115,
        },
    ],
    "placeholders": ["department", "district", "recipient_name"],
    "category": "HEALTH_AWARENESS",
    "provider": "mock",
    "model": "sandesh-mock-engine-v1",
    "metadata": {"mock": True},
}


def _make_http_response(data: dict, code: int = 200, headers: dict | None = None):
    """Helper to simulate urllib response."""
    body = json.dumps(data).encode("utf-8")
    mock_resp = MagicMock()
    mock_resp.read.return_value = body
    mock_resp.code = code
    mock_resp.headers = headers or {}
    mock_resp.__enter__.return_value = mock_resp
    return mock_resp


@pytest.fixture
def other_comm_user(db):
    return User.objects.create_user(
        email="other_comm_ai@sandesh.gov.in",
        password="ValidPassword123!",
        full_name="Other Comm User",
        status=UserStatus.ACTIVE,
        role=UserRole.COMMUNICATION_TEAM,
    )


@pytest.fixture
def draft_campaign(db, comm_user):
    """A campaign in DRAFT status owned by comm_user."""
    return Campaign.objects.create(
        code="CMP-2026-00001",
        title="Dengue Awareness Drive",
        category=CampaignCategory.HEALTH_AWARENESS,
        objectives="Inspect standing water weekly to prevent vector borne dengue transmission.",
        status=CampaignStatus.DRAFT,
        created_by=comm_user,
    )


@pytest.fixture
def approved_campaign(db, comm_user):
    """A campaign in APPROVED status."""
    return Campaign.objects.create(
        code="CMP-2026-00002",
        title="Emergency Cyclone Alert",
        category=CampaignCategory.EMERGENCY_ALERT,
        objectives="Evacuate coastal belt safely.",
        status=CampaignStatus.APPROVED,
        created_by=comm_user,
    )


# -----------------------------------------------------------------------------
# 1. Authentication & Permissions
# -----------------------------------------------------------------------------

def test_ai_generate_requires_authentication(draft_campaign):
    """Unauthenticated call to /generate must return 401."""
    client = APIClient()
    url = f"/api/v1/campaigns/{draft_campaign.pk}/generate"
    response = client.post(url, data={})
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_ai_generate_forbidden_for_user_without_permission(draft_campaign, comm_user):
    """User without campaigns.create or campaigns.manage must get 403."""
    with patch("apps.campaigns.permissions.user_has_permission", return_value=False):
        client = APIClient()
        client.force_authenticate(user=comm_user)
        url = f"/api/v1/campaigns/{draft_campaign.pk}/generate"
        response = client.post(url, data={})
        assert response.status_code == status.HTTP_403_FORBIDDEN


def test_ai_generate_forbidden_for_other_user_draft(draft_campaign, other_comm_user):
    """A creator cannot trigger generation for another creator's draft."""
    client = APIClient()
    client.force_authenticate(user=other_comm_user)
    url = f"/api/v1/campaigns/{draft_campaign.pk}/generate"
    response = client.post(url, data={})
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_ai_generate_allowed_for_manager_on_any_draft(draft_campaign, manager_user):
    """Campaign manager can trigger generation on any draft."""
    with patch("urllib.request.urlopen") as mock_urlopen:
        mock_urlopen.return_value = _make_http_response(MOCK_AI_SERVICE_RESPONSE)
        client = APIClient()
        client.force_authenticate(user=manager_user)
        url = f"/api/v1/campaigns/{draft_campaign.pk}/generate"
        response = client.post(url, data={}, format="json")
        assert response.status_code == status.HTTP_200_OK


# -----------------------------------------------------------------------------
# 2. Status Guard (Draft Only)
# -----------------------------------------------------------------------------

def test_ai_generate_rejected_for_non_draft_campaign(approved_campaign, comm_user):
    """Generation is rejected if campaign is not in DRAFT status (e.g. APPROVED)."""
    client = APIClient()
    client.force_authenticate(user=comm_user)
    url = f"/api/v1/campaigns/{approved_campaign.pk}/generate"
    response = client.post(url, data={})
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "only allowed for draft campaigns" in response.json()["error"]["message"]


# -----------------------------------------------------------------------------
# 3. Successful Generation & Audit Logging
# -----------------------------------------------------------------------------

@patch("urllib.request.urlopen")
def test_ai_generate_success_mock_service(mock_urlopen, draft_campaign, comm_user):
    """Successful generation returns structured preview and records an audit log."""
    mock_urlopen.return_value = _make_http_response(MOCK_AI_SERVICE_RESPONSE)

    client = APIClient()
    client.force_authenticate(user=comm_user)
    url = f"/api/v1/campaigns/{draft_campaign.pk}/generate"
    payload = {
        "instructions": "Focus on suburban areas and free clinic checkups",
        "action_type": "generate",
        "channels": ["EMAIL", "SMS", "WHATSAPP"],
        "tone": "empathetic",
    }
    response = client.post(url, data=payload, format="json")

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["campaign_title"] == "Polio Immunization Drive 2026"
    assert data["subject"] == "Protect your child: Free Polio Camp this Sunday"
    assert "variants" in data
    assert len(data["variants"]) == 3
    assert "placeholders" in data

    # Verify campaign was NOT modified
    draft_campaign.refresh_from_db()
    assert draft_campaign.status == CampaignStatus.DRAFT

    # Verify audit log was written
    log = AuditLog.objects.filter(
        action=AuditAction.CAMPAIGN_AI_GENERATE,
        entity_id=str(draft_campaign.pk),
    ).first()
    assert log is not None
    assert log.actor == comm_user


# -----------------------------------------------------------------------------
# 4. Error Handling: 429 Throttled with Retry-After
# -----------------------------------------------------------------------------

@patch("urllib.request.urlopen")
def test_ai_generate_rate_limit_propagates_429(mock_urlopen, draft_campaign, comm_user):
    """When upstream AI service returns 429, API returns 429 with Retry-After header."""
    err_body = json.dumps({"detail": "Rate limit exceeded"}).encode("utf-8")
    mock_urlopen.side_effect = urllib.error.HTTPError(
        url="http://test/generate",
        code=429,
        msg="Too Many Requests",
        hdrs={"Retry-After": "42"},
        fp=io.BytesIO(err_body),
    )

    client = APIClient()
    client.force_authenticate(user=comm_user)
    url = f"/api/v1/campaigns/{draft_campaign.pk}/generate"
    response = client.post(url, data={})

    assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    assert "Retry-After" in response.headers
    assert response.headers["Retry-After"] == "42"


# -----------------------------------------------------------------------------
# 5. Upstream 502 / 504 Error Envelope Handling
# -----------------------------------------------------------------------------

@patch("urllib.request.urlopen")
def test_ai_generate_upstream_unreachable_returns_502(mock_urlopen, draft_campaign, comm_user):
    """When upstream service connection fails, API returns 502 Bad Gateway."""
    mock_urlopen.side_effect = urllib.error.URLError("Connection refused")

    client = APIClient()
    client.force_authenticate(user=comm_user)
    url = f"/api/v1/campaigns/{draft_campaign.pk}/generate"
    response = client.post(url, data={})

    assert response.status_code == status.HTTP_502_BAD_GATEWAY
    assert response.json()["error"]["code"] == "bad_gateway"
