"""
Authentication views for SANDESH.
Implements PRD Section 10.3.
"""
from drf_spectacular.utils import extend_schema, OpenApiResponse
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    ChangePasswordSerializer,
    ForgotPasswordSerializer,
    LoginSerializer,
    RegisterSerializer,
    UserProfileSerializer,
    UserSummarySerializer,
)
from .services import (
    REFRESH_COOKIE_NAME,
    authenticate_user,
    blacklist_refresh_token,
    clear_refresh_cookie,
    generate_tokens_for_user,
    rotate_refresh_token,
    set_refresh_cookie,
)
from .throttles import (
    ForgotPasswordRateThrottle,
    LoginRateThrottle,
    RegisterRateThrottle,
)
from .user_services import change_user_password, request_password_reset
from apps.audit_logs.constants import AuditAction
from apps.audit_logs.services import record_audit_event


class RegisterView(APIView):
    """
    Public registration endpoint. Creates users with PENDING status.
    Tokens are never issued on registration.
    """

    permission_classes = [AllowAny]
    throttle_classes = [RegisterRateThrottle]

    @extend_schema(
        request=RegisterSerializer,
        responses={
            201: OpenApiResponse(
                description="Registration successful and pending approval."
            ),
            400: OpenApiResponse(description="Validation error."),
        },
    )
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            {
                "message": (
                    "Registration successful. Your account is pending administrator approval."
                )
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """
    Login endpoint. Returns access token (15 min) in body
    and sets refresh token (7 days) in httpOnly cookie.
    """

    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]

    @extend_schema(
        request=LoginSerializer,
        responses={
            200: OpenApiResponse(
                description="Login successful with access token and user payload."
            ),
            401: OpenApiResponse(description="Invalid credentials."),
            403: OpenApiResponse(
                description="Account pending, deactivated, or locked."
            ),
        },
    )
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]

        from .exceptions import (
            AccountDeactivated, AccountInvited, AccountLocked,
            AccountPending, InvalidCredentials,
        )
        try:
            user = authenticate_user(email=email, password=password)
        except (InvalidCredentials, AccountLocked, AccountPending, AccountDeactivated, AccountInvited) as exc:
            record_audit_event(
                action=AuditAction.AUTH_LOGIN_FAILED,
                actor_email=email.lower().strip() if email else "",
                entity_type="user",
                changes={"reason": type(exc).__name__},
                request=request,
            )
            raise
        access_token, refresh_token = generate_tokens_for_user(user)

        record_audit_event(
            action=AuditAction.AUTH_LOGIN,
            actor=user,
            entity_type="user",
            entity_id=str(user.pk),
            request=request,
        )

        response = Response(
            {
                "access": access_token,
                "user": UserSummarySerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )

        set_refresh_cookie(response, refresh_token)
        return response


class RefreshView(APIView):
    """
    Rotate refresh token and obtain a new access token.
    Uses httpOnly cookie for refresh token.
    """

    permission_classes = [AllowAny]

    @extend_schema(
        request=None,
        responses={
            200: OpenApiResponse(description="Refreshed access token."),
            401: OpenApiResponse(description="Token is invalid or expired."),
        },
    )
    def post(self, request):
        refresh_token_str = request.COOKIES.get(REFRESH_COOKIE_NAME)
        if not refresh_token_str and isinstance(request.data, dict):
            refresh_token_str = request.data.get("refresh")

        new_access, new_refresh, _ = rotate_refresh_token(refresh_token_str)

        response = Response(
            {"access": new_access},
            status=status.HTTP_200_OK,
        )
        set_refresh_cookie(response, new_refresh)
        return response


class LogoutView(APIView):
    """
    Logout endpoint. Blacklists the refresh token and clears the cookie.
    """

    permission_classes = [AllowAny]

    @extend_schema(
        request=None,
        responses={
            204: OpenApiResponse(description="Logout successful."),
        },
    )
    def post(self, request):
        refresh_token_str = request.COOKIES.get(REFRESH_COOKIE_NAME)
        if not refresh_token_str and isinstance(request.data, dict):
            refresh_token_str = request.data.get("refresh")

        blacklist_refresh_token(refresh_token_str)

        # Audit logout — actor may be unauthenticated if token already expired
        actor = request.user if getattr(request.user, "is_authenticated", False) else None
        record_audit_event(
            action=AuditAction.AUTH_LOGOUT,
            actor=actor,
            entity_type="user",
            entity_id=str(actor.pk) if actor else "",
            request=request,
        )

        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_refresh_cookie(response)
        return response


class MeView(APIView):
    """
    Current user profile and permissions endpoint.
    GET /api/v1/auth/me/: returns current profile and complete permissions array.
    PATCH /api/v1/auth/me/: updates full_name, phone, designation.
    Accessible to every active authenticated user for their own profile.
    PRD Sections 6.4, 10.3.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Get current user profile and permissions",
        responses={
            200: OpenApiResponse(
                response=UserProfileSerializer,
                description="Current user profile and effective permissions list.",
            ),
            401: OpenApiResponse(description="Unauthenticated or token expired."),
            403: OpenApiResponse(description="Account deactivated or pending."),
        },
    )
    def get(self, request):
        serializer = UserProfileSerializer(request.user, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Update current user profile",
        request=UserProfileSerializer,
        responses={
            200: OpenApiResponse(
                response=UserProfileSerializer,
                description="Updated user profile.",
            ),
            400: OpenApiResponse(description="Validation error."),
            401: OpenApiResponse(description="Unauthenticated or token expired."),
            403: OpenApiResponse(description="Account deactivated or pending."),
        },
    )
    def patch(self, request):
        serializer = UserProfileSerializer(
            request.user,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class ChangePasswordView(APIView):
    """
    Authenticated user password change endpoint.
    POST /api/v1/auth/change-password
    Requires current password; enforces password validators; invalidates other sessions.
    PRD Sections 8.2 D2-08, 10.3.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Change user password",
        request=ChangePasswordSerializer,
        responses={
            200: OpenApiResponse(description="Password changed successfully."),
            400: OpenApiResponse(description="Validation error or wrong current password."),
            401: OpenApiResponse(description="Unauthenticated."),
        },
    )
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        new_access, new_refresh = change_user_password(
            user=request.user,
            current_password=serializer.validated_data["current_password"],
            new_password=serializer.validated_data["new_password"],
            new_password_confirm=serializer.validated_data["new_password_confirm"],
        )

        record_audit_event(
            action=AuditAction.AUTH_PASSWORD_CHANGE,
            actor=request.user,
            entity_type="user",
            entity_id=str(request.user.pk),
            request=request,
        )

        response = Response(
            {
                "message": "Password changed successfully.",
                "access": new_access,
            },
            status=status.HTTP_200_OK,
        )
        set_refresh_cookie(response, new_refresh)
        return response


class ForgotPasswordView(APIView):
    """
    Public forgot password endpoint.
    POST /api/v1/auth/forgot-password
    Sends one-time reset link with 1-day expiry.
    Returns uniform 202 response to prevent account enumeration.
    PRD Sections 10.3, 12.1.
    """

    permission_classes = [AllowAny]
    throttle_classes = [ForgotPasswordRateThrottle]

    @extend_schema(
        summary="Request password reset link",
        request=ForgotPasswordSerializer,
        responses={
            202: OpenApiResponse(
                description="Uniform response indicating email sent if account exists."
            ),
            400: OpenApiResponse(description="Validation error."),
        },
    )
    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        request_password_reset(serializer.validated_data["email"])

        return Response(
            {
                "message": (
                    "If an active account exists with that email address, "
                    "a password reset link has been sent."
                )
            },
            status=status.HTTP_202_ACCEPTED,
        )


