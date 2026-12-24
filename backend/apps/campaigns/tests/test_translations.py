import io
import json
from datetime import timedelta
from urllib.error import HTTPError
from unittest.mock import Mock

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.campaigns.models import Campaign, CampaignCategory, GeneratedContent, GenerationRequest, TranslationJob
from apps.campaigns.tasks import translate_job_step
from apps.campaigns.translation_jobs import begin_step, reserve_step


@pytest.fixture
def draft(db, comm_user):
    campaign = Campaign.objects.create(
        code="CMP-2026-00301", title="Public notice", category=CampaignCategory.PUBLIC_AWARENESS, created_by=comm_user,
    )
    return campaign.generated_content.create(
        generation_request=campaign.generation_requests.create(author=comm_user, operation="generate"),
        payload={
            "campaign_title": "Public notice",
            "subject": "Office hours",
            "content": "Hello {{ recipient_name }}. See https://example.org/info.",
            "variants": [{"channel": "SMS", "subject": None, "content": "Visit https://example.org/info.", "char_count": 31}],
            "placeholders": ["recipient_name"],
            "category": campaign.category,
            "provider": "mock",
            "model": "generation-test",
            "estimated_reading_time_seconds": 3,
        },
    )


@pytest.fixture
def client(comm_user):
    api = APIClient()
    api.force_authenticate(comm_user)
    return api


@pytest.fixture
def upstream(monkeypatch, settings):
    settings.AI_TRANSLATION_PROVIDER = "mock"

    def translate(request, timeout):
        assert request.get_header("X-service-token") == settings.AI_SERVICE_TOKEN
        assert request.full_url.endswith("/v1/translate")
        assert timeout == settings.AI_TRANSLATION_LANGUAGE_TIMEOUT_SECONDS + 30
        data = json.loads(request.data)
        assert data["source_language"] == "en"
        assert set(data["texts"]) == {"campaign_title", "subject", "content", "SMS.content"}
        results = [
            {"language": language, "status": "ok", "provider": settings.AI_TRANSLATION_PROVIDER,
             "models": [{"id": "translation-test", "revision": data.get("model_revision", "1")}],
             "texts": {key: f"[{language}] {text}" for key, text in data["texts"].items()}}
            if language != "bn" else {"language": language, "status": "error", "code": "model_unavailable"}
            for language in data["target_languages"]
        ]
        return io.BytesIO(json.dumps({"source_language": "en", "results": results}).encode())

    mock = Mock(side_effect=translate)
    monkeypatch.setattr("apps.campaigns.translations.urlopen", mock)
    return mock


def draft_url(draft):
    return f"/api/v1/campaigns/{draft.campaign_id}/generated-content/{draft.pk}"


def completed_results(client, url, languages):
    response = client.post(url, {"target_languages": languages}, format="json")
    assert response.status_code == 202
    job_url = response["Location"]
    assert client.get(f"{url}/jobs").json()["job"]["id"] == response.json()["id"]
    while step := reserve_step():
        translate_job_step.run(*step)
    rows = client.get(job_url).json()["job"]["results"]
    for row in rows:
        if row["status"] == "ok":
            row["translation"] = client.get(f"{url}/{row['translation_id']}").json()
    return rows


def test_save_partial_results_and_reuse_successes(draft, client, upstream):
    url = f"{draft_url(draft)}/translations"
    failed, *saved = completed_results(client, url, ["bn", "hi", "ml", "mr"])
    assert failed == {"language": "bn", "status": "error", "code": "model_unavailable"}
    assert [result["language"] for result in saved] == ["hi", "ml", "mr"]
    assert all(result["cached"] is False for result in saved)
    row = saved[0]["translation"]
    assert row["translation_source_id"] == draft.pk
    assert row["source_version"] == draft.version
    assert len(row["source_hash"]) == 64
    assert row["metadata"]["models"] == [{"id": "translation-test", "revision": "1"}]
    assert row["review_status"] == "pending" and row["created_at"] and not row["stale"]
    assert "{{ recipient_name }}" in row["content"]
    assert "https://example.org/info" in row["variants"][0]["content"]
    assert row["variants"][0]["char_count"] == len(row["variants"][0]["content"])
    assert client.get(url).json()["count"] == 3
    assert client.get(draft_url(draft).rsplit("/", 1)[0]).json()["count"] == 1
    assert client.get(draft_url(draft).rsplit("/", 1)[0] + f"/{row['id']}").status_code == 404
    assert draft.campaign.generation_requests.filter(operation=GenerationRequest.Operation.TRANSLATE).count() == 3

    replay = completed_results(client, url, ["hi"])[0]
    assert replay["translation"]["id"] == row["id"]
    assert replay["cached"]
    assert upstream.call_count == 4

    completed_results(client, url, ["hi", "bn"])
    request = upstream.call_args.args[0]
    assert json.loads(request.data)["target_languages"] == ["bn"]


