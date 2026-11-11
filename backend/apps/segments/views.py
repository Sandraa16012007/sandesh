"""
Segment API (PRD Sections 9.7 and 10.8).

Mounted at `/api/v1/segments` without a trailing slash. Read actions require
`segments.view`; write actions require `segments.write`. Communication Team
responses are masked (contact data) via the serializers' mixin.
"""
from __future__ import annotations

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from apps.accounts.permissions import HasSegmentsView, HasSegmentsWrite

from .models import Segment
from .serializers import (
    SegmentDetailSerializer,
    SegmentListSerializer,
    SegmentPreviewResponseSerializer,
    SegmentPreviewSerializer,
    SegmentWriteSerializer,
)
from .services import (
    archive_segment,
    create_segment,
    delete_segment,
    duplicate_segment,
    recompute_segment_count,
    restore_segment,
    segment_members_queryset,
    segment_preview,
    update_segment,
)


class SegmentPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class SegmentViewSet(viewsets.GenericViewSet):
    queryset = Segment.objects.all()
    pagination_class = SegmentPagination

    def get_permissions(self):
        if self.action in {"list", "retrieve", "preview", "members", "recount"}:
            return [HasSegmentsView()]
        return [HasSegmentsWrite()]

    def get_serializer_class(self):
        if self.action == "list":
            return SegmentListSerializer
        if self.action in {"create", "update", "partial_update"}:
            return SegmentWriteSerializer
        if self.action == "preview":
            return SegmentPreviewSerializer
        return SegmentDetailSerializer

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------
    @extend_schema(
        summary="List segments",
        description="Filters: `is_active`, `search`. Paginated.",
        responses={200: SegmentListSerializer(many=True)},
    )
    def list(self, request):
        queryset = self.get_queryset()
        # Default to active (non-archived) segments; archived segments are
        # listed explicitly with ?is_active=false.
        is_active = request.query_params.get("is_active")
        if is_active is None:
            queryset = queryset.filter(is_active=True)
        else:
            queryset = queryset.filter(is_active=is_active.lower() == "true")
        search = (request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(name__icontains=search)
        queryset = queryset.order_by("-created_at", "-id")

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        serializer = SegmentListSerializer(
            page, many=True, context={"request": request}
        )
        return paginator.get_paginated_response(serializer.data)

    @extend_schema(
        summary="Retrieve a segment",
        description="Detail with a human-readable `rules_summary`.",
        responses={200: SegmentDetailSerializer},
    )
    def retrieve(self, request, pk=None):
        segment = get_object_or_404(self.get_queryset(), pk=pk)
        serializer = SegmentDetailSerializer(
            segment, context={"request": request}
        )
        return Response(serializer.data)

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------
    @extend_schema(
        summary="Create a segment",
        description="`{name, description, rules}`; response includes fresh `last_count`.",
        request=SegmentWriteSerializer,
        responses={
            201: SegmentDetailSerializer,
            400: OpenApiResponse(description="Validation error (invalid rules or duplicate name)."),
        },
    )
    def create(self, request):
        serializer = SegmentWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        segment = create_segment(
            serializer.validated_data, actor=request.user, request=request
        )
        return Response(
            SegmentDetailSerializer(segment, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(
        summary="Update a segment",
        request=SegmentWriteSerializer,
        responses={200: SegmentDetailSerializer},
    )
    def update(self, request, pk=None):
        return self._update(request, pk, partial=False)

    @extend_schema(
        summary="Partially update a segment",
        request=SegmentWriteSerializer,
        responses={200: SegmentDetailSerializer},
    )
    def partial_update(self, request, pk=None):
        return self._update(request, pk, partial=True)

    def _update(self, request, pk, *, partial: bool):
        segment = get_object_or_404(self.get_queryset(), pk=pk)
        serializer = SegmentWriteSerializer(
            segment, data=request.data, partial=partial
        )
        serializer.is_valid(raise_exception=True)
        segment = update_segment(
            segment, serializer.validated_data, actor=request.user, request=request
        )
        return Response(
            SegmentDetailSerializer(segment, context={"request": request}).data
        )

    @extend_schema(
        summary="Delete a segment",
        description="409 `in_use` if any campaign references the segment.",
        responses={204: OpenApiResponse(description="Deleted.")},
    )
    def destroy(self, request, pk=None):
        segment = get_object_or_404(self.get_queryset(), pk=pk)
        delete_segment(segment, actor=request.user, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)

    # ------------------------------------------------------------------
    # Custom actions
    # ------------------------------------------------------------------
    @extend_schema(
        summary="Preview rules without saving",
        description="`{rules}` → count and breakdowns; does not save.",
        request=SegmentPreviewSerializer,
        responses={200: SegmentPreviewResponseSerializer},
    )
    @action(detail=False, methods=["post"], url_path="preview")
    def preview(self, request):
        serializer = SegmentPreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = segment_preview(serializer.validated_data["rules"])
        return Response(SegmentPreviewResponseSerializer(result).data)

    @extend_schema(
        summary="Duplicate a segment",
        description='Creates "Copy of <name>" with the same rules.',
        responses={201: SegmentDetailSerializer},
    )
    @action(detail=True, methods=["post"], url_path="duplicate")
    def duplicate(self, request, pk=None):
        segment = get_object_or_404(self.get_queryset(), pk=pk)
        new_segment = duplicate_segment(segment, actor=request.user, request=request)
        return Response(
            SegmentDetailSerializer(new_segment, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(
        summary="Recount a segment",
        description="Recompute and cache `last_count`.",
        responses={200: SegmentDetailSerializer},
    )
    @action(detail=True, methods=["post"], url_path="recount")
    def recount(self, request, pk=None):
        segment = get_object_or_404(self.get_queryset(), pk=pk)
        segment = recompute_segment_count(segment)
        segment.refresh_from_db()
        return Response(
            SegmentDetailSerializer(segment, context={"request": request}).data
        )

    @extend_schema(
        summary="List members matching a segment",
        description="Paginated sample of matching members (contact masking applies).",
        responses={200: SegmentListSerializer(many=True)},
    )
    @action(detail=True, methods=["get"], url_path="members")
    def members(self, request, pk=None):
        segment = get_object_or_404(self.get_queryset(), pk=pk)
        queryset = segment_members_queryset(segment.rules)
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)

        from apps.audience.serializers import AudienceMemberListSerializer

        serializer = AudienceMemberListSerializer(
            page, many=True, context={"request": request}
        )
        return paginator.get_paginated_response(serializer.data)

    # Archive/restore are exposed as PATCH to /{id} with is_active via the
    # write serializer, so no separate action is required.
