"""
Serializers for the campaigns module (PRD Sections 9.8, 10.10).
"""
from __future__ import annotations

from rest_framework import serializers

from .models import (
    Campaign,
    CampaignCategory,
    CampaignStatus,
    CampaignStatusLog,
    CampaignTemplate,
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
        if all(ct.snapshot_at is not None for ct in templates):
            return "captured"
        return "pending"

    def get_linked_templates(self, obj: Campaign) -> list[dict]:
        return [
            {
                "template_id": ct.template_id,
                "template_name": ct.template.name if ct.template else ct.template_name,
                "channel_hint": ct.template.channel_hint if ct.template else ct.channel_hint_snapshot,
                "language": ct.language.code,
                "language_name": ct.language.name,
                "is_default": ct.is_default,
                "subject_snapshot": ct.subject_snapshot,
                "content_snapshot": ct.content_snapshot,
                "snapshot_at": ct.snapshot_at,
            }
            for ct in obj.linked_templates.select_related("language", "template").all()
        ]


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


class CampaignGenerateRequestSerializer(serializers.Serializer):
    """Payload for POST /api/v1/campaigns/{id}/generate (PRD Milestone 2 Phase 2)."""

    instructions = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=1000,
        help_text="Optional prompt/guidance to focus or refine generation.",
    )
    action_type = serializers.ChoiceField(
        choices=["generate", "regenerate", "shorten", "expand"],
        required=False,
        default="generate",
        help_text="Type of generation action: generate, regenerate, shorten, or expand.",
    )
    channels = serializers.ListField(
        child=serializers.ChoiceField(
            choices=["EMAIL", "SMS", "WHATSAPP", "PUSH", "WEB"]
        ),
        required=False,
        default=["EMAIL", "SMS", "WHATSAPP"],
        help_text="Target channels to generate variants for.",
    )
    tone = serializers.CharField(
        required=False,
        allow_blank=True,
        default="informative",
        max_length=50,
        help_text="Desired communication tone.",
    )


class ChannelVariantSerializer(serializers.Serializer):
    """Channel-specific message variant returned by AI service."""

    channel = serializers.CharField()
    subject = serializers.CharField(allow_null=True, required=False)
    content = serializers.CharField()
    char_count = serializers.IntegerField()


class CampaignGenerateResponseSerializer(serializers.Serializer):
    """Response payload for campaign AI generation."""

    campaign_title = serializers.CharField()
    subject = serializers.CharField()
    content = serializers.CharField()
    variants = ChannelVariantSerializer(many=True)
    placeholders = serializers.ListField(child=serializers.CharField())
    category = serializers.CharField()
    estimated_reading_time_seconds = serializers.IntegerField()
    provider = serializers.CharField()
    model = serializers.CharField()
    metadata = serializers.DictField(required=False)

