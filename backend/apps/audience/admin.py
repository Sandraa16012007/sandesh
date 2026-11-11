"""Django admin registration for audience members and CSV imports."""
from django.contrib import admin

from .models import AudienceMember, ImportJob, ImportRowError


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


class ImportRowErrorInline(admin.TabularInline):
    model = ImportRowError
    extra = 0
    can_delete = False
    fields = ("row_number", "field", "error_code", "message")
    readonly_fields = fields
    ordering = ("row_number", "id")


@admin.register(ImportJob)
class ImportJobAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "file_name",
        "status",
        "total_rows",
        "created_count",
        "duplicate_count",
        "error_count",
        "uploaded_by",
        "created_at",
    )
    list_filter = ("status", "created_at")
    search_fields = ("file_name", "uploaded_by__email")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    readonly_fields = (
        "file_name",
        "status",
        "consent_confirmed",
        "consent_source",
        "total_rows",
        "processed_rows",
        "created_count",
        "duplicate_count",
        "error_count",
        "failure_message",
        "uploaded_by",
        "created_at",
        "updated_at",
        "started_at",
        "finished_at",
    )
    inlines = [ImportRowErrorInline]

    def has_add_permission(self, request):
        return False

