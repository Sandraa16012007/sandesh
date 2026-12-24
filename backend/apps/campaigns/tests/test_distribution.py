from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import json
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from django.db import connections
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole, UserStatus
from apps.audience.models import AudienceMember
from apps.audit_logs.models import AuditLog
from apps.campaigns import distribution_providers, distribution_worker
from apps.campaigns.distribution_copy import sms_size
from apps.campaigns.distribution_models import CampaignDeliveryAttempt, CampaignOccurrence
from apps.campaigns.engagement_models import EngagementEvent, EngagementFeedback, EngagementLink
from apps.campaigns.models import Campaign, CampaignStatus, CampaignTemplate
from apps.campaigns.services import approve_campaign
from apps.campaigns.smoke_delivery import SmokeError
from apps.masters.models import Language, State
from apps.segments.models import Segment
from apps.templates.models import MessageTemplate

pytestmark = pytest.mark.django_db


@pytest.fixture
def actors():
    return {role: User.objects.create_user(email=f"{role}@example.test", password="fixture-password", role=role,
                                           full_name=role, status=UserStatus.ACTIVE)
            for role in (UserRole.ADMIN, UserRole.CAMPAIGN_MANAGER, UserRole.COMMUNICATION_TEAM)}


@pytest.fixture
def delivery_campaign(actors, settings, monkeypatch):
    settings.CAMPAIGN_EMAIL_PROVIDER = "mailpit"
    settings.CAMPAIGN_SMS_PROVIDER = "mock"
    settings.CAMPAIGN_ENGAGEMENT_ENABLED = False
    segment = Segment.objects.create(name="Delivery audience", rules={"version": 1, "filters": {}})
    manager = actors[UserRole.CAMPAIGN_MANAGER]
    campaign = Campaign.objects.create(code="CMP-SCHEDULE", title="Library", category="PUBLIC_AWARENESS",
                                       status=CampaignStatus.PENDING_APPROVAL, segment=segment, created_by=manager)
    languages = {}
    for code, name in [("en", "English"), ("hi", "Hindi"), ("ta", "Tamil")]:
        languages[code] = Language.objects.create(code=code, name=name, native_name=name, script="fixture")
    for code, body, channel in [("en", "Hello {{recipient_name}}", "ANY"), ("hi", "पुस्तकालय खुलेगा।", "SMS")]:
        template = MessageTemplate.objects.create(name=f"Library {code}", language=languages[code], category=campaign.category,
                                                  channel_hint=channel, content=body, subject="Library hours")
        CampaignTemplate.objects.create(campaign=campaign, template=template, language=languages[code], is_default=code == "en")
    campaign = approve_campaign(campaign, actor=manager)
    state = State.objects.create(code="DL", name="Delhi")

    def member(code, suffix, **overrides):
        data = {"full_name": f"Member {suffix}", "preferred_language": languages[code], "state": state,
                "email": f"member-{suffix}@example.test", "phone": f"+1202555{suffix}",
                "consent_given": True, "consent_email": True, "consent_sms": True, "consent_source": "fixture"}
        return AudienceMember.objects.create(**{**data, **overrides})

    send = Mock(side_effect=lambda provider, *_: ("SIMULATED", "") if provider == "mock" else ("ACCEPTED", "provider-id"))
    monkeypatch.setattr(distribution_worker, "submit", send)
    monkeypatch.setattr(distribution_worker, "lookup", Mock(return_value=None))
    return SimpleNamespace(campaign=campaign, path=f"/api/v1/campaigns/{campaign.pk}", manager=client(manager),
                           member=member, send=send)


def client(user=None):
    api = APIClient()
    if user:
        api.force_authenticate(user=user)
    return api


def schedule(fixture, channels=("EMAIL", "SMS"), key="demo", **options):
    return fixture.manager.post(fixture.path + "/schedule", {"channels": list(channels), **options},
                                format="json", HTTP_IDEMPOTENCY_KEY=key)


def start(fixture, channels=("EMAIL", "SMS")):
    result = schedule(fixture, channels)
    assert result.status_code == 201, result.data
    run_id = result.data["occurrences"][0]["id"]
    distribution_worker.start_occurrence(run_id, timezone.now())
    return CampaignOccurrence.objects.get(pk=run_id)


