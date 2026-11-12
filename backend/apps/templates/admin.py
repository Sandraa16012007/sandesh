"""
Admin configuration for the templates module (PRD Day 5).
"""
from django.contrib import admin

from .models import MessageTemplate


@admin.register(MessageTemplate)
class MessageTemplateAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "category", "language", "channel_hint", "is_active", "created_at"]
    list_filter = ["category", "language", "channel_hint", "is_active"]
    search_fields = ["name", "subject", "content"]
    ordering = ["-created_at"]

