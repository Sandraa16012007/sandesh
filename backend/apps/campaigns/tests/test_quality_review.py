import io
import json
from datetime import timedelta

import pytest
from rest_framework.test import APIClient

from apps.audit_logs.constants import AuditAction
from apps.audit_logs.models import AuditLog
from apps.campaigns.models import Campaign, CampaignCategory, CampaignStatus, ContentReview
from apps.campaigns.distribution_worker import dispatch_due
from apps.masters.models import Language
from apps.audience.models import AudienceMember
from apps.campaigns.quality import RULES_VERSION, digest
from apps.campaigns.translations import source_fingerprint
from apps.templates.models import MessageTemplate

pytestmark = pytest.mark.django_db


@pytest.fixture
def draft(comm_user, active_segment, future_dt, language_en):
    campaign = Campaign.objects.create(
        code="CMP-2026-00501", title="Library notice", category=CampaignCategory.PUBLIC_AWARENESS,
        objectives="Share updated opening hours.", segment=active_segment, start_at=future_dt,
        end_at=future_dt + timedelta(days=1), created_by=comm_user,
    )
    return campaign.generated_content.create(
        generation_request=campaign.generation_requests.create(author=comm_user, operation="generate"),
        payload={
            "campaign_title": "Library notice", "subject": "Library hours", "content": "Visit the library this Saturday.",
            "category": campaign.category, "variants": [
                {"channel": "EMAIL", "subject": "Extended hours", "content": "The library closes at six."},
            ],
        },
    )


@pytest.fixture
def api(comm_user):
    client = APIClient()
    client.force_authenticate(comm_user)
    return client


@pytest.fixture
def screener(monkeypatch, settings):
    def report(data, status="PASS"):
        return {
            "language": data["language"], "status": status,
            "policy_fingerprint": digest([RULES_VERSION, settings.AI_QUALITY_POLICY]),
            "findings": [{
                "status": status, "code": "CHECKS_PASSED" if status == "PASS" else "UNSUPPORTED_CLAIM",
                "field": "content", "reason": "Screening reason", "recommendation": "Review the draft.",
            }],
        }

    def respond(request, timeout):
        assert request.full_url.endswith("/v1/quality-check")
        assert request.get_header("X-service-token") == settings.AI_SERVICE_TOKEN
        data = json.loads(request.data)
        assert "recipient_name" in data["allowed_placeholders"]
        status = {"Unverified": "WARNING", "Blocked": "BLOCKED"}.get(data["subject"], "PASS")
        return io.BytesIO(json.dumps(report(data, status)).encode("utf-8"))

    monkeypatch.setattr("apps.campaigns.tone.urlopen", respond)
    return report


def campaign_url(draft):
    return f"/api/v1/campaigns/{draft.campaign_id}"


def content_url(draft):
    return f"{campaign_url(draft)}/generated-content/{draft.pk}"


def check(api, draft, expected=201):
    response = api.post(f"{content_url(draft)}/quality-check")
    assert response.status_code == expected, response.data
    return response.data


def review_url(api, draft):
    return f"{content_url(draft)}/reviews/{check(api, draft)['id']}"


def revise(draft, *, parent=None, **changes):
    return draft.campaign.generated_content.create(
        generation_request=draft.campaign.generation_requests.create(author=draft.campaign.created_by, operation="revise"),
        parent=parent, version=parent.version + 1 if parent else 1, payload={**draft.payload, **changes},
    )