def test_permissions_probe_audit_and_scoped_reads(delivery_campaign, actors, settings):
    f = delivery_campaign
    f.member("en", "0101")
    author = client(actors[UserRole.COMMUNICATION_TEAM])
    admin = client(actors[UserRole.ADMIN])
    assert client().get(f.path + "/runs").status_code == 401
    readiness = author.get(f.path + "/provider-readiness")
    assert readiness.status_code == 200
    assert readiness.data["EMAIL"] == {"provider": "mailpit", "ready": True, "reason_code": "", "mode": "local",
                                       "live_daily_cap": settings.CAMPAIGN_EMAIL_LIVE_DAILY_CAP, "allowlist_configured": None,
                                       "engagement_link_enabled": False}
    assert author.post(f.path + "/schedule", {"channels": ["WHATSAPP"]}, format="json",
                       HTTP_IDEMPOTENCY_KEY="comm-wa-denied").status_code == 403
    assert author.post(f.path + "/schedule", {"channels": ["EMAIL"]}, format="json",
                       HTTP_IDEMPOTENCY_KEY="comm-email-ok").status_code == 201
    comm_sched = author.get(f.path + "/schedules").data["results"][0]["id"]
    assert author.post(f"{f.path}/schedules/{comm_sched}/cancel", {}).status_code == 200
    assert f.manager.post(f.path + "/provider-test-send", {}).status_code == 403
    assert admin.post(f.path + "/provider-test-send", {"channel": "SMS", "destination": "+12025550101"},
                      format="json").data["result"] == "dry_run"
    settings.CAMPAIGN_SMS_PROVIDER = "textbee"
    assert admin.post(f.path + "/provider-test-send", {"channel": "SMS", "destination": "+12025550101", "send": True},
                      format="json").status_code == 400
    assert admin.get(f.path + "/provider-readiness").data["SMS"]["reason_code"] == "PROVIDER_DISABLED"
    assert AuditLog.objects.filter(action="campaign.distribution.test_send").count() == 2
    assert "+12025550101" not in str(list(AuditLog.objects.filter(action="campaign.distribution.test_send")
                                           .values_list("changes", flat=True)))
    assert admin.post(f.path + "/provider-test-send", {"channel": "SMS", "destination": ["+12025550101"]},
                      format="json").status_code == 400

    run = start(f, ("EMAIL",))
    distribution_worker.dispatch_due()
    deliveries = f"{f.path}/runs/{run.pk}/deliveries"
    assert author.get(f"{f.path}/runs/{run.pk}").data["delivery_totals"] == {"ACCEPTED": 1}
    assert author.get(deliveries).status_code == 200
    public = author.get(deliveries).data["results"][0]
    private = f.manager.get(deliveries).data["results"][0]
    assert "recipient_id" not in public and "provider_message_id" not in public["attempts"][0]
    assert private["recipient_id"] and private["attempts"][0]["provider_message_id"] == "provider-id"
    assert "@example.test" not in str(private)
    assert author.post(f"{deliveries}/{private['id']}/retry", {}).status_code == 409
    other = Campaign.objects.create(code="CMP-OTHER", title="Other", category="PUBLIC_AWARENESS")
    assert f.manager.get(f"/api/v1/campaigns/{other.pk}/runs/{run.pk}/deliveries").status_code == 404


