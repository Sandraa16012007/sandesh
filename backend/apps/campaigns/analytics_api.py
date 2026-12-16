from datetime import datetime, time, timezone as utc

from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.views import APIView

from apps.accounts.permissions import HasCampaignsView

from .analytics import PROVIDER_MODES, summarize_messages
from .approval import DELIVERY_CHANNELS
from .distribution_models import CampaignOccurrence
from .engagement_api import private_response
from .models import Campaign


class AnalyticsFilters(serializers.Serializer):
    campaign_id = serializers.IntegerField(min_value=1, required=False)
    run_id = serializers.IntegerField(min_value=1, required=False)
    start_date = serializers.DateField(required=False, input_formats=["%Y-%m-%d"])
    end_date = serializers.DateField(required=False, input_formats=["%Y-%m-%d"])
    channel = serializers.ChoiceField(choices=DELIVERY_CHANNELS, required=False)
    sent_language = serializers.RegexField(r"^[a-z]{2,3}(?:-[a-z0-9]{2,4})?\Z", max_length=8, required=False)
    provider_mode = serializers.ChoiceField(choices=PROVIDER_MODES, required=False)

    def validate(self, attrs):
        if attrs.get("start_date") and attrs.get("end_date") and attrs["start_date"] >= attrs["end_date"]:
            raise serializers.ValidationError({"end_date": "Choose an exclusive end date after the start date."})
        return attrs


class CampaignAnalyticsView(APIView):
    permission_classes = [HasCampaignsView]

    @extend_schema(
        summary="Delivery and engagement analytics for a UTC scheduled-run cohort",
        parameters=[AnalyticsFilters], responses={200: dict},
    )
    def get(self, request, pk=None, run_id=None):
        serializer = AnalyticsFilters(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        filters = serializer.validated_data
        for name, path_id in (("campaign_id", pk), ("run_id", run_id)):
            if path_id is not None:
                if name in filters and filters[name] != path_id:
                    raise serializers.ValidationError({name: "Filter must match the requested drilldown."})
                filters[name] = path_id
        runs = CampaignOccurrence.objects.all()
        if campaign_id := filters.get("campaign_id"):
            get_object_or_404(Campaign, pk=campaign_id)
            runs = runs.filter(schedule__campaign_id=campaign_id)
        if selected_run := filters.get("run_id"):
            get_object_or_404(runs.only("pk"), pk=selected_run)
            runs = runs.filter(pk=selected_run)
        if start := filters.get("start_date"):
            runs = runs.filter(scheduled_at__gte=datetime.combine(start, time.min, tzinfo=utc.utc))
        if end := filters.get("end_date"):
            runs = runs.filter(scheduled_at__lt=datetime.combine(end, time.min, tzinfo=utc.utc))
        return private_response({
            "as_of": timezone.now(), "timezone": "UTC", "date_basis": "scheduled_at", "filters": filters,
            **summarize_messages(runs, filters),
        })
