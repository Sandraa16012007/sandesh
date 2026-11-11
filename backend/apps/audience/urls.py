"""
URL configuration for the audience module.

Mounted at `api/v1/audience` (no trailing slash, PRD Section 10.1). The parent
mount deliberately has no trailing slash, so every sub-route begins with a
literal ``/`` and resolves to ``/api/v1/audience/<route>``. The collection route
itself stays empty so ``/api/v1/audience`` is served directly, and reverse()
produces the documented slash form (``/api/v1/audience/stats``).

Django's ``urls.W002`` style check flags the leading slashes; it is silenced
project-wide in ``config/settings/base.py`` because the no-trailing-slash mount
is a product requirement rather than an accident.
"""
from django.urls import path

from .views import AudienceImportViewSet, AudienceViewSet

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

import_template = AudienceImportViewSet.as_view({"get": "template"})
import_list = AudienceImportViewSet.as_view({"get": "list", "post": "create"})
import_detail = AudienceImportViewSet.as_view({"get": "retrieve"})
import_errors = AudienceImportViewSet.as_view({"get": "errors"})
import_errors_csv = AudienceImportViewSet.as_view({"get": "errors_csv"})

urlpatterns = [
    path("", audience_list, name="audience-list"),
    path("/stats", audience_stats, name="audience-stats"),
    path("/bulk-status", audience_bulk_status, name="audience-bulk-status"),
    path("/import/template", import_template, name="audience-import-template"),
    path("/imports", import_list, name="audience-import-list"),
    path("/imports/<int:pk>", import_detail, name="audience-import-detail"),
    path("/imports/<int:pk>/errors", import_errors, name="audience-import-errors"),
    path(
        "/imports/<int:pk>/errors.csv",
        import_errors_csv,
        name="audience-import-errors-csv",
    ),
    path("/<int:pk>", audience_detail, name="audience-detail"),
    path("/<int:pk>/activate", audience_activate, name="audience-activate"),
    path("/<int:pk>/deactivate", audience_deactivate, name="audience-deactivate"),
    path("/<int:pk>/opt-out", audience_opt_out, name="audience-opt-out"),
]
