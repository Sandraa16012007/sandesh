"""
Serializers for the templates module (PRD Day 5).
"""
from __future__ import annotations

from rest_framework import serializers

from .models import ChannelHint, MessageTemplate, TemplateCategory
from .services import VALID_PLACEHOLDERS, extract_placeholders, validate_placeholders


class MessageTemplateListSerializer(serializers.ModelSerializer):
    """Compact representation for GET /templates."""

    category_display = serializers.SerializerMethodField()
    language_name = serializers.SerializerMethodField()
    language_code = serializers.CharField(source="language.code", read_only=True)
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = MessageTemplate
        fields = [
            "id",
            "name",
            "category",
            "category_display",
            "language",
            "language_code",
            "language_name",
            "channel_hint",
            "is_active",
            "requires_content_review",
            "created_by_name",
            "created_at",
            "updated_at",
        ]

    def get_category_display(self, obj: MessageTemplate) -> str:
        return obj.get_category_display()

    def get_language_name(self, obj: MessageTemplate) -> str:
        return obj.language.name if obj.language_id else ""

    def get_created_by_name(self, obj: MessageTemplate) -> str:
        return obj.created_by.full_name if obj.created_by else ""


class MessageTemplateDetailSerializer(serializers.ModelSerializer):
    """Full representation for GET /templates/{id}."""

    category_display = serializers.SerializerMethodField()
    language_name = serializers.SerializerMethodField()
    language_code = serializers.CharField(source="language.code", read_only=True)
    created_by_name = serializers.SerializerMethodField()
    updated_by_name = serializers.SerializerMethodField()
    placeholder_warnings = serializers.SerializerMethodField()

    class Meta:
        model = MessageTemplate
        fields = [
            "id",
            "name",
            "category",
            "category_display",
            "language",
            "language_code",
            "language_name",
            "channel_hint",
            "subject",
            "content",
            "is_active",
            "requires_content_review",
            "placeholder_warnings",
            "created_by",
            "created_by_name",
            "updated_by",
            "updated_by_name",
            "created_at",
            "updated_at",
        ]

    def get_category_display(self, obj: MessageTemplate) -> str:
        return obj.get_category_display()

    def get_language_name(self, obj: MessageTemplate) -> str:
        return obj.language.name if obj.language_id else ""

    def get_created_by_name(self, obj: MessageTemplate) -> str:
        return obj.created_by.full_name if obj.created_by else ""

    def get_updated_by_name(self, obj: MessageTemplate) -> str:
        return obj.updated_by.full_name if obj.updated_by else ""

    def get_placeholder_warnings(self, obj: MessageTemplate) -> list[str]:
        """Return unknown placeholder names found in subject+content."""
        combined = (obj.subject or "") + " " + (obj.content or "")
        found = extract_placeholders(combined)
        return [p for p in found if p not in VALID_PLACEHOLDERS]


class MessageTemplateWriteSerializer(serializers.Serializer):
    """Create/update payload for a template."""

    name = serializers.CharField(max_length=200, trim_whitespace=True)
    category = serializers.ChoiceField(choices=[(c.value, c.label) for c in TemplateCategory])
    language = serializers.CharField(max_length=8)
    channel_hint = serializers.ChoiceField(
        choices=[(c.value, c.label) for c in ChannelHint],
        default=ChannelHint.ANY,
    )
    subject = serializers.CharField(max_length=200, allow_blank=True, default="", required=False, trim_whitespace=True)
    content = serializers.CharField(max_length=5000)
    is_active = serializers.BooleanField(default=True, required=False)

    def validate_name(self, value: str) -> str:
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("Name is required.")
        return value

    def validate_language(self, value: str) -> str:
        from apps.masters.models import Language

        if not Language.objects.filter(code=value).exists():
            raise serializers.ValidationError("Language does not exist.")
        return value

    def validate_content(self, value: str) -> str:
        if not value or not value.strip():
            raise serializers.ValidationError("Content is required.")
        if len(value) > 5000:
            raise serializers.ValidationError("Content cannot exceed 5,000 characters.")
        return value

    def validate_subject(self, value: str) -> str:
        if value and len(value) > 200:
            raise serializers.ValidationError("Subject cannot exceed 200 characters.")
        return value or ""

    def validate(self, attrs: dict) -> dict:
        # Validate placeholders in content
        content = attrs.get("content", "")
        subject = attrs.get("subject", "")
        try:
            validate_placeholders(content)
        except Exception as e:
            raise serializers.ValidationError({"content": str(e)})
        try:
            validate_placeholders(subject)
        except Exception as e:
            raise serializers.ValidationError({"subject": str(e)})

        # Validate EMAIL subject requirement
        channel_hint = attrs.get("channel_hint", ChannelHint.ANY)
        if channel_hint == ChannelHint.EMAIL and not (subject or "").strip():
            raise serializers.ValidationError({"subject": "Subject is required for EMAIL templates."})

        return attrs


class PreviewSerializer(serializers.Serializer):
    """Input for the preview action."""

    recipient_id = serializers.IntegerField(required=False, allow_null=True)
    campaign_id = serializers.IntegerField(required=False, allow_null=True)
    subject = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    content = serializers.CharField(required=False, allow_blank=True, allow_null=True)
