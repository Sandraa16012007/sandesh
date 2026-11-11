"""
Admin registration for apps.organizations.
"""
from django.contrib import admin

from .models import Department, Organization


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("name", "short_name", "primary_language", "is_active", "created_at")
    search_fields = ("name", "short_name")
    list_filter = ("is_active",)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "organization", "parent", "is_active")
    search_fields = ("name", "code")
    list_filter = ("is_active", "organization")
    raw_id_fields = ("organization", "parent")
