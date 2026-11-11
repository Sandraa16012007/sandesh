"""
Audience API (PRD Sections 10.1 and 10.7).

Mounted at `/api/v1/audience` without a trailing slash. List/retrieve/stats
require `audience.view`; every write action requires `audience.write`; hard
delete additionally requires the Admin role (`audience.delete`).
"""
from __future__ import annotations

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from apps.accounts.permissions import (
    HasAudienceDelete,
    HasAudienceImport,
    HasAudienceView,
    HasAudienceWrite,
    IsAdminRole,
)

from .filters import apply_audience_filters, apply_audience_ordering, audience_stats
from .import_service import (
    build_error_csv,
    build_template_csv,
    enqueue_import_job,
    error_csv_filename,
    template_filename,
    validate_import_file,
)
from .models import AudienceMember, ImportJob, ImportJobStatus
from .serializers import (
    AudienceMemberDetailSerializer,
    AudienceMemberListSerializer,
    AudienceMemberWriteSerializer,
    BulkStatusSerializer,
    ImportJobSerializer,
    ImportRowErrorSerializer,
    ImportUploadSerializer,
)
from .services import (
    bulk_set_audience_status,
    create_audience_member,
    delete_audience_member,
    set_audience_opt_out,
    set_audience_status,
    update_audience_member,
)



