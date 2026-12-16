"""
Serializers for the campaigns module (PRD Sections 9.8, 10.10).
"""
from __future__ import annotations

from rest_framework import serializers

from apps.templates.services import VALID_PLACEHOLDERS, extract_placeholders

from .models import (
    Campaign,
    CampaignCategory,
    CampaignStatus,
    CampaignStatusLog,
    GeneratedContent,
    GenerationRequest,
)


class CampaignListSerializer(serializers.ModelSerializer):
    """Compact representation used by GET /campaigns."""

    category_display = serializers.SerializerMethodField()
    status_display = serializers.SerializerMethodField()
    created_by_name = serializers.SerializerMethodField()
    segment_name = serializers.SerializerMethodField()

    class Meta:
        model = Campaign
        fields = [
            "id",
            "code",
            "title",
            "category",
            "category_display",
            "segment",
            "segment_name",
            "start_at",
            "end_at",
            "status",
            "status_display",
            "created_by",
            "created_by_name",
            "created_at",
            "updated_at",
        ]

    def get_category_display(self, obj: Campaign) -> str:
        return obj.get_category_display()

    def get_status_display(self, obj: Campaign) -> str:
        return obj.get_status_display()

    def get_created_by_name(self, obj: Campaign) -> str:
        return obj.created_by.full_name if obj.created_by else ""

    def get_segment_name(self, obj: Campaign) -> str:
        return obj.segment.name if obj.segment else None


class CampaignStatusLogSerializer(serializers.ModelSerializer):
    """Status timeline entry (actor, derived action, reason, timestamp)."""

    actor_name = serializers.SerializerMethodField()
    action = serializers.SerializerMethodField()

    class Meta:
        model = CampaignStatusLog
        fields = [
            "id",
            "from_status",
            "to_status",
            "action",
            "actor",
            "actor_name",
            "note",
            "created_at",
        ]

    def get_actor_name(self, obj: CampaignStatusLog) -> str:
        return obj.actor.full_name if obj.actor else ""

    def get_action(self, obj: CampaignStatusLog) -> str:
        """Human-readable action derived from the transition (PRD 9.8)."""
        if not obj.from_status:
            return "Created as draft"
        key = (obj.from_status, obj.to_status)
        labels = {
            ("DRAFT", "PENDING_APPROVAL"): "Submitted for approval",
            ("PENDING_APPROVAL", "APPROVED"): "Approved",
            ("PENDING_APPROVAL", "DRAFT"): "Rejected / sent back",
            ("APPROVED", "DRAFT"): "Reverted to draft",
            ("DRAFT", "CANCELLED"): "Cancelled",
            ("PENDING_APPROVAL", "CANCELLED"): "Cancelled",
            ("APPROVED", "CANCELLED"): "Cancelled",
        }
        return labels.get(key, f"{obj.from_status} to {obj.to_status}")


class CampaignDetailSerializer(serializers.ModelSerializer):
    """Full representation used by GET /campaigns/{id}."""

    category_display = serializers.SerializerMethodField()
    status_display = serializers.SerializerMethodField()
    created_by_name = serializers.SerializerMethodField()
    approved_by_name = serializers.SerializerMethodField()
    segment_name = serializers.SerializerMethodField()
    segment_live_count = serializers.SerializerMethodField()
    linked_templates = serializers.SerializerMethodField()
    template_snapshot_status = serializers.SerializerMethodField()
    approval_summary = serializers.SerializerMethodField()
    status_logs = CampaignStatusLogSerializer(many=True, read_only=True)

    class Meta:
        model = Campaign
        fields = [
            "id",
            "code",
            "title",
            "description",
            "category",
            "category_display",
            "objectives",
            "segment",
            "segment_name",
            "segment_live_count",
            "start_at",
            "end_at",
            "status",
            "status_display",
            "submitted_at",
            "approved_by",
            "approved_by_name",
            "approved_at",
            "status_reason",
            "audience_count_snapshot",
            "linked_templates",
            "template_snapshot_status",
            "approval_summary",
            "render_values",
            "status_logs",
            "created_by",
            "created_by_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "code",
            "status",
            "submitted_at",
            "approved_by",
            "approved_at",
            "audience_count_snapshot",
            "created_at",
            "updated_at",
        ]

    def get_category_display(self, obj: Campaign) -> str:
        return obj.get_category_display()

    def get_status_display(self, obj: Campaign) -> str:
        return obj.get_status_display()

    def get_created_by_name(self, obj: Campaign) -> str:
        return obj.created_by.full_name if obj.created_by else ""

    def get_approved_by_name(self, obj: Campaign) -> str:
        return obj.approved_by.full_name if obj.approved_by else ""

    def get_segment_name(self, obj: Campaign) -> str:
        return obj.segment.name if obj.segment else None

    def get_segment_live_count(self, obj: Campaign) -> int | None:
        """Live eligible member count for the target segment (detail view)."""
        if not obj.segment_id or not obj.segment:
            return None
        from apps.audience.models import AudienceMember
        from apps.segments.services import apply_segment_rules

        return apply_segment_rules(
            AudienceMember.objects.all(), obj.segment.rules or {}
        ).count()

    def get_template_snapshot_status(self, obj: Campaign) -> str:
        templates = list(obj.linked_templates.all())
        if obj.status != CampaignStatus.APPROVED or not templates:
            return "not_applicable"
        from .approval import approval_problems
        if not approval_problems(templates, frozen=True):
            return "captured"
        return "pending"

    def get_approval_summary(self, obj: Campaign) -> dict:
        from .approval import approval_summary
        return approval_summary(obj)

    def get_linked_templates(self, obj: Campaign) -> list[dict]:
        return [
            {
                "template_id": ct.template_id,
                "content_review_id": ct.content_review_id,
                "template_name": ct.template_name if ct.snapshot_at else ct.template.name,
                "channel_hint": ct.channel_hint_snapshot if ct.snapshot_at else ct.template.channel_hint,
                "channel_hint_snapshot": ct.channel_hint_snapshot,
                "language": ct.language.code,
                "language_name": ct.language.name,
                "is_default": ct.is_default,
                "subject_snapshot": ct.subject_snapshot,
                "content_snapshot": ct.content_snapshot,
                "snapshot_at": ct.snapshot_at,
            }
            for ct in obj.linked_templates.select_related("language", "template").all()
        ]


