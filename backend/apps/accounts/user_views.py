"""
Administrator user management views for SANDESH.
Implements endpoints specified in PRD Section 10.4.
Enforces permissions through users.manage (HasUsersManage).
"""
from django.conf import settings
from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, OpenApiResponse
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import User
from .permissions import HasUsersManage
from .user_serializers import (
    SetPasswordSerializer,
    UserActivateSerializer,
    UserApproveSerializer,
    UserDeactivateSerializer,
    UserDetailSerializer,
    UserInviteSerializer,
    UserListSerializer,
    UserRejectSerializer,
    UserUpdateSerializer,
)
from .user_services import (
    approve_pending_user,
    complete_set_password,
    deactivate_user,
    invite_user,
    reactivate_user,
    reject_pending_user,
    resend_user_invitation,
    trigger_user_password_reset,
    update_user_details,
)


class StandardUserPagination(PageNumberPagination):
    """Server-side pagination per PRD 10.1: page_size=20, max=100."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class UserListCreateView(APIView):
    """
    GET /api/v1/users - List users with server-side pagination, search, and filtering.
    POST /api/v1/users - Invite/create user with role and email invitation.
    Protected by permission 'users.manage'.
    """

    permission_classes = [HasUsersManage]

    @extend_schema(
        summary="List users",
        description="List users with pagination, search (name/email), role and status filters.",
        responses={200: UserListSerializer(many=True)},
    )
    def get(self, request):
        queryset = User.objects.all().order_by("-created_at")

        # Filters
        role = request.query_params.get("role")
        if role:
            queryset = queryset.filter(role=role)

        status_filter = request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        search = request.query_params.get("search")
        if search:
            search = search.strip()
            queryset = queryset.filter(
                Q(full_name__icontains=search) | Q(email__icontains=search)
            )

        ordering = request.query_params.get("ordering")
        if ordering:
            allowed_orderings = [
                "created_at",
                "-created_at",
                "full_name",
                "-full_name",
                "email",
                "-email",
                "role",
                "-role",
                "status",
                "-status",
            ]
            if ordering in allowed_orderings:
                queryset = queryset.order_by(ordering)

        paginator = StandardUserPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = UserListSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    @extend_schema(
        summary="Invite user",
        description="Invite user with email, name, and role. Sends invitation email.",
        request=UserInviteSerializer,
        responses={201: UserDetailSerializer},
    )
    def post(self, request):
        serializer = UserInviteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user, invite_link = invite_user(
            email=serializer.validated_data["email"],
            full_name=serializer.validated_data["full_name"],
            role=serializer.validated_data["role"],
            phone=serializer.validated_data.get("phone"),
            designation=serializer.validated_data.get("designation", ""),
            invited_by=request.user,
        )

        data = UserDetailSerializer(user).data
        if settings.DEBUG:
            data["invite_link"] = invite_link

        return Response(data, status=status.HTTP_201_CREATED)


class UserDetailView(APIView):
    """
    GET /api/v1/users/{id} - Retrieve user details.
    PATCH /api/v1/users/{id} - Update user profile & role.
    Protected by permission 'users.manage'.
    """

    permission_classes = [HasUsersManage]

    @extend_schema(
        summary="Get user details",
        responses={200: UserDetailSerializer, 404: OpenApiResponse(description="User not found")},
    )
    def get(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        return Response(UserDetailSerializer(user).data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Update user details and role",
        request=UserUpdateSerializer,
        responses={200: UserDetailSerializer, 400: OpenApiResponse(description="Validation error")},
    )
    def patch(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        serializer = UserUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        updated_user = update_user_details(
            user=user,
            data=serializer.validated_data,
            actor=request.user,
        )
        return Response(UserDetailSerializer(updated_user).data, status=status.HTTP_200_OK)


class UserApproveView(APIView):
    """
    POST /api/v1/users/{id}/approve - Approve pending registration and assign a role.
    Protected by permission 'users.manage'.
    """

    permission_classes = [HasUsersManage]

    @extend_schema(
        summary="Approve pending user registration",
        request=UserApproveSerializer,
        responses={200: UserDetailSerializer, 400: OpenApiResponse(description="Invalid transition or role")},
    )
    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        serializer = UserApproveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        approved_user = approve_pending_user(
            user=user,
            role=serializer.validated_data["role"],
            approved_by=request.user,
        )
        return Response(UserDetailSerializer(approved_user).data, status=status.HTTP_200_OK)


class UserRejectView(APIView):
    """
    POST /api/v1/users/{id}/reject - Reject pending registration (PENDING -> DEACTIVATED).
    Protected by permission 'users.manage'.
    """

    permission_classes = [HasUsersManage]

    @extend_schema(
        summary="Reject pending user registration",
        request=UserRejectSerializer,
        responses={200: UserDetailSerializer, 400: OpenApiResponse(description="Invalid transition")},
    )
    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        serializer = UserRejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        rejected_user = reject_pending_user(
            user=user,
            reason=serializer.validated_data.get("reason", ""),
            actor=request.user,
        )
        return Response(UserDetailSerializer(rejected_user).data, status=status.HTTP_200_OK)


class UserDeactivateView(APIView):
    """
    POST /api/v1/users/{id}/deactivate - Deactivate user and invalidate refresh sessions.
    Protected by permission 'users.manage'.
    """

    permission_classes = [HasUsersManage]

    @extend_schema(
        summary="Deactivate user account",
        request=UserDeactivateSerializer,
        responses={200: UserDetailSerializer, 400: OpenApiResponse(description="Invalid action or guard failure")},
    )
    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        serializer = UserDeactivateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        deactivated = deactivate_user(
            user=user,
            reason=serializer.validated_data["reason"],
            actor=request.user,
        )
        return Response(UserDetailSerializer(deactivated).data, status=status.HTTP_200_OK)


class UserActivateView(APIView):
    """
    POST /api/v1/users/{id}/activate - Reactivate a deactivated account.
    Protected by permission 'users.manage'.
    """

    permission_classes = [HasUsersManage]

    @extend_schema(
        summary="Reactivate deactivated user account",
        request=UserActivateSerializer,
        responses={200: UserDetailSerializer, 400: OpenApiResponse(description="Invalid transition or missing role")},
    )
    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        serializer = UserActivateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        activated = reactivate_user(
            user=user,
            role=serializer.validated_data.get("role"),
            actor=request.user,
        )
        return Response(UserDetailSerializer(activated).data, status=status.HTTP_200_OK)


class UserResendInviteView(APIView):
    """
    POST /api/v1/users/{id}/resend-invite - Resend invitation email.
    Protected by permission 'users.manage'.
    """

    permission_classes = [HasUsersManage]

    @extend_schema(
        summary="Resend invitation email",
        request=None,
        responses={200: OpenApiResponse(description="Invitation resent successfully")},
    )
    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        invite_link = resend_user_invitation(user, actor=request.user)

        data = {"message": "Invitation resent successfully."}
        if settings.DEBUG:
            data["invite_link"] = invite_link

        return Response(data, status=status.HTTP_200_OK)


class UserResetPasswordView(APIView):
    """
    POST /api/v1/users/{id}/reset-password - Send password reset email.
    Protected by permission 'users.manage'.
    """

    permission_classes = [HasUsersManage]

    @extend_schema(
        summary="Send password reset email to user",
        request=None,
        responses={200: OpenApiResponse(description="Password reset email sent")},
    )
    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        reset_link = trigger_user_password_reset(user, actor=request.user)

        data = {"message": "Password reset email sent successfully."}
        if settings.DEBUG:
            data["reset_link"] = reset_link

        return Response(data, status=status.HTTP_200_OK)


class SetPasswordView(APIView):
    """
    POST /api/v1/auth/set-password - Public endpoint for setting password from invitation or reset link.
    Transitions INVITED -> ACTIVE.
    """

    permission_classes = [AllowAny]

    @extend_schema(
        summary="Set password from invitation or reset token",
        request=SetPasswordSerializer,
        responses={200: OpenApiResponse(description="Password successfully set")},
    )
    def post(self, request):
        serializer = SetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        complete_set_password(
            uid_str=serializer.validated_data["uid"],
            token=serializer.validated_data["token"],
            password=serializer.validated_data["password"],
            password_confirm=serializer.validated_data["password_confirm"],
        )

        return Response(
            {"message": "Your password has been successfully set. You may now sign in."},
            status=status.HTTP_200_OK,
        )

