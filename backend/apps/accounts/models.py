"""
Custom user model for SANDESH platform.
Implements PRD Section 9.2 specifications.
"""
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from .managers import UserManager


class UserRole(models.TextChoices):
    ADMIN = "ADMIN", _("Administrator")
    CAMPAIGN_MANAGER = "CAMPAIGN_MANAGER", _("Campaign Manager")
    COMMUNICATION_TEAM = "COMMUNICATION_TEAM", _("Communication Team")


class UserStatus(models.TextChoices):
    PENDING = "PENDING", _("Pending")
    INVITED = "INVITED", _("Invited")
    ACTIVE = "ACTIVE", _("Active")
    DEACTIVATED = "DEACTIVATED", _("Deactivated")


class User(AbstractBaseUser, PermissionsMixin):
    """
    Custom user model where email is the primary identifier.
    Designed according to SANDESH PRD Section 9.2.
    """

    email = models.EmailField(
        _("email address"),
        max_length=254,
        unique=True,
        db_index=True,
    )
    full_name = models.CharField(
        _("full name"),
        max_length=150,
    )
    phone = models.CharField(
        _("phone number"),
        max_length=16,
        blank=True,
        null=True,
    )
    designation = models.CharField(
        _("designation"),
        max_length=100,
        blank=True,
        default="",
    )
    role = models.CharField(
        _("role"),
        max_length=30,
        choices=UserRole.choices,
        blank=True,
        null=True,
    )
    status = models.CharField(
        _("status"),
        max_length=20,
        choices=UserStatus.choices,
        default=UserStatus.PENDING,
    )
    deactivation_reason = models.TextField(
        _("deactivation reason"),
        blank=True,
        default="",
    )
    failed_login_count = models.PositiveSmallIntegerField(
        _("failed login count"),
        default=0,
    )
    locked_until = models.DateTimeField(
        _("locked until"),
        blank=True,
        null=True,
    )
    is_staff = models.BooleanField(
        _("staff status"),
        default=False,
        help_text=_("Designates whether the user can log into the Django admin site."),
    )
    invited_by = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="invited_users",
        verbose_name=_("invited by"),
    )
    approved_by = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="approved_users",
        verbose_name=_("approved by"),
    )
    approved_at = models.DateTimeField(
        _("approved at"),
        blank=True,
        null=True,
    )
    created_at = models.DateTimeField(
        _("created at"),
        auto_now_add=True,
    )
    updated_at = models.DateTimeField(
        _("updated at"),
        auto_now=True,
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        db_table = "users"
        verbose_name = _("user")
        verbose_name_plural = _("users")
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["role"], name="users_role_idx"),
            models.Index(fields=["status"], name="users_status_idx"),
            models.Index(fields=["role", "status"], name="users_role_status_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(status=UserStatus.ACTIVE) | models.Q(role__isnull=False),
                name="check_active_user_must_have_role",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.email} ({self.full_name})"

    @property
    def is_active(self) -> bool:
        """
        PRD 9.2: is_active is a property reflecting whether status is ACTIVE.
        """
        return self.status == UserStatus.ACTIVE

    @is_active.setter
    def is_active(self, value: bool) -> None:
        """
        Ensure compatibility with standard Django auth mechanisms.
        """
        self.status = UserStatus.ACTIVE if value else UserStatus.DEACTIVATED

    def clean(self):
        super().clean()
        if self.email:
            self.email = self.email.lower().strip()
        if self.status == UserStatus.ACTIVE and not self.role:
            raise ValidationError(
                {"role": _("An active user must have a role assigned.")}
            )

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.lower().strip()
        if self.status == UserStatus.ACTIVE and not self.role:
            raise ValidationError(
                {"role": _("An active user must have a role assigned.")}
            )
        super().save(*args, **kwargs)
