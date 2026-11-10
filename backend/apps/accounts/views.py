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
from .throttles import LoginRateThrottle, RegisterRateThrottle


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

        user = authenticate_user(email=email, password=password)
        access_token, refresh_token = generate_tokens_for_user(user)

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