def test_reach_duplicate_submission_and_ticks_frozen_fallback(delivery_campaign):
    f = delivery_campaign
    f.member("en", "0101", full_name="😀" * 36)
    hindi = f.member("hi", "0102")
    tamil = f.member("ta", "0103")
    f.member("en", "0104", phone=None)
    f.member("en", "0105", is_unsubscribed=True)
    estimate = f.manager.post(f.path + "/reach-estimate", {"channels": ["EMAIL", "SMS"]}, format="json").data
    assert estimate["eligible_segment_count"] == 4 and estimate["unique_reachable_count"] == 3
    assert estimate["missing_languages"] == {"hi": 1, "ta": 1}
    assert estimate["channels"]["SMS"]["excluded_by_reason"] == {"MISSING_CONTACT": 1, "MISSING_APPROVED_TRANSLATION": 1}
    assert estimate["channels"]["SMS"]["sms_segments"] == 3
    created = schedule(f)
    replay = schedule(f, ("SMS", "EMAIL"))
    assert (created.status_code, replay.status_code) == (201, 200)
    assert created.data["id"] == replay.data["id"]
    assert schedule(f, ("SMS",)).status_code == 409
    assert schedule(f, key="different").status_code == 409
    MessageTemplate.objects.filter(language_id="en").update(content="Changed", channel_hint="SMS")
    for _ in range(3):
        distribution_worker.dispatch_due()
    run = CampaignOccurrence.objects.get()
    assert run.status == "COMPLETED" and run.membership_count == 4
    assert Counter(run.messages.values_list("status", flat=True)) == Counter(ACCEPTED=2, SIMULATED=2, SKIPPED=4)
    assert run.messages.filter(recipient_id=hindi.pk, channel="EMAIL", reason_code="NO_COMPATIBLE_APPROVED_COPY").exists()
    assert run.messages.filter(recipient_id=hindi.pk, channel="SMS", selection="PREFERRED", sms_encoding="UCS-2").exists()
    assert run.messages.filter(recipient_id=tamil.pk, reason_code="MISSING_APPROVED_TRANSLATION").count() == 2
    assert all(call.args[1].body != "Changed" for call in f.send.call_args_list)
    assert f.send.call_count == 4
    assert AuditLog.objects.filter(action="campaign.run.start").count() == 1


def test_opt_in_uses_frozen_english_copy_only_for_language_gaps(delivery_campaign):
    f = delivery_campaign
    hindi = f.member("hi", "0101")
    tamil = f.member("ta", "0102", consent_sms=False)
    payload = {"channels": ["EMAIL", "SMS"], "fallback_to_english": True}
    estimate = f.manager.post(f.path + "/reach-estimate", payload, format="json").data
    assert estimate["missing_languages"] == {"hi": 1, "ta": 1}
    assert estimate["channels"]["EMAIL"]["fallback_count"] == 2
    assert estimate["channels"]["SMS"]["fallback_count"] == 0
    assert estimate["channels"]["SMS"]["excluded_by_reason"] == {"CHANNEL_CONSENT_MISSING": 1}

    created = schedule(f, fallback_to_english=True)
    assert created.status_code == 201 and created.data["fallback_to_english"] is True
    assert schedule(f, fallback_to_english=True).status_code == 200
    assert schedule(f).status_code == 409
    distribution_worker.dispatch_due()
    run = CampaignOccurrence.objects.get()
    assert run.messages.filter(channel="EMAIL", selection="DEFAULT", selected_language="en", status="ACCEPTED").count() == 2
    assert run.messages.filter(recipient_id=hindi.pk, channel="SMS", selection="PREFERRED", selected_language="hi").exists()
    assert run.messages.get(recipient_id=tamil.pk, channel="SMS").reason_code == "CHANNEL_CONSENT_MISSING"
    assert all(call.args[1].body.startswith("Hello Member") for call in f.send.call_args_list if call.args[0] == "mailpit")

    f.campaign.linked_templates.filter(language_id="en").update(snapshot_at=None)
    estimate = f.manager.post(f.path + "/reach-estimate", payload, format="json").data
    assert estimate["missing_english_channels"] == ["EMAIL", "SMS"]
    assert schedule(f, key="missing-english", fallback_to_english=True).status_code == 400


@pytest.mark.parametrize("cadence,interval", [("DAILY", 1), ("WEEKLY", 7)])
def test_recurrence_rescheduling_and_limited_catch_up(delivery_campaign, cadence, interval):
    f = delivery_campaign
    member = f.member("en", "0101")
    future = timezone.now() + timedelta(days=1)
    result = schedule(f, ("SMS",), cadence=cadence, occurrence_count=3, scheduled_at=future.isoformat())
    assert result.status_code == 201, result.data
    runs = list(CampaignOccurrence.objects.order_by("ordinal"))
    assert runs[1].scheduled_at - runs[0].scheduled_at == timedelta(days=interval)
    assert runs[2].scheduled_at - runs[1].scheduled_at == timedelta(days=interval)
    assert result.data["occurrences"][0]["scheduled_at"].endswith("Z")
    CampaignOccurrence.objects.filter(pk=runs[0].pk).update(scheduled_at=timezone.now() - timedelta(hours=2))
    distribution_worker.dispatch_due()
    runs[0].refresh_from_db()
    assert runs[0].status == "MISSED" and not runs[0].messages.exists()
    schedule_path = f"{f.path}/schedules/{result.data['id']}"
    new_start = future + timedelta(days=100)
    assert f.manager.post(schedule_path + "/reschedule", {"scheduled_at": new_start.isoformat()}, format="json").status_code == 200
    runs[1].refresh_from_db()
    assert runs[1].scheduled_at == new_start
    CampaignOccurrence.objects.filter(pk=runs[1].pk).update(scheduled_at=timezone.now() - timedelta(minutes=1))
    distribution_worker.dispatch_due()
    assert runs[1].messages.filter(recipient_id=member.pk, status="SIMULATED").exists()
    assert not runs[2].messages.exists()
    assert f.manager.post(schedule_path + "/cancel", {}).status_code == 200
    runs[2].refresh_from_db()
    assert runs[2].status == "CANCELLED"


