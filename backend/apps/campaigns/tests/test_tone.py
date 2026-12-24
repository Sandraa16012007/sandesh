import io
import json
from datetime import timedelta
from unittest.mock import patch
from urllib.error import HTTPError

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole, UserStatus
from apps.campaigns.models import (
    Campaign,
    CampaignCategory,
    CampaignStatus,
    ContentAnalysis,
    GeneratedContent,
)
from apps.segments.models import Segment

LANGUAGE_COPY = {
    "en": "Please utilize this page before 10 AM, {{recipient_name}}.",
    "hi": "कृपया यह पृष्ठ देखें, {{recipient_name}}।",
    "ml": "ഈ പേജ് കാണുക, {{recipient_name}}.",
    "bn": "এই পৃষ্ঠাটি দেখুন, {{recipient_name}}।",
    "mr": "हे पृष्ठ पहा, {{recipient_name}}.",
}
TONE = {
    key: {"level": "moderate", "evidence": "One example signal.", "guidance": "Check approved copy."}
    for key in ("urgency", "formality", "clarity", "empathy", "actionable_language")
}


@pytest.fixture
def draft(db, comm_user):
    campaign = Campaign.objects.create(
        code="CMP-2026-00410", title="Public notice", category=CampaignCategory.PUBLIC_AWARENESS, created_by=comm_user,
    )
    return campaign.generated_content.create(
        generation_request=campaign.generation_requests.create(author=comm_user, operation="generate"),
        payload={
            "campaign_title": "Public notice", "subject": "New hours", "content": LANGUAGE_COPY["en"],
            "category": campaign.category, "provider": "mock", "model": "test-generation", "placeholders": ["recipient_name"],
            "estimated_reading_time_seconds": 3,
            "variants": [{"channel": "SMS", "subject": None, "content": "Updated hours", "char_count": 13}],
        },
    )


@pytest.fixture
def api(comm_user):
    client = APIClient()
    client.force_authenticate(comm_user)
    return client


@pytest.fixture
def upstream(settings):
    def respond(request, timeout):
        assert request.get_header("X-service-token") == settings.AI_SERVICE_TOKEN
        assert timeout == settings.AI_SERVICE_TIMEOUT_SECONDS
        data = json.loads(request.data)
        if request.full_url.endswith("/sentiment"):
            result = {
                "rules_version": 1, "language": data["language"], "tone": TONE,
                "sentiment": {"label": "neutral", "method": "english_rules", "confidence": None, "confidence_kind": None,
                              "model": "test", "revision": None, "analysis_language": "en", "limitations": ["Heuristic"]},
                "suggestions": [], "limitations": ["Writing signals for review"],
            }
        else:
            assert request.full_url.endswith("/optimize")
            assert data["method"] == "local"
            result = {
                "rules_version": 1, "method": "local", "model": "sandesh-tone-rules-v1",
                "copy": {**data["copy"], "content": data["copy"]["content"].replace("Please utilize", "Please use")},
                "applied_rules": ["plain_use"], "before_tone": TONE, "after_tone": TONE,
            }
        return io.BytesIO(json.dumps(result).encode())

    with patch("apps.campaigns.tone.urlopen", side_effect=respond) as mock:
        yield mock


def copy_url(copy):
    return f"/api/v1/campaigns/{copy.campaign_id}/generated-content/{copy.pk}"


@pytest.mark.parametrize("language", LANGUAGE_COPY)
def test_analysis_cache_uses_saved_language_and_revision(draft, api, upstream, language):
    if language == "en":
        source = draft
    else:
        source = draft.translations.create(
            campaign=draft.campaign, language=language, source_version=draft.version,
            generation_request=draft.campaign.generation_requests.create(author=draft.generation_request.author, operation="translate"),
            payload={**draft.payload, "content": LANGUAGE_COPY[language]},
        )
    url = f"{copy_url(source)}/sentiment"
    assert api.post(url, {"language": "en"}, format="json").status_code == 400
    analyzed = api.post(url, {}, format="json")
    assert analyzed.status_code == 200, analyzed.data
    assert not analyzed.data["cached"] and analyzed.data["content_id"] == source.pk
    assert analyzed.data["language"] == language and len(analyzed.data["source_hash"]) == 64
    assert json.loads(upstream.call_args.args[0].data) == {
        "language": language, "category": draft.campaign.category,
        "copy": {"subject": draft.payload["subject"], "content": LANGUAGE_COPY[language]},
    }
    assert api.post(url).data["cached"]
    upstream.assert_called_once()
    source.analysis_reports.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert not api.post(url).data["cached"]
    assert source.analysis_reports.count() == 1 and upstream.call_count == 2


