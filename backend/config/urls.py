"""
URL configuration for SANDESH project.
"""
from django.contrib import admin
from django.urls import include, path, re_path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from apps.campaigns.engagement_api import BrevoCallbackView, PublicEngagementView
from apps.campaigns.analytics_api import CampaignAnalyticsView

urlpatterns = [
    # Admin
    path("admin/", admin.site.urls),

    # OpenAPI Schema & API Documentation
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path(
        "api/redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),

    # Version 1 API Root
    path("api/v1/analytics", CampaignAnalyticsView.as_view(), name="campaign-analytics-overview"),
    path("api/v1/public/engagement/<str:action>", PublicEngagementView.as_view(), name="public-engagement"),
    path("api/v1/webhooks/brevo", BrevoCallbackView.as_view(), name="brevo-callback"),
    path("api/v1/auth/", include("apps.accounts.urls", namespace="accounts")),
    re_path(r"^api/v1/users", include("apps.accounts.user_urls", namespace="users")),
    re_path(r"^api/v1/audit-logs", include("apps.audit_logs.urls", namespace="audit_logs")),
    path("api/v1/", include("apps.core.urls", namespace="core")),
    path("api/v1/meta/", include("apps.masters.urls", namespace="masters")),
    path("api/v1/", include("apps.organizations.urls", namespace="organizations")),
    re_path(r"^api/v1/audience", include("apps.audience.urls", namespace="audience")),
    re_path(r"^api/v1/segments", include("apps.segments.urls", namespace="segments")),
    re_path(r"^api/v1/campaigns", include("apps.campaigns.urls", namespace="campaigns")),
    re_path(r"^api/v1/templates", include("apps.templates.urls", namespace="templates")),
]

