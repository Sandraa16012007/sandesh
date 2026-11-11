"""
URL configuration for apps.organizations.

Exposes the department selector used by the audience form (PRD Section 10.5).
No trailing slashes on /api/v1 paths (PRD Section 10.1).
"""
from django.urls import path

from .views import DepartmentListView

app_name = "organizations"

urlpatterns = [
    path("departments", DepartmentListView.as_view(), name="department-list"),
]
