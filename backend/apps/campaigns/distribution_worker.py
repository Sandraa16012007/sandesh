"""PostgreSQL-backed due runs and delivery processing."""

from datetime import datetime, time, timedelta, timezone as utc
from time import monotonic

from django.conf import settings
from django.db import connection, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.audience.models import AudienceMember
from apps.audit_logs.constants import AuditAction
from apps.segments.services import segment_members_queryset

from apps.core.masking import mask_email, mask_phone

from .distribution_copy import choose_delivery, provider_readiness
from .distribution_models import (
    PENDING_DELIVERIES, CampaignDeliveryAttempt, CampaignMessage, CampaignOccurrence, DeliveryStatus, OccurrenceStatus,
)
from .distribution_providers import failure_outcome, lookup, submit
from .distribution_schedules import distribution_audit
from .engagement import apply_evidence, local_evidence, process_engagement
from .engagement_links import issue_link
from .models import Campaign, CampaignStatus
from .rendering import organization_render_values
from .services import Conflict
from .smoke_delivery import SmokeError

CATCH_UP = timedelta(hours=1)
ATTEMPT_LEASE = timedelta(minutes=2)
BACKOFF_SECONDS = (30, 120)
MAX_ATTEMPTS = len(BACKOFF_SECONDS) + 2  # Three automatic attempts, plus one explicit retry.
LOOKUP_DELAYS = (10, 30, 120, 300)
TICK_LOCK = 734531802


def same_approval(campaign, schedule):
    return campaign.status == CampaignStatus.APPROVED and campaign.approved_at == schedule.approval_revision


@transaction.atomic
def start_occurrence(run_id, now):
    run = CampaignOccurrence.objects.select_related("schedule").filter(pk=run_id).first()
    if run is None:
        return
    campaign = Campaign.objects.select_for_update().filter(pk=run.schedule.campaign_id).first()
    if campaign is None:
        return
    run.refresh_from_db()
    if run.status != OccurrenceStatus.SCHEDULED or run.scheduled_at > now:
        return
    schedule = run.schedule
    if schedule.cancelled_at or not same_approval(campaign, schedule):
        stop_run(run, OccurrenceStatus.CANCELLED, now, "APPROVAL_OR_SCHEDULE_INVALIDATED")
        return
    if run.scheduled_at < now - CATCH_UP:
        stop_run(run, OccurrenceStatus.MISSED, now, "CATCH_UP_WINDOW_EXPIRED")
        return
    segment = campaign.segment
    if segment is None or not segment.is_active:
        stop_run(run, OccurrenceStatus.CANCELLED, now, "SEGMENT_UNAVAILABLE")
        return
    rules = segment.rules
    members = segment_members_queryset(rules).order_by("pk").values_list("pk", flat=True)
    buffer = []
    count = 0
    for member_id in members.iterator(chunk_size=500):
        count += 1
        buffer.extend(CampaignMessage(occurrence=run, recipient_id=member_id, channel=channel, next_attempt_at=now)
                      for channel in schedule.channels)
        if len(buffer) >= 500:
            CampaignMessage.objects.bulk_create(buffer, batch_size=500)
            buffer.clear()
    CampaignMessage.objects.bulk_create(buffer, batch_size=500)
    run.status = OccurrenceStatus.ACTIVE
    run.membership_count = count
    run.membership_resolved_at = now
    run.segment_id_snapshot = segment.pk
    run.segment_rules = rules
    run.save(update_fields=["status", "membership_count", "membership_resolved_at", "segment_id_snapshot", "segment_rules"])
    distribution_audit(AuditAction.CAMPAIGN_RUN_START, campaign.pk, run_id=run.pk, membership_count=count)
    finish_if_done(run, now)


def stop_run(run, status, now, reason=""):
    run.status, run.finished_at, run.reason_code = status, now, reason
    run.save(update_fields=["status", "finished_at", "reason_code"])
    distribution_audit(AuditAction.CAMPAIGN_RUN_FINISH, run.schedule.campaign_id, run_id=run.pk,
                       status=status, reason_code=reason)


def finish_if_done(run, now):
    if run.status == OccurrenceStatus.ACTIVE and not run.messages.filter(status__in=PENDING_DELIVERIES).exists():
        stop_run(run, OccurrenceStatus.COMPLETED, now)