def test_single_template_freezes_pending_translation_and_resolves_run_three_placeholders(
    draft, manager_user, admin_user, settings, monkeypatch, language, state,
):
    settings.CAMPAIGN_ORGANIZATION_NAME = ""
    settings.CAMPAIGN_CONTACT_INFO = ""
    settings.CAMPAIGN_EMAIL_PROVIDER = "mailpit"
    settings.CAMPAIGN_ENGAGEMENT_ENABLED = False
    from apps.organizations.models import Organization
    Organization.objects.update(is_active=False)
    api = APIClient()
    api.force_authenticate(manager_user)
    path = campaign_url(draft)
    body = "{{organization_name}} · {{contact_info}}"
    draft.payload["content"] = "English " + body
    draft.save(update_fields=["payload"])
    link = api.post(content_url(draft) + "/template", {"name": "One template"}, format="json")
    assert link.status_code == 201, link.data
    template_id = link.data["template_id"]
    translation = draft.translations.create(
        campaign=draft.campaign, language="hi", review_status="pending",
        generation_request=draft.campaign.generation_requests.create(operation="translate"),
        payload={**draft.payload, "subject": "Hindi subject", "content": "Hindi {{organization_name}}"},
    )
    for member_language in (Language.objects.get(code="en"), language):
        AudienceMember.objects.create(full_name=f"Fixture {member_language.code}", state=state,
                                      preferred_language=member_language, email=f"{member_language.code}@example.test",
                                      consent_given=True, consent_email=True)
    assert api.post(path + "/submit").status_code == 200
    api.force_authenticate(admin_user)
    failed = api.post(path + "/approve")
    assert failed.status_code == 400
    errors = str(failed.data)
    assert all(value in errors for value in ("ANY / hi / body", "organization_name", "contact_info"))
    assert "Restore" not in errors
    draft.campaign.refresh_from_db()
    assert draft.campaign.status == CampaignStatus.PENDING_APPROVAL
    assert draft.campaign.linked_templates.get().snapshot_at is None
    assert api.patch(path + "/copy", {"organization_name": "Transit", "contact_info": "Local office"},
                     format="json").status_code == 200
    assert api.patch(path + "/copy", {"template_id": template_id, "language": "hi",
                     "subject": "Hindi subject", "body": "Hindi " + body}, format="json").status_code == 200
    preview = api.post(path + "/preview", {"template_id": template_id, "language": "hi"}, format="json")
    assert preview.data["content"] == "Hindi Transit · Local office"
    reloaded = api.get(path).data
    assert len(reloaded["linked_templates"]) == 1
    report = reloaded["approval_summary"]
    assert {copy["language"] for copy in report["copies"]} == {"en", "hi"}
    api.force_authenticate(admin_user)
    approved = api.post(path + "/approve", {"copy_revision": report["copy_revision"]}, format="json")
    assert approved.status_code == 200, approved.data
    assert approved.data["approval_summary"]["ready"]
    translation.refresh_from_db()
    assert translation.review_status == "pending"
    translation.payload["content"] = "Changed after approval"
    translation.save(update_fields=["payload"])
    sent = []
    monkeypatch.setattr("apps.campaigns.distribution_worker.submit",
                        lambda provider, choice, _: (sent.append((choice.subject, choice.body)) or ("ACCEPTED", "")))
    assert api.post(path + "/schedule", {"channels": ["EMAIL"]}, format="json",
                    HTTP_IDEMPOTENCY_KEY="multilingual").status_code == 201
    dispatch_due()
    assert sorted(sent) == [("Hindi subject", "Hindi Transit · Local office"),
                            ("Library hours", "English Transit · Local office")]


def test_owner_submits_manager_decides_and_comments_stay_out_of_audit(draft, api, screener, comm_user, manager_user):
    base = content_url(draft)
    assert APIClient().get(f"{base}/reviews").status_code == 401
    assert api.post(f"{base}/quality-check", {"content": "Override"}, format="json").status_code == 400
    url = review_url(api, draft)
    assert check(api, draft, expected=200)["status"] == "CHECKED"
    assert ContentReview.objects.count() == 1
    assert api.post(f"{url}/approve").status_code == 403
    assert api.post(f"{url}/reject", {"comment": "Incorrect"}).status_code == 403
    assert api.post(f"{url}/template", {"name": "Test"}).status_code == 201
    draft.campaign.linked_templates.all().delete()

    draft.campaign.created_by = manager_user
    draft.campaign.save(update_fields=["created_by"])
    assert api.post(f"{base}/quality-check").status_code == 200
    submitted = api.post(f"{url}/submit", {"comment": "Please check the hours."})
    assert submitted.data["status"] == "PENDING_REVIEW"
    draft.campaign.created_by = comm_user
    draft.campaign.save(update_fields=["created_by"])
    assert submitted.data["submitted_by"] == comm_user.pk and submitted.data["submitted_at"]
    api.force_authenticate(manager_user)
    assert api.get(f"{url}/template?channel_hint=ANY").status_code == 200
    approved = api.post(f"{url}/approve", {"comment": "Verified the timetable."})
    assert approved.data["status"] == "APPROVED"
    assert approved.data["reviewed_by"] == manager_user.pk and approved.data["reviewed_at"]
    assert approved.data["reviewer_comment"] == "Verified the timetable."
    assert api.post(f"{url}/reject", {"comment": "Too late"}).status_code == 409
    history = api.get(f"{base}/reviews")
    assert history.data["results"] == [approved.data]
    assert history.headers["Cache-Control"] == "no-store"
    audit = AuditLog.objects.get(action=AuditAction.CONTENT_REVIEW_APPROVE)
    assert audit.entity_id == str(approved.data["id"])
    assert "Verified the timetable." not in str(audit.changes)
    assert AuditLog.objects.filter(action=AuditAction.CONTENT_REVIEW_SUBMIT, actor=comm_user).exists()
    draft.campaign.refresh_from_db()
    assert draft.campaign.status == CampaignStatus.DRAFT
    assert draft.campaign.status_logs.count() == 0