def test_membership_snapshot_optout_current_contact_and_cancellation(delivery_campaign, actors):
    f = delivery_campaign
    admin = client(actors[UserRole.ADMIN])
    first = f.member("en", "0101")
    second = f.member("en", "0102")
    run = start(f)
    f.member("en", "0103")
    AudienceMember.objects.filter(pk=first.pk).update(is_unsubscribed=True)
    AudienceMember.objects.filter(pk=second.pk).update(email="updated@example.test")
    assert admin.post(f.path + "/revert-to-draft", {"reason": "Edit"}, format="json").status_code == 409
    attempt = distribution_worker.claim_message(run.messages.get(recipient_id=second.pk, channel="EMAIL").pk, timezone.now())
    distribution_worker.perform_attempt(attempt)
    assert f.send.call_args.args[1].destination == "updated@example.test"
    opted_out = run.messages.get(recipient_id=first.pk, channel="EMAIL")
    distribution_worker.perform_attempt(distribution_worker.claim_message(opted_out.pk, timezone.now()))
    opted_out.refresh_from_db()
    assert opted_out.reason_code == "GLOBAL_OPT_OUT" and f.send.call_count == 1
    assert f.manager.post(f.path + "/cancel", {"reason": "Withdraw notice"}, format="json").status_code == 403
    assert admin.post(f.path + "/cancel", {"reason": "Withdraw notice"}, format="json").status_code == 200
    distribution_worker.dispatch_due()
    assert set(run.messages.values_list("recipient_id", flat=True)) == {first.pk, second.pk}
    assert Counter(run.messages.values_list("status", flat=True)) == Counter(ACCEPTED=1, SKIPPED=1, CANCELLED=2)


def test_retry_backoff_eligibility_and_attempt_evidence(delivery_campaign):
    f = delivery_campaign
    member = f.member("en", "0101")
    run = start(f, ("EMAIL",))
    message = run.messages.get()
    f.send.side_effect = SmokeError("provider_rejected_smtp_451")
    distribution_worker.dispatch_due()
    message.refresh_from_db()
    assert message.status == "RETRYING" and message.next_attempt_at > timezone.now()
    distribution_worker.dispatch_due()
    assert f.send.call_count == 1
    for _ in range(2):
        run.messages.update(next_attempt_at=timezone.now())
        distribution_worker.dispatch_due()
    message.refresh_from_db()
    assert message.status == "FAILED" and message.attempt_count == 3
    path = f"{f.path}/runs/{run.pk}/deliveries/{message.pk}/retry"
    AudienceMember.objects.filter(pk=member.pk).update(consent_email=False)
    assert f.manager.post(path, {}).status_code == 409
    AudienceMember.objects.filter(pk=member.pk).update(consent_email=True)
    assert f.manager.post(path, {}).status_code == 202
    f.send.side_effect = None
    f.send.return_value = ("ACCEPTED", "accepted-4")
    distribution_worker.dispatch_due()
    assert list(message.attempts.order_by("number").values_list("status", flat=True)) == ["FAILED", "FAILED", "FAILED", "ACCEPTED"]
    assert f.manager.post(path, {}).status_code == 409


