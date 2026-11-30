"""
Views for the templates module (PRD Day 5).

Mounted at ``api/v1/templates`` without a trailing slash.
"""
from __future__ import annotations

from django.db import IntegrityError
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from apps.accounts.permissions import HasTemplatesManage, HasTemplatesView, HasTemplatesWrite
from apps.audit_logs.constants import AuditAction
from apps.audit_logs.services import record_audit_event

from .filters import TemplateFilter
from .models import MessageTemplate
from .serializers import (
    MessageTemplateDetailSerializer,
    MessageTemplateListSerializer,
    MessageTemplateWriteSerializer,
    PreviewSerializer,
)
from .services import build_preview_values, render_template

ENTITY_TYPE = "template"


class TemplatePagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class TemplateViewSet(viewsets.GenericViewSet):
    queryset = MessageTemplate.objects.select_related("language", "created_by", "updated_by")
    pagination_class = TemplatePagination
    filterset_class = TemplateFilter

    def get_permissions(self):
        if self.action in {"list", "retrieve", "preview"}:
            return [HasTemplatesView()]
        if self.action in {"create", "update", "partial_update", "duplicate"}:
            return [HasTemplatesWrite()]
        if self.action in {"destroy", "activate", "deactivate"}:
            return [HasTemplatesManage()]
        return [HasTemplatesView()]

    def get_serializer_class(self):
        if self.action == "list":
            return MessageTemplateListSerializer
        if self.action in {"create", "update", "partial_update"}:
            return MessageTemplateWriteSerializer
        if self.action == "preview":
            return PreviewSerializer
        return MessageTemplateDetailSerializer

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------
    def list(self, request):
        queryset = self.filter_queryset(self.get_queryset())
        search = (request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(name__icontains=search)
        queryset = queryset.order_by("-created_at", "-id")

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        serializer = MessageTemplateListSerializer(page, many=True, context={"request": request})
        return paginator.get_paginated_response(serializer.data)

    def retrieve(self, request, pk=None):
        template = self.get_object()
        serializer = MessageTemplateDetailSerializer(template, context={"request": request})
        return Response(serializer.data)

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------
    def create(self, request):
        serializer = MessageTemplateWriteSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        from apps.masters.models import Language

        language = Language.objects.get(code=data["language"])
        template = MessageTemplate(
            name=data["name"],
            category=data["category"],
            language=language,
            channel_hint=data.get("channel_hint", "ANY"),
            subject=data.get("subject", ""),
            content=data["content"],
            is_active=data.get("is_active", True),
            created_by=request.user,
            updated_by=request.user,
        )
        try:
            template.full_clean()
            template.save()
        except IntegrityError:
            return Response(
                {"error": {"code": "conflict", "message": "A template with this name and language already exists."}},
                status=status.HTTP_409_CONFLICT,
            )

        record_audit_event(
            action=AuditAction.TEMPLATE_CREATE,
            actor=request.user,
            entity_type=ENTITY_TYPE,
            entity_id=str(template.pk),
            changes={"name": template.name, "language": template.language_id, "category": template.category},
            request=request,
        )
        return Response(
            MessageTemplateDetailSerializer(template, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, pk=None, partial=False):
        template = self.get_object()
        serializer = MessageTemplateWriteSerializer(data=request.data, partial=partial, context={"request": request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        from apps.masters.models import Language

        if "name" in data:
            template.name = data["name"]
        if "category" in data:
            template.category = data["category"]
        if "language" in data:
            template.language = Language.objects.get(code=data["language"])
        if "channel_hint" in data:
            template.channel_hint = data["channel_hint"]
        if "subject" in data:
            template.subject = data["subject"]
        if "content" in data:
            template.content = data["content"]
        if "is_active" in data:
            template.is_active = data["is_active"]
        template.updated_by = request.user

        try:
            template.full_clean()
            template.save()
        except IntegrityError:
            return Response(
                {"error": {"code": "conflict", "message": "A template with this name and language already exists."}},
                status=status.HTTP_409_CONFLICT,
            )

        record_audit_event(
            action=AuditAction.TEMPLATE_UPDATE,
            actor=request.user,
            entity_type=ENTITY_TYPE,
            entity_id=str(template.pk),
            changes={"fields": sorted(data)},
            request=request,
        )
        return Response(MessageTemplateDetailSerializer(template, context={"request": request}).data)

    def partial_update(self, request, pk=None):
        return self.update(request, pk=pk, partial=True)

    def destroy(self, request, pk=None):
        template = self.get_object()
        # Check if any CampaignTemplate links to this template
        from apps.campaigns.models import CampaignTemplate

        if CampaignTemplate.objects.filter(template_id=template.pk).exists():
            return Response(
                {"error": {"code": "conflict", "message": "Cannot delete a template that is linked to campaigns."}},
                status=status.HTTP_409_CONFLICT,
            )
        record_audit_event(
            action=AuditAction.TEMPLATE_DELETE,
            actor=request.user,
            entity_type=ENTITY_TYPE,
            entity_id=str(template.pk),
            changes={"name": template.name},
            request=request,
        )
        template.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    # ------------------------------------------------------------------
    # Custom actions
    # ------------------------------------------------------------------
    @action(detail=True, methods=["post"], url_path="duplicate")
    def duplicate(self, request, pk=None):
        original = self.get_object()
        base_name = f"{original.name} (Copy)"
        if len(base_name) > 200:
            base_name = base_name[:200]

        # Find a unique name
        name = base_name
        counter = 2
        while MessageTemplate.objects.filter(name=name, language=original.language).exists():
            suffix = f" (Copy {counter})"
            max_base = 200 - len(suffix)
            name = original.name[:max_base] + suffix
            counter += 1

        copy = MessageTemplate.objects.create(
            name=name,
            category=original.category,
            language=original.language,
            channel_hint=original.channel_hint,
            subject=original.subject,
            content=original.content,
            is_active=False,  # copies start inactive
            requires_content_review=original.requires_content_review,
            created_by=request.user,
            updated_by=request.user,
        )
        record_audit_event(
            action=AuditAction.TEMPLATE_DUPLICATE,
            actor=request.user,
            entity_type=ENTITY_TYPE,
            entity_id=str(copy.pk),
            changes={"original_id": original.pk, "name": copy.name},
            request=request,
        )
        return Response(
            MessageTemplateDetailSerializer(copy, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], url_path="activate")
    def activate(self, request, pk=None):
        template = self.get_object()
        template.is_active = True
        template.updated_by = request.user
        template.save(update_fields=["is_active", "updated_by", "updated_at"])
        record_audit_event(
            action=AuditAction.TEMPLATE_ACTIVATE,
            actor=request.user,
            entity_type=ENTITY_TYPE,
            entity_id=str(template.pk),
            changes={"is_active": True},
            request=request,
        )
        return Response(MessageTemplateDetailSerializer(template, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="deactivate")
    def deactivate(self, request, pk=None):
        template = self.get_object()
        template.is_active = False
        template.updated_by = request.user
        template.save(update_fields=["is_active", "updated_by", "updated_at"])
        record_audit_event(
            action=AuditAction.TEMPLATE_DEACTIVATE,
            actor=request.user,
            entity_type=ENTITY_TYPE,
            entity_id=str(template.pk),
            changes={"is_active": False},
            request=request,
        )
        return Response(MessageTemplateDetailSerializer(template, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="preview")
    def preview(self, request, pk=None):
        template = self.get_object()
        serializer = PreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        recipient_id = data.get("recipient_id")
        campaign_id = data.get("campaign_id")
        # Allow live subject/content override for unsaved template preview
        subject_override = data.get("subject")
        content_override = data.get("content")

        subject_text = subject_override if subject_override is not None else template.subject
        content_text = content_override if content_override is not None else template.content

        recipient = None
        campaign = None

        if recipient_id:
            from apps.audience.models import AudienceMember

            try:
                recipient = AudienceMember.objects.get(pk=recipient_id)
            except AudienceMember.DoesNotExist:
                pass

        if campaign_id:
            from apps.campaigns.models import Campaign

            try:
                campaign = Campaign.objects.get(pk=campaign_id)
            except Campaign.DoesNotExist:
                pass

        values = build_preview_values(recipient=recipient, campaign=campaign)
        # Don't expose email unless recipient explicitly selected
        if not recipient_id:
            values.pop("email", None)

        rendered_subject, missing_subject = render_template(subject_text, values)
        rendered_content, missing_content = render_template(content_text, values)

        missing = list(set(missing_subject + missing_content))

        return Response({
            "template_id": template.pk,
            "language": template.language_id,
            "channel_hint": template.channel_hint,
            "subject": rendered_subject,
            "content": rendered_content,
            "missing_values": missing,
            "is_snapshot": False,
        })
