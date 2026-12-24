from datetime import datetime, timedelta, timezone as utc
from unittest.mock import MagicMock, Mock
from urllib.parse import urlsplit
from uuid import uuid4

import pytest
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.accounts.models import UserRole, UserStatus
from apps.campaigns import distribution_worker, engagement, engagement_api
from apps.campaigns.distribution_models import (
    CampaignDeliveryAttempt, CampaignMessage, CampaignOccurrence, CampaignSchedule,
)
from apps.campaigns.engagement_api import FIXTURE_RECEIPT_PREFIX
from apps.campaigns.engagement_links import digest
from apps.campaigns.engagement_models import EngagementEvent, EngagementFeedback, EngagementLink

from apps.campaigns.models import Campaign

from . import test_distribution
from .test_distribution import client, schedule, start

actors = test_distribution.actors
delivery_campaign = test_distribution.delivery_campaign

pytestmark = pytest.mark.django_db
PUBLIC = "/api/v1/public/engagement/"
CALLBACK = "/api/v1/webhooks/brevo"
ANALYTICS_TIME = datetime(2026, 12, 15, 18, 0, tzinfo=utc.utc)


@pytest.fixture
def tracked(delivery_campaign, settings, monkeypatch):
    settings.CAMPAIGN_ENGAGEMENT_ENABLED = True
    settings.CAMPAIGN_ENGAGEMENT_FIXTURE = True
    settings.CAMPAIGN_PUBLIC_BASE_URL = "http://localhost:3000"
    settings.CAMPAIGN_ENGAGEMENT_DESTINATION = "https://resources.example.test/details"
    monkeypatch.setattr(engagement_api, "limit_public_request", Mock())
    return delivery_campaign


def token_from(attempt):
    return urlsplit(attempt.submitted_payload["body"].splitlines()[-1]).fragment


def test_actions_segments_privacy_and_scoped_summary(tracked, actors, settings, monkeypatch):
    f = tracked
    member = f.member("en", "0101", full_name="A" * 149)
    reach = f.manager.post(f.path + "/reach-estimate", {"channels": ["EMAIL", "SMS"]}, format="json").data
    run = start(f)
    distribution_worker.dispatch_due()
    rows = {row.channel: row for row in run.messages.all()}
    email, sms = (rows[channel].attempts.get() for channel in ("EMAIL", "SMS"))
    email_token, sms_token = token_from(email), token_from(sms)
    assert email_token != sms_token and len(sms_token) == 24
    assert rows["SMS"].sms_segments == reach["channels"]["SMS"]["sms_segments"] == 2
    assert EngagementLink.objects.get(attempt=sms).digest == digest(sms_token)
    assert "engage#" not in run.schedule.approved_copy[0]["body"]

    guest = client()
    author = client(actors[UserRole.COMMUNICATION_TEAM])
    deliveries = f"{f.path}/runs/{run.pk}/deliveries/{rows['SMS'].pk}"
    assert author.get(deliveries + "/mock-engagement-link").status_code == 403
    replay = f.manager.get(deliveries + "/mock-engagement-link")
    assert urlsplit(replay.data["url"]).fragment == sms_token and replay["Cache-Control"] == "no-store"
    settings.CAMPAIGN_ENGAGEMENT_FIXTURE = False
    assert f.manager.get(deliveries + "/mock-engagement-link").status_code == 404
    visit = guest.post(PUBLIC + "visit", {"token": sms_token}, format="json")
    assert visit.data == {"action": "visit", "recorded": True, "destination": settings.CAMPAIGN_ENGAGEMENT_DESTINATION}
    assert guest.post(PUBLIC + "visit", {"token": sms_token}, format="json").data["recorded"] is False
    assert guest.post(PUBLIC + "visit", {"token": email_token}, format="json").data["recorded"] is True
    assert guest.post(PUBLIC + "feedback", {"token": sms_token, "rating": 0}, format="json").status_code == 400
    first = {"token": sms_token, "rating": 5, "comment": "This is helpful."}
    assert guest.post(PUBLIC + "feedback", first, format="json").data["recorded"] is True
    assert guest.post(PUBLIC + "feedback", {**first, "rating": 1}, format="json").data["recorded"] is False
    feedback = EngagementFeedback.objects.get()
    assert feedback.rating == 5 and feedback.sentiment_status == "pending"
    assert not EngagementEvent.objects.filter(kind="participate").exists()
    assert guest.post(PUBLIC + "participate", {"token": sms_token, "confirm": False}, format="json").status_code == 400
    for recorded in (True, False):
        assert guest.post(PUBLIC + "participate", {"token": sms_token, "confirm": True}, format="json").data["recorded"] is recorded
    member.refresh_from_db()
    assert member.engagement_score == 22 and member.last_engaged_at
    classify = Mock(return_value={"sentiment": {"label": "positive"}})
    monkeypatch.setattr(engagement, "request_copy_service", classify)
    engagement.process_engagement()
    feedback.refresh_from_db()
    assert feedback.sentiment_status == "classified" and feedback.sentiment_label == "positive"
    assert classify.call_args.kwargs["allow_redirects"] is False

    path = f"{f.path}/runs/{run.pk}/engagement"
    assert guest.get(path).status_code == 401
    summary = author.get(path).data
    assert summary["metrics"]["visit"] == 2 and summary["metrics"]["feedback"] == 1
    assert summary["unique_engaged_recipients"] == 1
    assert summary["availability"]["confirmation_channels"] == ["EMAIL"]
    assert summary["sentiment"] == {"classified": 1}
    assert summary["sentiment_labels"] == {"positive": 1}
    assert sms_token not in str(summary) and first["comment"] not in str(summary)

    assert author.post(deliveries + "/revoke-engagement-link").status_code == 403
    assert f.manager.post(deliveries + "/revoke-engagement-link").data == {"revoked": 1}
    assert guest.post(PUBLIC + "visit", {"token": sms_token}, format="json").status_code == 404
    EngagementLink.objects.filter(attempt=email).update(expires_at=timezone.now() - timedelta(seconds=1))
    assert guest.post(PUBLIC + "visit", {"token": email_token}, format="json").status_code == 404
    assert guest.post(PUBLIC + "visit", {"token": "A" * 24}, format="json").status_code == 404
    assert guest.post(PUBLIC + "visit", {"token": "invalid"}, format="json").status_code == 400