def locked_message(message_id):
    row = CampaignMessage.objects.select_related("occurrence__schedule").get(pk=message_id)
    campaign = Campaign.objects.select_for_update().filter(pk=row.occurrence.schedule.campaign_id).first()
    if campaign is None:
        raise CampaignMessage.DoesNotExist
    row.refresh_from_db()
    return campaign, row, row.occurrence


@transaction.atomic
def claim_message(message_id, now):
    try:
        _, message, run = locked_message(message_id)
    except CampaignMessage.DoesNotExist:
        return None
    if (run.status != OccurrenceStatus.ACTIVE or message.status not in {DeliveryStatus.PENDING, DeliveryStatus.RETRYING}
            or message.next_attempt_at is None or message.next_attempt_at > now):
        return None
    provider = provider_readiness(message.channel)["provider"]
    message.status = DeliveryStatus.SENDING
    message.attempt_count += 1
    message.next_attempt_at = None
    message.save(update_fields=["status", "attempt_count", "next_attempt_at", "updated_at"])
    return CampaignDeliveryAttempt.objects.create(message=message, provider=provider, number=message.attempt_count,
                                                  started_at=now, lease_until=now + ATTEMPT_LEASE).pk


def save_choice(message, choice):
    message.preferred_language = choice.preferred
    message.selected_language = choice.variant["language"] if choice.variant else ""
    message.template_snapshot_id = choice.variant["id"] if choice.variant else None
    message.selection = choice.selection
    message.sms_encoding = choice.encoding
    message.sms_segments = choice.segments
    message.missing_placeholders = list(choice.missing_placeholders)


def retry_due_at(attempt, now, seconds):
    due = now + timedelta(seconds=seconds)
    if attempt.provider == "brevo" and attempt.started_at.astimezone(utc.utc).date() == now.astimezone(utc.utc).date():
        # A confirmed live rejection consumes the Phase 1B cap for that UTC day.
        next_day = now.astimezone(utc.utc).date() + timedelta(days=1)
        return max(due, datetime.combine(next_day, time.min, tzinfo=utc.utc))
    return due


def finish_attempt(attempt, message, run, status, now, *, reason="", provider_id="", transient=False):
    attempt.status = status
    attempt.finished_at = now
    attempt.reason_code = reason
    attempt.provider_message_id = provider_id
    attempt.transient_failure = transient
    if status in {DeliveryStatus.UNKNOWN, DeliveryStatus.ACCEPTED} and attempt.provider in {"mailpit", "brevo"}:
        attempt.reconcile_at = now + timedelta(seconds=LOOKUP_DELAYS[0])
    attempt.save(update_fields=["status", "finished_at", "reason_code", "provider_message_id", "transient_failure", "reconcile_at",
                                "submitted_payload"])
    local_evidence(attempt, message, status.lower(), now, provider_id=provider_id)
    if message.status != DeliveryStatus.SENDING:
        return
    message.status = status
    message.reason_code = reason
    if status == DeliveryStatus.ACCEPTED:
        message.accepted_at = now
    if transient and attempt.number <= len(BACKOFF_SECONDS):
        message.status = DeliveryStatus.RETRYING
        message.next_attempt_at = retry_due_at(attempt, now, BACKOFF_SECONDS[attempt.number - 1])
    message.save(update_fields=["status", "reason_code", "accepted_at", "next_attempt_at", "preferred_language",
                                "selected_language", "selection", "template_snapshot_id", "sms_encoding", "sms_segments",
                                "missing_placeholders", "updated_at"])
    finish_if_done(run, now)


