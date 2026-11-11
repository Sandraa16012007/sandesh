"""Django admin registration for audience members."""
from django.contrib import admin

from .models import AudienceMember


@admin.register(AudienceMember)
class AudienceMemberAdmin(admin.ModelAdmin):
    list_display = (
        "full_name",
        "email",
        "phone",
        "state",
        "preferred_language",
        "is_active",
        "is_unsubscribed",
        "consent_given",
        "created_at",
    )
    list_filter = (
        "is_active",
        "is_unsubscribed",
        "consent_given",
        "gender",
        "state",
        "preferred_language",
        "source",
    )
    search_fields = ("full_name", "email", "phone", "city")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    readonly_fields = ("created_at", "updated_at")
