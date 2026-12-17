"""Durable campaign distribution records."""

import uuid

from django.conf import settings
from django.db import models


class OccurrenceStatus(models.TextChoices):
    SCHEDULED = "SCHEDULED"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    MISSED = "MISSED"


class DeliveryStatus(models.TextChoices):
    PENDING = "PENDING"
    SENDING = "SENDING"
    RETRYING = "RETRYING"
    ACCEPTED = "ACCEPTED"
    DELIVERED = "DELIVERED"
    SIMULATED = "SIMULATED"
    UNKNOWN = "UNKNOWN"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    CANCELLED = "CANCELLED"


PENDING_DELIVERIES = (
    DeliveryStatus.PENDING, DeliveryStatus.SENDING, DeliveryStatus.RETRYING,
)


class CampaignSchedule(models.Model):
    campaign = models.ForeignKey("campaigns.Campaign", on_delete=models.CASCADE, related_name="schedules")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True)
    idempotency_key = models.CharField(max_length=128)
    request_hash = models.CharField(max_length=64)
    approval_revision = models.DateTimeField()
    campaign_title = models.CharField(max_length=200)
    approved_copy = models.JSONField()
    render_values = models.JSONField(null=True, blank=True)
    channels = models.JSONField()
    fallback_to_english = models.BooleanField(default=False)
    cadence = models.CharField(max_length=8)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["campaign", "idempotency_key"], name="unique_campaign_schedule_key")]


class CampaignOccurrence(models.Model):
    schedule = models.ForeignKey(CampaignSchedule, on_delete=models.CASCADE, related_name="occurrences")
    ordinal = models.PositiveSmallIntegerField()
    scheduled_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=OccurrenceStatus.choices, default=OccurrenceStatus.SCHEDULED)
    reason_code = models.CharField(max_length=64, blank=True)
    membership_resolved_at = models.DateTimeField(null=True)
    membership_count = models.PositiveIntegerField(null=True)
    segment_id_snapshot = models.PositiveBigIntegerField(null=True)
    segment_rules = models.JSONField(null=True)
    finished_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["schedule", "ordinal"], name="unique_schedule_occurrence")]
        indexes = [models.Index(fields=["status", "scheduled_at"], name="campaign_occurrence_due_idx")]


class CampaignMessage(models.Model):
    occurrence = models.ForeignKey(CampaignOccurrence, on_delete=models.CASCADE, related_name="messages")
    # Preserve resolved identity and deduplication even if the audience record is erased.
    recipient_id = models.PositiveBigIntegerField()
    channel = models.CharField(max_length=8)
    status = models.CharField(max_length=12, choices=DeliveryStatus.choices, default=DeliveryStatus.PENDING)
    reason_code = models.CharField(max_length=64, blank=True)
    next_attempt_at = models.DateTimeField(null=True)
    missing_placeholders = models.JSONField(default=list, blank=True)
    preferred_language = models.CharField(max_length=8, blank=True)
    selected_language = models.CharField(max_length=8, blank=True)
    selection = models.CharField(max_length=10, blank=True)
    template_snapshot_id = models.PositiveBigIntegerField(null=True)
    sms_encoding = models.CharField(max_length=8, blank=True)
    sms_segments = models.PositiveIntegerField(null=True)
    attempt_count = models.PositiveSmallIntegerField(default=0)
    accepted_at = models.DateTimeField(null=True)
    delivered_at = models.DateTimeField(null=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["occurrence", "recipient_id", "channel"], name="unique_occurrence_recipient_channel")]
        indexes = [models.Index(fields=["status", "next_attempt_at"], name="campaign_message_due_idx")]


class CampaignDeliveryAttempt(models.Model):
    message = models.ForeignKey(CampaignMessage, on_delete=models.CASCADE, related_name="attempts")
    number = models.PositiveSmallIntegerField()
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    provider = models.CharField(max_length=12)
    status = models.CharField(max_length=12, choices=DeliveryStatus.choices, default=DeliveryStatus.SENDING)
    reason_code = models.CharField(max_length=64, blank=True)
    provider_message_id = models.CharField(max_length=255, blank=True)
    submitted_payload = models.JSONField(null=True, blank=True)
    transient_failure = models.BooleanField(default=False)
    started_at = models.DateTimeField()
    lease_until = models.DateTimeField()
    finished_at = models.DateTimeField(null=True)
    reconcile_at = models.DateTimeField(null=True)
    lookup_count = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["message", "number"], name="unique_message_attempt")]
        indexes = [
            models.Index(fields=["status", "lease_until"], name="campaign_attempt_lease_idx"),
            models.Index(fields=["reconcile_at"], name="campaign_attempt_lookup_idx"),
            models.Index(fields=["provider", "provider_message_id"], name="campaign_attempt_provider_idx"),
        ]