@pytest.mark.parametrize("targets", [[], ["en"], ["ta"], ["hi", "hi"]])
def test_invalid_targets(draft, client, upstream, targets):
    assert client.post(f"{draft_url(draft)}/translations", {"target_languages": targets}, format="json").status_code == 400
    upstream.assert_not_called()


def test_scope_permissions_review_and_superseded_version(draft, client, upstream, manager_user):
    url = f"{draft_url(draft)}/translations"
    row = completed_results(client, url, ["hi"])[0]["translation"]
    detail = f"{url}/{row['id']}"
    assert APIClient().get(detail).status_code == 401
    review = {"review_status": "approved"}
    assert client.patch(detail, review, format="json").status_code == 403

    manager = APIClient()
    manager.force_authenticate(manager_user)
    approval = manager.patch(detail, review, format="json")
    assert approval.status_code == 200
    assert approval.json()["review_status"] == "approved"
    assert approval.json()["reviewed_by_id"] == manager_user.pk
    assert approval.json()["reviewed_at"]

    revision = client.patch(draft_url(draft), {"content": "New office hours."}, format="json")
    assert revision.status_code == 201
    assert client.get(detail).json()["stale"]
    assert manager.patch(detail, review, format="json").status_code == 409
    assert client.post(url, {"target_languages": ["hi"]}, format="json").status_code == 409
    assert upstream.call_count == 1
    new_source = GeneratedContent.objects.get(pk=revision.json()["id"])
    assert client.get(f"{draft_url(new_source)}/translations/{row['id']}").status_code == 404


def test_source_hash_change_marks_translation_stale(draft, client, upstream):
    url = f"{draft_url(draft)}/translations"
    row = completed_results(client, url, ["hi"])[0]["translation"]
    draft.payload["subject"] = "Changed subject"
    draft.save(update_fields=["payload"])
    assert client.get(f"{url}/{row['id']}").json()["stale"]
    result = completed_results(client, url, ["hi"])[0]
    assert not result["cached"]
    assert result["translation"]["source_hash"] != row["source_hash"]


def test_invalid_upstream_payload_is_controlled(draft, client, upstream):
    upstream.side_effect = None
    upstream.return_value = io.BytesIO(b'{"source_language":"en","results":[]}')
    result = completed_results(client, f"{draft_url(draft)}/translations", ["hi"])[0]
    assert result["code"] == "service_unavailable"
    assert draft.translations.count() == 0


def test_cache_isolated_when_configured_provider_changes(draft, client, upstream, settings):
    url = f"{draft_url(draft)}/translations"
    first = completed_results(client, url, ["hi"])[0]
    settings.AI_TRANSLATION_PROVIDER = "indictrans2"
    settings.AI_TRANSLATION_EN_INDIC_REVISION = "a" * 40
    second = completed_results(client, url, ["hi"])[0]
    assert second["translation"]["provider"] == "indictrans2"
    assert first["translation"]["id"] != second["translation"]["id"]
    assert not second["cached"]
    assert upstream.call_count == 2


def test_source_is_rechecked_after_inference(draft, client, upstream):
    original_call = upstream.side_effect

    def revise_during_inference(request, timeout):
        revision = client.patch(draft_url(draft), {"content": "Revised while translating."}, format="json")
        assert revision.status_code == 201
        return original_call(request, timeout)

    upstream.side_effect = revise_during_inference
    result = completed_results(client, f"{draft_url(draft)}/translations", ["hi"])[0]
    assert result["code"] == "stale_version"
    assert not draft.translations.exists()


