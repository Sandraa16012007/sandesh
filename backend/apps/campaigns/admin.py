"""
Admin for the campaigns module.
"""
from django.contrib import admin

from .models import Campaign, CampaignStatusLog, CampaignTemplate


@admin.register(Campaign)
class CampaignAdmin(admin.ModelAdmin):
    list_display = ["code", "title", "category", "status", "segment", "created_by", "created_at"]
    list_filter = ["status", "category", "created_at"]
    search_fields = ["code", "title"]
    raw_id_fields = ["segment", "created_by", "updated_by", "approved_by"]
    readonly_fields = ["code", "created_at", "updated_at", "submitted_at", "approved_at"]


@admin.register(CampaignStatusLog)
class CampaignStatusLogAdmin(admin.ModelAdmin):
    list_display = ["campaign", "from_status", "to_status", "actor", "created_at"]
    list_filter = ["to_status", "created_at"]
    raw_id_fields = ["campaign", "actor"]


@admin.register(CampaignTemplate)
class CampaignTemplateAdmin(admin.ModelAdmin):
    list_display = ["campaign", "template_id", "language", "is_default"]
    list_filter = ["is_default", "language"]
    raw_id_fields = ["campaign"]