def test_confirmed_unsubscribe_blocks_the_next_occurrence(tracked):
    f = tracked
    member = f.member("en", "0101")
    created = schedule(f, ("SMS",), cadence="DAILY", occurrence_count=2,
                       scheduled_at=(timezone.now() + timedelta(minutes=2)).isoformat())
    assert created.status_code == 201
    ids = [item["id"] for item in created.data["occurrences"]]
    from apps.campaigns.distribution_models import CampaignOccurrence

    def due(run_id):
        CampaignOccurrence.objects.filter(pk=run_id).update(scheduled_at=timezone.now() - timedelta(seconds=1))
        distribution_worker.dispatch_due()
        return CampaignOccurrence.objects.get(pk=run_id)

    first = due(ids[0]).messages.get()
    token = token_from(first.attempts.get())
    guest = client()
    assert guest.get(PUBLIC + "unsubscribe", {"token": token}).status_code == 405
    assert guest.post(PUBLIC + "unsubscribe", {"token": token}, format="json").status_code == 400
    member.refresh_from_db()
    assert not member.is_unsubscribed
    for recorded in (True, False):
        assert guest.post(PUBLIC + "unsubscribe", {"token": token, "confirm": True}, format="json").data["recorded"] is recorded
    second = due(ids[1])
    assert second.status == "COMPLETED" and second.membership_count == 0 and not second.messages.exists()
    assert f.send.call_count == 1
    member.refresh_from_db()
    assert member.is_unsubscribed and member.unsubscribed_at
    assert member.engagement_score is None and member.last_engaged_at is None


