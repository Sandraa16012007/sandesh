"""
Serializers for administrator-managed user operations and password activation.
Implements field contracts for PRD Sections 9.2, 10.3, and 10.4.
"""
from rest_framework import serializers

from .models import User, UserRole
from .permissions import get_user_permissions


class UserSimpleRefSerializer(serializers.ModelSerializer):
    """Minimal reference for invited_by and approved_by relations."""

    class Meta:
        model = User
        fields = ["id", "full_name", "email"]


class UserListSerializer(serializers.ModelSerializer):
    """Serializer for paginated user list (GET /api/v1/users)."""

    department = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "phone",
            "designation",
            "role",
            "department",
            "status",
            "created_at",
        ]

    def get_department(self, obj: User) -> dict | None:
        dept = getattr(obj, "department", None)
        if dept:
            return {"id": dept.id, "name": getattr(dept, "name", "")}
        return None


class UserDetailSerializer(serializers.ModelSerializer):
    """Serializer for user detail view (GET /api/v1/users/{id})."""

    department = serializers.SerializerMethodField()
    invited_by = UserSimpleRefSerializer(read_only=True)
    approved_by = UserSimpleRefSerializer(read_only=True)
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "phone",
            "designation",
            "role",
            "department",
            "status",
            "deactivation_reason",
            "invited_by",
            "approved_by",
            "approved_at",
            "created_at",
            "updated_at",
            "last_login",
            "permissions",
        ]

    def get_department(self, obj: User) -> dict | None:
        dept = getattr(obj, "department", None)
        if dept:
            return {"id": dept.id, "name": getattr(dept, "name", "")}
        return None

    def get_permissions(self, obj: User) -> list[str]:
        return get_user_permissions(obj)


class UserInviteSerializer(serializers.Serializer):
    """Serializer for user invitation (POST /api/v1/users)."""

    email = serializers.EmailField(max_length=254)
    full_name = serializers.CharField(max_length=150)
    role = serializers.ChoiceField(choices=UserRole.choices)
    phone = serializers.CharField(
        max_length=16,
        required=False,
        allow_blank=True,
        allow_null=True,
    )
    designation = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        default="",
    )
    department = serializers.IntegerField(
        required=False,
        allow_null=True,
    )


class UserUpdateSerializer(serializers.Serializer):
    """Serializer for updating user profile & role (PATCH /api/v1/users/{id})."""

    full_name = serializers.CharField(max_length=150, required=False)
    phone = serializers.CharField(
        max_length=16,
        required=False,
        allow_blank=True,
        allow_null=True,
    )
    designation = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
    )
    role = serializers.ChoiceField(
        choices=UserRole.choices,
        required=False,
    )
    department = serializers.IntegerField(
        required=False,
        allow_null=True,
    )


class UserApproveSerializer(serializers.Serializer):
    """Serializer for approving a pending registration (POST /api/v1/users/{id}/approve)."""

    role = serializers.ChoiceField(choices=UserRole.choices)


class UserRejectSerializer(serializers.Serializer):
    """Serializer for rejecting a pending registration (POST /api/v1/users/{id}/reject)."""

    reason = serializers.CharField(
        max_length=500,
        required=False,
        allow_blank=True,
        default="",
    )


class UserDeactivateSerializer(serializers.Serializer):
    """Serializer for deactivating an account (POST /api/v1/users/{id}/deactivate)."""

    reason = serializers.CharField(
        max_length=500,
        required=True,
        allow_blank=False,
        error_messages={"required": "A reason for deactivation is required."},
    )


class UserActivateSerializer(serializers.Serializer):
    """Serializer for reactivating an account (POST /api/v1/users/{id}/activate)."""

    role = serializers.ChoiceField(
        choices=UserRole.choices,
        required=False,
    )


class SetPasswordSerializer(serializers.Serializer):
    """Serializer for public set-password / invitation activation (POST /api/v1/auth/set-password)."""

    uid = serializers.CharField(required=True)
    token = serializers.CharField(required=True)
    password = serializers.CharField(
        write_only=True,
        style={"input_type": "password"},
    )
    password_confirm = serializers.CharField(
        write_only=True,
        style={"input_type": "password"},
    )
