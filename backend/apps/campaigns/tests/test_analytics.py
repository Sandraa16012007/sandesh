from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import UserStatus
from apps.campaigns.distribution_models import CampaignDeliveryAttempt, CampaignMessage, CampaignOccurrence, CampaignSchedule
from apps.campaigns.engagement_api import FIXTURE_RECEIPT_PREFIX
from apps.campaigns.engagement_models import EngagementEvent, EngagementFeedback, EngagementLink
from apps.campaigns.models import Campaign

pytestmark = pytest.mark.django_db
NOW = datetime(2026, 12, 15, 18, 0, tzinfo=timezone.utc)


def occurrence(code, at=NOW):
    campaign = Campaign.objects.create(code=code, title=code, category="PUBLIC_AWARENESS")
    schedule = CampaignSchedule.objects.create(campaign=campaign, idempotency_key="seed", approval_revision=at,
                                               approved_copy=[], channels=["EMAIL", "SMS"], cadence="ONCE")
    return CampaignOccurrence.objects.create(schedule=schedule, ordinal=1, scheduled_at=at, status="COMPLETED")


def delivery(run, recipient, channel, provider, *, status="DELIVERED", language="en", offered=False,
             tracking=False, selection="PREFERRED", receipt=""):
    message = CampaignMessage.objects.create(occurrence=run, recipient_id=recipient, channel=channel,
                                             status=status, selected_language=language, selection=selection, attempt_count=1)
    attempt = CampaignDeliveryAttempt.objects.create(
        message=message, number=1, provider=provider, status=status, started_at=NOW, lease_until=NOW,
        submitted_payload={"language": language, "open_tracking": tracking}, provider_message_id=receipt,
    )
    if offered:
        EngagementLink.objects.create(attempt=attempt, digest=uuid4().hex, expires_at=NOW + timedelta(days=7))
    return attempt


def signal(attempt, kind, source):
    return EngagementEvent.objects.create(attempt=attempt, source=source, kind=kind, key=uuid4().hex,
                                          occurred_at=NOW, channel=attempt.message.channel,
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
    assert totals["sentiment"]["statuses"] == {"classified": 1, "pending": 1, "unclassified": 0, "failed": 0}
    assert totals["sentiment"]["labels"]["positive"] == 1
    assert next(row for row in result["by_sent_language"] if row["sent_language"] == "hi")["fallback_messages"] == 1
    assert "recipient_id" not in str(result) and "message-id" not in str(result)


def test_filter_dates_provider_modes_and_drilldown_permissions(comm_user, manager_user):
    run = occurrence("CMP-REPORT")
    fixture = occurrence("CMP-OFFLINE", datetime(2026, 12, 16, tzinfo=timezone.utc))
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
