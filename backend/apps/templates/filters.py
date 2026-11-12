"""
Filters for the templates module (PRD Day 5).
"""
from __future__ import annotations

import django_filters

from .models import ChannelHint, MessageTemplate, TemplateCategory


class TemplateFilter(django_filters.FilterSet):
    category = django_filters.ChoiceFilter(choices=TemplateCategory.choices)
    language = django_filters.CharFilter(field_name="language__code", lookup_expr="exact")
    channel_hint = django_filters.ChoiceFilter(choices=ChannelHint.choices)
    is_active = django_filters.BooleanFilter()

    class Meta:
        model = MessageTemplate
        fields = ["category", "language", "channel_hint", "is_active"]
