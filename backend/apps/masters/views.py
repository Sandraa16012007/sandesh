"""
Read-only API views for master data: languages, states, districts, occupations.

PRD Sections 9.4 and 10.2. Master data is read-only in Milestone 1 and edited
through Django Admin.
"""
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from .models import District, Language, Occupation, State
from .serializers import DistrictSerializer, LanguageSerializer, OccupationSerializer, StateSerializer


class LanguageListView(generics.ListAPIView):
    """GET /api/v1/meta/languages - active languages."""

    serializer_class = LanguageSerializer
    permission_classes = [IsAuthenticated]
    queryset = Language.objects.filter(is_active=True).order_by("sort_order", "name")
    pagination_class = None  # return the full list for selectors


class StateListView(generics.ListAPIView):
    """GET /api/v1/meta/states - all states and UTs."""

    serializer_class = StateSerializer
    permission_classes = [IsAuthenticated]
    queryset = State.objects.all().order_by("name")
    pagination_class = None


class DistrictListView(generics.ListAPIView):
    """
    GET /api/v1/meta/districts[?state=<id|code>]

    Returns the districts of one state for the dependent State -> District
    selector. An unknown state yields an empty list rather than an error so the
    selector never breaks while a user is typing.
    """

    serializer_class = DistrictSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        qs = District.objects.select_related("state").order_by("state__name", "name")
        state_value = (self.request.query_params.get("state") or "").strip()
        if not state_value:
            return qs

        if state_value.isdigit():
            return qs.filter(state_id=int(state_value))

        state = State.objects.filter(code__iexact=state_value).first()
        if not state:
            return qs.none()
        return qs.filter(state=state)


class OccupationListView(generics.ListAPIView):
    """GET /api/v1/meta/occupations - active occupations."""

    serializer_class = OccupationSerializer
    permission_classes = [IsAuthenticated]
    queryset = Occupation.objects.filter(is_active=True).order_by("sort_order", "name")
    pagination_class = None
