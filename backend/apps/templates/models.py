"""
Message template data model (PRD Day 5).

Provides reusable, language-specific message templates for campaigns across
multiple channels. Templates use ``{{placeholder}}`` syntax for personalisation.
"""
from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxLengthValidator
from django.db import models
from django.utils.translation import gettext_lazy as _


class TemplateCategory(models.TextChoices):
    PUBLIC_AWARENESS = "PUBLIC_AWARENESS", "Public Awareness"
    HEALTH_AWARENESS = "HEALTH_AWARENESS", "Health Awareness"
    EMERGENCY_ALERT = "EMERGENCY_ALERT", "Emergency Alert"
    EDUCATIONAL_NOTIFICATION = "EDUCATIONAL_NOTIFICATION", "Educational Notification"
    ORGANIZATIONAL_ANNOUNCEMENT = "ORGANIZATIONAL_ANNOUNCEMENT", "Organizational Announcement"


class ChannelHint(models.TextChoices):
    ANY = "ANY", "Any"
    EMAIL = "EMAIL", "Email"
    SMS = "SMS", "SMS"
    WHATSAPP = "WHATSAPP", "WhatsApp"


class MessageTemplate(models.Model):
    """A reusable message template (PRD Day 5)."""

    id = models.BigAutoField(primary_key=True)
    name = models.CharField(_("name"), max_length=200)
    category = models.CharField(
        _("category"),
        max_length=40,
        choices=TemplateCategory.choices,
    )
    language = models.ForeignKey(
        "masters.Language",
        on_delete=models.PROTECT,
        related_name="message_templates",
        verbose_name=_("language"),
    )
    channel_hint = models.CharField(
        _("channel hint"),
        max_length=20,
        choices=ChannelHint.choices,
        default=ChannelHint.ANY,
    )
    subject = models.CharField(
        _("subject"),
        max_length=200,
        blank=True,
        default="",
        help_text=_("Required for EMAIL channel_hint."),
    )
    content = models.TextField(
        _("content"),
        validators=[MaxLengthValidator(5000)],
        help_text=_("Template body. Use {{placeholder}} syntax. Max 5000 chars."),
    )
    is_active = models.BooleanField(_("is active"), default=True, db_index=True)
    requires_content_review = models.BooleanField(default=False, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_templates",
        verbose_name=_("created by"),
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_templates",
        verbose_name=_("updated by"),
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        db_table = "message_templates"
        verbose_name = _("message template")
        verbose_name_plural = _("message templates")
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["name", "language"],
                name="uniq_template_name_language",
            ),
        ]
        indexes = [
            models.Index(fields=["is_active"], name="template_is_active_idx"),
            models.Index(fields=["category"], name="template_category_idx"),
            models.Index(fields=["language"], name="template_language_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.language_id})"

    def clean(self):
        super().clean()
        self.name = (self.name or "").strip()
        self.subject = (self.subject or "").strip()
        if self.channel_hint == ChannelHint.EMAIL and not self.subject.strip():
            raise ValidationError({"subject": "Subject is required for EMAIL templates."})