class CampaignApprovalInput(serializers.Serializer):
    copy_revision = serializers.RegexField(r"^[0-9a-f]{64}\Z", required=False)


class CampaignWriteSerializer(serializers.Serializer):
    """Create/update payload for a campaign (PRD 10.10 create/update body)."""

    title = serializers.CharField(max_length=200, trim_whitespace=True)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    category = serializers.ChoiceField(
        choices=[(c.value, c.label) for c in CampaignCategory]
    )
    objectives = serializers.CharField(required=False, allow_blank=True, default="")
    segment = serializers.IntegerField(required=False, allow_null=True)
    start_at = serializers.DateTimeField(required=False, allow_null=True)
    end_at = serializers.DateTimeField(required=False, allow_null=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._instance = getattr(self, "instance", None)

    def validate_title(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("Title is required.")
        return value

    def validate_category(self, value):
        if value not in dict(CampaignCategory.choices):
            raise serializers.ValidationError("Invalid category.")
        return value

    def validate_objectives(self, value):
        if value and len(value) > 2000:
            raise serializers.ValidationError("Objectives cannot exceed 2,000 characters.")
        return value or ""

    def validate_segment(self, value):
        if value is not None:
            from apps.segments.models import Segment

            try:
                segment = Segment.objects.only("pk", "is_active").get(pk=value)
            except Segment.DoesNotExist:
                raise serializers.ValidationError("Target segment does not exist.")
            if not segment.is_active:
                raise serializers.ValidationError("Target segment must be active.")
        return value

    def validate(self, attrs):
        start_at = attrs.get("start_at")
        end_at = attrs.get("end_at")
        if start_at and end_at and end_at <= start_at:
            raise serializers.ValidationError(
                {"end_at": "End date/time must be after start date/time."}
            )
        return attrs


CHANNELS = ["EMAIL", "SMS", "WHATSAPP", "PUSH", "WEB"]
PROMPT_TYPES = ["awareness", "announcement", "emergency_alert", "educational_notice", "organizational_update"]


class CampaignGenerationOptionsSerializer(serializers.Serializer):

    instructions = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=1000,
        help_text="Optional prompt/guidance to focus or refine generation.",
    )
    channels = serializers.ListField(
        child=serializers.ChoiceField(choices=CHANNELS),
        required=False,
        default=["EMAIL", "SMS", "WHATSAPP"],
        max_length=len(CHANNELS),
        help_text="Target channels to generate variants for.",
    )
    tone = serializers.CharField(
        required=False,
        allow_blank=True,
        default="informative",
        max_length=50,
        help_text="Desired communication tone.",
    )
    prompt_type = serializers.ChoiceField(choices=PROMPT_TYPES, required=False)

    def validate_channels(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Each channel may be requested once.")
        return value or ["EMAIL", "SMS", "WHATSAPP"]


class CampaignGenerateRequestSerializer(CampaignGenerationOptionsSerializer):
    """Payload for the existing campaign generation endpoint."""

    action_type = serializers.ChoiceField(
        choices=["generate", "regenerate", "shorten", "expand"],
        required=False,
        default="generate",
    )


class DraftVariantSerializer(serializers.Serializer):
    channel = serializers.ChoiceField(choices=CHANNELS)
    subject = serializers.CharField(allow_null=True, allow_blank=True, required=False, max_length=200)
    content = serializers.CharField(max_length=10000, trim_whitespace=False)

    def validate_content(self, value):
        if not value.strip():
            raise serializers.ValidationError("Content cannot be blank.")
        return value


class DraftRevisionSerializer(serializers.Serializer):
    campaign_title = serializers.CharField(max_length=200, required=False)
    subject = serializers.CharField(max_length=200, required=False)
    content = serializers.CharField(max_length=10000, trim_whitespace=False, required=False)
    variants = DraftVariantSerializer(many=True, required=False, max_length=len(CHANNELS))

    def validate_content(self, value):
        if not value.strip():
            raise serializers.ValidationError("Content cannot be blank.")
        return value

    def validate_variants(self, variants):
        channels = {item["channel"] for item in variants}
        if len(channels) != len(variants):
            raise serializers.ValidationError("Each channel may appear once.")
        for variant in variants:
            channel = variant["channel"]
            max_length = {"SMS": 160, "PUSH": 100}.get(channel, 10000)
            if len(variant["content"]) > max_length:
                raise serializers.ValidationError(f"{channel} content may have at most {max_length} characters.")
            if channel == "EMAIL" and not variant.get("subject"):
                raise serializers.ValidationError("EMAIL requires a subject.")
        return variants

    def validate(self, attrs):
        unknown_fields = self.initial_data.keys() - self.fields.keys()
        if unknown_fields:
            raise serializers.ValidationError({key: "Unknown field." for key in sorted(unknown_fields)})
        if not attrs:
            raise serializers.ValidationError("Supply at least one field to revise.")
        return attrs


class ChannelVariantSerializer(DraftVariantSerializer):
    """Channel-specific message variant returned by AI service."""

    char_count = serializers.IntegerField(min_value=0)


class CampaignGenerateResponseSerializer(serializers.Serializer):
    """Response payload for campaign AI generation."""

    campaign_title = serializers.CharField(max_length=200)
    subject = serializers.CharField(max_length=200)
    content = serializers.CharField(max_length=10000, trim_whitespace=False)
    variants = ChannelVariantSerializer(many=True, max_length=len(CHANNELS))
    placeholders = serializers.ListField(child=serializers.CharField())
    category = serializers.ChoiceField(choices=CampaignCategory.choices)
    estimated_reading_time_seconds = serializers.IntegerField(min_value=1)
    provider = serializers.CharField(max_length=100)
    model = serializers.CharField(max_length=200)
    metadata = serializers.DictField(required=False)
    prompt_type = serializers.ChoiceField(choices=PROMPT_TYPES, required=False)
    prompt_version = serializers.CharField(max_length=32, required=False)

    def normalize_content(self, data):
        texts = [data["campaign_title"], data["subject"], data["content"]]
        data["variants"] = [dict(variant) for variant in data["variants"]]
        for variant in data["variants"]:
            variant["char_count"] = len(variant["content"])
            texts.extend((variant.get("subject"), variant["content"]))
        placeholders = set(extract_placeholders("\n".join(text for text in texts if text)))
        unknown = placeholders - VALID_PLACEHOLDERS
        if unknown:
            raise serializers.ValidationError({"content": f"Unknown placeholders: {', '.join(sorted(unknown))}."})
        data["placeholders"] = sorted(placeholders)
        return data

    def validate(self, attrs):
        if not attrs["content"].strip():
            raise serializers.ValidationError({"content": "Content cannot be blank."})
        if len({item["channel"] for item in attrs["variants"]}) != len(attrs["variants"]):
            raise serializers.ValidationError({"variants": "Each channel may appear once."})
        return self.normalize_content(attrs)


class GeneratedContentSerializer(CampaignGenerateResponseSerializer):
    id = serializers.IntegerField(read_only=True)
    campaign_id = serializers.IntegerField(read_only=True)
    generation_request_id = serializers.IntegerField(read_only=True)
    author_id = serializers.IntegerField(read_only=True, allow_null=True)
    parent_id = serializers.IntegerField(read_only=True, allow_null=True)
    version = serializers.IntegerField(read_only=True)
    status = serializers.ChoiceField(choices=GeneratedContent.Status.choices, read_only=True)
    operation = serializers.ChoiceField(choices=GenerationRequest.Operation.choices, read_only=True)
    created_at = serializers.DateTimeField(read_only=True)

    def to_representation(self, instance):
        return super().to_representation(self.content_fields(instance))

    def content_fields(self, instance):
        return {
            **instance.payload,
            "id": instance.pk,
            "campaign_id": instance.campaign_id,
            "generation_request_id": instance.generation_request_id,
            "author_id": instance.generation_request.author_id,
            "parent_id": instance.parent_id,
            "version": instance.version,
            "status": instance.status,
            "operation": instance.generation_request.operation,
            "created_at": instance.created_at,
        }

