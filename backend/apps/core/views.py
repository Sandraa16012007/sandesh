"""
Core views including health check endpoint.
"""
import logging
from datetime import timedelta
from typing import Any, Dict
from django.conf import settings
from django.db import connection
from django.db.models import Count
from django.db.models.functions import TruncMonth
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema, inline_serializer
import redis
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User, UserStatus
from apps.audience.models import AudienceMember
from apps.campaigns.models import Campaign, CampaignStatus
from apps.templates.models import MessageTemplate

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
        audience = AudienceMember.objects.all()
        audience_total = audience.count()
        by_language = audience.order_by().values(
            "preferred_language__name", "preferred_language__native_name",
        ).annotate(count=Count("pk")).order_by("-count", "preferred_language__name")
        by_state = audience.order_by().values("state__name").annotate(
            count=Count("pk"),
        ).order_by("-count", "state__name")[:5]

        campaign_counts = dict(Campaign.objects.order_by().values_list("status").annotate(count=Count("pk")))
        status_labels = {
            CampaignStatus.APPROVED: "Approved",
            CampaignStatus.PENDING_APPROVAL: "In Review",
            CampaignStatus.DRAFT: "Draft",
            CampaignStatus.CANCELLED: "Cancelled",
            CampaignStatus.SCHEDULED: "Scheduled",
            CampaignStatus.ACTIVE: "Active",
            CampaignStatus.COMPLETED: "Completed",
        }
        recent_campaigns = [
            {
                "id": str(campaign.pk),
                "name": campaign.title,
                "department": campaign.get_category_display(),
                "targetAudience": campaign.segment.name if campaign.segment else "No segment",
                "status": status_labels[campaign.status],
                "updatedAt": timezone.localtime(campaign.updated_at).strftime("%b %d, %Y"),
            }
            for campaign in Campaign.objects.select_related("segment").order_by("-updated_at", "-pk")[:5]
        ]
        payload = {
            "audience": {
                "total": audience_total,
                "active": audience.filter(is_active=True).count(),
                "eligible": audience.eligible().count(),
            },
            "campaigns": {
                "total": sum(campaign_counts.values()),
                "by_status": {status: campaign_counts.get(status, 0) for status in CampaignStatus.values},
            },
            "templates": {
                "total": MessageTemplate.objects.count(),
                "active": MessageTemplate.objects.filter(is_active=True).count(),
            },
            "languages_covered": audience.filter(is_active=True).values("preferred_language_id").distinct().count(),
            "audience_by_language": [
                {
                    "language": row["preferred_language__name"],
                    "nativeName": row["preferred_language__native_name"],
                    "count": row["count"],
                    "percentage": audience_percentage(row["count"], audience_total),
                }
                for row in by_language
            ],
            "audience_by_state": [
                {
                    "state": row["state__name"],
                    "count": row["count"],
                    "displayCount": str(row["count"]),
                    "percentage": audience_percentage(row["count"], audience_total),
                }
                for row in by_state
            ],
            "audience_growth": audience_growth(audience),
            "recent_campaigns": recent_campaigns,
        }

        if user_has_permission(request.user, PermissionCode.USERS_MANAGE):
            pending = User.objects.filter(status=UserStatus.PENDING).order_by("-created_at", "-pk")
            payload["pending_user_approval_count"] = pending.count()
            payload["awaiting_approval"] = [
                {
                    "id": str(user.pk),
                    "name": user.full_name or user.email,
                    "department": user.get_role_display(),
                    "appliedTime": timezone.localtime(user.created_at).strftime("%b %d, %Y"),
                    "initials": "".join(part[0].upper() for part in (user.full_name or user.email).split()[:2]),
                }
                for user in pending[:5]
            ]

        return Response(payload, status=status.HTTP_200_OK)


def audience_percentage(count, total):
    return round(count * 100 / total, 1) if total else 0


def audience_growth(audience):
    month = timezone.localdate().replace(day=1)
    months = [month]
    for _ in range(5):
        month = (month - timedelta(days=1)).replace(day=1)
        months.append(month)

    counts = {
        row["month"].date(): row["count"]
        for row in audience.filter(created_at__date__gte=months[-1]).order_by().annotate(
            month=TruncMonth("created_at"),
        ).values("month").annotate(count=Count("pk"))
    }
    cumulative = audience.filter(created_at__date__lt=months[-1]).count()
    growth = []
    for month in reversed(months):
        cumulative += counts.get(month, 0)
        growth.append({"month": month.strftime("%Y-%m"), "count": cumulative, "displayValue": str(cumulative)})
    return growth