@pytest.mark.parametrize("worker_lost", [False, True])
def test_timeout_and_restart_reconcile_without_blind_retry(delivery_campaign, monkeypatch, worker_lost):
    f = delivery_campaign
    f.member("en", "0101")
    run = start(f, ("EMAIL",))
    message = run.messages.get()
    if worker_lost:
        attempt_id = distribution_worker.claim_message(message.pk, timezone.now())
        CampaignDeliveryAttempt.objects.filter(pk=attempt_id).update(lease_until=timezone.now() - timedelta(seconds=1))
    else:
        f.send.side_effect = SmokeError("provider_outcome_unknown")
    distribution_worker.dispatch_due()
    message.refresh_from_db()
    assert message.status == "UNKNOWN" and message.attempt_count == 1
    path = f"{f.path}/runs/{run.pk}/deliveries/{message.pk}/retry"
    assert f.manager.post(path, {}).status_code == 409
    attempt = message.attempts.get()
    assert attempt.reference and attempt.started_at and attempt.finished_at
    CampaignDeliveryAttempt.objects.filter(pk=attempt.pk).update(reconcile_at=timezone.now())
    monkeypatch.setattr(distribution_worker, "lookup", Mock(return_value=("DELIVERED", "receipt-id")))
    distribution_worker.dispatch_due()
    message.refresh_from_db()
    assert message.status == "DELIVERED" and message.delivered_at and message.accepted_at
    assert f.send.call_count == (0 if worker_lost else 1)


def test_brevo_dispatch_shares_guards_and_matching_receipts(monkeypatch, settings):
    settings.CAMPAIGN_BREVO_API_KEY = "private-key"
    settings.CAMPAIGN_BREVO_SENDER_EMAIL = "sender@example.org"
    reserve = Mock()
    send = Mock(return_value="<receipt@relay.example.org>")
    monkeypatch.setattr(distribution_providers, "reserve_channel_attempt", reserve)
    monkeypatch.setattr(distribution_providers, "send_brevo", send)
    reference = uuid4()
    choice = SimpleNamespace(destination="inbox@example.org", subject="Frozen Subject", body="Frozen Body")
    assert distribution_providers.submit("brevo", choice, reference)[0] == "ACCEPTED"
    reserve.assert_called_once_with("email")
    assert send.call_args.kwargs == {"subject": "Frozen Subject", "body": "Frozen Body", "tag": f"sandesh-{reference.hex}"}
    opener = MagicMock()
    unopened = SimpleNamespace(provider="brevo", provider_message_id="", reference=reference)
    opener.open.return_value.__enter__.return_value.read.return_value = json.dumps({"events": [
        {"tag": "unrelated", "event": "delivered", "messageId": "wrong"},
        {"tag": f"sandesh-{reference.hex}", "event": "delivered", "messageId": "right"},
    ]}).encode()
    monkeypatch.setattr(distribution_providers, "build_opener", lambda *_: opener)
    assert distribution_providers.lookup(unopened) == ("DELIVERED", "right")
    assert json.loads(parse_qs(urlsplit(opener.open.call_args.args[0].full_url).query)["tags"][0]) == [f"sandesh-{reference.hex}"]


def test_brevo_allowlist_applies_to_estimate_and_before_send(delivery_campaign, settings):
    f = delivery_campaign
    settings.CAMPAIGN_EMAIL_PROVIDER = "brevo"
    settings.CAMPAIGN_BREVO_API_KEY = "private-key"
    settings.CAMPAIGN_BREVO_SENDER_EMAIL = "sender@example.org"
    settings.CAMPAIGN_EMAIL_LIVE_ALLOWLIST = ["allowlisted@example.org", "member-0102@example.test"]
    settings.CAMPAIGN_EMAIL_LIVE_DAILY_CAP = 1
    f.member("en", "0101", email="allowlisted@example.org")
    f.member("en", "0102")
    counts = f.manager.post(f.path + "/reach-estimate", {"channels": ["EMAIL"]}, format="json").data["channels"]["EMAIL"]
    assert counts["reachable_count"] == 1 and counts["excluded_by_reason"] == {"DESTINATION_NOT_ALLOWLISTED": 1}
    run = start(f, ("EMAIL",))
    settings.CAMPAIGN_EMAIL_LIVE_ALLOWLIST = ["other@example.org"]
    distribution_worker.dispatch_due()
    assert set(run.messages.values_list("reason_code", flat=True)) == {"DESTINATION_NOT_ALLOWLISTED"}
    f.send.assert_not_called()