def test_blocked_report_can_override_and_request_changes_require_a_new_revision(draft, api, screener, manager_user):
    blocked = revise(draft, subject="Blocked")
    url = review_url(api, blocked)
    submitted = api.post(f"{url}/submit")
    assert submitted.status_code == 200
    assert submitted.data["status"] == "PENDING_REVIEW"
    assert AuditLog.objects.filter(
        action=AuditAction.CONTENT_REVIEW_SUBMIT,
        changes__quality_override=True,
    ).exists()
    api.force_authenticate(manager_user)
    approved = api.post(f"{url}/approve")
    assert approved.status_code == 200
    assert approved.data["status"] == "APPROVED"
    assert AuditLog.objects.filter(
        action=AuditAction.CONTENT_REVIEW_APPROVE,
        changes__quality_override=True,
    ).exists()
    warned = revise(draft, subject="Unverified")
    url = review_url(api, warned)
    assert api.post(f"{url}/submit").data["report"]["status"] == "WARNING"
    api.force_authenticate(manager_user)
    assert api.post(f"{url}/reject").status_code == 400
    rejected = api.post(f"{url}/reject", {"comment": "Replace the unsupported claim."})
    assert rejected.data["status"] == "CHANGES_REQUESTED"
    assert rejected.data["reviewer_comment"] == "Replace the unsupported claim."
    assert api.post(f"{url}/submit").data["error"]["code"] == "invalid_review_state"
    assert api.post(f"{url}/approve").data["error"]["code"] == "invalid_review_state"
    changed = revise(warned, parent=warned, subject="New notice")
    assert check(api, changed)["content_version"] == 2


def test_stale_after_source_revision_or_policy_change(draft, api, screener, settings, manager_user):
    derived = draft.optimizations.create(
        campaign=draft.campaign, generation_request=draft.campaign.generation_requests.create(operation="optimize"),
        source_version=draft.version, source_hash=source_fingerprint(draft), payload=draft.payload,
    )
    url = review_url(api, derived)
    assert api.post(f"{url}/submit").status_code == 200
    new_draft = revise(draft, parent=draft, subject="New version")
    api.force_authenticate(manager_user)
    assert api.post(f"{url}/approve").data["error"]["code"] == "stale_quality_report"
    assert api.get(f"{content_url(derived)}/reviews").data["results"][0]["stale"]
    old_report = check(api, new_draft)
    settings.AI_QUALITY_POLICY = {"sms_body_limit": 100}
    assert api.post(f"{content_url(new_draft)}/reviews/{old_report['id']}/submit").data["error"]["code"] == "stale_quality_report"
    new_report = check(api, new_draft)
    assert new_report["id"] != old_report["id"]
    results = api.get(f"{content_url(new_draft)}/reviews").data["results"]
    assert [(row["id"], row["stale"]) for row in results] == [(new_report["id"], False), (old_report["id"], True)]


def test_rejects_mismatched_copy_scope_and_stale_screening_response(draft, api, screener, monkeypatch):
    url = review_url(api, draft)
    independent = revise(draft)
    assert api.post(f"{content_url(independent)}/reviews/{url.rsplit('/', 1)[1]}/submit").status_code == 404
    other_campaign = Campaign.objects.create(code="CMP-2026-00502", title="Other", category=draft.campaign.category)
    assert api.get(f"/api/v1/campaigns/{other_campaign.pk}/generated-content/{draft.pk}/reviews").status_code == 404

    def respond(request, timeout):
        revise(independent, parent=independent, subject="Concurrent edit")
        return io.BytesIO(json.dumps(screener(json.loads(request.data))).encode())

    monkeypatch.setattr("apps.campaigns.tone.urlopen", respond)
    response = api.post(f"{content_url(independent)}/quality-check")
    assert response.status_code == 409 and response.data["error"]["code"] == "stale_version"
    assert not independent.quality_reviews.exists()


