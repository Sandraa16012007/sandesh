"""
Core views including health check endpoint.
"""
import logging
from typing import Any, Dict
from django.conf import settings
from django.db import connection
from drf_spectacular.utils import OpenApiResponse, extend_schema, inline_serializer
import redis
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasDashboardView, PermissionCode, user_has_permission

logger = logging.getLogger(__name__)


class HealthCheckView(APIView):
    """
    Health check endpoint returning system status:
    - Django application status
    - PostgreSQL connectivity
    - Redis connectivity
    """

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="System health check",
        description="Public health check for application, database, and Redis.",
        responses={
            200: OpenApiResponse(
                description="All services operational",
                response=inline_serializer(
                    name="HealthCheckSuccessResponse",
                    fields={
                        "status": serializers.CharField(default="ok"),
                        "database": serializers.CharField(default="ok"),
                        "redis": serializers.CharField(default="ok"),
                        "version": serializers.CharField(default="1.0.0"),
                    },
                ),
            ),
            503: OpenApiResponse(
                description="One or more services unavailable",
                response=inline_serializer(
                    name="HealthCheckErrorResponse",
                    fields={
                        "status": serializers.CharField(default="error"),
                        "database": serializers.CharField(),
                        "redis": serializers.CharField(),
                        "version": serializers.CharField(default="1.0.0"),
                        "errors": serializers.DictField(required=False),
                    },
                ),
            ),
        },
    )
    def get(self, request, *args, **kwargs) -> Response:
        errors: Dict[str, str] = {}
        db_status = "ok"
        redis_status = "ok"

        # 1. PostgreSQL check
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1;")
                cursor.fetchone()
        except Exception as exc:
            logger.error("Health check - Database error: %s", exc)
            db_status = "error"
            errors["database"] = str(exc)

        # 2. Redis check
        try:
            redis_url = getattr(settings, "REDIS_URL", "redis://redis:6379/0")
            client = redis.from_url(redis_url, socket_timeout=2)
            if not client.ping():
                redis_status = "error"
                errors["redis"] = "Ping returned False"
        except Exception as exc:
            logger.error("Health check - Redis error: %s", exc)
            redis_status = "error"
            errors["redis"] = str(exc)

        is_healthy = (db_status == "ok") and (redis_status == "ok")
        overall_status = "ok" if is_healthy else "error"

        payload: Dict[str, Any] = {
            "status": overall_status,
            "database": db_status,
            "redis": redis_status,
            "version": "1.0.0",
        }

        if errors:
            payload["errors"] = errors

        http_status = (
            status.HTTP_200_OK if is_healthy else status.HTTP_503_SERVICE_UNAVAILABLE
        )
        return Response(payload, status=http_status)


class DashboardSummaryView(APIView):
    """
    Dashboard summary metrics endpoint.
    Protected by permission: dashboard.view.
    PRD Sections 6.3, 6.4, 10.6.
    """

    permission_classes = [HasDashboardView]

    @extend_schema(
        summary="Dashboard summary",
        description="Returns top-level KPIs, breakdowns and pending items. Requires dashboard.view.",
        responses={
            200: OpenApiResponse(description="Dashboard metrics summary"),
            401: OpenApiResponse(description="Unauthenticated"),
            403: OpenApiResponse(description="Permission denied"),
        },
    )
    def get(self, request, *args, **kwargs) -> Response:
        # Pending approvals are administrator-only information (PRD §6.4/6.5).
        can_manage_users = user_has_permission(request.user, PermissionCode.USERS_MANAGE)

        payload = {
            "audience": {"total": 0, "active": 0, "eligible": 0},
            "campaigns": {
                "total": 0,
                "by_status": {
                    "DRAFT": 0,
                    "PENDING_APPROVAL": 0,
                    "APPROVED": 0,
                    "CANCELLED": 0,
                },
            },
            "templates": {"total": 0, "active": 0},
            "languages_covered": 0,
            "audience_by_language": [],
            "audience_by_state": [],
            "audience_growth": [],
            "recent_campaigns": [],
        }
        if can_manage_users:
            payload["awaiting_approval"] = []
        return Response(payload, status=status.HTTP_200_OK)


