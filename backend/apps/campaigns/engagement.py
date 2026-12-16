"""Normalize delivery evidence and apply deduplicated recipient actions."""

import json
import re
from datetime import datetime, timedelta, timezone as utc
from urllib.parse import urlsplit
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import APIException, NotFound

from apps.audience.models import AudienceMember
from apps.audience.services import set_audience_opt_out

from .distribution_models import CampaignDeliveryAttempt, CampaignMessage, DeliveryStatus
from .engagement_links import digest
from .engagement_models import EngagementEvent, EngagementFeedback, EngagementLink
from .models import Campaign
from .smoke_delivery import safe_message_id
from .tone import request_copy_service
from .tone_serializers import LANGUAGES, AnalysisPayloadSerializer

BREVO_EVENTS = {
    "request": "accepted", "sent": "accepted", "delivered": "delivered",
    "hard_bounce": "failed", "hardBounce": "failed", "blocked": "failed", "invalid": "failed", "error": "failed",
    "soft_bounce": "deferred", "softBounce": "deferred", "deferred": "deferred",
    "opened": "provider_open", "unique_opened": "provider_open", "uniqueOpened": "provider_open",
    "proxy_open": "proxy_open", "unique_proxy_open": "proxy_open",
    "click": "provider_click", "clicked": "provider_click", "spam": "provider_complaint",
    "unsubscribed": "provider_unsubscribe", "unsubscribe": "provider_unsubscribe",
}
STATE_EVIDENCE = {"accepted": DeliveryStatus.ACCEPTED, "delivered": DeliveryStatus.DELIVERED, "failed": DeliveryStatus.FAILED}
POINTS = {"visit": 1, "feedback": 8, "participate": 12}
LINK_OUTCOMES = {DeliveryStatus.ACCEPTED, DeliveryStatus.DELIVERED, DeliveryStatus.SIMULATED, DeliveryStatus.UNKNOWN}


def event_key(*parts):
    return digest(json.dumps(parts, separators=(",", ":")))


def sent_fields(attempt, message):
    return {"attempt": attempt, "channel": message.channel,
            "language": (attempt.submitted_payload or {}).get("language") or message.selected_language}


def local_evidence(attempt, message, kind, at, source="transport", provider_id=""):
    event, _ = EngagementEvent.objects.get_or_create(
        key=event_key(source, attempt.pk, kind),
        defaults={"source": source, "kind": kind, "occurred_at": at,
                  "provider_message_id": provider_id, **sent_fields(attempt, message)},
    )
    return event


def apply_evidence(event, attempt, message):
    status = STATE_EVIDENCE.get(event.kind)
    if event.provider_message_id and not attempt.provider_message_id:
        attempt.provider_message_id = event.provider_message_id
        attempt.save(update_fields=["provider_message_id"])
    if status is None or attempt.status in {DeliveryStatus.DELIVERED, DeliveryStatus.SIMULATED,
                                            DeliveryStatus.SKIPPED, DeliveryStatus.CANCELLED}:
        return
    if attempt.status == DeliveryStatus.FAILED and status != DeliveryStatus.DELIVERED:
        return
    attempt.status = status
    attempt.reason_code = "PROVIDER_DELIVERY_FAILED" if status == DeliveryStatus.FAILED else ""
    fields = ["status", "reason_code"]
    if status in {DeliveryStatus.DELIVERED, DeliveryStatus.FAILED}:
        attempt.reconcile_at = None
        attempt.transient_failure = False
        fields.extend(["reconcile_at", "transient_failure"])
    attempt.save(update_fields=fields)
    if message.status in {DeliveryStatus.DELIVERED, DeliveryStatus.CANCELLED}:
        return
    if status != DeliveryStatus.DELIVERED and message.attempt_count != attempt.number:
        return
    message.status, message.reason_code = status, attempt.reason_code
    message.next_attempt_at = None
    if status in {DeliveryStatus.DELIVERED, DeliveryStatus.ACCEPTED} and message.accepted_at is None:
        message.accepted_at = event.occurred_at
    if status == DeliveryStatus.DELIVERED:
        message.delivered_at = event.occurred_at
    message.save(update_fields=["status", "reason_code", "accepted_at", "delivered_at", "next_attempt_at", "updated_at"])


