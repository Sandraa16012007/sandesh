"""
Serializers for the segments module.

`SegmentRulesSerializer` validates the segment rules schema (PRD 9.7.1):
unknown keys are rejected, referenced ids must exist, and ``age_min <= age_max``.
Read serializers are masked for the Communication Team through the shared
`ContactMaskingSerializerMixin`.
"""
from __future__ import annotations

from rest_framework import serializers

from apps.audience.models import Gender
from apps.core.masking import ContactMaskingSerializerMixin
from apps.masters.models import District, Language, Occupation, State
from apps.organizations.models import Department

from .models import Segment

ALLOWED_FILTER_KEYS = frozenset(
    {
        "age_min",
        "age_max",
        "genders",
        "languages",
        "state_ids",
        "district_ids",
        "cities",
        "occupation_ids",
        "department_ids",
        "include_sub_departments",
        "engagement",
    }
)
VALID_GENDERS = {choice[0] for choice in Gender.choices}


class SegmentRulesSerializer(serializers.Serializer):
    """
    Strict validator for segment rules (schema version 1, PRD 9.7.1).

    Every filter key is optional; absent or empty filters are ignored and match
    all eligible members. Unknown keys, dangling ids and inverted age bounds
    are rejected.
    """

    version = serializers.IntegerField(required=False, default=1, min_value=1, max_value=1)
    filters = serializers.DictField(required=False, default=dict, allow_empty=True)

    def validate_version(self, value):
        if value != 1:
            raise serializers.ValidationError("Only rules version 1 is supported.")
        return value

    def validate_filters(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("Filters must be an object.")

        unknown = set(value.keys()) - ALLOWED_FILTER_KEYS
        if unknown:
            raise serializers.ValidationError(
                {
                    "filters": [
                        f"Unknown filter key(s): {', '.join(sorted(unknown))}"
                    ]
                }
            )

        # --- age bounds ---------------------------------------------------
        age_min = value.get("age_min")
        age_max = value.get("age_max")
        for name, raw in (("age_min", age_min), ("age_max", age_max)):
            if raw is not None:
                if isinstance(raw, bool) or not isinstance(raw, int) or raw < 0:
                    raise serializers.ValidationError(
                        {name: ["Expected a non-negative integer."]}
                    )
        if age_min is not None and age_max is not None and age_min > age_max:
            raise serializers.ValidationError(
                {"age_min": ["age_min cannot be greater than age_max."]}
            )

        # --- genders (OR within list) ------------------------------------
        genders = value.get("genders") or []
        if not isinstance(genders, list):
            raise serializers.ValidationError({"genders": ["Expected a list of genders."]})
        bad = [g for g in genders if str(g).upper() not in VALID_GENDERS]
        if bad:
            raise serializers.ValidationError(
                {"genders": [f"Invalid gender(s): {', '.join(map(str, bad))}"]}
            )

        # --- preferred languages (OR within list, codes must exist) ------
        languages = value.get("languages") or []
        if not isinstance(languages, list):
            raise serializers.ValidationError({"languages": ["Expected a list of language codes."]})
        existing_lang_codes = set(
            Language.objects.filter(code__in=[str(l) for l in languages]).values_list("code", flat=True)
        )
        bad = [l for l in languages if str(l) not in existing_lang_codes]
        if bad:
            raise serializers.ValidationError(
                {"languages": [f"Unknown language code(s): {', '.join(map(str, bad))}"]}
            )

        # --- id list helpers ---------------------------------------------
        def _validate_id_list(key, model, id_label):
            raw = value.get(key) or []
            if not isinstance(raw, list):
                raise serializers.ValidationError({key: [f"Expected a list of {id_label} ids."]})
            cleaned = []
            for item in raw:
                try:
                    cleaned.append(int(item))
                except (TypeError, ValueError):
                    raise serializers.ValidationError(
                        {key: [f"Invalid {id_label} id: {item!r}"]}
                    )
            existing = set(
                model.objects.filter(pk__in=cleaned).values_list("pk", flat=True)
            )
            bad = [i for i in cleaned if i not in existing]
            if bad:
                raise serializers.ValidationError(
                    {key: [f"Unknown {id_label} id(s): {', '.join(map(str, bad))}"]}
                )
            return cleaned

        state_ids = _validate_id_list("state_ids", State, "state")
        district_ids = _validate_id_list("district_ids", District, "district")
        occupation_ids = _validate_id_list("occupation_ids", Occupation, "occupation")
        department_ids = _validate_id_list("department_ids", Department, "department")

        # --- cities (OR within list, case-insensitive exact) -------------
        cities = value.get("cities") or []
        if not isinstance(cities, list) or not all(isinstance(c, str) for c in cities):
            raise serializers.ValidationError(
                {"cities": ["Expected a list of city names."]}
            )

        # --- include_sub_departments -------------------------------------
        include_sub = value.get("include_sub_departments", False)
        if not isinstance(include_sub, bool):
            raise serializers.ValidationError(
                {"include_sub_departments": ["Expected a boolean."]}
            )

        # --- engagement (placeholder) ------------------------------------
        engagement = value.get("engagement")
        if engagement is not None:
            if not isinstance(engagement, dict):
                raise serializers.ValidationError(
                    {"engagement": ["Expected an object."]}
                )
            allowed_eng_keys = {"min_score", "max_score", "engaged_within_days", "never_engaged"}
            unknown_e = set(engagement.keys()) - allowed_eng_keys
            if unknown_e:
                raise serializers.ValidationError(
                    {
                        "engagement": [
                            f"Unknown engagement key(s): {', '.join(sorted(unknown_e))}"
                        ]
                    }
                )
            for score_key in ("min_score", "max_score"):
                raw = engagement.get(score_key)
                if raw is not None:
                    if (
                        isinstance(raw, bool)
                        or not isinstance(raw, int)
                        or not 0 <= raw <= 100
                    ):
                        raise serializers.ValidationError(
                            {"engagement": [f"{score_key} must be an integer between 0 and 100."]}
                        )
            raw = engagement.get("engaged_within_days")
            if raw is not None and (
                isinstance(raw, bool) or not isinstance(raw, int) or raw < 0
            ):
                raise serializers.ValidationError(
                    {
                        "engagement": [
                            "engaged_within_days must be a non-negative integer."
                        ]
                    }
            )
            if not isinstance(engagement.get("never_engaged", False), bool):
                raise serializers.ValidationError(
                    {"engagement": ["never_engaged must be a boolean."]}
                )

        return value


class SegmentListSerializer(ContactMaskingSerializerMixin, serializers.ModelSerializer):
    """Compact representation used by GET /segments."""

    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Segment
        fields = [
            "id",
            "name",
            "description",
            "rules_version",
            "is_active",
            "last_count",
            "last_count_at",
            "created_at",
            "updated_at",
            "created_by",
            "created_by_name",
        ]

    def get_created_by_name(self, obj: Segment) -> str:
        return obj.created_by.full_name if obj.created_by else ""


class SegmentDetailSerializer(SegmentListSerializer):
    """Full representation used by retrieve/update, with a human-readable rules summary."""

    rules_summary = serializers.SerializerMethodField()

    class Meta(SegmentListSerializer.Meta):
        fields = SegmentListSerializer.Meta.fields + ["rules", "rules_summary"]

    def get_rules_summary(self, obj: Segment) -> str:
        filters = (obj.rules or {}).get("filters") or {}
        parts = []
        age_min = filters.get("age_min")
        age_max = filters.get("age_max")
        if age_min is not None or age_max is not None:
            parts.append(f"Age {age_min if age_min is not None else 'any'}–{age_max if age_max is not None else 'any'}")
        if filters.get("genders"):
            parts.append(f"Gender: {', '.join(filters['genders'])}")
        if filters.get("languages"):
            parts.append(f"Language: {', '.join(filters['languages'])}")
        if filters.get("state_ids"):
            parts.append(f"States: {len(filters['state_ids'])} selected")
        if filters.get("district_ids"):
            parts.append(f"Districts: {len(filters['district_ids'])} selected")
        if filters.get("cities"):
            parts.append(f"Cities: {', '.join(filters['cities'])}")
        if filters.get("occupation_ids"):
            parts.append(f"Occupations: {len(filters['occupation_ids'])} selected")
        if filters.get("department_ids"):
            extra = " (incl. sub-departments)" if filters.get("include_sub_departments") else ""
            parts.append(f"Departments: {len(filters['department_ids'])} selected{extra}")
        if not parts:
            parts.append("All eligible recipients")
        return "; ".join(parts)


class SegmentWriteSerializer(serializers.Serializer):
    """Create/update payload for a segment."""

    name = serializers.CharField(max_length=150, trim_whitespace=True)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    rules = SegmentRulesSerializer()
    is_active = serializers.BooleanField(required=False, default=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._instance = getattr(self, "instance", None)

    def validate_name(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("Name is required.")
        qs = Segment.objects.all()
        if self._instance is not None:
            qs = qs.exclude(pk=self._instance.pk)
        if qs.filter(name__iexact=value).exists():
            raise serializers.ValidationError("A segment with this name already exists.")
        return value

    def validate_rules(self, value):
        if isinstance(value, dict) and "version" not in value:
            value = dict(value, version=1)
        return value


class SegmentPreviewSerializer(serializers.Serializer):
    """Input for POST /segments/preview."""

    rules = SegmentRulesSerializer()

    def validate_rules(self, value):
        if isinstance(value, dict) and "version" not in value:
            value = dict(value, version=1)
        return value


class SegmentPreviewResponseSerializer(serializers.Serializer):
    """Output for POST /segments/preview."""

    count = serializers.IntegerField()
    by_language = serializers.ListField(child=serializers.DictField())
    by_state = serializers.ListField(child=serializers.DictField())
    reach_by_channel = serializers.DictField()
