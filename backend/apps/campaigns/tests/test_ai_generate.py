"""
Tests for Campaign AI Content Generation endpoint (Milestone 2 Phase 2).
POST /api/v1/campaigns/{id}/generate
"""
import io
import json
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import MagicMock, patch

import pytest
from django.db import ProgrammingError, connection, connections
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole, UserStatus
from apps.audit_logs.constants import AuditAction
from apps.audit_logs.models import AuditLog
from apps.campaigns.models import Campaign, CampaignCategory, CampaignStatus, GeneratedContent, GenerationRequest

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


def test_ai_generate_allowed_for_other_user_draft(draft_campaign, other_comm_user):
    """Communication team members can trigger generation for any draft campaign."""
    with patch("urllib.request.urlopen") as mock_urlopen:
        mock_urlopen.return_value = _make_http_response(MOCK_AI_SERVICE_RESPONSE)
        client = APIClient()
        client.force_authenticate(user=other_comm_user)
        url = f"/api/v1/campaigns/{draft_campaign.pk}/generate"
        response = client.post(url, data={}, format="json")
        assert response.status_code == status.HTTP_200_OK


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
# 2. Status Guard (Before Approval)
# -----------------------------------------------------------------------------

def test_ai_generate_rejected_after_campaign_approval(approved_campaign, comm_user, manager_user):
    client = APIClient()
    client.force_authenticate(user=comm_user)
    url = f"/api/v1/campaigns/{approved_campaign.pk}/generate"
    assert client.post(url, data={}).status_code == status.HTTP_403_FORBIDDEN
    client.force_authenticate(user=manager_user)
    response = client.post(url, data={})
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "only allowed before campaign approval" in response.json()["error"]["message"]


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
    assert not GenerationRequest.objects.exists()

@pytest.mark.parametrize(("http_status", "code", "message"), [
    (429, "gemini_quota_exhausted", "project quota"),
    (503, "gemini_unavailable", "Gemini is temporarily unavailable"),
    (503, "gemini_configuration", "check the API key"),
    (504, "gemini_timeout", "too long"),
])
def test_generation_shows_sanitized_gemini_status(upstream, draft_campaign, generation_client, http_status, code, message):
    upstream.side_effect = urllib.error.HTTPError(
        "http://test/generate", http_status, "Provider error", {},
        io.BytesIO(json.dumps({"detail": {"code": code, "message": "private provider detail"}}).encode()),
    )
    response = generation_client.post(f"/api/v1/campaigns/{draft_campaign.pk}/generate", {})
    assert response.status_code == http_status
    assert response.data["error"]["code"] == code
    assert message in response.data["error"]["message"]
    assert "private provider detail" not in str(response.data)
    assert "Retry-After" not in response.headers
    assert not GenerationRequest.objects.exists()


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


@pytest.fixture
def generation_client(comm_user):
    client = APIClient()
    client.force_authenticate(user=comm_user)
    return client


@pytest.fixture
def upstream():
    with patch("urllib.request.urlopen") as urlopen:
        urlopen.return_value = _make_http_response({
            **MOCK_AI_SERVICE_RESPONSE, "prompt_type": "awareness", "prompt_version": "1",
        })
        yield urlopen


