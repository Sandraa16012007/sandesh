"""
Campaigns app configuration (PRD Sections 8.4, 8.5, 9.8).
"""
from django.apps import AppConfig


class CampaignsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.campaigns"
    verbose_name = "Campaigns"
