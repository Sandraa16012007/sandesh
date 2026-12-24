import io
import json
from datetime import date
from unittest.mock import Mock, patch

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole, UserStatus
from apps.audience.models import AudienceMember
from apps.campaigns.models import (
    Campaign,
    CampaignCategory,
    CampaignStatus,
    GeneratedContent,
    GenerationRequest,
)
from apps.masters.models import Occupation
from apps.segments.models import Segment
from apps.segments.profiles import build_audience_profile


@pytest.fixture
def draft(db, comm_user):
    campaign = Campaign.objects.create(
        code="CMP-2026-00401", title="Health notice", category=CampaignCategory.HEALTH_AWARENESS, created_by=comm_user,
    )
    return campaign.generated_content.create(
        generation_request=campaign.generation_requests.create(author=comm_user, operation="generate"),
        payload={
            "campaign_title": "Health notice",
            "subject": "Clinic hours",
            "content": "For further information, visit https://example.org/clinic, {{ recipient_name }}.",
            "variants": [{"channel": "SMS", "subject": None, "content": "Visit at 10 AM.", "char_count": 15}],
            "placeholders": ["recipient_name"],
            "category": campaign.category,
            "provider": "mock",
            "model": "generation-test",
            "estimated_reading_time_seconds": 3,
        },
    )


@pytest.fixture
def targets(db):
    student, _ = Occupation.objects.get_or_create(name="Student")
    return [
        Segment.objects.create(
            name="Recipient Private Name", description="secret@example.org",
            rules={"version": 1, "filters": {"occupation_ids": [student.pk], "cities": ["Private city"]}},
        ),
        Segment.objects.create(name="Older residents", rules={"version": 1, "filters": {"age_min": 60}}),
    ]


@pytest.fixture
def client(comm_user):
    client = APIClient()
    client.force_authenticate(comm_user)
    return client


@pytest.fixture
def upstream(settings):
    def personalize(request, timeout):
        assert request.get_header("X-service-token") == settings.AI_SERVICE_TOKEN
        assert request.full_url.endswith("/v1/personalize")
        assert timeout == settings.AI_SERVICE_TIMEOUT_SECONDS
        data = json.loads(request.data)
        results = [
            {"target": index, "texts": {**data["texts"], "content": f"{audience['group']}: {data['texts']['content']}"}}
            for index, audience in enumerate(data["audiences"], start=1)
        ]
        return io.BytesIO(json.dumps({"method": "local", "rules_version": 1, "results": results}).encode())

    with patch("apps.campaigns.personalization.urlopen", side_effect=personalize) as mock:
        yield mock


def draft_url(draft):
    return f"/api/v1/campaigns/{draft.campaign_id}/generated-content/{draft.pk}"


def test_batch_profiles_privacy_and_version_history(draft, targets, client, upstream, state, language):
    AudienceMember.objects.create(
        full_name=targets[0].name, email=targets[0].description, city="Private city", phone="+919876543210",
        state=state, preferred_language=language, consent_given=True, date_of_birth=date(2005, 1, 17),
        occupation_id=targets[0].rules["filters"]["occupation_ids"][0],
    )
    url = f"{draft_url(draft)}/personalizations"
    segment_ids = [segment.pk for segment in targets]
    response = client.post(url, {"segment_ids": segment_ids}, format="json")
    assert response.status_code == 201, response.data
    upstream.assert_called_once()
    request = json.loads(upstream.call_args.args[0].data)
    assert request == {
        "method": "local", "category": "HEALTH_AWARENESS",
        "audiences": [{"group": "students", "basis": "segment_filter"},
                      {"group": "older_adults", "basis": "segment_filter"}],
        "texts": {"campaign_title": draft.payload["campaign_title"], "subject": draft.payload["subject"],
                  "content": draft.payload["content"], "SMS.content": "Visit at 10 AM."},
    }
    first, second = response.json()["results"]
    assert first["content"] != second["content"]
    for variation, segment_id, profile in zip((first, second), segment_ids, request["audiences"]):
        assert variation["segment_id"] == segment_id and variation["audience_profile"] == profile
        assert variation["method"] == "local" and variation["status"] == "PERSONALIZED"
        assert variation["operation"] == "personalize" and variation["author_id"] == draft.generation_request.author_id
        assert variation["source_version"] == 1 and variation["personalization_source_id"] == draft.pk
        assert len(variation["source_hash"]) == 64
        assert variation["version"] == 1 and variation["parent_id"] is None
        assert variation["metadata"] == {"rules_version": 1, "changed_fields": ["content"]}
        assert "{{ recipient_name }}" in variation["content"]
    repeated = client.post(url, {"segment_ids": segment_ids[:1]}, format="json").json()["results"][0]
    assert repeated["version"] == 2 and repeated["parent_id"] == first["id"]
    assert repeated["source_hash"] == first["source_hash"]
    assert client.get(url).json()["count"] == 3
    assert client.get(draft_url(draft).rsplit("/", 1)[0]).json()["count"] == 1
    assert client.get(f"{draft_url(draft).rsplit('/', 1)[0]}/{first['id']}").status_code == 404
    revision = client.patch(draft_url(draft), {"subject": "New clinic hours"}, format="json")
    assert revision.status_code == 201
    assert client.post(url, {"segment_ids": segment_ids}, format="json").status_code == 409
    assert client.get(url).json()["count"] == 3
    new_source_url = f"{draft_url(draft).rsplit('/', 1)[0]}/{revision.json()['id']}/personalizations"
    new_source = client.post(new_source_url, {"segment_ids": segment_ids[:1]}, format="json").json()["results"][0]
    assert new_source["source_version"] == 2 and new_source["version"] == 1
    assert new_source["source_hash"] != first["source_hash"]


