"""
Core views including health check endpoint.
"""
import logging
from typing import Any, Dict
from django.conf import settings
from django.db import connection
from django.db.models import Count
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

        # 1. Audience Metrics
        aud_total = 0
        aud_active = 0
        aud_eligible = 0
        languages_covered = 0
        audience_by_language = []
        audience_by_state = []
        try:
            from apps.audience.models import AudienceMember

            aud_total = AudienceMember.objects.count()
            aud_active = AudienceMember.objects.filter(is_active=True).count()
            aud_eligible = AudienceMember.objects.filter(is_active=True, opt_out=False).count()
            languages_covered = (
                AudienceMember.objects.filter(is_active=True, preferred_language__isnull=False)
                .values("preferred_language")
                .distinct()
                .count()
            )

            if aud_total > 0:
                lang_qs = (
                    AudienceMember.objects.filter(preferred_language__isnull=False)
                    .values("preferred_language__name", "preferred_language__native_name")
                    .annotate(count=Count("id"))
                    .order_by("-count")[:5]
                )
                audience_by_language = [
                    {
                        "language": item["preferred_language__name"],
                        "nativeName": item["preferred_language__native_name"],
                        "percentage": round((item["count"] / aud_total) * 100, 1),
                    }
                    for item in lang_qs
                ]

                state_qs = (
                    AudienceMember.objects.filter(state__isnull=False)
                    .values("state__name")
                    .annotate(count=Count("id"))
                    .order_by("-count")[:5]
                )
                audience_by_state = [
                    {
                        "state": item["state__name"],
                        "count": item["count"],
                        "displayCount": str(item["count"]),
                        "percentage": round((item["count"] / aud_total) * 100, 1),
                    }
                    for item in state_qs
                ]
        except Exception:
            pass

        # 2. Campaign Metrics
        camp_total = 0
        camp_by_status = {
            "DRAFT": 0,
            "PENDING_APPROVAL": 0,
            "APPROVED": 0,
            "CANCELLED": 0,
        }
        recent_campaigns = []
        try:
            from apps.campaigns.models import Campaign

            camp_total = Campaign.objects.count()
            counts = dict(Campaign.objects.values_list("status").annotate(c=Count("id")))
            for k in camp_by_status:
                camp_by_status[k] = counts.get(k, 0)

            status_map = {
                "APPROVED": "Approved",
                "PENDING_APPROVAL": "In Review",
                "DRAFT": "Draft",
                "CANCELLED": "Pending",
            }
            for c in Campaign.objects.select_related("segment").order_by("-updated_at")[:5]:
                recent_campaigns.append({
                    "id": str(c.id),
                    "name": c.title,
                    "department": c.category or "General",
                    "targetAudience": c.segment.name if c.segment else "All Audience",
                    "status": status_map.get(c.status, "Draft"),
                    "updatedAt": c.updated_at.strftime("%b %d, %Y") if c.updated_at else "",
                })
        except Exception:
            pass

        # 3. Template Metrics
        tmpl_total = 0
        tmpl_active = 0
        try:
            from apps.templates.models import MessageTemplate

            tmpl_total = MessageTemplate.objects.count()
            tmpl_active = MessageTemplate.objects.filter(is_active=True).count()
        except Exception:
            pass

        payload = {
            "audience": {
                "total": aud_total,
                "active": aud_active,
                "eligible": aud_eligible,
            },
            "campaigns": {
                "total": camp_total,
                "by_status": camp_by_status,
            },
            "templates": {
                "total": tmpl_total,
                "active": tmpl_active,
            },
            "languages_covered": languages_covered,
            "audience_by_language": audience_by_language,
            "audience_by_state": audience_by_state,
            "audience_growth": [],
            "recent_campaigns": recent_campaigns,
        }

        # 4. User Approvals (admin-only)
        if can_manage_users:
            awaiting_approval = []
            try:
                from apps.accounts.models import User

                for u in User.objects.filter(status="PENDING_APPROVAL").order_by("-created_at")[:5]:
                    name = u.full_name or u.email
                    initials = "".join([part[0].upper() for part in name.split()[:2]]) or "U"
                    awaiting_approval.append({
                        "id": str(u.id),
                        "name": name,
                        "department": u.role,
                        "appliedTime": u.created_at.strftime("%b %d, %Y") if u.created_at else "",
                        "initials": initials,
                    })
            except Exception:
                pass
            payload["awaiting_approval"] = awaiting_approval

        return Response(payload, status=status.HTTP_200_OK)