def test_review_and_revise_translation_keep_unicode_and_review_history(draft, client, upstream, manager_user):
    url = f"{draft_url(draft)}/translations"
    first = completed_results(client, url, ["hi"])[0]["translation"]
    first_url = f"{url}/{first['id']}"
    manager = APIClient()
    manager.force_authenticate(manager_user)
    notes = "कृपया संदेश को सरल बनाएं।"
    review = manager.patch(first_url, {"review_status": "rejected", "review_notes": notes}, format="json")
    assert review.status_code == 200
    assert review.json()["review_notes"] == notes

    hindi = "नमस्कार {{recipient_name}}। https://example.org/info देखें।"
    edit = {"subject": "कार्यालय का समय", "content": hindi}
    save = client.post(f"{first_url}/revisions", edit, format="json")
    assert save.status_code == 201
    revised = save.json()
    assert revised["version"] == 2 and revised["is_latest"]
    assert revised["review_status"] == "pending" and revised["review_notes"] == ""
    assert revised["reviewed_at"] is None and revised["parent_id"] == first["id"]
    assert revised["translation_source_id"] == first["translation_source_id"] == draft.pk
    assert revised["source_hash"] == first["source_hash"]
    assert revised["content"] == hindi and revised["subject"] == edit["subject"]
    assert not client.get(first_url).json()["is_latest"]
    assert client.get(first_url).json()["review_notes"] == notes
    assert client.post(f"{first_url}/revisions", edit, format="json").status_code == 409
    assert manager.patch(first_url, {"review_status": "approved"}, format="json").status_code == 409

    current_url = f"{url}/{revised['id']}"
    approved = manager.patch(
        current_url, {"review_status": "approved", "review_notes": "Approved for this draft."}, format="json",
    )
    assert approved.status_code == 200
    assert client.get(current_url).json()["review_notes"] == "Approved for this draft."
    history = client.get(url).json()["results"]
    assert [(item["version"], item["review_status"]) for item in history] == [(2, "approved"), (1, "rejected")]
    replay = completed_results(client, url, ["hi"])[0]
    assert replay["cached"] and replay["translation"]["id"] == revised["id"]
    assert replay["translation"]["review_status"] == "approved"
    upstream.assert_called_once()


def test_edit_channel_translation_validates_scope_and_placeholders(draft, client, upstream, comm_user):
    url = f"{draft_url(draft)}/translations"
    first = completed_results(client, url, ["ml"])[0]["translation"]
    endpoint = f"{url}/{first['id']}/revisions"
    assert APIClient().post(endpoint, {"subject": "സമയം"}, format="json").status_code == 401
    assert client.post(endpoint, {"content": "Unsupported {{unknown_field}}"}, format="json").status_code == 400
    assert client.post(endpoint, {"channel": "EMAIL", "content": "Channel {{unknown_field}}"}, format="json").status_code == 400
    assert client.post(endpoint, {"channel": "SMS", "subject": "Message without subject"}, format="json").status_code == 400
    assert client.post(endpoint, {"subject": "  "}, format="json").status_code == 400

    other = Campaign.objects.create(code="CMP-2026-00302", title="Other campaign", created_by=comm_user)
    cross_campaign = endpoint.replace(f"/campaigns/{draft.campaign_id}/", f"/campaigns/{other.pk}/")
    assert client.post(cross_campaign, {"subject": "സമയം"}, format="json").status_code == 404

    message = "സന്ദർശിക്കുക https://example.org/info."
    response = client.post(endpoint, {"channel": "SMS", "content": message}, format="json")
    assert response.status_code == 201
    record = response.json()
    assert record["content"] == first["content"]
    assert record["variants"][0]["content"] == message
    assert record["variants"][0]["char_count"] == len(message)
    upstream.assert_called_once()


