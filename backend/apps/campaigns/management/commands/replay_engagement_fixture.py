"""Seed one offline provider attempt and replay authenticated callbacks for the local walkthrough."""

import json
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.audience.models import AudienceMember
from apps.campaigns.distribution_copy import approval_copy
from apps.campaigns.distribution_models import CampaignDeliveryAttempt, CampaignMessage, CampaignOccurrence, CampaignSchedule
from apps.campaigns.engagement import local_evidence
from apps.campaigns.engagement_api import FIXTURE_RECEIPT_PREFIX
from apps.campaigns.models import Campaign

FIXTURE_KEY = "phase-3b-offline-provider"


class Command(BaseCommand):
    help = __doc__

    def add_arguments(self, parser):
        parser.add_argument("operation", choices=["seed", "replay"])
        parser.add_argument("campaign", type=int)

    def handle(self, operation, campaign, **options):
        if (not settings.DEBUG or not settings.CAMPAIGN_ENGAGEMENT_FIXTURE or not settings.CAMPAIGN_BREVO_WEBHOOK_SECRET
                or settings.CAMPAIGN_EMAIL_PROVIDER != "mailpit" or settings.CAMPAIGN_SMS_PROVIDER != "mock"):
            raise CommandError("Use the isolated Phase 3B fixture in Mailpit and mock SMS mode.")
        target = Campaign.objects.filter(pk=campaign, created_by__email="author@example.test").first()
        recipient = AudienceMember.objects.filter(email="m3-english@example.test").first()
        if target is None or recipient is None:
            raise CommandError("The synthetic campaign and recipient are required.")
        if operation == "seed":
            return self.seed(target, recipient)
        if operation == "replay":
            return self.replay(target)

    @transaction.atomic
    def seed(self, campaign, recipient):
        now = timezone.now()
        schedule, _ = CampaignSchedule.objects.get_or_create(
            campaign=campaign, idempotency_key=FIXTURE_KEY,
            defaults={"request_hash": "", "approval_revision": campaign.approved_at, "campaign_title": campaign.title,
                      "approved_copy": approval_copy(campaign), "channels": ["EMAIL"], "cadence": "ONCE"},
        )
        run, _ = CampaignOccurrence.objects.get_or_create(
            schedule=schedule, ordinal=1, defaults={"scheduled_at": now, "status": "COMPLETED", "membership_count": 1,
                                                    "membership_resolved_at": now, "finished_at": now},
        )
        message, _ = CampaignMessage.objects.get_or_create(
            occurrence=run, recipient_id=recipient.pk, channel="EMAIL",
            defaults={"status": "ACCEPTED", "accepted_at": now, "attempt_count": 1, "preferred_language": "en",
                      "selected_language": "en", "selection": "PREFERRED"},
        )
        attempt, _ = CampaignDeliveryAttempt.objects.get_or_create(
            message=message, number=1, defaults={"provider": "brevo", "provider_message_id": f"{FIXTURE_RECEIPT_PREFIX}{run.pk}@example.test>",
                                                 "status": "ACCEPTED", "started_at": now, "finished_at": now, "lease_until": now,
                                                 "submitted_payload": {"subject": "Offline Brevo fixture", "body": "Synthetic provider evidence.",
                                                                       "language": "en", "masked_destination": None,
                                                                       "open_tracking": True}},
        )
        local_evidence(attempt, message, "accepted", now, provider_id=attempt.provider_message_id)
        return f"Offline Brevo fixture run #{run.pk} starts Provider accepted."

    def replay(self, campaign):
        attempt = CampaignDeliveryAttempt.objects.filter(
            message__occurrence__schedule__campaign=campaign, message__occurrence__schedule__idempotency_key=FIXTURE_KEY,
            provider_message_id__startswith=FIXTURE_RECEIPT_PREFIX,
        ).first()
        if attempt is None:
            raise CommandError("Seed the offline provider run first.")
        timestamp = int(attempt.started_at.timestamp())
        for kind, offset in (("delivered", 0), ("opened", 0), ("proxy_open", 0), ("request", -1), ("opened", 0)):
            payload = {"event": kind, "message-id": attempt.provider_message_id, "ts_event": timestamp + offset}
            request = Request("http://127.0.0.1:8000/api/v1/webhooks/brevo", data=json.dumps(payload).encode(), headers={
                "Content-Type": "application/json", "X-Sandesh-Webhook-Secret": settings.CAMPAIGN_BREVO_WEBHOOK_SECRET,
            })
            with urlopen(request, timeout=5) as response:
                if response.status != 202 or json.load(response).get("result") != "matched":
                    raise CommandError("The offline callback did not match the fixture record.")
        attempt.refresh_from_db()
        if attempt.status != "DELIVERED":
            raise CommandError("The offline receipt did not confirm delivery.")
        return f"Replayed authenticated events for run #{attempt.message.occurrence_id}. Expected 1 open, 1 proxy open, 1 delivered."
