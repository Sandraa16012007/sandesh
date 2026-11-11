"""
Custom JWT Authentication for SANDESH.
Implements PRD Sections 4.4, 4.5, 6.2, 10.1, 10.3 and Requirement 7:
Rejects deactivated users immediately on their next API request even if their JWT has not expired.
"""
from django.utils.translation import gettext_lazy as _
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed, InvalidToken
from rest_framework_simplejwt.settings import api_settings

from .exceptions import AccountDeactivated, AccountPending
from .models import UserStatus


class SANDESHJWTScheme(OpenApiAuthenticationExtension):
    target_class = "apps.accounts.authentication.SANDESHJWTAuthentication"
    name = "jwtAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
        }


class SANDESHJWTAuthentication(JWTAuthentication):
    """
    Subclasses SimpleJWT's JWTAuthentication to enforce immediate rejection
    of deactivated or pending accounts on every API request.
    """

    def get_user(self, validated_token):
        """
        Attempts to find and return a user using the given validated token.
        Checks user status directly from the database on every request.
        """
        try:
            user_id = validated_token[api_settings.USER_ID_CLAIM]
        except KeyError:
            raise InvalidToken(_("Token contained no recognizable user identification"))

        try:
            user = self.user_model.objects.get(**{api_settings.USER_ID_FIELD: user_id})
        except self.user_model.DoesNotExist:
            raise AuthenticationFailed(_("User not found"), code="user_not_found")

        # Requirement 7 & PRD 4.5: Deactivated user is rejected immediately on next API request
        if user.status == UserStatus.DEACTIVATED:
            raise AccountDeactivated()

        # Pending or invited accounts cannot call authenticated endpoints
        if not user.is_active or user.status != UserStatus.ACTIVE:
            raise AccountPending()

        return user