def test_submission_deduplicates_while_worker_is_running(draft, client, upstream):
    url = f"{draft_url(draft)}/translations"
    first = client.post(url, {"target_languages": ["ml", "hi"]}, format="json")
    assert first.status_code == 202 and first.json()["status"] == "queued"
    upstream.assert_not_called()
    original = upstream.side_effect

    def inference(request, timeout):
        replay = client.post(url, {"target_languages": ["hi", "ml"]}, format="json")
        assert replay.status_code == 202 and replay.json()["id"] == first.json()["id"]
        assert replay.json()["status"] == "running"
        assert reserve_step() is None
        return original(request, timeout)

    upstream.side_effect = inference
    reservation = reserve_step()
    translate_job_step.run(*reservation)
    translate_job_step.run(*reservation)  # Stale broker delivery.
    assert upstream.call_count == 1
    assert APIClient().get(first["Location"]).status_code == 401
    assert client.get(first["Location"]).json()["job"]["results"][0]["status"] == "ok"
    assert TranslationJob.objects.count() == 1


def test_timeout_is_not_retried_and_worker_loss_resumes_remaining_languages(draft, client, upstream):
    url = f"{draft_url(draft)}/translations"
    submitted = client.post(url, {"target_languages": ["hi", "ml", "mr"]}, format="json")
    original = upstream.side_effect
    upstream.side_effect = TimeoutError
    translate_job_step.run(*reserve_step())
    assert upstream.call_count == 1
    interrupted = reserve_step()
    assert begin_step(*interrupted, draft.campaign_id)[2] == "ml"
    TranslationJob.objects.filter(pk=submitted.json()["id"]).update(lease_until=timezone.now() - timedelta(seconds=1))
    upstream.side_effect = original
    next_step = reserve_step()
    translate_job_step.run(*interrupted)
    translate_job_step.run(*next_step)
    job = client.get(submitted["Location"]).json()["job"]
    assert job["status"] == "completed"
    assert [(step["status"], step.get("code")) for step in job["results"]] == [
        ("error", "translation_timeout"), ("error", "worker_interrupted"), ("ok", None),
    ]
    assert upstream.call_count == 2
    retry = client.post(url, {"target_languages": ["mr", "hi", "ml"], "retry_failed": True}, format="json")
    assert retry.json()["id"] == job["id"]
    assert [step["status"] for step in retry.json()["results"]] == ["queued", "queued", "ok"]


def test_only_confirmed_busy_is_retried(draft, client, upstream, monkeypatch):
    url = f"{draft_url(draft)}/translations"
    original = upstream.side_effect
    sleeps = []
    monkeypatch.setattr("apps.campaigns.tasks.sleep", sleeps.append)

    def busy(request, timeout):
        if not sleeps:
            raise HTTPError(request.full_url, 503, "Busy", {}, io.BytesIO(b'{"detail":{"code":"translation_busy"}}'))
        return original(request, timeout)

    upstream.side_effect = busy
    assert completed_results(client, url, ["hi"])[0]["status"] == "ok"
    assert sleeps == [5]
    assert upstream.call_count == 2


def test_exact_model_revision_reuses_legacy_review_and_isolates_new_checkpoint(
    draft, client, upstream, settings,
):
    settings.AI_TRANSLATION_PROVIDER = "indictrans2"
    settings.AI_TRANSLATION_EN_INDIC_REVISION = "a" * 40
    url = f"{draft_url(draft)}/translations"
    first = completed_results(client, url, ["hi"])[0]["translation"]
    GeneratedContent.objects.filter(pk=first["id"]).update(translation_profile="old-alias", review_status="approved")
    same_revision = completed_results(client, url, ["hi", "ml"])
    assert same_revision[0]["cached"] and same_revision[0]["translation"]["review_status"] == "approved"
    assert same_revision[0]["translation_id"] == first["id"]
    settings.AI_TRANSLATION_EN_INDIC_REVISION = "b" * 40
    newer = completed_results(client, url, ["hi"])[0]
    assert newer["translation_id"] != first["id"] and newer["translation"]["review_status"] == "pending"
    assert client.get(f"{url}/{first['id']}").json()["review_status"] == "approved"
    assert upstream.call_count == 3
