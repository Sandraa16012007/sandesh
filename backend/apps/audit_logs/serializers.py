"""
Serializers for Audit Log API (GET /api/v1/audit-logs).
Implements PRD Section 10.4 specifications.
"""
from rest_framework import serializers

from .models import AuditLog


class AuditActorSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    full_name = serializers.CharField(read_only=True)
    email = serializers.EmailField(read_only=True)


class AuditLogSerializer(serializers.ModelSerializer):
    """
    Serializer for viewing audit log entries.
    Read-only presentation.
    """

    actor = AuditActorSerializer(read_only=True)

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "actor",
            "actor_email",
            "action",
            "entity_type",
            "entity_id",
            "changes",
            "ip_address",
            "user_agent",
            "created_at",
        ]
        read_only_fields = fields