def test_optimization_and_manual_versions_preserve_comparison_and_source(draft, api, upstream):
    url = f"{copy_url(draft)}/optimizations"
    response = api.post(url, {}, format="json", HTTP_IDEMPOTENCY_KEY="local-optimization-1")
    assert response.status_code == 201, response.data
    first = response.json()
    assert first["status"] == "OPTIMIZED" and first["method"] == "local"
    assert first["optimization_source_id"] == draft.pk and first["source_version"] == 1
    assert first["comparison"] == {
        "before_content_id": draft.pk, "before": {"subject": "New hours", "content": draft.payload["content"]},
        "after": {"subject": "New hours", "content": LANGUAGE_COPY["en"].replace("utilize", "use")},
        "changed_fields": ["content"], "before_tone": TONE, "after_tone": TONE,
    }
    assert first["variants"] == draft.payload["variants"]
    assert api.post(url, {}, format="json", HTTP_IDEMPOTENCY_KEY="local-optimization-1").json()["id"] == first["id"]
    upstream.assert_called_once()
    changes = {"method": "manual", "parent_id": first["id"], "copy": {"subject": "Updated hours", "content": first["content"]}}
    invalid = {**changes, "copy": {"subject": "Updated", "content": "Unsupported {{unknown_field}}"}}
    assert api.post(url, invalid, format="json").status_code == 400
    edited = api.post(url, changes, format="json")
    assert edited.status_code == 201, edited.data
    assert edited.data["version"] == 2 and edited.data["parent_id"] == first["id"]
    assert edited.data["comparison"]["before_content_id"] == first["id"]
    assert edited.data["comparison"]["changed_fields"] == ["subject"]
    assert api.post(url, changes, format="json").status_code == 409
    assert api.get(url).data["count"] == 2
    assert api.get(copy_url(draft).rsplit("/", 1)[0]).data["count"] == 1
    assert api.post(f"{copy_url(draft).rsplit('/', 1)[0]}/{edited.data['id']}/sentiment").status_code == 200
    assert api.post(f"{copy_url(draft)}/sentiment").status_code == 200
    assert ContentAnalysis.objects.count() == 2
    draft.refresh_from_db()
    assert draft.payload["content"] == LANGUAGE_COPY["en"]
    assert not draft.review_status and draft.campaign.status == CampaignStatus.DRAFT


def test_optimization_on_personalization_and_stale_source(draft, api, upstream):
    segment = Segment.objects.create(name="Students")
    personalized = draft.personalizations.create(
        campaign=draft.campaign, status=GeneratedContent.Status.PERSONALIZED, source_version=1, payload=draft.payload,
        generation_request=draft.campaign.generation_requests.create(operation="personalize", parameters={"segment_id": segment.pk}),
    )
    url = f"{copy_url(personalized)}/optimizations"
    assert api.post(url).data["optimization_source_id"] == personalized.pk
    assert api.patch(copy_url(draft), {"subject": "Revised source"}, format="json").status_code == 201
    assert api.post(url).status_code == 409
    assert api.get(url).data["count"] == 1


def test_permissions_and_shared_quota_propagation(draft, api, upstream, manager_user):
    url = f"{copy_url(draft)}/optimizations"
    assert APIClient().post(url).status_code == 401
    assert APIClient().post(f"{copy_url(draft)}/sentiment").status_code == 401
    non_owner = User.objects.create_user(
        email="other-writer@example.org", full_name="Other Writer", status=UserStatus.ACTIVE, role=UserRole.COMMUNICATION_TEAM,
    )
    api.force_authenticate(non_owner)
    assert api.post(url).status_code == 201
    assert api.post(f"{copy_url(draft)}/sentiment").status_code == 200
    api.force_authenticate(manager_user)
    another = Campaign.objects.create(code="CMP-2026-00411", title="Another", created_by=manager_user)
    wrong = f"/api/v1/campaigns/{another.pk}/generated-content/{draft.pk}"
    assert api.post(f"{wrong}/sentiment").status_code == 404
    assert api.post(f"{wrong}/optimizations").status_code == 404
    Campaign.objects.filter(pk=draft.campaign_id).update(status=CampaignStatus.APPROVED)
    assert api.post(url).status_code == 400
    Campaign.objects.filter(pk=draft.campaign_id).update(status=CampaignStatus.DRAFT)
    upstream.side_effect = HTTPError("http://test/v1/optimize", 429, "Busy", {"Retry-After": "21"}, io.BytesIO())
    limited = api.post(url, {"method": "gemini"}, format="json")
    assert limited.status_code == 429 and limited["Retry-After"] == "21"
    assert draft.optimizations.count() == 1