@transaction.atomic
def perform_attempt(attempt_id):
    attempt = CampaignDeliveryAttempt.objects.filter(pk=attempt_id).first()
    if attempt is None:
        return
    try:
        campaign, message, run = locked_message(attempt.message_id)
    except CampaignMessage.DoesNotExist:
        return
    attempt.refresh_from_db()
    if attempt.status != DeliveryStatus.SENDING:
        return
    now = timezone.now()
    if message.status != DeliveryStatus.SENDING:
        finish_attempt(attempt, message, run, DeliveryStatus.CANCELLED, now, reason="MESSAGE_NO_LONGER_PENDING")
        return
    if attempt.lease_until <= now:
        finish_attempt(attempt, message, run, DeliveryStatus.UNKNOWN, now, reason="ATTEMPT_LEASE_EXPIRED")
        return
    if run.status != OccurrenceStatus.ACTIVE or run.schedule.cancelled_at or not same_approval(campaign, run.schedule):
        finish_attempt(attempt, message, run, DeliveryStatus.CANCELLED, now, reason="CANCELLED")
        return
    # The campaign and recipient locks serialize the final consent/cancellation check with provider handoff.
    member = AudienceMember.objects.select_for_update(of=("self",)).with_related().filter(pk=message.recipient_id).first()
    provider = provider_readiness(message.channel)
    choice = choose_delivery(member, message.channel, run.schedule.approved_copy, run.schedule.campaign_title,
                             schedule_render_values(run.schedule), provider, link_url="",
                             fallback_to_english=run.schedule.fallback_to_english)
    save_choice(message, choice)
    reason = choice.reason or ("PROVIDER_CHANGED" if attempt.provider != provider["provider"] else "")
    if reason:
        finish_attempt(attempt, message, run, DeliveryStatus.SKIPPED, timezone.now(), reason=reason)
        return
    if link_url := issue_link(attempt, message.channel, now):
        choice = choice.with_tracking(message.channel, link_url)
        save_choice(message, choice)
    destination = None
    if message.channel == "EMAIL":
        destination = mask_email(choice.destination)
    elif message.channel in {"SMS", "WHATSAPP"}:
        destination = mask_phone(choice.destination)
    attempt.submitted_payload = {"subject": choice.subject, "body": choice.body,
                                 "language": choice.variant["language"], "masked_destination": destination}
    if attempt.provider == "brevo" and settings.CAMPAIGN_BREVO_OPEN_TRACKING and settings.CAMPAIGN_BREVO_WEBHOOK_SECRET:
        attempt.submitted_payload["open_tracking"] = True
    try:
        status, provider_id = submit(attempt.provider, choice, attempt.reference)
    except SmokeError as error:
        status, reason, transient = failure_outcome(error)
        if status == DeliveryStatus.SKIPPED:
            attempt.submitted_payload = None
        finish_attempt(attempt, message, run, status, timezone.now(), reason=reason, transient=transient)
    else:
        finish_attempt(attempt, message, run, status, timezone.now(), provider_id=provider_id)


@transaction.atomic
def recover_attempt(attempt_id, now):
    attempt = CampaignDeliveryAttempt.objects.filter(pk=attempt_id).first()
    if attempt is None:
        return
    try:
        _, message, run = locked_message(attempt.message_id)
    except CampaignMessage.DoesNotExist:
        return
    attempt.refresh_from_db()
    if attempt.status == DeliveryStatus.SENDING and attempt.lease_until <= now:
        finish_attempt(attempt, message, run, DeliveryStatus.UNKNOWN, now, reason="ATTEMPT_LEASE_EXPIRED")


def reconcile_attempt(attempt_id, now):
    # Network lookup has no send side effects. Perform it without holding the campaign lock.
    attempt = CampaignDeliveryAttempt.objects.filter(pk=attempt_id).first()
    if attempt is None:
        return
    evidence = lookup(attempt)
    with transaction.atomic():
        try:
            _, message, _ = locked_message(attempt.message_id)
        except CampaignMessage.DoesNotExist:
            return
        attempt.refresh_from_db()
        if attempt.reconcile_at is None or attempt.reconcile_at > now:
            return
        attempt.lookup_count += 1
        if evidence:
            status, provider_id = evidence
            event = local_evidence(attempt, message, status.lower(), now, source="lookup", provider_id=provider_id)
            apply_evidence(event, attempt, message)
        if attempt.lookup_count < len(LOOKUP_DELAYS) and attempt.status in {DeliveryStatus.ACCEPTED, DeliveryStatus.UNKNOWN}:
            attempt.reconcile_at = now + timedelta(seconds=LOOKUP_DELAYS[attempt.lookup_count])
        else:
            attempt.reconcile_at = None
        attempt.save(update_fields=["lookup_count", "reconcile_at"])


