"""
URL configuration for the segments module.

Mounted at `api/v1/segments` (no trailing slash, PRD Section 10.1). The parent
mount deliberately has no trailing slash, so every sub-route begins with a
literal ``/`` and resolves to ``/api/v1/segments/<route>``. The collection
route itself stays empty so ``/api/v1/segments`` is served directly.

Django's ``urls.W002`` style check flags the leading slashes; it is silenced
project-wide in ``config/settings/base.py`` because the no-trailing-slash mount
is a product requirement rather than an accident.
"""
from django.urls import path

from .views import SegmentViewSet

app_name = "segments"

segment_list = SegmentViewSet.as_view({"get": "list", "post": "create"})
segment_preview = SegmentViewSet.as_view({"post": "preview"})
segment_detail = SegmentViewSet.as_view(
    {
        "get": "retrieve",
        "put": "update",
        "patch": "partial_update",
        "delete": "destroy",
    }
)
segment_duplicate = SegmentViewSet.as_view({"post": "duplicate"})
segment_recount = SegmentViewSet.as_view({"post": "recount"})
segment_members = SegmentViewSet.as_view({"get": "members"})

urlpatterns = [
    path("", segment_list, name="segment-list"),
    path("/preview", segment_preview, name="segment-preview"),
    path("/<int:pk>", segment_detail, name="segment-detail"),
    path("/<int:pk>/duplicate", segment_duplicate, name="segment-duplicate"),
    path("/<int:pk>/recount", segment_recount, name="segment-recount"),
    path("/<int:pk>/members", segment_members, name="segment-members"),
]
