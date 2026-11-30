from collections.abc import Mapping

from rest_framework import serializers

from .serializers import GeneratedContentSerializer

LANGUAGES = ("en", "hi", "ml", "bn", "mr")


class ToneFindingSerializer(serializers.Serializer):
    level = serializers.ChoiceField(choices=("low", "moderate", "high", "undetermined"))
    evidence = serializers.CharField(max_length=300)
    guidance = serializers.CharField(max_length=300)


class ToneReportSerializer(serializers.Serializer):
    urgency = ToneFindingSerializer()
    formality = ToneFindingSerializer()
    clarity = ToneFindingSerializer()
    empathy = ToneFindingSerializer()
    actionable_language = ToneFindingSerializer()


class SuggestionSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=60)
    guidance = serializers.CharField(max_length=300)
    auto_applicable = serializers.BooleanField()


class SentimentFindingSerializer(serializers.Serializer):
    label = serializers.ChoiceField(choices=("positive", "negative", "neutral", "mixed", "undetermined"))
    method = serializers.ChoiceField(choices=("multilingual_model", "english_rules", "translated_english_rules", "unavailable"))
    confidence = serializers.FloatField(min_value=0, max_value=1, allow_null=True)
    confidence_kind = serializers.ChoiceField(choices=["uncalibrated_model_score"], allow_null=True)
    model = serializers.CharField(max_length=200, allow_null=True)
    revision = serializers.CharField(max_length=64, allow_null=True)
    analysis_language = serializers.ChoiceField(choices=LANGUAGES)
    limitations = serializers.ListField(child=serializers.CharField(max_length=300), max_length=10)


class AnalysisPayloadSerializer(serializers.Serializer):
    rules_version = serializers.ChoiceField(choices=[1])
    language = serializers.ChoiceField(choices=LANGUAGES)
    sentiment = SentimentFindingSerializer()
    tone = ToneReportSerializer()
    suggestions = SuggestionSerializer(many=True, max_length=15)
    limitations = serializers.ListField(child=serializers.CharField(max_length=300), max_length=10)


class ContentAnalysisSerializer(AnalysisPayloadSerializer):
    content_id = serializers.IntegerField()
    source_hash = serializers.CharField()
    cached = serializers.BooleanField()


class PrimaryCopySerializer(serializers.Serializer):
    subject = serializers.CharField(max_length=10000, trim_whitespace=False)
    content = serializers.CharField(max_length=10000, trim_whitespace=False)

    def to_internal_value(self, data):
        if isinstance(data, Mapping) and data.keys() - self.fields.keys():
            raise serializers.ValidationError("Supply subject and content only.")
        return super().to_internal_value(data)

    def validate(self, attrs):
        if any(not value.strip() for value in attrs.values()):
            raise serializers.ValidationError("Copy must contain non-whitespace text.")
        return attrs


class OptimizationRequestSerializer(serializers.Serializer):
    method = serializers.ChoiceField(choices=("local", "gemini", "manual"), default="local")
    parent_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)
    copy = PrimaryCopySerializer(required=False)

    def validate(self, attrs):
        if self.initial_data.keys() - self.fields.keys():
            raise serializers.ValidationError("Unknown optimization options.")
        if attrs["method"] == "manual" and "copy" in attrs:
            return attrs
        if attrs["method"] == "manual" or {"copy", "parent_id"} & attrs.keys():
            raise serializers.ValidationError("Include copy only for manual edits. A manual edit can identify its parent.")
        return attrs


class OptimizationPayloadSerializer(serializers.Serializer):
    rules_version = serializers.ChoiceField(choices=[1])
    method = serializers.ChoiceField(choices=("local", "gemini"))
    model = serializers.CharField(max_length=200)
    copy = PrimaryCopySerializer()
    applied_rules = serializers.ListField(child=serializers.CharField(max_length=60), max_length=5)
    before_tone = ToneReportSerializer()
    after_tone = ToneReportSerializer()


class CopyComparisonSerializer(serializers.Serializer):
    before_content_id = serializers.IntegerField()
    before = PrimaryCopySerializer()
    after = PrimaryCopySerializer()
    changed_fields = serializers.ListField(child=serializers.ChoiceField(choices=("subject", "content")))
    before_tone = ToneReportSerializer(allow_null=True)
    after_tone = ToneReportSerializer(allow_null=True)


class OptimizedContentSerializer(GeneratedContentSerializer):
    optimization_source_id = serializers.IntegerField(read_only=True)
    source_version = serializers.IntegerField(read_only=True)
    source_hash = serializers.CharField(read_only=True)
    language = serializers.ChoiceField(choices=LANGUAGES, read_only=True)
    method = serializers.ChoiceField(choices=("local", "gemini", "manual"), read_only=True)
    comparison = CopyComparisonSerializer(read_only=True)

    def content_fields(self, instance):
        method = instance.generation_request.parameters["method"]
        base = instance.parent if method == "manual" and instance.parent_id else instance.optimization_source
        metadata = instance.payload["metadata"]
        return {
            **super().content_fields(instance),
            "optimization_source_id": instance.optimization_source_id,
            "source_version": instance.source_version,
            "source_hash": instance.source_hash,
            "language": instance.language,
            "method": method,
            "comparison": {
                "before_content_id": base.pk,
                "before": primary_copy(base),
                "after": primary_copy(instance),
                "changed_fields": metadata["changed_fields"],
                "before_tone": metadata.get("before_tone"),
                "after_tone": metadata.get("after_tone"),
            },
        }


def primary_copy(content):
    return {field: content.payload[field] for field in ("subject", "content")}
