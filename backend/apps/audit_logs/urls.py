"""
URL configuration for audit logs application.
Mounted at /api/v1/audit-logs.
"""
from django.urls import re_path

from .views import AuditLogListView

app_name = "audit_logs"

urlpatterns = [
    re_path(r"^(?:/)?$", AuditLogListView.as_view(), name="audit-log-list"),
]

