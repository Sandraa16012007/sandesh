"""Campaign schedule mutations. All writers lock the campaign first."""

import hashlib
import json
import re
from datetime import timedelta, timezone as utc

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit_logs.constants import AuditAction
from apps.audit_logs.services import record_audit_event
from apps.templates.services import extract_placeholders

from .approval import missing_campaign_values
from .distribution_copy import approval_copy, missing_english_channels
from .distribution_models import CampaignMessage, CampaignOccurrence, CampaignSchedule, DeliveryStatus, OccurrenceStatus
from .models import Campaign
from .rendering import organization_render_values
from .services import Conflict

OPEN_RUNS = (OccurrenceStatus.SCHEDULED, OccurrenceStatus.ACTIVE)
MAX_OCCURRENCES = 12
CADENCES = {"ONCE": 0, "DAILY": 1, "WEEKLY": 7}


def distribution_audit(action, campaign_id, request=None, **changes):
    record_audit_event(action=action, entity_type="campaign", entity_id=str(campaign_id),
                       request=request, changes=changes)


def has_open_runs(campaign):
    return CampaignOccurrence.objects.filter(schedule__campaign=campaign, status__in=OPEN_RUNS).exists()


def schedule_times(start, cadence, count, now):
    if start is None:
        if cadence != "ONCE":
            raise ValidationError({"scheduled_at": "A recurring schedule requires a start time."})
        start = now
    elif start < now:
        raise ValidationError({"scheduled_at": "Use a future time or omit it for Send now."})
    start = start.astimezone(utc.utc)
    return [start + timedelta(days=index * CADENCES[cadence]) for index in range(count)]


@transaction.atomic
def create_schedule(campaign_id, *, key, channels, scheduled_at, cadence, occurrence_count, request, fallback_to_english=False):
    if not re.fullmatch(r"[!-~]{1,128}", key or ""):
        raise ValidationError({"idempotency_key": "Supply a 1–128 character Idempotency-Key header without spaces."})
    campaign = get_object_or_404(Campaign.objects.select_for_update(), pk=campaign_id)
    channels = sorted(channels)
    start = scheduled_at.astimezone(utc.utc).isoformat() if scheduled_at else None
    options = [channels, start, cadence, occurrence_count]
    if fallback_to_english:
        options.append(True)
    payload = json.dumps(options, separators=(",", ":"))
    fingerprint = hashlib.sha256(payload.encode()).hexdigest()
    existing = campaign.schedules.filter(idempotency_key=key).first()
    if existing:
        if existing.request_hash != fingerprint:
            raise Conflict("Idempotency key belongs to a different request.", code="idempotency_conflict")
        return existing, False
    if has_open_runs(campaign):
        raise Conflict("Campaign already has pending or active occurrences.", code="open_schedule")
    if (cadence == "ONCE" and occurrence_count != 1) or (cadence != "ONCE" and not 2 <= occurrence_count <= MAX_OCCURRENCES):
        raise ValidationError({"occurrence_count": "Use 1 for ONCE or 2–12 for DAILY and WEEKLY."})
    variants = approval_copy(campaign)
    if fallback_to_english and (missing := missing_english_channels(variants, channels)):
        raise ValidationError({"fallback_to_english": f"Approve compatible English copy for {', '.join(missing)} first."})
    values = campaign.render_values_snapshot
    if values is None:
        values = organization_render_values(campaign.render_values)
    for variant in variants:
        for channel in channels:
            if variant["channel"] not in {channel, "ANY"}:
                continue
            text = variant["body"]
            if channel in {"EMAIL", "PUSH"}:
                text += "\n" + variant["subject"]
            missing = list(missing_campaign_values(campaign, variant["language"], set(extract_placeholders(text)), values))
            if missing:
                raise ValidationError({"copy": f"{channel} / {variant['language']}: supply {', '.join(missing)} in Templates and approve again."})
    times = schedule_times(scheduled_at, cadence, occurrence_count, timezone.now())
    schedule = CampaignSchedule.objects.create(
        campaign=campaign, idempotency_key=key, request_hash=fingerprint, channels=channels,
        cadence=cadence, approval_revision=campaign.approved_at, campaign_title=campaign.title,
        approved_copy=variants, created_by=request.user,
        render_values=values, fallback_to_english=fallback_to_english,
    )
    CampaignOccurrence.objects.bulk_create([
        CampaignOccurrence(schedule=schedule, ordinal=index, scheduled_at=start_time)
        for index, start_time in enumerate(times, 1)
    ])
    distribution_audit(AuditAction.CAMPAIGN_DISTRIBUTION_CREATE, campaign_id, request,
                       schedule_id=schedule.pk, channels=channels, occurrence_count=len(times),
                       fallback_to_english=fallback_to_english)
    return schedule, True


@transaction.atomic
def reschedule(campaign_id, schedule_id, start, request):
    campaign = get_object_or_404(Campaign.objects.select_for_update(), pk=campaign_id)
    schedule = get_object_or_404(campaign.schedules, pk=schedule_id)
    occurrences = list(schedule.occurrences.filter(status=OccurrenceStatus.SCHEDULED).order_by("ordinal"))
    if schedule.cancelled_at or not occurrences:
        raise Conflict("No pending occurrences can be rescheduled.", code="no_pending_occurrences")
    times = schedule_times(start, schedule.cadence, len(occurrences), timezone.now())
    for run, due in zip(occurrences, times):
        run.scheduled_at = due
    CampaignOccurrence.objects.bulk_update(occurrences, ["scheduled_at"])
    distribution_audit(AuditAction.CAMPAIGN_DISTRIBUTION_RESCHEDULE, campaign_id, request,
                       schedule_id=schedule.pk, scheduled_at=times[0].isoformat())
    return schedule


def cancel_schedule_locked(schedule, now):
    if schedule.cancelled_at:
        return False
    schedule.cancelled_at = now
    schedule.save(update_fields=["cancelled_at"])
    runs = schedule.occurrences.filter(status__in=OPEN_RUNS)
    CampaignMessage.objects.filter(occurrence__in=runs, status__in=[DeliveryStatus.PENDING, DeliveryStatus.RETRYING]).update(
        status=DeliveryStatus.CANCELLED, reason_code="CANCELLED", next_attempt_at=None, updated_at=now,
    )
    runs.update(status=OccurrenceStatus.CANCELLED, reason_code="CANCELLED", finished_at=now)
    return True


def cancel_open_schedules_locked(campaign, request=None):
    now = timezone.now()
    schedules = campaign.schedules.filter(cancelled_at__isnull=True, occurrences__status__in=OPEN_RUNS).distinct()
    for schedule in schedules:
        cancel_schedule_locked(schedule, now)
        distribution_audit(AuditAction.CAMPAIGN_DISTRIBUTION_CANCEL, campaign.pk, request, schedule_id=schedule.pk)


@transaction.atomic
def cancel_schedule(campaign_id, schedule_id, request):
    campaign = get_object_or_404(Campaign.objects.select_for_update(), pk=campaign_id)
    schedule = get_object_or_404(campaign.schedules, pk=schedule_id)
    if cancel_schedule_locked(schedule, timezone.now()):
        distribution_audit(AuditAction.CAMPAIGN_DISTRIBUTION_CANCEL, campaign_id, request, schedule_id=schedule.pk)
    return schedule
