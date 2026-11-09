"""
Admin registration for custom User model.
"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """
    Custom admin configuration for SANDESH User model.
    """

    ordering = ["email"]
    list_display = [
        "email",
        "full_name",
        "role",
        "status",
        "is_staff",
        "is_superuser",
        "created_at",
    ]
    list_filter = ["role", "status", "is_staff", "is_superuser"]
    search_fields = ["email", "full_name", "phone", "designation"]
    readonly_fields = ["created_at", "updated_at", "last_login", "approved_at"]

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            _("Personal info"),
            {"fields": ("full_name", "phone", "designation")},
        ),
        (
            _("Role & Status"),
            {"fields": ("role", "status", "deactivation_reason")},
        ),
        (
            _("Security & Lockout"),
            {"fields": ("failed_login_count", "locked_until")},
        ),
        (
            _("Approvals"),
            {"fields": ("invited_by", "approved_by", "approved_at")},
        ),
        (
            _("Permissions"),
            {
                "fields": (
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        (
            _("Important dates"),
            {"fields": ("last_login", "created_at", "updated_at")},
        ),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "full_name",
                    "role",
                    "status",
                    "password1",
                    "password2",
                ),
            },
        ),
    )