def test_saved_draft_versions(generation_client, upstream, draft_campaign, comm_user):
    url = f"/api/v1/campaigns/{draft_campaign.pk}"
    original = generation_client.post(f"{url}/generate", {
        "tone": "empathetic", "prompt_type": "awareness",
    }, format="json", HTTP_IDEMPOTENCY_KEY="generate-1")
    assert original.status_code == 200, original.data
    root = original.json()
    assert root["author_id"] == comm_user.pk
    assert root["status"] == "DRAFT"
    assert root["version"] == 1
    assert root["parent_id"] is None
    assert root["prompt_version"] == "1"
    record = GenerationRequest.objects.get(pk=root["generation_request_id"])
    assert record.author == comm_user and record.campaign == draft_campaign
    assert record.result.payload["content"] == root["content"]

    detail_url = f"{url}/generated-content/{root['id']}"
    changes = {
        "content": "Updated public notice for {{city}}.",
        "subject": "Notice for {{state}}",
        "variants": [{"channel": "SMS", "content": "Notice for {{city}}."}],
    }
    revision = generation_client.patch(detail_url, changes, format="json", HTTP_IDEMPOTENCY_KEY="revise-1")
    assert revision.status_code == 201, revision.data
    edited = revision.json()
    assert edited["version"] == 2
    assert edited["parent_id"] == root["id"]
    assert edited["operation"] == "revise"
    assert edited["placeholders"] == ["city", "state"]
    assert edited["variants"][0]["char_count"] == len(changes["variants"][0]["content"])
    assert upstream.call_count == 1
    replay = generation_client.patch(detail_url, changes, format="json", HTTP_IDEMPOTENCY_KEY="revise-1")
    assert replay.json() == edited
    assert generation_client.patch(detail_url, changes, format="json").status_code == 409
    assert generation_client.get(detail_url).json() == root

    regenerate_url = f"{url}/generated-content/{edited['id']}/regenerate"
    regenerated = generation_client.post(regenerate_url, {}, format="json", HTTP_IDEMPOTENCY_KEY="regenerate-1")
    assert regenerated.status_code == 201, regenerated.data
    replacement = regenerated.json()
    assert replacement["version"] == 3
    assert replacement["parent_id"] == edited["id"]
    assert replacement["operation"] == "regenerate"
    sent = json.loads(upstream.call_args.args[0].data)
    assert sent["prompt_type"] == "awareness" and sent["tone"] == "empathetic"
    assert "alternative" in sent["key_points"][0]
    replay = generation_client.post(regenerate_url, {}, format="json", HTTP_IDEMPOTENCY_KEY="regenerate-1")
    assert replay.json() == replacement
    assert upstream.call_count == 2
    assert GeneratedContent.objects.count() == GenerationRequest.objects.count() == 3
    assert generation_client.get(f"{url}/generated-content").json()["results"] == [replacement, edited, root]


def test_generation_key_replays_and_conflicts(generation_client, upstream, draft_campaign):
    url = f"/api/v1/campaigns/{draft_campaign.pk}/generate"
    first = generation_client.post(url, {}, format="json", HTTP_IDEMPOTENCY_KEY="same")
    retry = generation_client.post(url, {}, format="json", HTTP_IDEMPOTENCY_KEY="same")
    conflict = generation_client.post(url, {"tone": "formal"}, format="json", HTTP_IDEMPOTENCY_KEY="same")
    assert first.status_code == retry.status_code == 200
    assert retry.json() == first.json()
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "idempotency_conflict"
    assert upstream.call_count == GeneratedContent.objects.count() == 1


@pytest.mark.parametrize("headers", [{}, {"HTTP_IDEMPOTENCY_KEY": "studio-missing-migration"}])
def test_unmigrated_draft_storage_fails_before_provider(generation_client, upstream, draft_campaign, headers):
    url = f"/api/v1/campaigns/{draft_campaign.pk}/generate"
    with patch.object(GenerationRequest, "save", side_effect=ProgrammingError(
        'relation "campaigns_generationrequest" does not exist'
    )):
        response = generation_client.post(url, {}, format="json", **headers)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "draft_storage_unavailable"
    upstream.assert_not_called()


@pytest.mark.django_db(transaction=True)
def test_concurrent_generation_replays_one_version(upstream, draft_campaign, comm_user):
    if not connection.features.has_select_for_update:
        pytest.skip("Requires database row locks.")

    upstream_entered = Event()
    release_upstream = Event()
    second_started = Event()
    url = f"/api/v1/campaigns/{draft_campaign.pk}/generate"

    def generate_in_thread():
        try:
            client = APIClient()
            client.force_authenticate(user=comm_user)
            return client.post(url, {}, format="json", HTTP_IDEMPOTENCY_KEY="concurrent")
        finally:
            connections.close_all()

    def wait_at_upstream(*args, **kwargs):
        upstream_entered.set()
        assert release_upstream.wait(timeout=10)
        return upstream.return_value

    def replay_in_thread():
        second_started.set()
        return generate_in_thread()

    upstream.side_effect = wait_at_upstream
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(generate_in_thread)
        try:
            assert upstream_entered.wait(timeout=10)
            second = pool.submit(replay_in_thread)
            assert second_started.wait(timeout=10)
        finally:
            release_upstream.set()
        first_response, second_response = first.result(timeout=10), second.result(timeout=10)

    assert first_response.status_code == second_response.status_code == 200
    assert first_response.json() == second_response.json()
    assert upstream.call_count == GeneratedContent.objects.count() == GenerationRequest.objects.count() == 1


