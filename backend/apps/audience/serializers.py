"""
Serializers for the audience module.

Read serializers expose nested lookup objects and the derived `age`; write
serializers accept primary keys / language codes as described in PRD 10.7.
Communication Team responses are masked through the shared
`ContactMaskingSerializerMixin`.
"""
from __future__ import annotations

from django.utils import timezone
from rest_framework import serializers

from apps.core.masking import ContactMaskingSerializerMixin
from apps.masters.models import District, Language, Occupation, State
from apps.organizations.models import Department

from .exceptions import DuplicateContactError
from .models import AudienceMember, Gender, ImportJob, ImportRowError
from .utils import calculate_age, normalize_phone

MAX_AGE = 120


# ---------------------------------------------------------------------------
# Read serializers
# ---------------------------------------------------------------------------
class LanguageReferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Language
        fields = ["code", "name", "native_name", "is_rtl"]


class StateReferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = State
        fields = ["id", "code", "name"]


class DistrictReferenceSerializer(serializers.ModelSerializer):
    state_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = District
        fields = ["id", "name", "state_id"]


class OccupationReferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Occupation
        fields = ["id", "name"]


class DepartmentReferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "name", "code"]


class AudienceMemberListSerializer(ContactMaskingSerializerMixin, serializers.ModelSerializer):
    """Compact representation used by GET /audience."""

    age = serializers.IntegerField(read_only=True, allow_null=True)
    preferred_language = LanguageReferenceSerializer(read_only=True)
    state = StateReferenceSerializer(read_only=True)
    district = DistrictReferenceSerializer(read_only=True)
    occupation = OccupationReferenceSerializer(read_only=True)
    department = DepartmentReferenceSerializer(read_only=True)

    class Meta:
        model = AudienceMember
        fields = [
            "id",
            "full_name",
            "email",
            "phone",
            "age",
            "gender",
            "preferred_language",
            "state",
            "district",
            "city",
            "occupation",
            "department",
            "designation",
            "organization_name",
            "is_active",
            "is_unsubscribed",
            "consent_given",
            "consent_email",
            "consent_sms",
            "consent_whatsapp",
            "consent_push",
            "source",
            "created_at",
            "updated_at",
        ]


class AudienceMemberDetailSerializer(AudienceMemberListSerializer):
    """Full representation used by create/retrieve/update and status actions."""

    class Meta(AudienceMemberListSerializer.Meta):
        fields = AudienceMemberListSerializer.Meta.fields + [
            "date_of_birth",
            "consent_source",
            "consent_recorded_at",
            "deactivated_at",
            "unsubscribed_at",
            "engagement_score",
            "last_engaged_at",
            "created_by",
        ]


