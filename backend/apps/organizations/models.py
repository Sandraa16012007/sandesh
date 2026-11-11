"""
Organization and Department models for SANDESH.
Implements PRD Section 9.3 specifications.
"""
from django.db import models
from django.utils.translation import gettext_lazy as _


class Organization(models.Model):
    """
    Singleton organization model. SANDESH runs within a single org context.
    PRD Section 9.3.
    """
    name = models.CharField(_("name"), max_length=200)
    short_name = models.CharField(_("short name"), max_length=50, blank=True, default="")
    website = models.URLField(_("website"), blank=True, default="")
    logo_url = models.URLField(_("logo URL"), blank=True, default="")
    primary_language = models.CharField(
        _("primary language code"),
        max_length=8,
        default="en",
    )
    is_active = models.BooleanField(_("is active"), default=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        db_table = "organizations"
        verbose_name = _("organization")
        verbose_name_plural = _("organizations")

    def __str__(self) -> str:
        return self.name


class Department(models.Model):
    """
    Department within an Organization.
    PRD Section 9.3 — hierarchical structure via self-referential FK.
    """
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="departments",
        verbose_name=_("organization"),
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
        verbose_name=_("parent department"),
    )
    name = models.CharField(_("name"), max_length=200)
    code = models.CharField(_("code"), max_length=50)
    is_active = models.BooleanField(_("is active"), default=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        db_table = "departments"
        verbose_name = _("department")
        verbose_name_plural = _("departments")
        ordering = ["organization", "name"]
        # code unique per organization
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "code"],
                name="unique_department_code_per_org",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "is_active"], name="dept_org_active_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.organization.name} / {self.name}"
