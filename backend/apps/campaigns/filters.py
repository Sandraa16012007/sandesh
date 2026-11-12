"""
Campaign list filters (PRD Section 10.10: GET /campaigns).

Filters: status, category, created_by, start_from, start_to, search.
"""
import django_filters

from .models import Campaign


class CampaignFilter(django_filters.FilterSet):
    status = django_filters.CharFilter(field_name="status", lookup_expr="iexact")
    category = django_filters.CharFilter(field_name="category", lookup_expr="iexact")
    created_by = django_filters.NumberFilter(field_name="created_by")
    start_from = django_filters.IsoDateTimeFilter(
        field_name="start_at", lookup_expr="gte"
    )
    start_to = django_filters.IsoDateTimeFilter(
        field_name="start_at", lookup_expr="lte"
    )
    end_from = django_filters.IsoDateTimeFilter(
        field_name="end_at", lookup_expr="gte"
    )
    end_to = django_filters.IsoDateTimeFilter(
        field_name="end_at", lookup_expr="lte"
    )

    class Meta:
        model = Campaign
        fields = ["status", "category", "created_by", "start_from", "start_to"]
