"""
Django admin for AuditLog — read-only, no add/change/delete.
"""
from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["id", "action", "actor_email", "entity_type", "entity_id", "ip_address", "created_at"]
    list_filter = ["action", "entity_type", "created_at"]
    search_fields = ["actor_email", "action", "entity_type", "entity_id"]
    readonly_fields = [f.name for f in AuditLog._meta.get_fields() if hasattr(f, "name")]
    ordering = ["-created_at"]
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