def receive_brevo(payload):
    event_name = payload.get("event")
    if not isinstance(event_name, str) or event_name not in BREVO_EVENTS:
        return None
    contact = payload.get("email")
    provider_id = safe_message_id(payload.get("message-id"), (
        contact if isinstance(contact, str) else "", settings.CAMPAIGN_BREVO_WEBHOOK_SECRET,
    ))
    tags = payload.get("tags")
    candidates = tags[:20] if isinstance(tags, list) else []
    references = {UUID(tag[8:]) for tag in [payload.get("tag"), *candidates]
                  if isinstance(tag, str) and re.fullmatch(r"sandesh-[0-9a-f]{32}", tag)}
    if len(references) > 1 or not (provider_id or references):
        return None
    reference = next(iter(references), None)
    now = timezone.now()
    try:
        stamp = payload.get("ts_event") or payload.get("ts")
        occurred_at = datetime.fromtimestamp(int(stamp), tz=utc.utc)
        if occurred_at > now + timedelta(minutes=5):
            return None
    except (ValueError, TypeError, OverflowError, OSError):
        return None
    kind = BREVO_EVENTS[event_name]
    event, _ = EngagementEvent.objects.get_or_create(
        key=event_key("brevo", provider_id or str(reference), kind, occurred_at.isoformat()),
        defaults={"source": "brevo", "kind": kind, "occurred_at": occurred_at,
                  "provider_message_id": provider_id, "reference": reference, "next_match_at": now},
    )
    return event


def match_brevo(event_id):
    event = EngagementEvent.objects.filter(pk=event_id).first()
    if event is None:
        return False
    if event.attempt_id:
        return True
    match = Q(reference=event.reference) if event.reference else Q(provider_message_id=event.provider_message_id)
    attempts = list(CampaignDeliveryAttempt.objects.filter(match, provider="brevo", message__channel="EMAIL")[:2])
    with transaction.atomic():
        if len(attempts) == 1:
            from .distribution_worker import finish_if_done, locked_message

            attempt = attempts[0]
            try:
                _, message, run = locked_message(attempt.message_id)
            except CampaignMessage.DoesNotExist:
                return False
            attempt.refresh_from_db()
            event = EngagementEvent.objects.select_for_update().get(pk=event_id)
            if event.attempt_id:
                return True
            identifiers_agree = not (attempt.provider_message_id and event.provider_message_id
                                     and attempt.provider_message_id != event.provider_message_id)
            if identifiers_agree and attempt.status not in {DeliveryStatus.SENDING, DeliveryStatus.SKIPPED, DeliveryStatus.CANCELLED}:
                for field, value in sent_fields(attempt, message).items():
                    setattr(event, field, value)
                event.next_match_at = None
                event.save(update_fields=["attempt", "channel", "language", "next_match_at"])
                apply_evidence(event, attempt, message)
                finish_if_done(run, timezone.now())
                return True
        now = timezone.now()
        next_match = now + timedelta(minutes=1) if now - event.received_at < timedelta(days=7) else None
        EngagementEvent.objects.filter(pk=event_id, attempt__isnull=True).update(next_match_at=next_match)
    return False


