from django.urls import re_path
from .views import DashboardSummaryView, HealthCheckView

app_name = "core"

urlpatterns = [
    re_path(r"^health/?$", HealthCheckView.as_view(), name="health"),
    re_path(r"^dashboard/summary/?$", DashboardSummaryView.as_view(), name="dashboard-summary"),
]