def test_cancel_between_claim_and_send_and_delete_only_after_attempt_finishes(delivery_campaign, actors):
    f = delivery_campaign
    f.member("en", "0101")
    run = start(f, ("EMAIL",))
    message_id = run.messages.get().pk
    assert f.manager.delete(f.path).status_code == 409
    claimed = distribution_worker.claim_message(message_id, timezone.now())
    assert f.manager.post(f"{f.path}/schedules/{run.schedule_id}/cancel", {}).status_code == 200
    assert f.manager.delete(f.path).status_code == 409
    distribution_worker.perform_attempt(claimed)
    assert run.messages.get().status == "CANCELLED"
    f.send.assert_not_called()
    assert f.manager.post(f.path + "/revert-to-draft", {"reason": "Update copy"}, format="json").status_code == 403
    assert client(actors[UserRole.ADMIN]).post(f.path + "/revert-to-draft", {"reason": "Update copy"}, format="json").status_code == 200
    assert run.messages.exists()
    assert client(actors[UserRole.COMMUNICATION_TEAM]).delete(f.path).status_code == 403
    assert f.manager.delete(f.path).status_code == 204
    distribution_worker.start_occurrence(run.pk, timezone.now())
    distribution_worker.claim_message(message_id, timezone.now())
    distribution_worker.perform_attempt(claimed)
    distribution_worker.recover_attempt(claimed, timezone.now())
    distribution_worker.reconcile_attempt(claimed, timezone.now())
    f.send.assert_not_called()


@pytest.mark.django_db(transaction=True)
def test_concurrent_submission_and_ticks(delivery_campaign, actors):
    f = delivery_campaign
    manager = actors[UserRole.CAMPAIGN_MANAGER]
    f.member("en", "0101")

    def submit_schedule(_):
        try:
            return client(manager).post(f.path + "/schedule", {"channels": ["SMS"]}, format="json",
                                        HTTP_IDEMPOTENCY_KEY="concurrent").status_code
        finally:
            connections.close_all()

    def tick(_):
        try:
            distribution_worker.dispatch_due()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(submit_schedule, range(2))) == [200, 201]
        list(pool.map(tick, range(2)))
    assert CampaignOccurrence.objects.count() == 1
    assert CampaignDeliveryAttempt.objects.count() == 1
    assert f.send.call_count == 1


def test_sms_segment_encoding_counts_rendered_units():
    assert sms_size("a" * 160) == ("GSM-7", 1)
    assert sms_size("{" * 153) == ("GSM-7", 3)  # Escape pairs cannot cross segment boundaries.
    assert sms_size("क" * 70) == ("UCS-2", 1)
    assert sms_size("😀" * 36) == ("UCS-2", 2)


def test_approval_warns_about_current_delivery_exclusions_and_omits_department(delivery_campaign, actors):
    f = delivery_campaign
    f.campaign.status = CampaignStatus.PENDING_APPROVAL
    f.campaign.save(update_fields=["status"])
    link = f.campaign.linked_templates.get(language_id="en")
    link.template.content = "Library hours for {{city}} {{ department }}"
    link.template.save(update_fields=["content"])
    f.member("en", "0101", email=None)
    f.member("en", "0102", city="Delhi")
    f.member("ta", "0103")

    report = f.manager.get(f.path).json()["approval_summary"]
    english = next(copy for copy in report["copies"] if copy["language"] == "en")
    assert english["body"] == "Library hours for {{city}}"
    assert not report["issues"]
    warnings = {item["reason"]: item for item in report["delivery_warnings"] if item["channel"] == "EMAIL"}
    assert warnings["MISSING_REQUIRED_PLACEHOLDER"]["placeholders"] == ["city"]
    assert warnings["MISSING_CONTACT"]["count"] == 1
    assert warnings["MISSING_APPROVED_TRANSLATION"]["language"] == "ta"

    assert f.manager.post(f.path + "/approve", {"copy_revision": report["copy_revision"]}, format="json").status_code == 403
    response = client(actors[UserRole.ADMIN]).post(f.path + "/approve", {"copy_revision": report["copy_revision"]}, format="json")
    assert response.status_code == 200, response.data
    link.refresh_from_db()
    assert link.content_snapshot == "Library hours for {{city}}"

    run = start(f, ("EMAIL",))
    legacy_copy = next(copy for copy in run.schedule.approved_copy if copy["language"] == "en")
    legacy_copy["body"] += " {{ department }}"
    run.schedule.save(update_fields=["approved_copy"])
    distribution_worker.dispatch_due()
    assert f.send.call_count == 1
    assert f.send.call_args.args[1].body == "Library hours for Delhi"