def approve_copy(api, draft, manager):
    url = review_url(api, draft)
    assert api.post(f"{url}/submit").status_code == 200
    api.force_authenticate(manager)
    assert api.post(f"{url}/approve").status_code == 200
    return url


def test_create_reviewed_template_and_preserve_campaign_approval_snapshots(draft, api, screener, manager_user, admin_user):
    url = approve_copy(api, draft, manager_user)
    linked = api.post(f"{url}/template", {"name": "Reviewed library hours", "channel_hint": "EMAIL"})
    assert linked.status_code == 201, linked.data
    template = MessageTemplate.objects.get(pk=linked.data["template_id"])
    assert template.requires_content_review
    assert (template.channel_hint, template.subject, template.content) == (
        "EMAIL", "Extended hours", "The library closes at six.",
    )
    assert linked.data["is_default"]
    duplicate = api.post(f"{url}/template", {"name": "Second English template", "channel_hint": "EMAIL"})
    assert duplicate.status_code == 409
    assert not MessageTemplate.objects.filter(name="Second English template").exists()
    link = draft.campaign.linked_templates.get()
    assert link.content_review_id == linked.data["content_review_id"] and link.snapshot_at is None
    assert api.post(f"{campaign_url(draft)}/submit").data["status"] == "PENDING_APPROVAL"
    template.content = ""
    template.save(update_fields=["content"])
    api.force_authenticate(admin_user)
    invalid = api.post(f"{campaign_url(draft)}/approve")
    assert invalid.status_code == 400
    assert invalid.data["error"]["details"]["copy"] == ["EMAIL / en / body: Enter a message body."]
    draft.campaign.refresh_from_db()
    link.refresh_from_db()
    assert draft.campaign.status == CampaignStatus.PENDING_APPROVAL and link.snapshot_at is None
    stale = api.get(campaign_url(draft)).data["approval_summary"]["copy_revision"]
    template.content = "The library closes at six."
    template.save(update_fields=["content"])
    changed = api.post(f"{campaign_url(draft)}/approve", {"copy_revision": stale})
    assert changed.status_code == 409 and changed.data["error"]["code"] == "approval_copy_changed"
    current = api.get(campaign_url(draft)).data["approval_summary"]["copy_revision"]
    assert api.post(f"{campaign_url(draft)}/approve", {"copy_revision": current}).data["status"] == "APPROVED"
    template.content = "Later edit"
    template.save(update_fields=["content"])
    link.refresh_from_db()
    assert link.snapshot_at and link.content_snapshot == "The library closes at six."


def test_review_candidates_audit_and_controlled_relink(draft, api, screener, manager_user, language_en):
    source = content_url(draft)
    campaign = campaign_url(draft)
    candidates = f"{campaign}/generated-content/review-candidates"
    assert api.get(candidates).data["results"][0]["content"] == draft.payload["content"]
    candidate = api.get(f"{candidates}/{draft.pk}").data
    assert candidate["kind"] == "DRAFT" and candidate["language"] == "en" and not candidate["stale"]

    url = approve_copy(api, draft, manager_user)
    template = MessageTemplate.objects.create(
        name="Matching template", language=language_en, category=draft.campaign.category,
        subject=draft.payload["subject"], content=draft.payload["content"],
    )
    assert api.get(f"{url}/template?channel_hint=ANY").data["results"] == [{"id": template.pk, "name": template.name}]
    linked = api.post(f"{url}/template", {"name": "AI-origin notice"}).data
    assert api.delete(f"{campaign}/templates/{linked['template_id']}").status_code == 204
    ordinary = api.post(f"{campaign}/templates", {"template_id": linked["template_id"]})
    assert ordinary.status_code == 201
    assert api.delete(f"{campaign}/templates/{linked['template_id']}").status_code == 204
    assert api.post(f"{url}/template", {"template_id": linked["template_id"]}).status_code == 201
    history = api.get(f"{source}/review-audit").data["results"]
    assert history[0]["action"] == AuditAction.CONTENT_REVIEW_TEMPLATE_LINK
    assert history[0]["template_id"] == linked["template_id"]
    assert all(set(event) == {"id", "action", "actor_id", "review_id", "created_at", "template_id"} for event in history)
    other = revise(draft)
    assert api.get(f"{content_url(other)}/review-audit").data["results"] == []
    revise(draft, parent=draft, subject="New version")
    assert api.get(f"{candidates}/{draft.pk}").data["stale"]


