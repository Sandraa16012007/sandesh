from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from .models import GeneratedContent, TranslationJob
from .serializers import CHANNELS, GeneratedContentSerializer

LANGUAGES = ("en", "hi", "ml", "bn", "mr")


class CampaignTranslationRequestSerializer(serializers.Serializer):
    retry_failed = serializers.BooleanField(default=False)
    target_languages = serializers.ListField(
        child=serializers.ChoiceField(choices=LANGUAGES), min_length=1, max_length=4,
    )

    def validate_target_languages(self, languages):
        if "en" in languages:
            raise serializers.ValidationError("The source draft is already in English.")
        if len(languages) != len(set(languages)):
            raise serializers.ValidationError("Target languages must be unique.")
        return languages


class TranslationReviewSerializer(serializers.Serializer):
    review_status = serializers.ChoiceField(choices=[
        GeneratedContent.ReviewStatus.APPROVED, GeneratedContent.ReviewStatus.REJECTED,
    ])
    review_notes = serializers.CharField(max_length=2000, allow_blank=True, required=False)

    def validate_review_notes(self, value):
        return validate_unicode(value)


def validate_unicode(value):
    try:
        value.encode("utf-8")
    except UnicodeError as exc:
        raise serializers.ValidationError(_("Enter valid Unicode text.")) from exc
    return value


class TranslationRevisionSerializer(serializers.Serializer):
    channel = serializers.ChoiceField(choices=CHANNELS, required=False)
    subject = serializers.CharField(max_length=1000, trim_whitespace=False, required=False)
    content = serializers.CharField(max_length=10000, trim_whitespace=False, required=False)

    def validate(self, attrs):
        if not {"subject", "content"}.intersection(attrs):
            raise serializers.ValidationError(_("Supply a subject or message to revise."))
        for field in ("subject", "content"):
            if field in attrs:
                if not attrs[field].strip():
                    raise serializers.ValidationError({field: _("This field cannot be blank.")})
                validate_unicode(attrs[field])
        return attrs


class CampaignTranslationSerializer(GeneratedContentSerializer):
    translation_source_id = serializers.IntegerField(read_only=True)
    source_version = serializers.IntegerField(read_only=True)
    source_hash = serializers.CharField(read_only=True)
    language = serializers.ChoiceField(choices=LANGUAGES, read_only=True)
    review_status = serializers.ChoiceField(choices=GeneratedContent.ReviewStatus.choices, read_only=True)
    review_notes = serializers.CharField(read_only=True)
    is_latest = serializers.BooleanField(read_only=True)
    reviewed_by_id = serializers.IntegerField(read_only=True, allow_null=True)
    reviewed_at = serializers.DateTimeField(read_only=True, allow_null=True)
    stale = serializers.BooleanField(read_only=True)

    def to_representation(self, instance):
        current_hash, current_version, superseded = self.context["source_state"]
        data = super().to_representation(instance)
        data.update({
            "translation_source_id": instance.translation_source_id,
            "source_version": instance.source_version,
            "source_hash": instance.source_hash,
            "language": instance.language,
            "review_status": instance.review_status,
            "review_notes": instance.review_notes,
            "is_latest": not hasattr(instance, "next_version"),
            "reviewed_by_id": instance.reviewed_by_id,
            "reviewed_at": serializers.DateTimeField().to_representation(instance.reviewed_at)
            if instance.reviewed_at else None,
            "stale": superseded or instance.source_hash != current_hash or instance.source_version != current_version,
        })
        return data


class TranslationStepSerializer(serializers.Serializer):
    language = serializers.ChoiceField(choices=LANGUAGES)
    status = serializers.ChoiceField(choices=["queued", "running", "ok", "error"])
    cached = serializers.BooleanField(required=False)
    translation_id = serializers.IntegerField(required=False)
    code = serializers.CharField(required=False)


class TranslationJobSerializer(serializers.ModelSerializer):
    results = serializers.SerializerMethodField()

    class Meta:
        model = TranslationJob
        fields = ("id", "source_id", "source_version", "provider", "model_revision", "status",
                  "targets", "results", "created_at", "updated_at")

    def get_results(self, job) -> list:
        data = [{"language": target, **job.results[target]} for target in job.targets]
        return TranslationStepSerializer(data, many=True).data


class TranslationJobStatusSerializer(serializers.Serializer):
    job = TranslationJobSerializer(allow_null=True)
