"""
Audit log views for SANDESH.
Implements GET /api/v1/audit-logs per PRD Section 10.4.
Enforces permission 'audit.view'.
"""
from drf_spectacular.utils import extend_schema, OpenApiParameter
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasAuditView
from .models import AuditLog
from .serializers import AuditLogSerializer


class StandardAuditPagination(PageNumberPagination):
    """Server-side pagination per PRD 10.1."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class AuditLogListView(APIView):
    """
    GET /api/v1/audit-logs
    Lists audit log records with pagination and filtering.
    Restricted to users with 'audit.view' permission (Administrators).
    """

    permission_classes = [HasAuditView]

    @extend_schema(
        summary="List audit logs",
        description="List audit log entries with filters for actor, action, entity type, and timestamp range.",
        parameters=[
            OpenApiParameter("actor", str, description="Filter by actor ID or actor email substring"),
            OpenApiParameter("action", str, description="Filter by action code, e.g. auth.login, user.deactivate"),
            OpenApiParameter("entity_type", str, description="Filter by entity type, e.g. user"),
            OpenApiParameter("created_from", str, description="ISO-8601 timestamp for start date range"),
            OpenApiParameter("created_to", str, description="ISO-8601 timestamp for end date range"),
        ],
        responses={200: AuditLogSerializer(many=True)},
    )
    def get(self, request):
        queryset = AuditLog.objects.select_related("actor").order_by("-created_at")

        actor_query = request.query_params.get("actor")
        if actor_query:
            actor_query = actor_query.strip()
            if actor_query.isdigit():
                queryset = queryset.filter(actor_id=int(actor_query))
            else:
                queryset = queryset.filter(actor_email__icontains=actor_query)

        action_query = request.query_params.get("action")
        if action_query:
            queryset = queryset.filter(action=action_query.strip())

        entity_type_query = request.query_params.get("entity_type")
        if entity_type_query:
            queryset = queryset.filter(entity_type=entity_type_query.strip())

        created_from = request.query_params.get("created_from")
        if created_from:
            queryset = queryset.filter(created_at__gte=created_from)

        created_to = request.query_params.get("created_to")
        if created_to:
            queryset = queryset.filter(created_at__lte=created_to)

        paginator = StandardAuditPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = AuditLogSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

