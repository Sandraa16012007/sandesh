"""
Campaign data model and status machine (PRD Sections 8.4, 8.5, 9.8).

Campaigns reference saved segments (FK PROTECT), never copied static audience
lists. Template linkage is provided via ``CampaignTemplate`` as an integration
point for Day 5 (the ``message_templates`` module does not exist yet).

Status machine (PRD 8.5):
    new        -> DRAFT             (create)
    DRAFT      -> PENDING_APPROVAL  (submit; creator or campaigns.manage)
    PENDING_APPROVAL -> APPROVED    (approve; campaigns.manage; snapshots)
    PENDING_APPROVAL -> DRAFT       (reject/send back; reason required)
    APPROVED   -> DRAFT             (revert; reason required; clears snapshots)
    DRAFT/PENDING_APPROVAL/APPROVED -> CANCELLED (cancel; reason required)
    CANCELLED and COMPLETED are terminal.
"""
from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from .engagement_models import EngagementEvent, EngagementFeedback, EngagementLink  # noqa: F401
from .distribution_models import (  # noqa: F401 - Django discovers these models here.
    CampaignDeliveryAttempt,
    CampaignMessage,
    CampaignOccurrence,
    CampaignSchedule,
)


class CampaignCategory(models.TextChoices):
    """The five shared campaign categories (PRD 9.10 / A1)."""

    PUBLIC_AWARENESS = "PUBLIC_AWARENESS", _("Public Awareness")
    HEALTH_AWARENESS = "HEALTH_AWARENESS", _("Health Awareness")
    EMERGENCY_ALERT = "EMERGENCY_ALERT", _("Emergency Alert")
    EDUCATIONAL_NOTIFICATION = "EDUCATIONAL_NOTIFICATION", _("Educational Notification")
    ORGANIZATIONAL_ANNOUNCEMENT = "ORGANIZATIONAL_ANNOUNCEMENT", _("Organizational Announcement")


class CampaignStatus(models.TextChoices):
    """Campaign statuses (PRD 9.10). Reserved statuses are not offered in M1."""

    DRAFT = "DRAFT", _("Draft")
    PENDING_APPROVAL = "PENDING_APPROVAL", _("Pending Approval")
    APPROVED = "APPROVED", _("Approved")
    SCHEDULED = "SCHEDULED", _("Scheduled")
    ACTIVE = "ACTIVE", _("Active")
    COMPLETED = "COMPLETED", _("Completed")
    CANCELLED = "CANCELLED", _("Cancelled")

    @classmethod
    def milestones_1_statuses(cls):
        """Statuses offered/implemented in Milestone 1 (excludes reserved SCHEDULED/ACTIVE/COMPLETED)."""
        return [cls.DRAFT, cls.PENDING_APPROVAL, cls.APPROVED, cls.CANCELLED]

    @classmethod
    def terminal_statuses(cls):
        return [cls.CANCELLED, cls.COMPLETED]


COPY_EDITABLE_STATUSES = (CampaignStatus.DRAFT, CampaignStatus.PENDING_APPROVAL)


class CampaignCodeSequence(models.Model):
    """
    Database-backed sequence for campaign code generation.

    Guarantees unique ``CMP-YYYY-NNNNN`` codes under concurrent creation via
    ``select_for_update()`` row locking (PRD 1.3 / Section 1 requirement). This
    avoids the race-prone "count existing campaigns" approach.
    """

    year = models.PositiveSmallIntegerField(_("year"), primary_key=True)
    counter = models.PositiveIntegerField(_("counter"), default=0)

    class Meta:
        db_table = "campaign_code_sequences"
        verbose_name = _("campaign code sequence")
        verbose_name_plural = _("campaign code sequences")

    def __str__(self) -> str:
        return f"{self.year}:{self.counter}"


