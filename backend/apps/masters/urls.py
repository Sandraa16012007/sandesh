"""
URL configuration for apps.masters.

PRD Section 10.1: no trailing slashes on /api/v1 paths.
"""
from django.urls import path

from .views import DistrictListView, LanguageListView, OccupationListView, StateListView

app_name = "masters"

urlpatterns = [
    path("languages", LanguageListView.as_view(), name="language-list"),
    path("states", StateListView.as_view(), name="state-list"),
    path("districts", DistrictListView.as_view(), name="district-list"),
    path("occupations", OccupationListView.as_view(), name="occupation-list"),
]
