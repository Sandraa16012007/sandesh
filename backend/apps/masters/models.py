"""
Master data models for SANDESH.
Implements PRD Section 9.4 specifications.
"""
from django.db import models
from django.utils.translation import gettext_lazy as _


class Language(models.Model):
    """Supported languages in SANDESH. code is the PK (e.g. 'hi', 'en')."""

    code = models.CharField(_("code"), max_length=8, primary_key=True)
    name = models.CharField(_("name"), max_length=100)
    native_name = models.CharField(_("native name"), max_length=100)
    script = models.CharField(_("script"), max_length=50)
    is_rtl = models.BooleanField(_("is RTL"), default=False)
    is_active = models.BooleanField(_("is active"), default=True)
    sort_order = models.PositiveSmallIntegerField(_("sort order"), default=0)

    class Meta:
        db_table = "languages"
        verbose_name = _("language")
        verbose_name_plural = _("languages")
        ordering = ["sort_order", "name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class StateType(models.TextChoices):
    STATE = "STATE", _("State")
    UT = "UT", _("Union Territory")


class State(models.Model):
    """Indian States and Union Territories. PRD Section 9.4."""

    id = models.BigAutoField(primary_key=True)
    code = models.CharField(_("ISO 3166-2:IN code"), max_length=5, unique=True)
    name = models.CharField(_("name"), max_length=100, unique=True)
    type = models.CharField(
        _("type"),
        max_length=10,
        choices=StateType.choices,
        default=StateType.STATE,
    )

    class Meta:
        db_table = "states"
        verbose_name = _("state")
        verbose_name_plural = _("states")
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class District(models.Model):
    """Districts within a State. PRD Section 9.4."""

    id = models.BigAutoField(primary_key=True)
    state = models.ForeignKey(
        State,
        on_delete=models.PROTECT,
        related_name="districts",
        verbose_name=_("state"),
    )
    name = models.CharField(_("name"), max_length=100)
    lgd_code = models.CharField(_("LGD code"), max_length=10, blank=True, null=True)

    class Meta:
        db_table = "districts"
        verbose_name = _("district")
        verbose_name_plural = _("districts")
        ordering = ["state", "name"]
        constraints = [
            models.UniqueConstraint(fields=["state", "name"], name="unique_district_per_state"),
        ]

    def __str__(self) -> str:
        return f"{self.name}, {self.state.code}"


class Occupation(models.Model):
    """Occupation categories for audience members. PRD Section 9.4."""

    id = models.BigAutoField(primary_key=True)
    name = models.CharField(_("name"), max_length=100, unique=True)
    sort_order = models.PositiveSmallIntegerField(_("sort order"), default=0)
    is_active = models.BooleanField(_("is active"), default=True)

    class Meta:
        db_table = "occupations"
        verbose_name = _("occupation")
        verbose_name_plural = _("occupations")
        ordering = ["sort_order", "name"]

    def __str__(self) -> str:
        return self.name