class Campaign(models.Model):
    render_values = models.JSONField(default=dict, blank=True)
    render_values_snapshot = models.JSONField(null=True, blank=True)
    """A planned communication effort (PRD 9.8)."""

    id = models.BigAutoField(primary_key=True)
    code = models.CharField(
        _("campaign code"),
        max_length=20,
        unique=True,
        help_text=_("Auto-generated in the format CMP-YYYY-NNNNN."),
    )
    title = models.CharField(_("title"), max_length=200)
    description = models.TextField(_("description"), blank=True, default="")
    category = models.CharField(
        _("category"),
        max_length=40,
        choices=CampaignCategory.choices,
    )
    objectives = models.TextField(
        _("objectives"),
        blank=True,
        default="",
        help_text=_("Required to submit for approval. Max 2,000 characters."),
    )
    segment = models.ForeignKey(
        "segments.Segment",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="campaigns",
        verbose_name=_("target segment"),
        help_text=_("Required to submit. Must be an active segment."),
    )
    start_at = models.DateTimeField(
        _("start at"),
        null=True,
        blank=True,
        help_text=_("Required to submit. Must be in the future at submission."),
    )
    end_at = models.DateTimeField(
        _("end at"),
        null=True,
        blank=True,
        help_text=_("Required to submit. Must be after start_at."),
    )
    status = models.CharField(
        _("status"),
        max_length=20,
        choices=CampaignStatus.choices,
        default=CampaignStatus.DRAFT,
        db_index=True,
    )
    submitted_at = models.DateTimeField(_("submitted at"), null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_campaigns",
        verbose_name=_("approved by"),
    )
    approved_at = models.DateTimeField(_("approved at"), null=True, blank=True)
    status_reason = models.TextField(
        _("status reason"),
        blank=True,
        default="",
        help_text=_("Last reject / revert / cancel reason."),
    )
    audience_count_snapshot = models.IntegerField(
        _("audience count snapshot"),
        null=True,
        blank=True,
        help_text=_("Captured segment count at approval."),
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="campaigns_created",
        verbose_name=_("created by"),
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="campaigns_updated",
        verbose_name=_("updated by"),
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    objects = models.Manager()

    class Meta:
        db_table = "campaigns"
        verbose_name = _("campaign")
        verbose_name_plural = _("campaigns")
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"], name="campaign_status_idx"),
            models.Index(fields=["category"], name="campaign_category_idx"),
            models.Index(fields=["created_by"], name="campaign_created_by_idx"),
            models.Index(fields=["start_at"], name="campaign_start_at_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                name="campaign_end_after_start",
                condition=~models.Q(end_at__isnull=True)
                | ~models.Q(start_at__isnull=True)
                | models.Q(end_at__gt=models.F("start_at")),
            ),
        ]

    def __str__(self) -> str:
        return f"{self.code} - {self.title}"

    def clean(self):
        super().clean()
        self.title = (self.title or "").strip()
        if self.end_at and self.start_at and self.end_at <= self.start_at:
            raise ValidationError(
                {"end_at": _("End date/time must be after start date/time.")}
            )


class CampaignStatusLog(models.Model):
    """Immutable log of every campaign status change (PRD 9.8)."""

    id = models.BigAutoField(primary_key=True)
    campaign = models.ForeignKey(
        Campaign,
        on_delete=models.CASCADE,
        related_name="status_logs",
        verbose_name=_("campaign"),
    )
    from_status = models.CharField(_("from status"), max_length=20, blank=True, default="")
    to_status = models.CharField(_("to status"), max_length=20)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="campaign_status_logs",
        verbose_name=_("actor"),
    )
    note = models.TextField(_("note / reason"), blank=True, default="")
    created_at = models.DateTimeField(_("created at"), auto_now_add=True, db_index=True)

    class Meta:
        db_table = "campaign_status_logs"
        verbose_name = _("campaign status log")
        verbose_name_plural = _("campaign status logs")
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["campaign", "created_at"], name="campaign_log_campaign_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.campaign.code}: {self.from_status} -> {self.to_status}"


class CampaignTemplate(models.Model):
    studio_source = models.ForeignKey(
        "GeneratedContent", null=True, blank=True, on_delete=models.SET_NULL, related_name="included_templates",
    )
    draft_variants = models.JSONField(default=dict, blank=True)
    variant_snapshots = models.JSONField(default=dict, blank=True)
    """
    Campaign <-> message template linkage (PRD 9.8, Day 5).
    """

    id = models.BigAutoField(primary_key=True)
    campaign = models.ForeignKey(
        Campaign,
        on_delete=models.CASCADE,
        related_name="linked_templates",
        verbose_name=_("campaign"),
    )
    template = models.ForeignKey(
        "templates.MessageTemplate",
        on_delete=models.PROTECT,
        related_name="campaign_links",
        verbose_name=_("template"),
    )
    content_review = models.ForeignKey(
        "ContentReview", on_delete=models.RESTRICT, null=True, blank=True, related_name="template_links",
    )
    template_name = models.CharField(_("template name"), max_length=200, blank=True, default="")
    channel_hint_snapshot = models.CharField(_("channel hint snapshot"), max_length=20, blank=True, default="")
    language = models.ForeignKey(
        "masters.Language",
        on_delete=models.PROTECT,
        related_name="campaign_templates",
        verbose_name=_("language"),
        help_text=_("Copied from the linked template at link time."),
    )
    is_default = models.BooleanField(_("is default"), default=False)
    subject_snapshot = models.CharField(_("subject snapshot"), max_length=200, blank=True, default="")
    content_snapshot = models.TextField(_("content snapshot"), blank=True, default="")
    snapshot_at = models.DateTimeField(_("snapshot at"), null=True, blank=True)

    class Meta:
        db_table = "campaign_templates"
        verbose_name = _("campaign template")
        verbose_name_plural = _("campaign templates")
        constraints = [
            models.UniqueConstraint(
                fields=["campaign", "template"],
                name="uniq_campaign_template",
            ),
            models.UniqueConstraint(
                fields=["campaign", "language", "channel_hint_snapshot"],
                name="uniq_campaign_template_lang_channel",
            ),
            models.UniqueConstraint(
                fields=["campaign"],
                condition=models.Q(is_default=True),
                name="uniq_campaign_default_template",
            ),
        ]
        indexes = [
            models.Index(fields=["campaign"], name="campaign_template_campaign_idx"),
        ]

    def __str__(self) -> str:
        return f"CampaignTemplate(campaign={self.campaign_id}, template={self.template_id})"