class AudiencePagination(PageNumberPagination):
    """Page sizes allowed by PRD 10.1: 10, 20, 50 and 100 (default 20)."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
    allowed_page_sizes = {10, 20, 50, 100}

    def get_page_size(self, request):
        size = super().get_page_size(request)
        if size is None:
            return self.page_size
        return size


class AudienceViewSet(viewsets.GenericViewSet):
    queryset = AudienceMember.objects.with_related()
    permission_classes = [HasAudienceView]

    def get_permissions(self):
        if self.action in {"list", "retrieve", "stats"}:
            return [HasAudienceView()]
        if self.action == "destroy":
            return [HasAudienceDelete(), IsAdminRole()]
        return [HasAudienceWrite()]

    def get_serializer_class(self):
        if self.action in {"list"}:
            return AudienceMemberListSerializer
        if self.action in {"create", "update", "partial_update"}:
            return AudienceMemberWriteSerializer
        if self.action == "bulk_status":
            return BulkStatusSerializer
        return AudienceMemberDetailSerializer

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------
    @extend_schema(summary="List audience members", responses={200: AudienceMemberListSerializer(many=True)})
    def list(self, request):
        queryset = apply_audience_filters(self.get_queryset(), request.query_params)
        queryset = apply_audience_ordering(queryset, request.query_params)

        paginator = AudiencePagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = AudienceMemberListSerializer(
            page, many=True, context={"request": request}
        )
        return paginator.get_paginated_response(serializer.data)

    @extend_schema(summary="Retrieve an audience member", responses={200: AudienceMemberDetailSerializer})
    def retrieve(self, request, pk=None):
        member = get_object_or_404(self.get_queryset(), pk=pk)
        serializer = AudienceMemberDetailSerializer(
            member, context={"request": request}
        )
        return Response(serializer.data)

    @extend_schema(
        summary="Audience summary counts",
        description="Header counts: total, active, inactive, opted-out, no-consent, by language and by state.",
    )
    def stats(self, request):
        queryset = apply_audience_filters(self.get_queryset(), request.query_params)
        return Response(audience_stats(queryset))

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------
    @extend_schema(
        summary="Create an audience member",
        request=AudienceMemberWriteSerializer,
        responses={
            201: AudienceMemberDetailSerializer,
            400: OpenApiResponse(description="Validation or duplicate contact error."),
        },
    )
    def create(self, request):
        serializer = AudienceMemberWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        member = create_audience_member(
            serializer.validated_data, actor=request.user, request=request
        )
        return Response(
            AudienceMemberDetailSerializer(
                member, context={"request": request}
            ).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(
        summary="Update an audience member",
        request=AudienceMemberWriteSerializer,
        responses={200: AudienceMemberDetailSerializer},
    )
    def update(self, request, pk=None):
        return self._update(request, pk, partial=False)

    @extend_schema(
        summary="Partially update an audience member",
        request=AudienceMemberWriteSerializer,
        responses={200: AudienceMemberDetailSerializer},
    )
    def partial_update(self, request, pk=None):
        return self._update(request, pk, partial=True)

    def _update(self, request, pk, *, partial: bool):
        member = get_object_or_404(self.get_queryset(), pk=pk)
        serializer = AudienceMemberWriteSerializer(
            member, data=request.data, partial=partial
        )
        serializer.is_valid(raise_exception=True)
        member = update_audience_member(
            member, serializer.validated_data, actor=request.user, request=request
        )
        return Response(
            AudienceMemberDetailSerializer(
                member, context={"request": request}
            ).data
        )

    @extend_schema(
        summary="Hard delete an audience member (Admin only)",
        responses={204: OpenApiResponse(description="Deleted.")},
    )
    def destroy(self, request, pk=None):
        member = get_object_or_404(self.get_queryset(), pk=pk)
        delete_audience_member(member, actor=request.user, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(summary="Activate an audience member", request=None, responses={200: AudienceMemberDetailSerializer})
    @action(detail=True, methods=["post"], url_path="activate")
    def activate(self, request, pk=None):
        member = get_object_or_404(self.get_queryset(), pk=pk)
        member = set_audience_status(
            member, is_active=True, actor=request.user, request=request
        )
        return Response(
            AudienceMemberDetailSerializer(
                member, context={"request": request}
            ).data
        )

    @extend_schema(summary="Deactivate an audience member", request=None, responses={200: AudienceMemberDetailSerializer})
    @action(detail=True, methods=["post"], url_path="deactivate")
    def deactivate(self, request, pk=None):
        member = get_object_or_404(self.get_queryset(), pk=pk)
        member = set_audience_status(
            member, is_active=False, actor=request.user, request=request
        )
        return Response(
            AudienceMemberDetailSerializer(
                member, context={"request": request}
            ).data
        )

    @extend_schema(
        summary="Mark an audience member as globally opted out",
        request=None,
        responses={200: AudienceMemberDetailSerializer},
    )
    @action(detail=True, methods=["post"], url_path="opt-out")
    def opt_out(self, request, pk=None):
        member = get_object_or_404(self.get_queryset(), pk=pk)
        member = set_audience_opt_out(
            member, is_unsubscribed=True, actor=request.user, request=request
        )
        return Response(
            AudienceMemberDetailSerializer(
                member, context={"request": request}
            ).data
        )

    @extend_schema(
        summary="Bulk activate/deactivate audience members",
        request=BulkStatusSerializer,
        responses={200: OpenApiResponse(description="{updated} count.")},
    )
    @action(detail=False, methods=["post"], url_path="bulk-status")
    def bulk_status(self, request):
        serializer = BulkStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = bulk_set_audience_status(
            serializer.validated_data["ids"],
            is_active=serializer.validated_data["is_active"],
            actor=request.user,
            request=request,
        )
        return Response({"updated": updated})


class AudienceImportViewSet(viewsets.GenericViewSet):
    """
    CSV template, upload, history, progress, row errors and error report.

    Uploads and error reports need ``audience.import``. History and job status
    use ``audience.view`` because the PRD exposes import history to every role
    that can read the audience. Row errors intentionally omit raw contact data
    and the error CSV is import-only, keeping Communication Team reads masked.
    """

    queryset = ImportJob.objects.select_related("uploaded_by")
    # Import endpoints do not use the global search/ordering backends.
    filter_backends: list = []

    PAGE_PARAMETERS = [
        OpenApiParameter("page", OpenApiTypes.INT, description="Page number."),
        OpenApiParameter(
            "page_size",
            OpenApiTypes.INT,
            enum=[10, 20, 50, 100],
            description="Page size (default 20).",
        ),
    ]

    def get_permissions(self):
        if self.action in {"create", "template", "errors", "errors_csv"}:
            return [HasAudienceImport()]
        return [HasAudienceView()]

    def get_serializer_class(self):
        if self.action == "create":
            return ImportUploadSerializer
        if self.action == "errors":
            return ImportRowErrorSerializer
        return ImportJobSerializer

    @extend_schema(
        summary="Download the audience CSV template",
        description=(
            "Returns a header-only UTF-8 CSV with the complete Appendix B column "
            "list: full_name, email, phone, date_of_birth, gender, occupation, "
            "preferred_language, state, district, city, department_code, "
            "designation, organization_name, consent_given, consent_email, "
            "consent_sms, consent_whatsapp, consent_push."
        ),
        responses={(200, "text/csv"): OpenApiTypes.BINARY},
    )
    def template(self, request):
        response = HttpResponse(
            build_template_csv().encode("utf-8"),
            content_type="text/csv; charset=utf-8",
        )
        response["Content-Disposition"] = (
            f'attachment; filename="{template_filename()}"'
        )
        return response

    @extend_schema(
        summary="Upload a CSV and queue an import",
        request=ImportUploadSerializer,
        responses={
            202: ImportJobSerializer,
            400: OpenApiResponse(
                description="invalid_file or consent/field validation error."
            ),
        },
    )
    def create(self, request):
        serializer = ImportUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        uploaded = serializer.validated_data["file"]
        text, row_count = validate_import_file(uploaded)

        job = ImportJob.objects.create(
            file_name=str(uploaded.name)[:255],
            file_content=text,
            total_rows=row_count,
            consent_confirmed=serializer.validated_data["consent_confirmed"],
            consent_source=serializer.validated_data["consent_source"].strip(),
            uploaded_by=request.user,
        )
        enqueue_import_job(job)
        job.refresh_from_db()

        return Response(
            {"job": ImportJobSerializer(job).data},
            status=status.HTTP_202_ACCEPTED,
        )

    @extend_schema(
        summary="List import history",
        description="Newest first. Optional status filter. Paginated (default 20).",
        parameters=[
            OpenApiParameter(
                "status",
                OpenApiTypes.STR,
                enum=list(ImportJobStatus.values),
                description="Filter by job status.",
            ),
            *PAGE_PARAMETERS,
        ],
        responses={200: ImportJobSerializer(many=True)},
    )
    def list(self, request):
        queryset = self.get_queryset()
        status_filter = (request.query_params.get("status") or "").strip().upper()
        if status_filter:
            if status_filter not in ImportJobStatus.values:
                return Response(
                    {
                        "error": {
                            "code": "validation_error",
                            "message": "One or more fields are invalid.",
                            "details": {"status": ["Unknown import status."]},
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(status=status_filter)

        paginator = AudiencePagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = ImportJobSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    @extend_schema(
        summary="Retrieve import status, progress and counts",
        responses={200: ImportJobSerializer},
    )
    def retrieve(self, request, pk=None):
        job = get_object_or_404(self.get_queryset(), pk=pk)
        return Response(ImportJobSerializer(job).data)

    @extend_schema(
        summary="List row-level errors for an import",
        description=(
            "Paginated. Includes duplicate reports for visibility, but duplicates "
            "are counted separately from invalid rows in the job counters."
        ),
        parameters=PAGE_PARAMETERS,
        responses={200: ImportRowErrorSerializer(many=True)},
    )
    def errors(self, request, pk=None):
        job = get_object_or_404(self.get_queryset(), pk=pk)
        paginator = AudiencePagination()
        page = paginator.paginate_queryset(
            job.row_errors.all().order_by("row_number", "id"), request
        )
        serializer = ImportRowErrorSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    @extend_schema(
        summary="Download the import error CSV",
        description=(
            "UTF-8 (BOM) CSV with row_number, field, error_code, message and the "
            "original row values. Cells beginning with =, +, - or @ are escaped "
            "against spreadsheet formula injection."
        ),
        responses={(200, "text/csv"): OpenApiTypes.BINARY},
    )
    def errors_csv(self, request, pk=None):
        job = get_object_or_404(self.get_queryset(), pk=pk)
        response = HttpResponse(
            build_error_csv(job), content_type="text/csv; charset=utf-8"
        )
        response["Content-Disposition"] = (
            f'attachment; filename="{error_csv_filename(job)}"'
        )
        return response