def test_brevo_auth_early_replay_and_late_events(delivery_campaign, settings):
    f = delivery_campaign
    settings.CAMPAIGN_BREVO_WEBHOOK_SECRET = "fixture-secret"
    settings.CAMPAIGN_EMAIL_PROVIDER = "brevo"
    settings.CAMPAIGN_BREVO_API_KEY = "fake-key"
    settings.CAMPAIGN_BREVO_SENDER_EMAIL = "sender@example.test"
    settings.CAMPAIGN_EMAIL_LIVE_ALLOWLIST = ["fixture-inbox@example.org"]
    settings.CAMPAIGN_EMAIL_LIVE_DAILY_CAP = 1
    f.member("en", "0101", email="fixture-inbox@example.org")
    run = start(f, ("EMAIL",))
    message = run.messages.get()
    receipt = "<receipt@provider.example.test>"
    now = int(timezone.now().timestamp())
    result = {"event": "delivered", "message-id": receipt, "ts_event": now, "email": "fixture-inbox@example.org", "id": 17}
    guest = client()
    assert guest.post(CALLBACK, result, format="json").status_code == 403

    def callback(data):
        return guest.post(CALLBACK, data, format="json", HTTP_X_SANDESH_WEBHOOK_SECRET="fixture-secret")

    assert callback(result).data == {"result": "pending"}
    assert callback({**result, "id": 99}).data == {"result": "pending"}
    assert EngagementEvent.objects.filter(source="brevo").count() == 1
    f.send.side_effect = None
    f.send.return_value = ("ACCEPTED", receipt)
    distribution_worker.dispatch_due()
    message.refresh_from_db()
    assert message.status == "ACCEPTED"
    EngagementEvent.objects.filter(source="brevo").update(next_match_at=timezone.now())
    engagement.process_engagement()
    message.refresh_from_db()
    assert message.status == "DELIVERED" and message.delivered_at
    assert callback(result).data == {"result": "matched"}
    for index, kind in enumerate(["hard_bounce", "request", "opened", "proxy_open"]):
        assert callback({**result, "event": kind, "ts_event": now - index - 1}).data["result"] == "matched"
    message.refresh_from_db()
    assert message.status == "DELIVERED"
    assert not message.attempts.get().reconcile_at
    summary = f.manager.get(f.path + "/engagement").data
    assert summary["metrics"]["provider_open"] == 1 and summary["metrics"]["proxy_open"] == 1
    assert summary["metrics"]["visit"] == 0
    assert "fixture-inbox@example.org" not in str(list(EngagementEvent.objects.values()))


@pytest.mark.parametrize("classification", ["undetermined", "failed"])
def test_optional_local_sentiment_outcomes(tracked, monkeypatch, classification):
    f = tracked
    f.member("en", "0101")
    run = start(f, ("SMS",))
    distribution_worker.dispatch_due()
    token = token_from(run.messages.get().attempts.get())
    assert client().post(PUBLIC + "feedback", {"token": token, "rating": 3, "comment": "..."}, format="json").status_code == 200
    report = Mock(return_value={"sentiment": {"label": classification}})
    if classification == "failed":
        report.side_effect = ValidationError("fixture rejection")
    monkeypatch.setattr(engagement, "request_copy_service", report)
    engagement.process_engagement()
    feedback = EngagementFeedback.objects.get()
    assert feedback.sentiment_status == ("unclassified" if classification == "undetermined" else "failed")
    assert feedback.sentiment_label == ""


def test_rate_limit_happens_before_token_processing(monkeypatch):
    redis_context = MagicMock()
    redis_context.__enter__.return_value.eval.return_value = 61
    monkeypatch.setattr(engagement_api.Redis, "from_url", Mock(return_value=redis_context))
    result = client().post(PUBLIC + "visit", {"token": "A" * 24}, format="json")
    assert result.status_code == 429 and result["Retry-After"] == "60"
    assert not EngagementEvent.objects.exists()