# ---------------------------------------------------------------------------
# Write serializer
# ---------------------------------------------------------------------------
class AudienceMemberWriteSerializer(serializers.ModelSerializer):
    """
    Create/update payload for audience members.

    Duplicate detection is explicit (lower-cased email OR normalized phone)
    so the response names the conflicting field. The database partial unique
    indexes remain the concurrency backstop.
    """

    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField(
        max_length=254, required=False, allow_null=True, allow_blank=True
    )
    phone = serializers.CharField(
        max_length=32, required=False, allow_null=True, allow_blank=True
    )
    gender = serializers.ChoiceField(
        choices=Gender.choices, required=False, allow_blank=True
    )
    preferred_language = serializers.SlugRelatedField(
        slug_field="code",
        queryset=Language.objects.filter(is_active=True),
    )
    state = serializers.PrimaryKeyRelatedField(queryset=State.objects.all())
    district = serializers.PrimaryKeyRelatedField(
        queryset=District.objects.all(), required=False, allow_null=True
    )
    occupation = serializers.PrimaryKeyRelatedField(
        queryset=Occupation.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )
    department = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )
    is_active = serializers.BooleanField(required=False)
    consent_source = serializers.CharField(
        max_length=200, required=False, allow_blank=True
    )

    class Meta:
        model = AudienceMember
        fields = [
            "full_name",
            "email",
            "phone",
            "date_of_birth",
            "gender",
            "occupation",
            "preferred_language",
            "state",
            "district",
            "city",
            "department",
            "designation",
            "organization_name",
            "is_active",
            "consent_given",
            "consent_email",
            "consent_sms",
            "consent_whatsapp",
            "consent_push",
            "consent_source",
            "consent_recorded_at",
        ]
        extra_kwargs = {
            "date_of_birth": {"required": False, "allow_null": True},
            "city": {"required": False, "allow_blank": True},
            "designation": {"required": False, "allow_blank": True},
            "organization_name": {"required": False, "allow_blank": True},
            "consent_given": {"required": False},
            "consent_email": {"required": False},
            "consent_sms": {"required": False},
            "consent_whatsapp": {"required": False},
            "consent_push": {"required": False},
            "consent_recorded_at": {"required": False, "allow_null": True},
        }

    # -- field validation -------------------------------------------------
    def validate_full_name(self, value: str) -> str:
        value = (value or "").strip()
        if len(value) < 2:
            raise serializers.ValidationError(
                "Full name must be between 2 and 150 characters."
            )
        return value

    def validate_email(self, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().lower()
        if not value:
            return None
        return value

    def validate_phone(self, value: str | None) -> str | None:
        try:
            return normalize_phone(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def validate_date_of_birth(self, value):
        if value is None:
            return None
        today = timezone.localdate()
        if value > today:
            raise serializers.ValidationError("Date of birth cannot be in the future.")
        age = calculate_age(value, today)
        if age is not None and age > MAX_AGE:
            raise serializers.ValidationError(
                "Age derived from date of birth cannot exceed 120 years."
            )
        return value

    # -- object validation ------------------------------------------------
    def validate(self, attrs):
        instance = self.instance
        partial = bool(self.partial)

        def effective(field: str):
            if field in attrs:
                return attrs[field]
            if instance is not None:
                return getattr(instance, field)
            return None

        email = attrs.get("email") if "email" in attrs else effective("email")
        phone = attrs.get("phone") if "phone" in attrs else effective("phone")

        if not email and not phone:
            raise serializers.ValidationError(
                {
                    "non_field_errors": [
                        "At least one contact method (email or phone) is required."
                    ]
                }
            )

        # Duplicate checks (case-insensitive email, normalized phone).
        qs = AudienceMember.objects.all()
        if instance is not None:
            qs = qs.exclude(pk=instance.pk)

        if email and qs.filter(email__iexact=email).exists():
            raise DuplicateContactError(
                "email", "An audience member with this email address already exists."
            )

        if phone and qs.filter(phone=phone).exists():
            raise DuplicateContactError(
                "phone", "An audience member with this phone number already exists."
            )

        # State/district consistency.
        state = effective("state")
        district = effective("district")
        if district is not None and state is not None and district.state_id != state.pk:
            raise serializers.ValidationError(
                {
                    "district": [
                        "The selected district does not belong to the selected state."
                    ]
                }
            )

        # Consent rules.
        consent_given = bool(effective("consent_given"))
        channel_fields = [
            "consent_email",
            "consent_sms",
            "consent_whatsapp",
            "consent_push",
        ]

        if consent_given:
            any_channel_in_payload = any(field in attrs for field in channel_fields)
            if not any_channel_in_payload and instance is None:
                # PRD 9.5: channel flags default to true together with consent
                # unless the caller specifies them.
                for field in channel_fields:
                    attrs[field] = True

            source = attrs.get("consent_source", effective("consent_source")) or ""
            if not str(source).strip():
                raise serializers.ValidationError(
                    {
                        "consent_source": [
                            "Consent source is required when consent is given."
                        ]
                    }
                )
        else:
            for field in channel_fields:
                if attrs.get(field):
                    raise serializers.ValidationError(
                        {
                            "consent_given": [
                                "Channel consent cannot be granted without overall consent."
                            ]
                        }
                    )

        return attrs


class BulkStatusSerializer(serializers.Serializer):
    """POST /audience/bulk-status body (PRD 10.7, max 500 ids)."""

    ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
        max_length=500,
    )
    is_active = serializers.BooleanField()

    def validate_ids(self, value):
        # Preserve order while removing duplicates.
        return list(dict.fromkeys(value))


# ---------------------------------------------------------------------------
# CSV import
# ---------------------------------------------------------------------------
class ImportJobSerializer(serializers.ModelSerializer):
    """Status, progress and counts for an import job (PRD 9.6 / 10.7)."""

    status_display = serializers.CharField(
        source="get_status_display", read_only=True
    )
    progress_percent = serializers.IntegerField(read_only=True)
    uploaded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ImportJob
        fields = [
            "id",
            "file_name",
            "status",
            "status_display",
            "consent_confirmed",
            "consent_source",
            "total_rows",
            "processed_rows",
            "created_count",
            "duplicate_count",
            "error_count",
            "progress_percent",
            "failure_message",
            "uploaded_by",
            "uploaded_by_name",
            "created_at",
            "started_at",
            "finished_at",
        ]
        read_only_fields = fields

    def get_uploaded_by_name(self, obj: ImportJob) -> str:
        return obj.uploaded_by.full_name if obj.uploaded_by else ""


class ImportRowErrorSerializer(serializers.ModelSerializer):
    """
    Row-level report without raw cell data.

    Original row values are deliberately omitted here; they are only available
    to holders of ``audience.import`` through the error CSV, so read-only roles
    such as the Communication Team cannot see unmasked contacts.
    """

    class Meta:
        model = ImportRowError
        fields = ["id", "row_number", "field", "error_code", "message"]
        read_only_fields = fields


class ImportUploadSerializer(serializers.Serializer):
    """Multipart body for POST /audience/imports."""

    file = serializers.FileField()
    consent_confirmed = serializers.BooleanField()
    consent_source = serializers.CharField(
        max_length=200, allow_blank=False, trim_whitespace=True
    )

    def validate_consent_confirmed(self, value: bool) -> bool:
        if not value:
            raise serializers.ValidationError(
                "You must confirm these recipients have consented to be contacted."
            )
        return value

