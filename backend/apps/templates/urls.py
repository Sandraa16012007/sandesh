"""
URL configuration for the templates module (PRD Day 5).
"""
from rest_framework.routers import DefaultRouter

from .views import TemplateViewSet

app_name = "templates"

router = DefaultRouter(trailing_slash=False)
router.register("", TemplateViewSet, basename="template")

urlpatterns = router.urls

