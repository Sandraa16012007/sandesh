"""
URL configuration for the audience module.

Mounted at `api/v1/audience` (no trailing slash, PRD Section 10.1).
"""
from django.urls import path

from .views import AudienceViewSet

app_name = "audience"

audience_list = AudienceViewSet.as_view({"get": "list", "post": "create"})
audience_stats = AudienceViewSet.as_view({"get": "stats"})
audience_bulk_status = AudienceViewSet.as_view({"post": "bulk_status"})
audience_detail = AudienceViewSet.as_view(
    {
        "get": "retrieve",
        "put": "update",
        "patch": "partial_update",
        "delete": "destroy",
    }
)
audience_activate = AudienceViewSet.as_view({"post": "activate"})
audience_deactivate = AudienceViewSet.as_view({"post": "deactivate"})
audience_opt_out = AudienceViewSet.as_view({"post": "opt_out"})

urlpatterns = [
    path("", audience_list, name="audience-list"),
    path("stats", audience_stats, name="audience-stats"),
    path("bulk-status", audience_bulk_status, name="audience-bulk-status"),
    path("<int:pk>", audience_detail, name="audience-detail"),
    path("<int:pk>/activate", audience_activate, name="audience-activate"),
    path("<int:pk>/deactivate", audience_deactivate, name="audience-deactivate"),
    path("<int:pk>/opt-out", audience_opt_out, name="audience-opt-out"),
]
