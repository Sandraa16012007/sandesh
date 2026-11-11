"""
Admin registration for apps.masters.
"""
from django.contrib import admin

from .models import District, Language, Occupation, State


@admin.register(Language)
class LanguageAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "native_name", "script", "is_rtl", "is_active", "sort_order")
    search_fields = ("code", "name", "native_name")
    list_filter = ("is_active", "is_rtl")


@admin.register(State)
class StateAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "type")
    search_fields = ("code", "name")
    list_filter = ("type",)


@admin.register(District)
class DistrictAdmin(admin.ModelAdmin):
    list_display = ("name", "state", "lgd_code")
    search_fields = ("name", "lgd_code")
    list_filter = ("state",)
    raw_id_fields = ("state",)


@admin.register(Occupation)
class OccupationAdmin(admin.ModelAdmin):
    list_display = ("name", "sort_order", "is_active")
    search_fields = ("name",)
    list_filter = ("is_active",)