def test_link_existing_matching_template_keeps_selected_copy_after_source_revision(draft, api, screener, manager_user, admin_user, language_en):
    url = approve_copy(api, draft, manager_user)
    template = MessageTemplate.objects.create(
        name="Reusable notice", language=language_en, category=draft.campaign.category,
        subject=draft.payload["subject"], content="Mismatched content",
    )
    assert api.post(f"{url}/template", {"template_id": template.pk}).data["error"]["code"] == "reviewed_template_mismatch"
    template.content = draft.payload["content"]
    template.save(update_fields=["content"])
    response = api.post(f"{url}/template", {"template_id": template.pk})
    assert response.status_code == 201 and response.data["template_id"] == template.pk
    assert MessageTemplate.objects.count() == 1
    revise(draft, parent=draft, subject="New revision")
    assert api.post(f"{campaign_url(draft)}/submit").data["status"] == "PENDING_APPROVAL"
    api.force_authenticate(admin_user)
    assert api.post(f"{campaign_url(draft)}/approve").data["status"] == "APPROVED"
    assert MessageTemplate.objects.filter(pk=template.pk).exists()


def test_one_approval_dispatches_pending_reviews_and_translation(draft, api, screener, manager_user, admin_user, monkeypatch, state, settings):
    from apps.audience.models import AudienceMember
    from apps.campaigns import distribution_worker
    from apps.campaigns.distribution_models import CampaignOccurrence
    from apps.masters.models import Language

    hi, _ = Language.objects.get_or_create(code="hi", defaults={"name": "Hindi", "native_name": "Hindi", "script": "Devanagari"})
    settings.CAMPAIGN_EMAIL_PROVIDER = "mailpit"
    settings.CAMPAIGN_SMS_PROVIDER = "mock"
    settings.CAMPAIGN_ENGAGEMENT_ENABLED = False
    translation = draft.campaign.generated_content.create(
        generation_request=draft.campaign.generation_requests.create(operation="translate"),
        translation_source=draft, source_version=draft.version, source_hash=source_fingerprint(draft),
        language=hi.pk, review_status="pending", payload={**draft.payload, "subject": "Library Hindi", "content": "Hindi text"},
    )
    reviews = [review_url(api, copy) for copy in (draft, translation)]
    for path in reviews:
        assert api.post(path + "/submit").status_code == 200
    assert api.post(content_url(draft) + "/template", {"name": "English included"}).status_code == 201
    api.force_authenticate(manager_user)
    campaign = campaign_url(draft)
    assert api.post(campaign + "/submit").status_code == 200
    assert api.post(content_url(translation) + "/template", {"name": "Hindi included"}).status_code == 201
    for index, language in enumerate(("en", "hi")):
        AudienceMember.objects.create(full_name=language, preferred_language_id=language, state=state,
                                      email=f"copy-{index}@example.test", phone=f"+1202555010{index}",
                                      consent_given=True, consent_email=True, consent_sms=True, consent_source="test")
    api.force_authenticate(admin_user)
    approved = api.post(campaign + "/approve")
    assert approved.status_code == 200 and approved.data["approval_summary"]["ready"]
    assert set(ContentReview.objects.values_list("status", flat=True)) == {"PENDING_REVIEW"}
    translation.refresh_from_db()
    assert translation.review_status == "pending"
    MessageTemplate.objects.update(content="Post-approval edit")
    monkeypatch.setattr(distribution_worker, "submit", lambda provider, *_: ("SIMULATED" if provider == "mock" else "ACCEPTED", ""))
    scheduled = api.post(campaign + "/schedule", {"channels": ["EMAIL", "SMS"]}, format="json", HTTP_IDEMPOTENCY_KEY="one-approval")
    assert scheduled.status_code == 201, scheduled.data
    distribution_worker.dispatch_due()
    rows = CampaignOccurrence.objects.get(pk=scheduled.data["occurrences"][0]["id"]).messages.all()
    assert rows.count() == 4
    for row in rows:
        payload = row.attempts.get().submitted_payload
        assert payload["language"] == row.selected_language
        assert payload["body"] == ("Hindi text" if row.selected_language == "hi" else draft.payload["content"])
        assert row.status == ("SIMULATED" if row.channel == "SMS" else "ACCEPTED")
