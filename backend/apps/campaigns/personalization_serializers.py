from rest_framework import serializers

from .serializers import GeneratedContentSerializer


class CampaignPersonalizationRequestSerializer(serializers.Serializer):
    segment_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=2**63 - 1), min_length=1, max_length=10,
    )
    method = serializers.ChoiceField(choices=["local"], default="local")

    def validate_segment_ids(self, value):
        if len(set(value)) != len(value):
            raise serializers.ValidationError("Each segment may be requested once.")
        return value

    def validate(self, attrs):
        unknown_fields = self.initial_data.keys() - self.fields.keys()
        if unknown_fields:
            raise serializers.ValidationError({key: "Unknown field." for key in sorted(unknown_fields)})
        return attrs


class AudienceProfileSerializer(serializers.Serializer):
    group = serializers.CharField(read_only=True)
    basis = serializers.ChoiceField(choices=["segment_filter", "aggregate", "general"], read_only=True)


class PersonalizedContentSerializer(GeneratedContentSerializer):
    personalization_source_id = serializers.IntegerField(read_only=True)
    source_version = serializers.IntegerField(read_only=True)
    source_hash = serializers.CharField(read_only=True)
    segment_id = serializers.IntegerField(read_only=True)
    audience_profile = AudienceProfileSerializer(read_only=True)
    method = serializers.ChoiceField(choices=["local"], read_only=True)

    def content_fields(self, instance):
        parameters = instance.generation_request.parameters
        return {
            **super().content_fields(instance),
            "personalization_source_id": instance.personalization_source_id,
            "source_version": instance.source_version,
            "source_hash": instance.source_hash,
            "segment_id": parameters["segment_id"],
            "audience_profile": parameters["audience_profile"],
            "method": parameters["method"],
        }


class CampaignPersonalizationBatchSerializer(serializers.Serializer):
    results = PersonalizedContentSerializer(many=True)