@transaction.atomic
def record_action(token, action, values):
    now = timezone.now()
    campaign_id = EngagementLink.objects.filter(digest=digest(token)).values_list(
        "attempt__message__occurrence__schedule__campaign_id", flat=True,
    ).first()
    if campaign_id is None or not Campaign.objects.select_for_update().filter(pk=campaign_id).exists():
        raise NotFound("This engagement link is unavailable.")
    link = active_link(token, lock=True)
    attempt = link.attempt
    message = attempt.message
    member = None
    if action == "unsubscribe":
        member = AudienceMember.objects.select_for_update().filter(pk=message.recipient_id).first()
        if member is None or member.is_unsubscribed:
            return {"action": action, "recorded": False, "destination": link.destination or None}
    event, created = EngagementEvent.objects.get_or_create(
        key=event_key("public", message.pk, action),
        defaults={"source": "public", "kind": action, "occurred_at": now, **sent_fields(attempt, message)},
    )
    if created:
        if action == "feedback":
            status = "pending" if values.get("comment") and event.language in LANGUAGES else "unclassified"
            EngagementFeedback.objects.create(event=event, **values,
                                               sentiment_status=status)
        if action == "unsubscribe":
            set_audience_opt_out(member)
        elif action in POINTS:
            member = AudienceMember.objects.select_for_update().filter(pk=message.recipient_id).first()
            if member:
                member.last_engaged_at = max(member.last_engaged_at or now, now)
                member.engagement_score = min(100, (member.engagement_score or 0) + POINTS[action])
                member.save(update_fields=["last_engaged_at", "engagement_score", "updated_at"])
    return {"action": action, "recorded": created, "destination": link.destination or None}


def active_link(token, *, lock=False):
    links = EngagementLink.objects.select_related("attempt__message").filter(
        digest=digest(token), action="campaign_engagement", revoked_at__isnull=True, expires_at__gt=timezone.now(),
    )
    if lock:
        links = links.select_for_update(of=("self",))
    link = links.first()
    if not link or link.attempt.status not in LINK_OUTCOMES:
        raise NotFound("This engagement link is unavailable.")
    return link


def link_status(token):
    link = active_link(token)
    message = link.attempt.message
    keys = [event_key("public", message.pk, action) for action in ("feedback", "participate", "unsubscribe")]
    completed = set(EngagementEvent.objects.filter(key__in=keys).values_list("kind", flat=True))
    member = AudienceMember.objects.filter(pk=message.recipient_id).values_list("is_unsubscribed", flat=True).first()
    return {"has_destination": bool(link.destination), "feedback_submitted": "feedback" in completed,
            "participation_confirmed": "participate" in completed, "unsubscribe_processed": "unsubscribe" in completed,
            "unsubscribed": member is not False}


def process_engagement():
    unmatched = EngagementEvent.objects.filter(next_match_at__lte=timezone.now()).order_by("next_match_at", "pk")
    for event_id in list(unmatched.values_list("pk", flat=True)[:30]):
        match_brevo(event_id)
    pending = EngagementFeedback.objects.filter(sentiment_status="pending").select_related(
        "event__attempt__message__occurrence__schedule__campaign",
    ).order_by("pk")
    # One local analysis per tick. A worker restart leaves unfinished feedback pending.
    for feedback in pending[:1]:
        analyze_feedback(feedback)


def analyze_feedback(feedback):
    campaign = feedback.event.attempt.message.occurrence.schedule.campaign
    try:
        service = urlsplit(settings.AI_SERVICE_URL)
        if service.hostname not in {"ai-service", "localhost", "127.0.0.1", "::1"}:
            raise ValueError("Feedback analysis requires the local service")
        report = request_copy_service("sentiment", {
            "language": feedback.event.language, "category": campaign.category,
            "copy": {"subject": ".", "content": feedback.comment},
        }, AnalysisPayloadSerializer, allow_redirects=False, timeout=5)
        label = report["sentiment"]["label"]
        status = "unclassified" if label == "undetermined" else "classified"
    except (APIException, OSError, ValueError):
        label, status = "", "failed"
    EngagementFeedback.objects.filter(pk=feedback.pk, sentiment_status="pending").update(
        sentiment_status=status, sentiment_label=label if status == "classified" else "",
    )