def test_legacy_partial_snapshot_keeps_usable_copy_and_empty_snapshot_has_recovery(delivery_campaign):
    f = delivery_campaign
    f.member("en", "0101")
    f.member("hi", "0102")
    f.campaign.linked_templates.filter(language_id="en").update(snapshot_at=None)
    report = f.manager.get(f.path).data["approval_summary"]
    assert report["ready"] and report["issues"][0]["field"] == "snapshot"
    estimate = f.manager.post(f.path + "/reach-estimate", {"channels": ["SMS"]}, format="json").data
    assert estimate["channels"]["SMS"]["reachable_count"] == 1
    assert estimate["missing_languages"] == {"en": 1}
    f.campaign.linked_templates.update(snapshot_at=None)
    response = schedule(f)
    assert response.status_code == 409
    assert response.data["error"]["code"] == "snapshot_required"
    assert "Revert to draft" in response.data["error"]["message"]


def test_bus_scheme_render_inputs_and_immutable_saved_message(delivery_campaign, actors, settings):
    f = delivery_campaign
    f.member("en", "0101", city="Delhi", consent_push=True, consent_whatsapp=True)
    f.campaign.linked_templates.filter(language_id="en").update(
        content_snapshot="{{recipient_name}} · {{organization_name}} · {{city}} · {{contact_info}}",
        variant_snapshots={},
    )
    Campaign.objects.filter(pk=f.campaign.pk).update(render_values_snapshot=None)
    settings.CAMPAIGN_ORGANIZATION_NAME = ""
    settings.CAMPAIGN_CONTACT_INFO = ""
    estimate = f.manager.post(f.path + "/reach-estimate", {"channels": ["EMAIL"]}, format="json").data
    assert estimate["channels"]["EMAIL"]["missing_placeholders"] == {"contact_info": 1, "organization_name": 1}
    settings.CAMPAIGN_ORGANIZATION_NAME = "Transit office"
    settings.CAMPAIGN_CONTACT_INFO = "https://transit.example.test/help"
    run = start(f, ("EMAIL", "SMS", "WHATSAPP", "PUSH"))
    distribution_worker.dispatch_due()
    assert Counter(run.messages.values_list("status", flat=True)) == Counter(ACCEPTED=1, SIMULATED=3)
    for row in run.messages.all():
        url = f"{f.path}/runs/{run.pk}/deliveries/{row.pk}/content"
        assert client(actors[UserRole.COMMUNICATION_TEAM]).get(url).status_code == 403
        payload = f.manager.get(url).data["payload"]
        assert payload["body"] == "Member 0101 · Transit office · Delhi · https://transit.example.test/help"
        assert payload["language"] == "en"
        if row.channel == "PUSH":
            assert payload["masked_destination"] is None
    MessageTemplate.objects.update(content="Edited after send")
    assert f.manager.get(url).data["payload"] == payload


def test_delete_cascades_engagement_preserving_templates_and_opt_out(delivery_campaign, settings):
    f = delivery_campaign
    settings.CAMPAIGN_ENGAGEMENT_ENABLED = True
    settings.CAMPAIGN_PUBLIC_BASE_URL = "http://localhost:3000"
    f.send.side_effect = lambda *_: ("SIMULATED", "")
    member = f.member("en", "0101")
    run = start(f, ("SMS",))
    distribution_worker.dispatch_due()
    token = run.messages.get().attempts.get().submitted_payload["body"].rsplit("#", 1)[-1]
    from apps.campaigns.engagement import record_action, link_status
    from rest_framework.exceptions import NotFound

    record_action(token, "feedback", {"rating": 4, "comment": "Synthetic"})
    record_action(token, "unsubscribe", {})
    assert link_status(token)["unsubscribed"]
    assert f.manager.delete(f.path).status_code == 204
    with pytest.raises(NotFound):
        link_status(token)
    assert not (EngagementFeedback.objects.exists() or EngagementEvent.objects.exists() or EngagementLink.objects.exists())
    assert not CampaignOccurrence.objects.filter(pk=run.pk).exists()
    assert MessageTemplate.objects.count() == 2
    member.refresh_from_db()
    assert member.is_unsubscribed and member.consent_sms
