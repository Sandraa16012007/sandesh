from rest_framework import serializers

from apps.audit_logs.constants import AuditAction
from apps.templates.models import ChannelHint

from .models import ContentReview, GeneratedContent
from .serializers import CHANNELS, DraftVariantSerializer

FINDING_RANK = {"PASS": 0, "WARNING": 1, "BLOCKED": 2}


class QualityFindingSerializer(serializers.Serializer):
    code = serializers.RegexField(r"^[A-Z_]{1,40}$")
    status = serializers.ChoiceField(choices=FINDING_RANK)
    field = serializers.ChoiceField(choices=[
        "copy", "category", "campaign_title", "subject", "content",
        *(f"variants.{channel}{suffix}" for channel in CHANNELS for suffix in ("", ".subject", ".content")),
    ])
    reason = serializers.CharField(max_length=300)
    recommendation = serializers.CharField(max_length=300)


class QualityReportSerializer(serializers.Serializer):
    language = serializers.RegexField(r"^[a-z]{2}$")
    status = serializers.ChoiceField(choices=FINDING_RANK)
    policy_fingerprint = serializers.RegexField(r"^[a-f0-9]{64}$")
    findings = QualityFindingSerializer(many=True, allow_empty=False, max_length=150)

    def validate(self, attrs):
        if attrs["status"] != max((item["status"] for item in attrs["findings"]), key=FINDING_RANK.__getitem__):
            raise serializers.ValidationError("Invalid report status.")
        return attrs


class ContentReviewSerializer(serializers.ModelSerializer):
    content_id = serializers.IntegerField(read_only=True)
    report = QualityReportSerializer(read_only=True)
    stale = serializers.BooleanField(read_only=True)

    class Meta:
        model = ContentReview
        fields = (
            "id", "content_id", "content_version", "status", "stale", "report", "checked_at",
            "submitted_by", "submitted_at", "submission_comment", "reviewed_by", "reviewed_at", "reviewer_comment",
        )
        read_only_fields = fields


class ReviewCommentSerializer(serializers.Serializer):
    comment = serializers.CharField(max_length=2000, default="", allow_blank=True)


class RequestChangesSerializer(serializers.Serializer):
    comment = serializers.CharField(max_length=2000)


class ReviewedTemplateInputSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200, required=False)
    template_id = serializers.IntegerField(min_value=1, required=False)
    channel_hint = serializers.ChoiceField(choices=ChannelHint.choices, required=False)
    is_default = serializers.BooleanField(default=False)

    def validate(self, attrs):
        if ("name" in attrs) == ("template_id" in attrs):
            raise serializers.ValidationError("Provide a name to create a template or a template_id to link one.")
        return attrs


class ReviewedTemplateLinkSerializer(serializers.Serializer):
    content_review_id = serializers.IntegerField(allow_null=True)
    template_id = serializers.IntegerField()
    template_name = serializers.CharField(source="template.name")
    language = serializers.CharField(source="language.code")
    language_name = serializers.CharField(source="language.name")
    is_default = serializers.BooleanField()


class ReviewCandidateSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    version = serializers.IntegerField()
    kind = serializers.ChoiceField(choices=["DRAFT", "TRANSLATION", "PERSONALIZATION", "OPTIMIZATION"])
    language = serializers.CharField()
    campaign_title = serializers.CharField()
    subject = serializers.CharField()
    content = serializers.CharField()
    variants = DraftVariantSerializer(many=True)
    stale = serializers.BooleanField()
    created_at = serializers.DateTimeField()
    translation_review_status = serializers.ChoiceField(choices=GeneratedContent.ReviewStatus.choices, allow_null=True)
    translation_source_id = serializers.IntegerField(allow_null=True)
    translation_id = serializers.IntegerField(allow_null=True)


class ReviewAuditEventSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    action = serializers.ChoiceField(choices=[
        AuditAction.CONTENT_QUALITY_CHECK, AuditAction.CONTENT_REVIEW_SUBMIT, AuditAction.CONTENT_REVIEW_APPROVE,
        AuditAction.CONTENT_REVIEW_REJECT, AuditAction.CONTENT_REVIEW_TEMPLATE_LINK,
    ])
    actor_id = serializers.IntegerField(allow_null=True)
    review_id = serializers.IntegerField(source="entity_id")
    created_at = serializers.DateTimeField()
    template_id = serializers.IntegerField(source="changes.template_id", default=None, allow_null=True)


class ReviewedTemplateFilterSerializer(serializers.Serializer):
    channel_hint = serializers.ChoiceField(choices=ChannelHint.choices, default=ChannelHint.ANY)


class MatchingReviewedTemplateSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
