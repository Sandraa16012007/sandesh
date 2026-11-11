"""
Read-only serializers for master data models.
"""
from rest_framework import serializers

from .models import District, Language, Occupation, State


class LanguageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Language
        fields = ["code", "name", "native_name", "script", "is_rtl", "is_active", "sort_order"]


class StateSerializer(serializers.ModelSerializer):
    class Meta:
        model = State
        fields = ["id", "code", "name", "type"]


class DistrictSerializer(serializers.ModelSerializer):
    state_code = serializers.CharField(source="state.code", read_only=True)
    state_name = serializers.CharField(source="state.name", read_only=True)

    class Meta:
        model = District
        fields = ["id", "state_id", "state_code", "state_name", "name", "lgd_code"]


class OccupationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Occupation
        fields = ["id", "name", "sort_order", "is_active"]
