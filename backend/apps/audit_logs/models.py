"""
Audit log model for SANDESH platform.
Implements exact schema from PRD Section 9.11.
Append-only log recording security, authentication, and administrative actions.
"""
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class AuditLog(models.Model):
    """
    Append-only audit log.
    Captures actor, action code, affected entity, structured non-sensitive metadata,
    client IP address, user agent, and timestamp.
    """

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
        verbose_name=_("actor"),
    )
    actor_email = models.CharField(
        _("actor email"),
        max_length=254,
        blank=True,
        default="",
        help_text=_("Denormalized email of the actor so records survive user deletion/changes."),
    )
    action = models.CharField(
        _("action"),
        max_length=60,
        db_index=True,
        help_text=_("Event code, e.g. auth.login, user.approve, user.deactivate"),
    )
    entity_type = models.CharField(
        _("entity type"),
        max_length=40,
        blank=True,
        default="",
        db_index=True,
        help_text=_("Type of entity affected, e.g. user, organization, campaign"),
    )
    entity_id = models.CharField(
        _("entity ID"),
        max_length=40,
        blank=True,
        default="",
        db_index=True,
        help_text=_("Primary identifier of the affected entity as a string."),
    )
    changes = models.JSONField(
        _("changes / metadata"),
        default=dict,
        blank=True,
        help_text=_("Structured non-sensitive changes. Never stores passwords, tokens, or PII."),
    )
    ip_address = models.GenericIPAddressField(
        _("IP address"),
        null=True,
        blank=True,
        help_text=_("Client IP address resolved behind trusted reverse proxies."),
    )
    user_agent = models.CharField(
        _("user agent"),
        max_length=300,
        blank=True,
        default="",
    )
    created_at = models.DateTimeField(
        _("created at"),
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        db_table = "audit_logs"
        verbose_name = _("audit log")
        verbose_name_plural = _("audit logs")
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["action", "created_at"], name="audit_act_time_idx"),
            models.Index(fields=["entity_type", "entity_id"], name="audit_entity_idx"),
            models.Index(fields=["actor_email", "created_at"], name="audit_actor_time_idx"),
        ]

    def __str__(self) -> str:
        actor_str = self.actor_email or (self.actor.email if self.actor else "system/anonymous")
        return f"[{self.created_at}] {actor_str} - {self.action} ({self.entity_type} {self.entity_id})"