def test_public_status_is_read_only_and_tracks_global_unsubscribe(tracked):
    f = tracked
    member = f.member("en", "0101")
    run = start(f)
    distribution_worker.dispatch_due()
    email, sms = [token_from(run.messages.get(channel=channel).attempts.get()) for channel in ("EMAIL", "SMS")]
    guest = client()

    def read(token):
        return guest.post(PUBLIC + "status", {"token": token}, format="json")

    assert read(email).data == {"has_destination": True, "feedback_submitted": False, "participation_confirmed": False,
                                "unsubscribe_processed": False, "unsubscribed": False}
    for action in ("status", "feedback", "participate", "unsubscribe"):
        assert guest.get(PUBLIC + action).status_code == 405
    assert not EngagementEvent.objects.filter(source="public").exists()
    assert guest.post(PUBLIC + "feedback", {"token": sms, "rating": 4}, format="json").data["recorded"]
    assert read(sms).data["feedback_submitted"]
    assert not read(email).data["feedback_submitted"]
    assert guest.post(PUBLIC + "unsubscribe", {"token": email, "confirm": True}, format="json").data["recorded"]
    assert read(sms).data["unsubscribed"] and not read(sms).data["unsubscribe_processed"]
    assert not guest.post(PUBLIC + "unsubscribe", {"token": sms, "confirm": True}, format="json").data["recorded"]
    member.refresh_from_db()
    assert member.is_unsubscribed
    summary = f.manager.get(f.path + "/engagement").data
    assert summary["metrics"]["unsubscribe"] == 1
    assert summary["ratings"] == {4: 1}
    assert summary["coverage"] == [
        {"channel": "EMAIL", "language": "en", "providers": ["mailpit"], "tracked_actions": True},
        {"channel": "SMS", "language": "en", "providers": ["mock"], "tracked_actions": True},
    ]


def occurrence(code, at=ANALYTICS_TIME):
    campaign = Campaign.objects.create(code=code, title=code, category="PUBLIC_AWARENESS")
    schedule = CampaignSchedule.objects.create(campaign=campaign, idempotency_key="seed", approval_revision=at,
                                               approved_copy=[], channels=["EMAIL", "SMS"], cadence="ONCE")
    return CampaignOccurrence.objects.create(schedule=schedule, ordinal=1, scheduled_at=at, status="COMPLETED")


def delivery(run, recipient, channel, provider, *, status="DELIVERED", language="en", offered=False,
             tracking=False, selection="PREFERRED", receipt=""):
    message = CampaignMessage.objects.create(occurrence=run, recipient_id=recipient, channel=channel,
                                             status=status, selected_language=language, selection=selection, attempt_count=1)
    attempt = CampaignDeliveryAttempt.objects.create(
        message=message, number=1, provider=provider, status=status, started_at=ANALYTICS_TIME, lease_until=ANALYTICS_TIME,
        submitted_payload={"language": language, "open_tracking": tracking}, provider_message_id=receipt,
    )
    if offered:
        EngagementLink.objects.create(attempt=attempt, digest=uuid4().hex, expires_at=ANALYTICS_TIME + timedelta(days=7))
    return attempt


def signal(attempt, kind, source):
    return EngagementEvent.objects.create(attempt=attempt, source=source, kind=kind, key=uuid4().hex,
                                          occurred_at=ANALYTICS_TIME, channel=attempt.message.channel,
                                          language=attempt.submitted_payload["language"])