def test_aggregation_uses_eligible_members_and_suppresses_small_groups(active_segment, state, language):
    farmer, _ = Occupation.objects.get_or_create(name="Farmer")
    base = {"state": state, "preferred_language": language, "occupation": farmer}
    AudienceMember.objects.bulk_create([
        AudienceMember(full_name=f"Farmer {index}", email=f"farmer{index}@example.org", consent_given=True, **base)
        for index in range(9)
    ])
    AudienceMember.objects.create(
        full_name="Opted-out farmer", email="opted-out@example.org", consent_given=True, is_unsubscribed=True, **base,
    )
    assert build_audience_profile(active_segment) == {"group": "general", "basis": "general"}
    AudienceMember.objects.create(full_name="Eligible farmer", email="eligible@example.org", consent_given=True, **base)
    assert build_audience_profile(active_segment) == {"group": "farmers", "basis": "aggregate"}
    AudienceMember.objects.bulk_create([
        AudienceMember(full_name=f"Member {index}", email=f"general{index}@example.org",
                       state=state, preferred_language=language, consent_given=True)
        for index in range(3)
    ])
    assert build_audience_profile(active_segment) == {"group": "general", "basis": "general"}


def test_generate_only_sends_allowlisted_segment_group(draft, targets, client):
    draft.campaign.segment = targets[0]
    draft.campaign.save(update_fields=["segment"])
    response = Mock()
    response.read.return_value = json.dumps(draft.payload).encode()
    with patch("urllib.request.urlopen", return_value=Mock(__enter__=Mock(return_value=response), __exit__=Mock())) as upstream:
        result = client.post(f"/api/v1/campaigns/{draft.campaign_id}/generate", {}, format="json")
    assert result.status_code == 200
    data = json.loads(upstream.call_args.args[0].data)
    assert data["audience_profile"] == {"target_group": "students", "language": "en"}
    assert targets[0].name not in json.dumps(data)


@pytest.mark.parametrize("payload", [
    {"segment_ids": []}, {"segment_ids": [1, 1]}, {"segment_ids": list(range(1, 12))},
    {"segment_ids": [-1]}, {"segment_ids": [1], "method": "gemini"}, {"segment_ids": [1], "email": "secret"},
])
def test_invalid_personalization_requests(draft, client, upstream, payload):
    assert client.post(f"{draft_url(draft)}/personalizations", payload, format="json").status_code == 400
    upstream.assert_not_called()


def test_personalization_source_segments_and_permissions(draft, targets, archived_segment, client, manager_user, upstream):
    url = f"{draft_url(draft)}/personalizations"
    payload = {"segment_ids": [targets[0].pk]}
    assert APIClient().post(url, payload, format="json").status_code == 401
    non_owner = User.objects.create_user(
        email="non-owner@example.org", full_name="Non owner", role=UserRole.COMMUNICATION_TEAM, status=UserStatus.ACTIVE,
    )
    client.force_authenticate(non_owner)
    assert client.post(url, payload, format="json").status_code == 201
    client.force_authenticate(manager_user)
    other = Campaign.objects.create(code="CMP-2026-00402", title="Other campaign", created_by=manager_user)
    wrong_campaign_url = f"/api/v1/campaigns/{other.pk}/generated-content/{draft.pk}/personalizations"
    assert client.post(wrong_campaign_url, payload, format="json").status_code == 404
    for segment_id in (archived_segment.pk, 2**63 - 1):
        assert client.post(url, {"segment_ids": [segment_id]}, format="json").status_code == 400
    Campaign.objects.filter(pk=draft.campaign_id).update(status=CampaignStatus.APPROVED)
    assert client.post(url, payload, format="json").status_code == 400
    assert upstream.call_count == 1
    Campaign.objects.filter(pk=draft.campaign_id).update(status=CampaignStatus.DRAFT)
    assert client.post(url, payload, format="json").status_code == 201


def test_bad_batch_response_cannot_partially_persist(draft, targets, client, upstream):
    valid_response = upstream.side_effect

    def remove_placeholder(*args, **kwargs):
        batch = json.load(valid_response(*args, **kwargs))
        batch["results"][1]["texts"]["content"] = "Copy without the original placeholder."
        return io.BytesIO(json.dumps(batch).encode())

    upstream.side_effect = remove_placeholder
    response = client.post(f"{draft_url(draft)}/personalizations", {"segment_ids": [s.pk for s in targets]}, format="json")
    assert response.status_code == 502
    assert not GeneratedContent.objects.filter(status=GeneratedContent.Status.PERSONALIZED).exists()
    assert not GenerationRequest.objects.filter(operation=GenerationRequest.Operation.PERSONALIZE).exists()
    upstream.assert_called_once()
