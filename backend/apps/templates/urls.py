"""
URL configuration for the templates module (PRD Day 5).

Mounted at `api/v1/templates` (no trailing slash, PRD Section 10.1).
"""
from django.urls import path

from .views import TemplateViewSet

app_name = "templates"

template_list = TemplateViewSet.as_view({"get": "list", "post": "create"})
template_detail = TemplateViewSet.as_view(
    {
        "get": "retrieve",
        "put": "update",
        "patch": "partial_update",
        "delete": "destroy",
    }
)
template_duplicate = TemplateViewSet.as_view({"post": "duplicate"})
template_activate = TemplateViewSet.as_view({"post": "activate"})
template_deactivate = TemplateViewSet.as_view({"post": "deactivate"})
template_preview = TemplateViewSet.as_view({"post": "preview"})

urlpatterns = [
    path("", template_list, name="template-list"),
    path("/<int:pk>", template_detail, name="template-detail"),
    path("/<int:pk>/duplicate", template_duplicate, name="template-duplicate"),
    path("/<int:pk>/activate", template_activate, name="template-activate"),
    path("/<int:pk>/deactivate", template_deactivate, name="template-deactivate"),
    path("/<int:pk>/preview", template_preview, name="template-preview"),
]

