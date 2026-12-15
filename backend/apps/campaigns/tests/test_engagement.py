from datetime import timedelta
from unittest.mock import MagicMock, Mock
from urllib.parse import urlsplit

import pytest
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import UserRole
from apps.campaigns import distribution_worker, engagement, engagement_api
from apps.campaigns.engagement_links import digest
from apps.campaigns.engagement_models import EngagementEvent, EngagementFeedback, EngagementLink

from . import test_distribution
from .test_distribution import client, schedule, start

actors = test_distribution.actors
delivery_campaign = test_distribution.delivery_campaign

pytestmark = pytest.mark.django_db
PUBLIC = "/api/v1/public/engagement/"
CALLBACK = "/api/v1/webhooks/brevo"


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