def test_generation_rejects_malformed_output_and_allows_key_retry(generation_client, upstream, draft_campaign):
    url = f"/api/v1/campaigns/{draft_campaign.pk}/generate"
    valid_response = upstream.return_value
    upstream.return_value = _make_http_response({**MOCK_AI_SERVICE_RESPONSE, "content": "{{unknown}}"})
    failed = generation_client.post(url, {}, format="json", HTTP_IDEMPOTENCY_KEY="retry")
    assert failed.status_code == 502
    assert not GenerationRequest.objects.exists()
    assert not GeneratedContent.objects.exists()
    assert not AuditLog.objects.filter(action=AuditAction.CAMPAIGN_AI_GENERATE).exists()
    upstream.return_value = valid_response
    assert generation_client.post(url, {}, format="json", HTTP_IDEMPOTENCY_KEY="retry").status_code == 200
    assert GenerationRequest.objects.count() == 1


@pytest.mark.parametrize("data", [
    {}, {"content": "  "}, {"content": "Hello {{unknown}}"}, {"status": "APPROVED"},
    {"variants": [{"channel": "SMS", "content": "x" * 161}]},
    {"variants": [{"channel": "EMAIL", "content": "Missing subject"}]},
    {"variants": [{"channel": "SMS", "content": "One"}, {"channel": "SMS", "content": "Two"}]},
])
def test_manual_revision_validation(generation_client, upstream, draft_campaign, data):
    url = f"/api/v1/campaigns/{draft_campaign.pk}"
    original = generation_client.post(f"{url}/generate", {}, format="json").json()
    response = generation_client.patch(f"{url}/generated-content/{original['id']}", data, format="json")
    assert response.status_code == 400, response.data
    assert GeneratedContent.objects.count() == upstream.call_count == 1


def test_saved_content_access(generation_client, upstream, draft_campaign, approved_campaign, other_comm_user):
    url = f"/api/v1/campaigns/{draft_campaign.pk}"
    original = generation_client.post(f"{url}/generate", {}, format="json").json()
    version_id = original["id"]
    detail = f"{url}/generated-content/{version_id}"
    assert APIClient().get(detail).status_code == 401
    approved_campaign.status = CampaignStatus.DRAFT
    approved_campaign.save(update_fields=["status"])
    outside = f"/api/v1/campaigns/{approved_campaign.pk}/generated-content/{version_id}"
    assert generation_client.get(outside).status_code == 404
    assert generation_client.patch(outside, {"subject": "New title"}, format="json").status_code == 404
    assert generation_client.post(f"{outside}/regenerate", {}, format="json").status_code == 404

    other = APIClient()
    other.force_authenticate(user=other_comm_user)
    assert other.get(detail).status_code == 200
    assert other.post(f"{detail}/regenerate", {}, format="json").status_code == 201
    assert other.patch(detail, {"subject": "New title"}, format="json").status_code == 409
    assert GeneratedContent.objects.count() == 2

    draft_campaign.status = CampaignStatus.APPROVED
    draft_campaign.save(update_fields=["status"])
    assert generation_client.get(detail).status_code == 200
    assert other.patch(detail, {"subject": "New title"}, format="json").status_code == 403
    assert generation_client.patch(detail, {"subject": "New title"}, format="json").status_code == 403
    assert GeneratedContent.objects.count() == 2
    assert upstream.call_count == 2