class GenerationRequest(models.Model):
    """A completed request to create a version of campaign copy."""

    class Operation(models.TextChoices):
        GENERATE = "generate", "Generate"
        REGENERATE = "regenerate", "Regenerate"
        REVISE = "revise", "Manual revision"
        TRANSLATE = "translate", "Translation"
        PERSONALIZE = "personalize", "Personalization"
        OPTIMIZE = "optimize", "Tone optimization"

    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="generation_requests")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="generation_requests"
    )
    operation = models.CharField(max_length=12, choices=Operation.choices)
    idempotency_key = models.CharField(max_length=128, null=True, blank=True)
    parameters = models.JSONField(default=dict)
    generation_options = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["campaign", "author", "idempotency_key"],
                name="uniq_campaign_generation_request_key",
            ),
        ]


class GeneratedContent(models.Model):
    """An immutable copy of a campaign draft version."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PERSONALIZED = "PERSONALIZED", "Personalized"
        OPTIMIZED = "OPTIMIZED", "Optimized"

    class ReviewStatus(models.TextChoices):
        PENDING = "pending", "Pending review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="generated_content")
    generation_request = models.OneToOneField(
        GenerationRequest, on_delete=models.CASCADE, related_name="result"
    )
    parent = models.OneToOneField(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="next_version"
    )
    version = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    payload = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    translation_source = models.ForeignKey(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="translations",
    )
    personalization_source = models.ForeignKey(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="personalizations",
    )
    optimization_source = models.ForeignKey(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="optimizations",
    )
    source_version = models.PositiveIntegerField(null=True, blank=True)
    source_hash = models.CharField(max_length=64, blank=True, default="")
    language = models.CharField(max_length=2, blank=True, default="")
    translation_profile = models.CharField(max_length=64, blank=True, default="")
    review_status = models.CharField(max_length=8, choices=ReviewStatus.choices, blank=True, default="")
    review_notes = models.TextField(blank=True, default="")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="reviewed_translations",
    )

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["translation_source", "source_version", "source_hash", "language", "translation_profile"],
                name="uniq_source_translation_language",
                condition=models.Q(parent__isnull=True),
            ),
        ]


class ContentAnalysis(models.Model):
    """A local diagnostic report for an immutable generated-content revision."""

    content = models.ForeignKey(GeneratedContent, on_delete=models.CASCADE, related_name="analysis_reports")
    fingerprint = models.CharField(max_length=64)
    report = models.JSONField()
    expires_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["content", "fingerprint"], name="uniq_content_analysis_profile")]


class ContentReview(models.Model):
    """A quality report and human decision for one saved content revision."""

    class Status(models.TextChoices):
        CHECKED = "CHECKED", "Checked"
        PENDING_REVIEW = "PENDING_REVIEW", "Pending review"
        APPROVED = "APPROVED", "Approved"
        CHANGES_REQUESTED = "CHANGES_REQUESTED", "Changes requested"

    content = models.ForeignKey(GeneratedContent, on_delete=models.CASCADE, related_name="quality_reviews")
    content_version = models.PositiveIntegerField()
    fingerprint = models.CharField(max_length=64)
    report = models.JSONField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CHECKED)
    checked_at = models.DateTimeField(auto_now_add=True)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="submitted_content_reviews",
    )
    submitted_at = models.DateTimeField(null=True)
    submission_comment = models.TextField(blank=True, default="")
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="decided_content_reviews",
    )
    reviewed_at = models.DateTimeField(null=True)
    reviewer_comment = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-pk"]


class TranslationJob(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    source = models.ForeignKey(GeneratedContent, on_delete=models.CASCADE, related_name="translation_jobs")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    request_key = models.CharField(max_length=64)
    source_version = models.PositiveIntegerField()
    source_hash = models.CharField(max_length=64)
    provider = models.CharField(max_length=20)
    model_revision = models.CharField(max_length=40)
    status = models.CharField(max_length=9, choices=Status.choices, default=Status.QUEUED, db_index=True)
    targets = models.JSONField()
    results = models.JSONField(default=dict)
    lease_token = models.UUIDField(null=True, editable=False)
    lease_until = models.DateTimeField(null=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["source", "request_key"], name="uniq_translation_job_request"),
        ]