def test_cohort_rates_bound_to_confirmed_messages_and_deduplicated(manager_user):
    run = occurrence("CMP-RATES")
    opened = delivery(run, 11, "EMAIL", "brevo", offered=True)
    unopened = delivery(run, 12, "EMAIL", "brevo", language="hi", tracking=True, selection="DEFAULT")
    mail = delivery(run, 13, "EMAIL", "mailpit", offered=True)
    delivery(run, 13, "SMS", "textbee")
    accepted = delivery(run, 14, "EMAIL", "brevo", status="ACCEPTED", offered=True, tracking=True)
    simulated = delivery(run, 15, "SMS", "mock", status="SIMULATED", offered=True)
    for attempt in (opened, mail):
        signal(attempt, "accepted", "transport")
    for _ in range(2):
        signal(opened, "provider_open", "brevo")
        signal(opened, "visit", "public")
    signal(opened, "proxy_open", "brevo")
    signal(opened, "participate", "public")
    signal(unopened, "visit", "public")  # Legacy evidence from an uninstrumented attempt.
    signal(accepted, "provider_open", "brevo")
    signal(accepted, "visit", "public")
    signal(simulated, "visit", "public")
    EngagementFeedback.objects.create(event=signal(opened, "feedback", "public"), rating=5,
                                       sentiment_status="classified", sentiment_label="positive")
    EngagementFeedback.objects.create(event=signal(simulated, "feedback", "public"), rating=3, sentiment_status="pending")
    api = APIClient()
    api.force_authenticate(manager_user)
    path = f"/api/v1/campaigns/{run.schedule.campaign_id}/runs/{run.pk}/analytics"
    response = api.get(path)
    assert response.status_code == 200, response.data
    result = response.data
    totals = result["totals"]
    assert totals["confirmed_reach"] == 3 and totals["confirmed_deliveries"] == 4
    assert totals["provider_accepted"] == 3 and totals["accepted_only"] == 1
    assert totals["fallback_messages"] == 1
    assert totals["engagement"]["visit"] == 4 and totals["engagement"]["provider_open"] == 2
    assert totals["rates"]["open_rate"] == {
        "state": "measured", "numerator": 1, "denominator": 2, "candidate_messages": 3, "value": 0.5,
    }
    for metric in ("proxy_open_rate", "ctr", "response_rate", "participation_rate"):
        assert totals["rates"][metric]["value"] == 0.5
    assert totals["targeted_recipients"] == 5
    assert result["by_date"][0]["date"] == ANALYTICS_TIME.date().isoformat()
    assert result["by_date"][0]["confirmed_reach"] == 3
    assert result["by_campaign"][0]["campaign_code"] == "CMP-RATES"
    assert result["by_campaign"][0]["targeted_recipients"] == 5
    assert totals["sentiment"]["statuses"] == {"classified": 1, "pending": 1, "unclassified": 0, "failed": 0}
    assert totals["sentiment"]["labels"]["positive"] == 1
    assert next(row for row in result["by_sent_language"] if row["sent_language"] == "hi")["fallback_messages"] == 1
    assert "recipient_id" not in str(result) and "message-id" not in str(result)


def test_filter_dates_provider_modes_and_drilldown_permissions(comm_user, manager_user):
    run = occurrence("CMP-REPORT")
    fixture = occurrence("CMP-OFFLINE", datetime(2026, 12, 16, tzinfo=utc.utc))
    delivery(run, 1, "EMAIL", "mailpit", offered=True)
    delivery(run, 1, "SMS", "mock", status="SIMULATED", offered=True)
    delivery(fixture, 2, "EMAIL", "brevo", tracking=True, receipt=f"{FIXTURE_RECEIPT_PREFIX}2@example.test>")
    api = APIClient()
    assert api.get("/api/v1/analytics").status_code == 401
    api.force_authenticate(comm_user)
    result = api.get("/api/v1/analytics", {"start_date": "2026-12-15", "end_date": "2026-12-16",
                                         "channel": "EMAIL", "sent_language": "en", "provider_mode": "mailpit"}).data
    assert result["timezone"] == "UTC" and result["totals"]["messages"] == 1
    assert result["by_run"][0]["run_id"] == run.pk
    assert result["totals"]["rates"]["open_rate"]["state"] == "unavailable"
    assert result["totals"]["rates"]["ctr"]["value"] == 0
    mock = api.get("/api/v1/analytics", {"campaign_id": run.schedule.campaign_id, "provider_mode": "simulated"}).data
    assert mock["totals"]["rates"]["ctr"]["state"] == "no_eligible_data"
    replay = api.get("/api/v1/analytics", {"start_date": "2026-12-16", "provider_mode": "fixture"}).data
    assert replay["by_run"][0]["run_id"] == fixture.pk
    assert replay["totals"]["rates"]["open_rate"]["value"] == 0
    assert replay["totals"]["rates"]["ctr"]["state"] == "unavailable"
    assert api.get("/api/v1/analytics", {"start_date": "2026-12-16", "end_date": "2026-12-16"}).status_code == 400
    assert api.get(f"/api/v1/campaigns/{run.schedule.campaign_id}/runs/{fixture.pk}/analytics").status_code == 404
    assert api.get(f"/api/v1/campaigns/{run.schedule.campaign_id}/analytics", {"campaign_id": fixture.schedule.campaign_id}).status_code == 400
    manager_user.status = UserStatus.DEACTIVATED
    manager_user.save(update_fields=["status"])
    api.force_authenticate(manager_user)
    assert api.get("/api/v1/analytics").status_code == 403
