"""
Campaign API (PRD Sections 8.4, 8.5, 9.8, 10.10).

Mounted at ``api/v1/campaigns`` without a trailing slash. Read actions require
``campaigns.view``; write actions require ``campaigns.create`` or
``campaigns.manage`` depending on the action and object ownership.

Every successful status transition writes a CampaignStatusLog and an audit log
entry (see apps.campaigns.services).
"""
from __future__ import annotations

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from apps.accounts.permissions import (
    HasCampaignsCreate,
    HasCampaignsManage,
    HasCampaignsView,
    HasSegmentsView,
    IsAdminRole,
)
from apps.audit_logs.constants import AuditAction
from apps.audit_logs.models import AuditLog
from apps.audit_logs.services import record_audit_event
from .filters import CampaignFilter
from .generation import DraftStorageUnavailable, get_generated_content, is_missing_draft_storage, save_generated_content
from .models import COPY_EDITABLE_STATUSES, Campaign, GenerationRequest
from .permissions import CanApproveCampaign, CanDeleteCampaign, CanManageCampaign, CanSubmitCampaign
from .personalization import save_personalizations
from .personalization_serializers import (
    CampaignPersonalizationBatchSerializer,
    CampaignPersonalizationRequestSerializer,
    PersonalizedContentSerializer,
)
from .quality import (
    check_quality, current_policy, decide_review, link_reviewed_template, matching_reviewed_templates, read_reviews,
    review_candidate, review_is_current, submit_review,
)
from .quality_serializers import (
    ContentReviewSerializer,
    MatchingReviewedTemplateSerializer,
    RequestChangesSerializer,
    ReviewAuditEventSerializer,
    ReviewCandidateSerializer,
    ReviewCommentSerializer,
    ReviewedTemplateFilterSerializer,
    ReviewedTemplateInputSerializer,
    ReviewedTemplateLinkSerializer,
)
from .serializers import (
    CampaignApprovalInput,
    CampaignDetailSerializer,
    CampaignGenerateRequestSerializer,
    CampaignGenerationOptionsSerializer,
    CampaignListSerializer,
    CampaignStatusLogSerializer,
    CampaignWriteSerializer,
    DraftRevisionSerializer,
    GeneratedContentSerializer,
)
from .services import (
    approve_campaign,
    cancel_campaign,
    create_campaign,
    delete_campaign,
    link_template,
    reject_campaign,
    revert_campaign,
    set_default_template,
    submit_for_approval,
    unlink_template,
    update_campaign,
    Conflict,
)
from .rendering import organization_render_values, render_copy
from .template_variants import draft_copies, frozen_copies
from .tone import analyze_copy, get_review_content, save_optimization
from .tone_serializers import ContentAnalysisSerializer, OptimizationRequestSerializer, OptimizedContentSerializer
from .translation_serializers import (
    CampaignTranslationRequestSerializer,
    CampaignTranslationSerializer,
    TranslationJobSerializer,
    TranslationJobStatusSerializer,
    TranslationRevisionSerializer,
    TranslationReviewSerializer,
)
from .translation_jobs import ACTIVE, enqueue_translation
from .translations import resolve_translation_profile, review_translation, revise_translation, source_state

IDEMPOTENCY_HEADER = OpenApiParameter(
    "Idempotency-Key", str, OpenApiParameter.HEADER,
    description="Optional replay key scoped to the authenticated user and campaign (1–128 ASCII characters without spaces).",
)
REVIEW_CONFLICT = OpenApiResponse(description="Campaign is locked, the report is stale or blocked, or the review state disallows this action.")


class CampaignPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class CampaignViewSet(viewsets.GenericViewSet):
    queryset = Campaign.objects.all().select_related("segment", "created_by")
    pagination_class = CampaignPagination
    filterset_class = CampaignFilter

    def handle_exception(self, exc):
        if is_missing_draft_storage(exc):
            exc = DraftStorageUnavailable()
        return super().handle_exception(exc)

    def get_permissions(self):
        if self.action in {"list", "retrieve", "history", "templates", "preview"}:
            return [HasCampaignsView()]
        if self.action in {"submit"}:
            return [HasCampaignsCreate(), CanSubmitCampaign()]
        if self.action in {
            "approve",
            "reject",
            "revert_to_draft",
            "cancel",
        }:
            return [IsAdminRole()]
        if self.action in {
            "review_draft_translation",
            "approve_content_review",
            "reject_content_review",
        }:
            return [HasCampaignsManage(), CanApproveCampaign()]
        if self.action in {
            "link_template",
            "set_default_template",
            "unlink_template",
            "link_content_review_template",
            "list_matching_reviewed_templates",
        }:
            return [CanManageCampaign()]
        if self.action in {"create"}:
            return [HasCampaignsCreate()]
        if self.action == "personalize_generated_content":
            return [CanManageCampaign(), HasSegmentsView()]
        if self.action in {
            "generate", "revise_generated_content", "regenerate", "translate_generated_content", "revise_draft_translation",
            "optimize_generated_content",
            "check_generated_content_quality", "submit_content_review",
        }:
            return [CanManageCampaign()]
        if self.action == "destroy":
            return [CanDeleteCampaign()]
        if self.action == "edit_campaign_copy":
            return [CanManageCampaign()]
        if self.action in {"update", "partial_update"}:
            return [HasCampaignsCreate(), CanManageCampaign()]
        return [HasCampaignsView()]

    def get_serializer_class(self):
        if self.action == "list":
            return CampaignListSerializer
        if self.action in {"create", "update", "partial_update"}:
            return CampaignWriteSerializer
        if self.action == "history":
            return CampaignStatusLogSerializer
        return CampaignDetailSerializer

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------
    @extend_schema(
        summary="List campaigns",
        description="Filters: `status`, `category`, `created_by`, `start_from`, `start_to`, `search`. Paginated.",
        responses={200: CampaignListSerializer(many=True)},
    )
    def list(self, request):
        queryset = self.filter_queryset(self.get_queryset())
        search = (request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) | Q(code__icontains=search)
            )
        queryset = queryset.order_by("-created_at", "-id")

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        serializer = CampaignListSerializer(
            page, many=True, context={"request": request}
        )
        return paginator.get_paginated_response(serializer.data)

    @extend_schema(
        summary="Retrieve a campaign",
        description="Detail with segment summary, linked templates and status timeline.",
        responses={200: CampaignDetailSerializer},
    )
    def retrieve(self, request, pk=None):
        campaign = self.get_object()
        serializer = CampaignDetailSerializer(
            campaign, context={"request": request}
        )
        return Response(serializer.data)

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------
    @extend_schema(
        summary="Create a campaign as DRAFT",
        description="Creates a draft campaign with an auto-generated `CMP-YYYY-NNNNN` code.",
        request=CampaignWriteSerializer,
        responses={201: CampaignDetailSerializer},
    )
    def create(self, request):
        serializer = CampaignWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        campaign = create_campaign(
            serializer.validated_data, actor=request.user, request=request
        )
        return Response(
            CampaignDetailSerializer(campaign, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, pk=None):
        return self._update(request, pk, partial=False)

    def partial_update(self, request, pk=None):
        return self._update(request, pk, partial=True)

    def _update(self, request, pk, *, partial: bool):
        campaign = self.get_object()
        serializer = CampaignWriteSerializer(
            campaign, data=request.data, partial=partial
        )
        serializer.is_valid(raise_exception=True)
        campaign = update_campaign(
            campaign, serializer.validated_data, actor=request.user, request=request
        )
        return Response(
            CampaignDetailSerializer(campaign, context={"request": request}).data
        )

    @extend_schema(
        summary="Delete a campaign",
        description="Managers may delete after scheduled work is cancelled and active sends finish. Creators may delete their own drafts.",
        responses={204: OpenApiResponse(description="Deleted.")},
    )
    def destroy(self, request, pk=None):
        campaign = self.get_object()
        delete_campaign(campaign, actor=request.user, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)

    # ------------------------------------------------------------------
    # Status machine actions
    # ------------------------------------------------------------------
    @extend_schema(
        summary="Submit for approval",
        description="DRAFT -> PENDING_APPROVAL. Requires title, category, objectives, active segment, dates, future start, and >=1 linked template.",
        responses={200: CampaignDetailSerializer, 409: OpenApiResponse(description="invalid_transition")},
    )
    @action(detail=True, methods=["post"], url_path="submit")
    def submit(self, request, pk=None):
        campaign = self.get_object()
        campaign = submit_for_approval(campaign, actor=request.user, request=request)
        return Response(
            CampaignDetailSerializer(campaign, context={"request": request}).data
        )

    @extend_schema(
        summary="Approve",
        description="Approves and freezes the included copy in one transaction.",
        request=CampaignApprovalInput,
        responses={200: CampaignDetailSerializer, 409: OpenApiResponse(description="invalid_transition")},
    )
    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        campaign = self.get_object()
        serializer = CampaignApprovalInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        campaign = approve_campaign(campaign, actor=request.user, request=request,
                                    expected_copy_revision=serializer.validated_data.get("copy_revision"))
        return Response(
            CampaignDetailSerializer(campaign, context={"request": request}).data
        )

    @extend_schema(
        summary="Reject / send back to draft",
        description="PENDING_APPROVAL -> DRAFT. Reason required.",
        request=serializers.Serializer,
        responses={200: CampaignDetailSerializer, 409: OpenApiResponse(description="invalid_transition")},
    )
    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        campaign = self.get_object()
        reason = (request.data.get("reason") or "").strip()
        campaign = reject_campaign(campaign, reason=reason, actor=request.user, request=request)
        return Response(
            CampaignDetailSerializer(campaign, context={"request": request}).data
        )

    @extend_schema(
        summary="Revert to draft",
        description="APPROVED -> DRAFT. Reason required; clears snapshots.",
        request=serializers.Serializer,
        responses={200: CampaignDetailSerializer, 409: OpenApiResponse(description="invalid_transition")},
    )
    @action(detail=True, methods=["post"], url_path="revert-to-draft")
    def revert_to_draft(self, request, pk=None):
        campaign = self.get_object()
        reason = (request.data.get("reason") or "").strip()
        campaign = revert_campaign(campaign, reason=reason, actor=request.user, request=request)
        return Response(
            CampaignDetailSerializer(campaign, context={"request": request}).data
        )

    @extend_schema(
        summary="Cancel",
        description="DRAFT/PENDING_APPROVAL/APPROVED -> CANCELLED. Reason required.",
        request=serializers.Serializer,
        responses={200: CampaignDetailSerializer, 409: OpenApiResponse(description="invalid_transition")},
    )
    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        campaign = self.get_object()
        reason = (request.data.get("reason") or "").strip()
        campaign = cancel_campaign(campaign, reason=reason, actor=request.user, request=request)
        return Response(
            CampaignDetailSerializer(campaign, context={"request": request}).data
        )

    # ------------------------------------------------------------------
    # History / templates
    # ------------------------------------------------------------------
    @extend_schema(
        summary="Campaign status history",
        description="Status timeline with actor, action, reason and timestamp.",
        responses={200: CampaignStatusLogSerializer(many=True)},
    )
    @action(detail=True, methods=["get"], url_path="history")
    def history(self, request, pk=None):
        campaign = self.get_object()
        logs = campaign.status_logs.select_related("actor").order_by("-created_at")
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(logs, request)
        serializer = CampaignStatusLogSerializer(page, many=True, context={"request": request})
        return paginator.get_paginated_response(serializer.data)

    @extend_schema(
        summary="Linked templates",
        description="Templates linked to this campaign (integration point; Day 5 wires message_templates FK).",
        responses={200: OpenApiResponse(description="List of linked templates.")},
    )
    @action(detail=True, methods=["get"], url_path="templates")
    def templates(self, request, pk=None):
        campaign = self.get_object()
        data = CampaignDetailSerializer(campaign, context={"request": request}).data.get(
            "linked_templates", []
        )
        return Response(data)

    @transaction.atomic
    def edit_campaign_copy(self, request, pk=None):
        campaign = get_object_or_404(Campaign.objects.select_for_update(), pk=pk)
        self.check_object_permissions(request, campaign)
        if campaign.status not in COPY_EDITABLE_STATUSES:
            raise Conflict("Revert to draft before changing approved copy.")
        serializer = serializers.Serializer(data=request.data)
        if "template_id" in request.data:
            serializer.fields.update({
                "template_id": serializers.IntegerField(min_value=1),
                "language": serializers.CharField(max_length=8),
                "subject": serializers.CharField(max_length=200, allow_blank=True),
                "body": serializers.CharField(max_length=10000),
            })
            serializer.is_valid(raise_exception=True)
            data = serializer.validated_data
            links = list(campaign.linked_templates.select_related("template"))
            ct = next((link for link in links if link.template_id == data["template_id"]), None)
            if ct is None or data["language"] not in draft_copies(campaign, links)[ct.pk]:
                raise ValidationError({"language": "Choose a saved language of the included template."})
            ct.draft_variants[data["language"]] = {field: data[field] for field in ("subject", "body")}
            ct.save(update_fields=["draft_variants"])
            changes = {"template_id": ct.template_id, "language": data["language"]}
        else:
            serializer.fields.update({key: serializers.CharField(max_length=250, allow_blank=True)
                                      for key in ("organization_name", "contact_info")})
            serializer.is_valid(raise_exception=True)
            campaign.render_values = serializer.validated_data
            campaign.save(update_fields=["render_values", "updated_at"])
            changes = {"render_values_updated": True}
        record_audit_event(action=AuditAction.CAMPAIGN_UPDATE, actor=request.user, entity_type="campaign",
                           entity_id=str(campaign.pk), changes=changes, request=request)
        return Response(CampaignDetailSerializer(campaign, context={"request": request}).data)

    @extend_schema(
        summary="Link a template",
        description="`{template_id, language, is_default?}`; draft only.",
        responses={201: OpenApiResponse(description="Linked.")},
    )
    @action(detail=True, methods=["post"], url_path="templates")
    def link_template(self, request, pk=None):
        campaign = self.get_object()
        template_id = request.data.get("template_id")
        language = request.data.get("language")
        is_default = bool(request.data.get("is_default", False))
        try:
            template_id = int(template_id)
        except (TypeError, ValueError):
            template_id = None
        if not template_id:
            return Response(
                {
                    "error": {
                        "code": "validation_error",
                        "message": "template_id is required.",
                        "details": {},
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        ct = link_template(
            campaign,
            template_id=template_id,
            language_id=language,
            is_default=is_default,
            actor=request.user,
            request=request,
        )
        return Response(
            {
                "template_id": ct.template_id,
                "template_name": ct.template.name,
                "language": ct.language.code,
                "language_name": ct.language.name,
                "is_default": ct.is_default,
            },
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(
        summary="Set default template",
        description="`{is_default: true}`; draft only.",
    )
    @action(detail=True, methods=["patch"], url_path="templates/(?P<template_id>[^/.]+)")
    def set_default_template(self, request, pk=None, template_id=None):
        campaign = self.get_object()
        ct = set_default_template(
            campaign,
            int(template_id),
            actor=request.user,
            request=request,
        )
        return Response(
            {
                "template_id": ct.template_id,
                "language": ct.language.code,
                "is_default": ct.is_default,
            }
        )

    @extend_schema(
        summary="Unlink a template",
        description="Draft only.",
        responses={204: OpenApiResponse(description="Unlinked.")},
    )
    @action(detail=True, methods=["delete"], url_path="templates/(?P<template_id>[^/.]+)")
    def unlink_template(self, request, pk=None, template_id=None):
        campaign = self.get_object()
        unlink_template(campaign, int(template_id), actor=request.user, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        summary="Preview campaign message",
        description="Choose a linked template and an optional sample recipient to see personalized content.",
    )
    @action(detail=True, methods=["post"], url_path="preview")
    def preview(self, request, pk=None):
        campaign = self.get_object()
        template_id = request.data.get("template_id")
        recipient_id = request.data.get("recipient_id")
        try:
            template_id = int(template_id)
        except (TypeError, ValueError):
            return Response(
                {"error": {"code": "validation_error", "message": "template_id is required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        ct = campaign.linked_templates.filter(template_id=template_id).select_related("template", "language").first()
        if not ct:
            return Response(
                {"error": {"code": "not_found", "message": "Template is not linked to this campaign."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        from apps.masters.models import Language

        is_snapshot = campaign.status not in COPY_EDITABLE_STATUSES
        channel_hint = ct.channel_hint_snapshot if is_snapshot else ct.template.channel_hint
        links = list(campaign.linked_templates.select_related("template"))
        variants = frozen_copies(ct) if is_snapshot else draft_copies(campaign, links)[ct.pk]
        language = request.data.get("language", ct.language_id)
        copy = variants.get(language) if isinstance(language, str) else None
        if copy is None:
            raise ValidationError({"language": "This template has no saved copy for that language."})

        recipient = None
        if recipient_id:
            from apps.audience.models import AudienceMember
            recipient = AudienceMember.objects.filter(pk=recipient_id).first()

        values = campaign.render_values_snapshot if is_snapshot else None
        if values is None:
            values = organization_render_values(campaign.render_values)
        rendered_subject, rendered_content, missing_values = render_copy(
            copy["subject"], copy["body"], campaign.title, values, recipient,
        )

        return Response({
            "campaign_id": campaign.pk,
            "template_id": ct.template_id,
            "template_name": ct.template.name if ct.template else ct.template_name,
            "language": language,
            "language_name": Language.objects.filter(pk=language).values_list("name", flat=True).first() or language,
            "channel_hint": channel_hint,
            "subject": rendered_subject,
            "content": rendered_content,
            "missing_values": missing_values,
            "is_snapshot": is_snapshot,
        })

    @extend_schema(
        summary="Generate campaign content with AI",
        description="Generates and saves a new draft lineage with AI. DRAFT campaigns only.",
        parameters=[IDEMPOTENCY_HEADER],
        request=CampaignGenerateRequestSerializer,
        responses={
            200: GeneratedContentSerializer,
            400: OpenApiResponse(description="Validation error or non-draft campaign."),
            401: OpenApiResponse(description="Not authenticated."),
            403: OpenApiResponse(description="Permission denied."),
            404: OpenApiResponse(description="Campaign not found."),
            409: OpenApiResponse(description="Idempotency key conflict."),
            429: OpenApiResponse(description="Rate limit exceeded (maximum 2 attempts per rolling 60s)."),
            502: OpenApiResponse(description="AI service unreachable or returned error."),
            503: OpenApiResponse(description="AI service temporarily unavailable."),
            504: OpenApiResponse(description="AI service timed out."),
        },
    )
    @action(detail=True, methods=["post"], url_path="generate")
    def generate(self, request, pk=None):
        return self._save_generated_content(
            request, GenerationRequest.Operation.GENERATE, CampaignGenerateRequestSerializer
        )

    @extend_schema(
        summary="List saved campaign draft versions",
        filters=False,
        responses={200: GeneratedContentSerializer(many=True)},
    )
    def generated_content(self, request, pk=None):
        campaign = self.get_object()
        versions = campaign.generated_content.filter(
            translation_source__isnull=True, personalization_source__isnull=True, optimization_source__isnull=True,
        ).select_related("generation_request")
        page = self.paginate_queryset(versions)
        return self.get_paginated_response(GeneratedContentSerializer(page, many=True).data)

    @extend_schema(summary="Retrieve a saved campaign draft version", responses={200: GeneratedContentSerializer})
    def retrieve_generated_content(self, request, pk=None, content_id=None):
        return Response(GeneratedContentSerializer(get_generated_content(self.get_object(), content_id)).data)

    @extend_schema(summary="List saved AI copy available for quality review", filters=False,
                   responses={200: ReviewCandidateSerializer(many=True)})
    def list_review_candidates(self, request, pk=None):
        campaign = self.get_object()
        candidates = campaign.generated_content.select_related(
            "optimization_source", "translation_source", "personalization_source", "next_version",
        )
        policy = current_policy()
        page = self.paginate_queryset(candidates)
        data = ReviewCandidateSerializer([review_candidate(item, campaign, policy) for item in page], many=True).data
        response = self.get_paginated_response(data)
        response["Cache-Control"] = "no-store"
        return response

    @extend_schema(summary="Read saved copy for quality review", responses={200: ReviewCandidateSerializer})
    def retrieve_review_candidate(self, request, pk=None, content_id=None):
        campaign = self.get_object()
        content = get_review_content(campaign, content_id)
        return Response(ReviewCandidateSerializer(review_candidate(content, campaign, current_policy())).data,
                        headers={"Cache-Control": "no-store"})

    @extend_schema(summary="List quality review audit events for a copy version", filters=False,
                   responses={200: ReviewAuditEventSerializer(many=True)})
    def list_review_audit(self, request, pk=None, content_id=None):
        campaign = self.get_object()
        content = get_review_content(campaign, content_id)
        logs = AuditLog.objects.filter(entity_type="content_review", changes__campaign_id=campaign.pk,
                                       changes__content_id=content.pk).order_by("-created_at", "-pk")
        page = self.paginate_queryset(logs)
        response = self.get_paginated_response(ReviewAuditEventSerializer(page, many=True).data)
        response["Cache-Control"] = "no-store"
        return response

    @extend_schema(summary="Check the quality of saved AI copy", request=None,
                   responses={200: ContentReviewSerializer, 201: ContentReviewSerializer, 409: REVIEW_CONFLICT,
                              502: OpenApiResponse(description="Quality service failed or returned an incompatible policy.")})
    def check_generated_content_quality(self, request, pk=None, content_id=None):
        campaign = self.get_object()
        if request.data != {}:
            raise ValidationError({"detail": "Quality screening uses the saved revision. Use an empty request body."})
        review, created = check_quality(campaign, content_id, request)
        return self._review_response(review, status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @extend_schema(summary="List quality reviews for a saved revision", filters=False,
                   responses={200: ContentReviewSerializer(many=True)})
    def list_content_reviews(self, request, pk=None, content_id=None):
        campaign = self.get_object()
        content = get_review_content(campaign, content_id)
        reviews, fingerprint, latest_id = read_reviews(campaign, content)
        page = self.paginate_queryset(reviews)
        for review in page:
            review.stale = not review_is_current(review, fingerprint, latest_id)
        response = self.get_paginated_response(ContentReviewSerializer(page, many=True).data)
        response["Cache-Control"] = "no-store"
        return response

    @extend_schema(summary="Submit checked AI copy for human review", request=ReviewCommentSerializer,
                   responses={200: ContentReviewSerializer, 409: REVIEW_CONFLICT})
    def submit_content_review(self, request, pk=None, content_id=None, review_id=None):
        campaign = self.get_object()
        serializer = ReviewCommentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = submit_review(campaign, content_id, review_id, serializer.validated_data["comment"], request)
        return self._review_response(review)

    @extend_schema(summary="Approve a pending content review", request=ReviewCommentSerializer,
                   responses={200: ContentReviewSerializer, 409: REVIEW_CONFLICT})
    def approve_content_review(self, request, pk=None, content_id=None, review_id=None):
        return self._decide_content_review(request, content_id, review_id, approve=True)

    @extend_schema(summary="Reject AI copy and request changes", request=RequestChangesSerializer,
                   responses={200: ContentReviewSerializer, 409: REVIEW_CONFLICT})
    def reject_content_review(self, request, pk=None, content_id=None, review_id=None):
        return self._decide_content_review(request, content_id, review_id, approve=False)

    def _decide_content_review(self, request, content_id, review_id, *, approve):
        campaign = self.get_object()
        serializer_class = ReviewCommentSerializer if approve else RequestChangesSerializer
        serializer = serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = decide_review(campaign, content_id, review_id, serializer.validated_data["comment"], request, approve=approve)
        return self._review_response(review)

    @staticmethod
    def _review_response(review, response_status=status.HTTP_200_OK):
        review.stale = False
        return Response(ContentReviewSerializer(review).data, status=response_status, headers={"Cache-Control": "no-store"})

    @extend_schema(summary="Include saved AI copy in campaign approval",
                   request=ReviewedTemplateInputSerializer,
                   responses={201: ReviewedTemplateLinkSerializer,
                              409: OpenApiResponse(description="Review conflict, mismatched template or duplicate language.")})
    def link_content_review_template(self, request, pk=None, content_id=None, review_id=None):
        campaign = self.get_object()
        serializer = ReviewedTemplateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        link = link_reviewed_template(campaign, content_id, review_id, serializer.validated_data, request)
        return Response(ReviewedTemplateLinkSerializer(link).data, status=status.HTTP_201_CREATED)

    @extend_schema(summary="List active templates matching the selected copy",
                   parameters=[ReviewedTemplateFilterSerializer], filters=False,
                   responses={200: MatchingReviewedTemplateSerializer(many=True), 409: REVIEW_CONFLICT})
    def list_matching_reviewed_templates(self, request, pk=None, content_id=None, review_id=None):
        campaign = self.get_object()
        content = get_review_content(campaign, content_id)
        serializer = ReviewedTemplateFilterSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        templates = matching_reviewed_templates(campaign, content, review_id, serializer.validated_data["channel_hint"])
        page = self.paginate_queryset(templates)
        return self.get_paginated_response(MatchingReviewedTemplateSerializer(page, many=True).data)

    @extend_schema(
        summary="Generate audience variations of the latest saved draft",
        request=CampaignPersonalizationRequestSerializer,
        responses={
            201: CampaignPersonalizationBatchSerializer,
            400: OpenApiResponse(description="Invalid request or campaign status."),
            403: OpenApiResponse(description="Permission denied."),
            404: OpenApiResponse(description="Campaign or source draft not found."),
            409: OpenApiResponse(description="Source draft is stale."),
            502: OpenApiResponse(description="AI service unreachable or returned an invalid batch."),
            503: OpenApiResponse(description="AI service temporarily unavailable."),
            504: OpenApiResponse(description="AI service timed out."),
        },
    )
    def personalize_generated_content(self, request, pk=None, content_id=None):
        campaign = self.get_object()
        serializer = CampaignPersonalizationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        versions = save_personalizations(campaign, content_id, actor=request.user, **serializer.validated_data)
        data = CampaignPersonalizationBatchSerializer({"results": versions}).data
        return Response(data, status=status.HTTP_201_CREATED)

    @extend_schema(
        summary="List saved audience versions for a source draft",
        filters=False,
        responses={200: PersonalizedContentSerializer(many=True)},
    )
    def list_draft_personalizations(self, request, pk=None, content_id=None):
        source = get_generated_content(self.get_object(), content_id)
        page = self.paginate_queryset(source.personalizations.select_related("generation_request"))
        return self.get_paginated_response(PersonalizedContentSerializer(page, many=True).data)

    @extend_schema(summary="Analyze the primary copy of a saved revision", request=None,
                   responses={200: ContentAnalysisSerializer})
    def analyze_generated_content(self, request, pk=None, content_id=None):
        content = get_review_content(self.get_object(), content_id)
        if request.data != {}:
            raise ValidationError({"detail": "Analysis uses the saved revision. Use an empty request body."})
        data = ContentAnalysisSerializer(analyze_copy(content)).data
        return Response(data, headers={"Cache-Control": "no-store"})

    @extend_schema(summary="List optimization versions for a saved revision", filters=False,
                   responses={200: OptimizedContentSerializer(many=True)})
    def list_optimizations(self, request, pk=None, content_id=None):
        source = get_review_content(self.get_object(), content_id, source_only=True)
        versions = source.optimizations.select_related("generation_request", "optimization_source", "parent")
        page = self.paginate_queryset(versions)
        return self.get_paginated_response(OptimizedContentSerializer(page, many=True).data)

    @extend_schema(
        summary="Save a new optimization or manual copy revision",
        parameters=[IDEMPOTENCY_HEADER],
        request=OptimizationRequestSerializer,
        responses={
            201: OptimizedContentSerializer,
            400: OpenApiResponse(description="Invalid copy, no applicable changes, or campaign is not a draft."),
            403: OpenApiResponse(description="Campaign edit permission denied."),
            404: OpenApiResponse(description="Campaign or source revision not found."),
            409: OpenApiResponse(description="Source or parent is stale, or idempotency key already used."),
            429: OpenApiResponse(description="Shared Gemini quota exhausted. See Retry-After."),
            502: OpenApiResponse(description="AI service returned an invalid response."),
            503: OpenApiResponse(description="Requested service unavailable."),
            504: OpenApiResponse(description="Service request timed out."),
        },
    )
    def optimize_generated_content(self, request, pk=None, content_id=None):
        campaign = self.get_object()
        serializer = OptimizationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = save_optimization(campaign, content_id, serializer.validated_data, request)
        return Response(OptimizedContentSerializer(result).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        summary="Translate a saved English draft",
        request=CampaignTranslationRequestSerializer,
        responses={202: TranslationJobSerializer},
    )
    def translate_generated_content(self, request, pk=None, content_id=None):
        campaign = self.get_object()
        source = get_generated_content(campaign, content_id)
        serializer = CampaignTranslationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        job = enqueue_translation(
            campaign, source, serializer.validated_data["target_languages"], resolve_translation_profile(),
            request.user, serializer.validated_data["retry_failed"],
        )
        return Response(
            TranslationJobSerializer(job).data, status=status.HTTP_202_ACCEPTED,
            headers={"Location": f"{request.path}/jobs/{job.pk}", "Cache-Control": "no-store"},
        )

    @extend_schema(summary="Get translation job progress", responses={200: TranslationJobStatusSerializer})
    def draft_translation_job(self, request, pk=None, content_id=None, job_id=None):
        source = get_generated_content(self.get_object(), content_id)
        jobs = source.translation_jobs.order_by("-updated_at", "-id")
        if job_id is not None:
            job = get_object_or_404(jobs, pk=job_id)
        else:
            job = jobs.filter(status__in=ACTIVE).first() or jobs.first()
        return Response({"job": TranslationJobSerializer(job).data if job else None},
                        headers={"Cache-Control": "no-store"})

    @extend_schema(
        summary="List translations for a saved draft",
        filters=False,
        responses={200: CampaignTranslationSerializer(many=True)},
    )
    def list_draft_translations(self, request, pk=None, content_id=None):
        source = get_generated_content(self.get_object(), content_id)
        page = self.paginate_queryset(source.translations.select_related("generation_request", "next_version"))
        serializer = CampaignTranslationSerializer(page, many=True, context={"source_state": source_state(source)})
        return self.get_paginated_response(serializer.data)

    @extend_schema(summary="Retrieve a draft translation", responses={200: CampaignTranslationSerializer})
    def retrieve_draft_translation(self, request, pk=None, content_id=None, translation_id=None):
        source = get_generated_content(self.get_object(), content_id)
        translation = get_object_or_404(source.translations.select_related("generation_request"), pk=translation_id)
        return Response(CampaignTranslationSerializer(translation, context={"source_state": source_state(source)}).data)

    @extend_schema(
        summary="Review a draft translation",
        request=TranslationReviewSerializer,
        responses={200: CampaignTranslationSerializer},
    )
    def review_draft_translation(self, request, pk=None, content_id=None, translation_id=None):
        campaign = self.get_object()
        serializer = TranslationReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        translation, state = review_translation(
            campaign, content_id, translation_id, serializer.validated_data, request.user, request,
        )
        return Response(CampaignTranslationSerializer(translation, context={"source_state": state}).data)

    @extend_schema(
        summary="Save a new revision of a draft translation",
        request=TranslationRevisionSerializer,
        responses={201: CampaignTranslationSerializer},
    )
    def revise_draft_translation(self, request, pk=None, content_id=None, translation_id=None):
        campaign = self.get_object()
        serializer = TranslationRevisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        translation, state = revise_translation(
            campaign, content_id, translation_id, serializer.validated_data, request.user,
        )
        return Response(
            CampaignTranslationSerializer(translation, context={"source_state": state}).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(
        summary="Save a manual revision of the latest draft version",
        parameters=[IDEMPOTENCY_HEADER],
        request=DraftRevisionSerializer,
        responses={
            201: GeneratedContentSerializer,
            400: OpenApiResponse(description="Invalid revision or campaign status."),
            409: OpenApiResponse(description="Stale version or idempotency key conflict."),
        },
    )
    def revise_generated_content(self, request, pk=None, content_id=None):
        return self._save_generated_content(
            request, GenerationRequest.Operation.REVISE, DraftRevisionSerializer, content_id
        )

    @extend_schema(
        summary="Regenerate the latest draft version with AI",
        parameters=[IDEMPOTENCY_HEADER],
        request=CampaignGenerationOptionsSerializer,
        responses={
            201: GeneratedContentSerializer,
            400: OpenApiResponse(description="Invalid options or campaign status."),
            409: OpenApiResponse(description="Stale version or idempotency key conflict."),
            429: OpenApiResponse(description="Gemini quota exhausted. See Retry-After."),
            502: OpenApiResponse(description="AI service unreachable or invalid response."),
            503: OpenApiResponse(description="AI service temporarily unavailable."),
            504: OpenApiResponse(description="AI service timed out."),
        },
    )
    def regenerate(self, request, pk=None, content_id=None):
        return self._save_generated_content(
            request, GenerationRequest.Operation.REGENERATE, CampaignGenerationOptionsSerializer, content_id,
            partial=True,
        )

    def _save_generated_content(self, request, operation, serializer_class, content_id=None, *, partial=False):
        campaign = self.get_object()
        serializer = serializer_class(data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        result = save_generated_content(
            campaign, operation=operation, options=serializer.validated_data, content_id=content_id, request=request
        )
        response_status = status.HTTP_200_OK if content_id is None else status.HTTP_201_CREATED
        return Response(GeneratedContentSerializer(result).data, status=response_status)
