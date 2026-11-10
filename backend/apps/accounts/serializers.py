"""
Serializers for authentication endpoints.
"""
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from .models import User, UserStatus
from .permissions import get_user_permissions


class RegisterSerializer(serializers.Serializer):
    """
    Public registration serializer.
    Creates a user with PENDING status and never issues tokens.
    """

    email = serializers.EmailField(max_length=254)
    full_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(
        max_length=16,
        required=False,
        allow_blank=True,
        allow_null=True,
    )
    password = serializers.CharField(
        write_only=True,
        style={"input_type": "password"},
    )
    password_confirm = serializers.CharField(
        write_only=True,
        style={"input_type": "password"},
    )

    def validate_email(self, value: str) -> str:
        normalized = value.lower().strip()
        if User.objects.filter(email=normalized).exists():
            raise serializers.ValidationError(
                _("A user with this email address already exists.")
            )
        return normalized

    def validate(self, attrs):
        password = attrs.get("password")
        password_confirm = attrs.get("password_confirm")

        if password != password_confirm:
            raise serializers.ValidationError(
                {"password_confirm": [_("Passwords do not match.")]}
            )

        email = attrs.get("email")
        temp_user = User(email=email, full_name=attrs.get("full_name", ""))
        try:
            password_validation.validate_password(password, user=temp_user)
        except ValidationError as e:
            raise serializers.ValidationError({"password": list(e.messages)})

        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm", None)
        password = validated_data.pop("password")
        user = User.objects.create_user(
            password=password,
            status=UserStatus.PENDING,
            **validated_data,
        )
        return user


class LoginSerializer(serializers.Serializer):
    """
    Serializer for user login request.
    """

    email = serializers.EmailField(write_only=True)
    password = serializers.CharField(
        write_only=True,
        style={"input_type": "password"},
    )


class UserSummarySerializer(serializers.ModelSerializer):
    """
    User summary serializer returned in login response.
    """

    permissions = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "role",
            "status",
            "permissions",
        ]

    def get_permissions(self, obj: User) -> list[str]:
        return get_user_permissions(obj)


class UserProfileSerializer(serializers.ModelSerializer):
    """
    Profile serializer for GET / PATCH /api/v1/auth/me/.
    Returns user details along with the complete permissions array.
    Allows updating full_name, phone, and designation.
    """

    permissions = serializers.SerializerMethodField()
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
            "permissions",
        ]
        read_only_fields = [
            "id",
            "email",
            "role",
            "department",
            "status",
            "permissions",
        ]

    def get_permissions(self, obj: User) -> list[str]:
        return get_user_permissions(obj)

    def get_department(self, obj: User) -> dict | None:
        dept = getattr(obj, "department", None)
        if dept:
            return {"id": dept.id, "name": getattr(dept, "name", "")}
        return None


class ChangePasswordSerializer(serializers.Serializer):
    """
    Serializer for authenticated user password change (POST /api/v1/auth/change-password).
    """

    current_password = serializers.CharField(
        write_only=True,
        style={"input_type": "password"},
    )
    new_password = serializers.CharField(
        write_only=True,
        style={"input_type": "password"},
    )
    new_password_confirm = serializers.CharField(
        write_only=True,
        style={"input_type": "password"},
    )


class ForgotPasswordSerializer(serializers.Serializer):
    """
    Serializer for public forgot password request (POST /api/v1/auth/forgot-password).
    """

    email = serializers.EmailField(max_length=254)