@transaction.atomic
def retry_message(campaign_id, run_id, message_id, request):
    get_object_or_404(CampaignMessage, pk=message_id, occurrence_id=run_id, occurrence__schedule__campaign_id=campaign_id)
    try:
        campaign, message, run = locked_message(message_id)
    except CampaignMessage.DoesNotExist as exc:
        from rest_framework.exceptions import NotFound
        raise NotFound() from exc
    attempt = message.attempts.order_by("-number").first()
    if (message.status != DeliveryStatus.FAILED or message.attempt_count >= MAX_ATTEMPTS or not attempt
            or not attempt.transient_failure or run.status not in {OccurrenceStatus.COMPLETED, OccurrenceStatus.ACTIVE}
            or run.schedule.cancelled_at or not same_approval(campaign, run.schedule)
            or CampaignOccurrence.objects.filter(schedule__campaign=campaign, status__in=[OccurrenceStatus.ACTIVE, OccurrenceStatus.SCHEDULED])
            .exclude(schedule_id=run.schedule_id).exists()):
        raise Conflict("Only confirmed transient failures in a valid run can be retried.", code="retry_ineligible")
    member = AudienceMember.objects.with_related().filter(pk=message.recipient_id).first()
    choice = choose_delivery(member, message.channel, run.schedule.approved_copy, run.schedule.campaign_title,
                             schedule_render_values(run.schedule), provider_readiness(message.channel),
                             fallback_to_english=run.schedule.fallback_to_english)
    if choice.reason:
        raise Conflict("Delivery is no longer eligible.", code=choice.reason)
    message.status = DeliveryStatus.RETRYING
    message.next_attempt_at = retry_due_at(attempt, timezone.now(), 0)
    message.save(update_fields=["status", "next_attempt_at", "updated_at"])
    run.status, run.finished_at = OccurrenceStatus.ACTIVE, None
    run.save(update_fields=["status", "finished_at"])
    distribution_audit(AuditAction.CAMPAIGN_DISTRIBUTION_RETRY, campaign_id, request, run_id=run.pk, message_id=message.pk)
    return message


def schedule_render_values(schedule):
    return schedule.render_values if schedule.render_values is not None else organization_render_values()


def dispatch_due():
    # Beat can publish another tick before the prior task exits. The session lock is released on worker loss.
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s)", [TICK_LOCK])
        acquired = cursor.fetchone()[0]
    if not acquired:
        return
    try:
        now = timezone.now()
        due_runs = CampaignOccurrence.objects.filter(status=OccurrenceStatus.SCHEDULED, scheduled_at__lte=now)
        fresh = list(due_runs.filter(scheduled_at__gte=now - CATCH_UP).order_by("scheduled_at", "pk")
                     .values_list("pk", flat=True)[:4])
        overdue = list(due_runs.filter(scheduled_at__lt=now - CATCH_UP).order_by("scheduled_at", "pk")
                       .values_list("pk", flat=True)[:8])
        for run_id in fresh + overdue:
            start_occurrence(run_id, now)
        expired = list(CampaignDeliveryAttempt.objects.filter(status=DeliveryStatus.SENDING, lease_until__lte=now)
                       .order_by("lease_until", "pk").values_list("pk", flat=True)[:50])
        for attempt_id in expired:
            recover_attempt(attempt_id, now)
        due = list(CampaignMessage.objects.filter(status__in=[DeliveryStatus.PENDING, DeliveryStatus.RETRYING],
                                                 occurrence__status=OccurrenceStatus.ACTIVE, next_attempt_at__lte=now)
                   .order_by("next_attempt_at", "pk").values_list("pk", flat=True)[:8])
        deadline = monotonic() + 20
        for message_id in due:
            if attempt_id := claim_message(message_id, timezone.now()):
                perform_attempt(attempt_id)
            if monotonic() >= deadline:
                break
        checks = list(CampaignDeliveryAttempt.objects.filter(reconcile_at__lte=now)
                      .order_by("reconcile_at", "pk").values_list("pk", flat=True)[:4])
        for attempt_id in checks:
            reconcile_attempt(attempt_id, timezone.now())
        process_engagement()
    finally:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_unlock(%s)", [TICK_LOCK])
