"""
Segment model for dynamic audience segmentation (PRD Section 9.7).

A segment is a saved, dynamic filter over eligible audience members. Membership
is computed at query time; `last_count`/`last_count_at` are a cached snapshot
refreshed on save and via the recount endpoint. The Segment model deliberately
does not reference the (not-yet-built) campaign app to avoid circular imports;
the campaign↔segment relationship is deferred to Milestone 2.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _


class Segment(models.Model):
    """A dynamic audience segment defined by JSON filter rules."""

    id = models.BigAutoField(primary_key=True)
    name = models.CharField(_("name"), max_length=150)
    description = models.TextField(_("description"), blank=True, default="")
    rules = models.JSONField(_("filter rules"), default=dict, blank=True)
    rules_version = models.PositiveSmallIntegerField(_("rules version"), default=1)
    is_active = models.BooleanField(_("is active"), default=True)
    last_count = models.IntegerField(_("last counted size"), blank=True, null=True)
    last_count_at = models.DateTimeField(_("last counted at"), blank=True, null=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="segments_created",
        verbose_name=_("created by"),
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="segments_updated",
        verbose_name=_("updated by"),
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    objects = models.Manager()

    class Meta:
        db_table = "segments"
        verbose_name = _("segment")
        verbose_name_plural = _("segments")
        ordering = ["-created_at"]
        constraints = [
            # Case-insensitive unique name (PRD 9.7).
            models.UniqueConstraint(
                Lower("name"),
                name="uniq_segment_name_ci",
            ),
        ]
        indexes = [
            models.Index(fields=["is_active"], name="seg_active_idx"),
            models.Index(fields=["created_at"], name="seg_created_idx"),
        ]

    def __str__(self) -> str:
        return self.name

    def clean(self):
        super().clean()
        self.name = (self.name or "").strip()
        if not self.name:
            raise ValidationError({"name": _("Name is required.")})

    @property
    def is_archived(self) -> bool:
        return not self.is_active
