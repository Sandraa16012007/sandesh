"""
Audience data model.

Implements PRD Section 9.5 (`audience_members`) and the enumerations in
Section 9.10. Age is never stored: it is derived from `date_of_birth`.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.masters.models import District, Language, Occupation, State
from apps.organizations.models import Department

from .utils import calculate_age

MAX_AGE = 120


class Gender(models.TextChoices):
    MALE = "MALE", _("Male")
    FEMALE = "FEMALE", _("Female")
    OTHER = "OTHER", _("Other")
    PREFER_NOT_TO_SAY = "PREFER_NOT_TO_SAY", _("Prefer not to say")


class AudienceSource(models.TextChoices):
    MANUAL = "MANUAL", _("Manual")
    CSV_IMPORT = "CSV_IMPORT", _("CSV import")


class ImportJobStatus(models.TextChoices):
    QUEUED = "QUEUED", _("Queued")
    PROCESSING = "PROCESSING", _("Processing")
    COMPLETED = "COMPLETED", _("Completed")
    COMPLETED_WITH_ERRORS = "COMPLETED_WITH_ERRORS", _("Completed with errors")
    FAILED = "FAILED", _("Failed")


TERMINAL_IMPORT_STATUSES = frozenset(
    {
        ImportJobStatus.COMPLETED,
        ImportJobStatus.COMPLETED_WITH_ERRORS,
        ImportJobStatus.FAILED,
    }
)


class ImportJob(models.Model):
    """
    One CSV upload and its processing outcome (PRD Sections 8.3 and 9.6).

    The raw CSV text is kept only for the lifetime of the job. It is cleared by
    the import service when processing reaches a terminal state, whether the
    job succeeds or fails.
    """

    id = models.BigAutoField(primary_key=True)
    file_name = models.CharField(_("file name"), max_length=255)
    file_content = models.TextField(_("file content"), blank=True, default="")
    status = models.CharField(
        _("status"),
        max_length=30,
        choices=ImportJobStatus.choices,
        default=ImportJobStatus.QUEUED,
    )

    consent_confirmed = models.BooleanField(_("consent confirmed"), default=False)
    consent_source = models.CharField(
        _("consent source"), max_length=200, blank=True, default=""
    )

    total_rows = models.PositiveIntegerField(_("total rows"), default=0)
    processed_rows = models.PositiveIntegerField(_("processed rows"), default=0)
    created_count = models.PositiveIntegerField(_("created count"), default=0)
    duplicate_count = models.PositiveIntegerField(_("duplicate count"), default=0)
    error_count = models.PositiveIntegerField(_("error count"), default=0)
    failure_message = models.TextField(_("failure message"), blank=True, default="")

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="import_jobs",
        verbose_name=_("uploaded by"),
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)
    started_at = models.DateTimeField(_("started at"), blank=True, null=True)
    finished_at = models.DateTimeField(_("finished at"), blank=True, null=True)

    class Meta:
        db_table = "import_jobs"
        verbose_name = _("import job")
        verbose_name_plural = _("import jobs")
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"], name="import_status_idx"),
            models.Index(fields=["created_at"], name="import_created_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.file_name} ({self.status})"

    @property
    def is_terminal(self) -> bool:
        return self.status in TERMINAL_IMPORT_STATUSES

    @property
    def progress_percent(self) -> int:
        if self.status == ImportJobStatus.COMPLETED:
            return 100
        if self.status == ImportJobStatus.COMPLETED_WITH_ERRORS:
            return 100
        if self.total_rows <= 0:
            return 0
        return min(100, int((self.processed_rows / self.total_rows) * 100))


class ImportRowError(models.Model):
    """A row-level validation or duplicate report for an import job."""

    id = models.BigAutoField(primary_key=True)
    job = models.ForeignKey(
        ImportJob,
        on_delete=models.CASCADE,
        related_name="row_errors",
        verbose_name=_("job"),
    )
    row_number = models.PositiveIntegerField(
        _("row number"), help_text=_("1 = first data row")
    )
    field = models.CharField(_("field"), max_length=50, blank=True, default="")
    error_code = models.CharField(_("error code"), max_length=50)
    message = models.TextField(_("message"))
    raw_data = models.JSONField(_("raw data"), default=dict, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        db_table = "import_row_errors"
        verbose_name = _("import row error")
        verbose_name_plural = _("import row errors")
        ordering = ["row_number", "id"]
        indexes = [
            models.Index(
                fields=["job", "row_number"], name="import_row_job_row_idx"
            ),
        ]

    def __str__(self) -> str:
        return f"Row {self.row_number}: {self.error_code}"


class AudienceMemberQuerySet(models.QuerySet):
    """Query helpers shared by the API, filters and future segmentation."""

    def eligible(self) -> "AudienceMemberQuerySet":
        """
        Members eligible for future communication (PRD 8.4): active, consented
        and not globally opted out.
        """
        return self.filter(
            is_active=True,
            consent_given=True,
            is_unsubscribed=False,
        )

    def with_related(self) -> "AudienceMemberQuerySet":
        return self.select_related(
            "preferred_language",
            "state",
            "district",
            "occupation",
            "department",
        )


class AudienceMember(models.Model):
    """A person a campaign can be designed to reach."""

    id = models.BigAutoField(primary_key=True)

    # Personal / contact
    full_name = models.CharField(_("full name"), max_length=150)
    email = models.EmailField(_("email"), max_length=254, blank=True, null=True)
    phone = models.CharField(_("phone"), max_length=16, blank=True, null=True)
    date_of_birth = models.DateField(_("date of birth"), blank=True, null=True)
    gender = models.CharField(
        _("gender"),
        max_length=20,
        choices=Gender.choices,
        blank=True,
        default="",
    )

    # Location
    state = models.ForeignKey(
        State,
        on_delete=models.PROTECT,
        related_name="audience_members",
        verbose_name=_("state"),
    )
    district = models.ForeignKey(
        District,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
        related_name="audience_members",
        verbose_name=_("district"),
    )
    city = models.CharField(_("city"), max_length=100, blank=True, default="")

    # Professional
    occupation = models.ForeignKey(
        Occupation,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="audience_members",
        verbose_name=_("occupation"),
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="audience_members",
        verbose_name=_("department"),
    )
    designation = models.CharField(_("designation"), max_length=100, blank=True, default="")
    organization_name = models.CharField(
        _("organization name"), max_length=200, blank=True, default=""
    )

    # Language
    preferred_language = models.ForeignKey(
        Language,
        on_delete=models.PROTECT,
        related_name="audience_members",
        verbose_name=_("preferred language"),
    )

    # Account status
    is_active = models.BooleanField(_("is active"), default=True)
    deactivated_at = models.DateTimeField(_("deactivated at"), blank=True, null=True)

    # Consent (PRD 9.5 / 12.2)
    consent_given = models.BooleanField(_("consent given"), default=False)
    consent_email = models.BooleanField(_("email consent"), default=False)
    consent_sms = models.BooleanField(_("SMS consent"), default=False)
    consent_whatsapp = models.BooleanField(_("WhatsApp consent"), default=False)
    consent_push = models.BooleanField(_("push consent"), default=False)
    consent_source = models.CharField(
        _("consent source"), max_length=200, blank=True, default=""
    )
    consent_recorded_at = models.DateTimeField(
        _("consent recorded at"), blank=True, null=True
    )

    # Global opt-out
    is_unsubscribed = models.BooleanField(_("is opted out"), default=False)
    unsubscribed_at = models.DateTimeField(_("opted out at"), blank=True, null=True)

    # Engagement placeholders (Milestone 3)
    engagement_score = models.SmallIntegerField(
        _("engagement score"), blank=True, null=True
    )
    last_engaged_at = models.DateTimeField(_("last engaged at"), blank=True, null=True)

    # Provenance
    source = models.CharField(
        _("source"),
        max_length=20,
        choices=AudienceSource.choices,
        default=AudienceSource.MANUAL,
    )
    import_job = models.ForeignKey(
        ImportJob,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="audience_members",
        verbose_name=_("import job"),
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="audience_members_created",
        verbose_name=_("created by"),
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    objects = AudienceMemberQuerySet.as_manager()

    class Meta:
        db_table = "audience_members"
        verbose_name = _("audience member")
        verbose_name_plural = _("audience members")
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(email__isnull=False) | Q(phone__isnull=False),
                name="audience_contact_required",
            ),
            models.CheckConstraint(
                condition=Q(engagement_score__isnull=True)
                | Q(engagement_score__gte=0, engagement_score__lte=100),
                name="audience_engagement_score_range",
            ),
            models.UniqueConstraint(
                Lower("email"),
                condition=Q(email__isnull=False),
                name="uniq_audience_email_ci",
            ),
            models.UniqueConstraint(
                "phone",
                condition=Q(phone__isnull=False),
                name="uniq_audience_phone",
            ),
        ]
        indexes = [
            models.Index(fields=["state", "district"], name="aud_state_district_idx"),
            models.Index(fields=["preferred_language"], name="aud_language_idx"),
            models.Index(fields=["occupation"], name="aud_occupation_idx"),
            models.Index(fields=["department"], name="aud_department_idx"),
            models.Index(fields=["is_active"], name="aud_active_idx"),
            models.Index(fields=["is_unsubscribed"], name="aud_optout_idx"),
            models.Index(fields=["date_of_birth"], name="aud_dob_idx"),
            models.Index(fields=["created_at"], name="aud_created_idx"),
        ]

    def __str__(self) -> str:
        return self.full_name

    # ------------------------------------------------------------------
    # Derived values
    # ------------------------------------------------------------------
    @property
    def age(self) -> int | None:
        """Age in whole years derived from `date_of_birth` (never stored)."""
        return calculate_age(self.date_of_birth)

    @property
    def is_eligible(self) -> bool:
        return self.is_active and self.consent_given and not self.is_unsubscribed

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------
    def clean(self):
        super().clean()
        self.full_name = (self.full_name or "").strip()
        if self.email:
            self.email = self.email.lower().strip()
        else:
            self.email = None

        if not self.full_name:
            raise ValidationError({"full_name": _("Full name is required.")})
        if len(self.full_name) < 2:
            raise ValidationError(
                {"full_name": _("Full name must be at least 2 characters.")}
            )

        if not self.email and not self.phone:
            raise ValidationError(
                {
                    "non_field_errors": _(
                        "At least one contact method (email or phone) is required."
                    )
                }
            )

        if self.date_of_birth:
            today = timezone.localdate()
            if self.date_of_birth > today:
                raise ValidationError(
                    {"date_of_birth": _("Date of birth cannot be in the future.")}
                )
            age = calculate_age(self.date_of_birth, today)
            if age is not None and age > MAX_AGE:
                raise ValidationError(
                    {"date_of_birth": _("Age derived from date of birth cannot exceed 120 years.")}
                )

        if self.district_id and self.state_id and self.district.state_id != self.state_id:
            raise ValidationError(
                {"district": _("The selected district does not belong to the selected state.")}
            )

        if self.consent_given:
            if not (self.consent_source or "").strip():
                raise ValidationError(
                    {"consent_source": _("Consent source is required when consent is given.")}
                )
        elif self.consent_email or self.consent_sms or self.consent_whatsapp or self.consent_push:
            raise ValidationError(
                {
                    "consent_given": _(
                        "Channel consent cannot be granted without overall consent."
                    )
                }
            )

        if self.engagement_score is not None and not 0 <= self.engagement_score <= 100:
            raise ValidationError(
                {"engagement_score": _("Engagement score must be between 0 and 100.")}
            )

    def save(self, *args, **kwargs):
        # Normalize before persisting so the partial unique indexes behave.
        if self.email:
            self.email = self.email.lower().strip() or None
        else:
            self.email = None

        if self.phone is not None:
            self.phone = str(self.phone).strip() or None
        if self.phone:
            try:
                from .utils import normalize_phone

                self.phone = normalize_phone(self.phone)
            except ValueError:
                # Invalid values are rejected by the serializer; keep the raw
                # value for direct ORM/admin use so saves do not explode.
                pass

        now = timezone.now()

        if self.is_active:
            self.deactivated_at = None
        elif self.deactivated_at is None:
            self.deactivated_at = now

        if self.is_unsubscribed:
            if self.unsubscribed_at is None:
                self.unsubscribed_at = now
        else:
            self.unsubscribed_at = None

        if self.consent_given and self.consent_recorded_at is None:
            self.consent_recorded_at = now

        super().save(*args, **kwargs)
