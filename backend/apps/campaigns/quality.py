"""Screen saved revisions and gate their use in campaign templates."""
import hashlib
import json

from django.conf import settings
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.permissions import PermissionCode, user_has_permission
from apps.audit_logs.constants import AuditAction
from apps.audit_logs.services import record_audit_event
from apps.masters.models import Language
from apps.templates.models import ChannelHint, MessageTemplate
from apps.templates.serializers import MessageTemplateWriteSerializer
from apps.templates.services import VALID_PLACEHOLDERS

from .models import Campaign, CampaignStatus, ContentReview
from .quality_serializers import QualityReportSerializer
from .services import AIServiceBadGateway, Conflict, link_template
from .tone import get_review_content, request_copy_service
from .translations import source_fingerprint

# Must match the deployed FastAPI screening rules.
RULES_VERSION = 1


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def current_policy():
    return digest([RULES_VERSION, settings.AI_QUALITY_POLICY])


def review_fingerprint(content, campaign, policy):
    """Return None for superseded copy or copy derived from a stale source."""
    ancestry = []
    candidate = content
    while candidate:
        if (candidate.campaign_id != campaign.pk or candidate.payload.get("category") != campaign.category
                or hasattr(candidate, "next_version") or candidate.pk in ancestry):
            return None
        ancestry.append(candidate.pk)
        source = candidate.optimization_source or candidate.translation_source or candidate.personalization_source
        if source and (candidate.source_hash != source_fingerprint(source) or candidate.source_version != source.version):
            return None
        candidate = source
    return digest([source_fingerprint(content), content.version, content.language or "en", campaign.category,
                   ancestry, sorted(VALID_PLACEHOLDERS), policy])


def review_is_current(review, fingerprint, latest_id):
    return fingerprint is not None and review.pk == latest_id and review.fingerprint == fingerprint


def read_reviews(campaign, content):
    reviews = content.quality_reviews.all()
    policy = current_policy()
    fingerprint = review_fingerprint(content, campaign, policy)
    latest_id = reviews.values_list("pk", flat=True).first()
    return reviews, fingerprint, latest_id


def translation_for_review(content):
    source = content.optimization_source or content
    return source if source.translation_source_id else None


def review_candidate(content, campaign, policy):
    translation = translation_for_review(content)
    kind = ("OPTIMIZATION" if content.optimization_source_id else "TRANSLATION" if translation
            else "PERSONALIZATION" if content.personalization_source_id else "DRAFT")
    return {
        "id": content.pk, "version": content.version, "kind": kind, "created_at": content.created_at,
        "language": content.language or "en", "campaign_title": content.payload.get("campaign_title", ""),
        "subject": content.payload.get("subject") or "", "content": content.payload.get("content") or "",
        "variants": content.payload.get("variants", []),
        "stale": review_fingerprint(content, campaign, policy) is None,
        "translation_review_status": (translation.review_status or translation.ReviewStatus.PENDING) if translation else None,
        "translation_source_id": translation.translation_source_id if translation else None,
        "translation_id": translation.pk if translation else None,
    }


def require_accepted_translation(content):
    translation = translation_for_review(content)
    if translation and translation.review_status != translation.ReviewStatus.APPROVED:
        raise Conflict("Accept the translation before using it in a campaign template.", code="translation_review_required")


def require_draft(campaign):
    if campaign.status != CampaignStatus.DRAFT:
        raise Conflict("Content review changes are only allowed on draft campaigns.")


def require_current_content(content, campaign, policy):
    fingerprint = review_fingerprint(content, campaign, policy)
    if fingerprint is None:
        raise Conflict("Use a current version of the saved copy and its source.", code="stale_version")
    return fingerprint


def audit_review(action, review, request, **changes):
    record_audit_event(
        action=action, actor=request.user, entity_type="content_review", entity_id=str(review.pk), request=request,
        changes={"campaign_id": review.content.campaign_id, "content_id": review.content_id,
                 "content_version": review.content_version, "status": review.status, **changes},
    )


def quality_input(campaign, content):
    payload = content.payload
    return {
        "language": content.language or "en",
        "category": campaign.category,
        **{field: payload.get(field) or "" for field in ("campaign_title", "subject", "content")},
        "variants": [
            {field: variant[field] for field in ("channel", "subject", "content") if field in variant}
            for variant in payload.get("variants", [])
        ],
        "allowed_placeholders": sorted(VALID_PLACEHOLDERS),
    }


def check_quality(campaign, content_id, request):
    require_draft(campaign)
    content = get_review_content(campaign, content_id)
    policy = current_policy()
    fingerprint = require_current_content(content, campaign, policy)
    data = quality_input(campaign, content)
    # The copy is immutable. Screen outside the campaign lock and recheck just before persisting.
    report = request_copy_service("quality-check", data, QualityReportSerializer)
    if report["language"] != data["language"] or report["policy_fingerprint"] != policy:
        raise AIServiceBadGateway("The quality service returned an incompatible report or policy.")

    with transaction.atomic():
        campaign = get_object_or_404(Campaign.objects.select_for_update(), pk=campaign.pk)
        require_draft(campaign)
        content = get_review_content(campaign, content_id)
        if fingerprint != require_current_content(content, campaign, policy):
            raise Conflict("The copy changed during screening. Run the check again.", code="stale_version")
        review = content.quality_reviews.first()
        created = review is None or review.fingerprint != fingerprint
        if created:
            review = content.quality_reviews.create(content_version=content.version, fingerprint=fingerprint, report=report)
            audit_review(AuditAction.CONTENT_QUALITY_CHECK, review, request, quality_status=report["status"])
    return review, created


def lock_review(campaign, content_id, review_id):
    campaign = get_object_or_404(Campaign.objects.select_for_update(), pk=campaign.pk)
    require_draft(campaign)
    content = get_review_content(campaign, content_id)
    review = get_object_or_404(content.quality_reviews.all(), pk=review_id)
    policy = current_policy()
    fingerprint = review_fingerprint(content, campaign, policy)
    latest_id = content.quality_reviews.values_list("pk", flat=True).first()
    if not review_is_current(review, fingerprint, latest_id):
        raise Conflict("Run quality screening for the current copy and policy.", code="stale_quality_report")
    return campaign, content, review


@transaction.atomic
def submit_review(campaign, content_id, review_id, comment, request):
    _, content, review = lock_review(campaign, content_id, review_id)
    if review.status != ContentReview.Status.CHECKED:
        raise Conflict("Only checked content can be submitted for review.", code="invalid_review_state")
    if review.report["status"] == "BLOCKED":
        raise Conflict("Resolve blocking quality findings before submitting.", code="quality_blocked")
    if content.quality_reviews.filter(status=ContentReview.Status.CHANGES_REQUESTED).exists():
        raise Conflict("Save a new copy revision to address the review comments.", code="invalid_review_state")
    review.status = ContentReview.Status.PENDING_REVIEW
    review.submitted_at = timezone.now()
    review.submitted_by = request.user
    review.submission_comment = comment
    review.save(update_fields=["status", "submitted_at", "submitted_by", "submission_comment"])
    audit_review(AuditAction.CONTENT_REVIEW_SUBMIT, review, request)
    return review


@transaction.atomic
def decide_review(campaign, content_id, review_id, comment, request, *, approve):
    _, _, review = lock_review(campaign, content_id, review_id)
    if review.status != ContentReview.Status.PENDING_REVIEW:
        raise Conflict("Only pending content reviews can receive a decision.", code="invalid_review_state")
    if approve and review.report["status"] == "BLOCKED":
        raise Conflict("Resolve blocking quality findings before approving.", code="quality_blocked")
    review.status = ContentReview.Status.APPROVED if approve else ContentReview.Status.CHANGES_REQUESTED
    review.reviewed_at = timezone.now()
    review.reviewed_by = request.user
    review.reviewer_comment = comment
    review.save(update_fields=["status", "reviewed_at", "reviewed_by", "reviewer_comment"])
    action = AuditAction.CONTENT_REVIEW_APPROVE if approve else AuditAction.CONTENT_REVIEW_REJECT
    audit_review(action, review, request)
    return review


def reviewed_template_copy(content, channel):
    copy = content.payload
    if channel != ChannelHint.ANY:
        copy = next((variant for variant in copy.get("variants", []) if variant.get("channel") == channel), None)
        if copy is None:
            raise ValidationError({"channel_hint": "The reviewed copy has no variant for this channel."})
    return {field: (copy.get(field) or "").strip() for field in ("subject", "content")}


def check_template_match(template, campaign, content, channel):
    expected = reviewed_template_copy(content, channel)
    if (not template.is_active or template.channel_hint != channel or template.category != campaign.category
            or template.language.code != (content.language or "en")
            or any(getattr(template, field) != value for field, value in expected.items())):
        raise Conflict("The template must be active and match the reviewed copy, language, category and channel.",
                       code="reviewed_template_mismatch")


def matching_reviewed_templates(campaign, content, review_id, channel):
    require_draft(campaign)
    reviews, fingerprint, latest_id = read_reviews(campaign, content)
    review = get_object_or_404(reviews, pk=review_id)
    if not review_is_current(review, fingerprint, latest_id):
        raise Conflict("Run quality screening for the current copy and policy.", code="stale_quality_report")
    require_publishable_review(content, review)
    return MessageTemplate.objects.filter(
        channel_hint=channel, language__code=content.language or "en", category=campaign.category, is_active=True,
        **reviewed_template_copy(content, channel),
    ).order_by("name", "pk")


def require_publishable_review(content, review):
    if review.status != ContentReview.Status.APPROVED or review.report["status"] == "BLOCKED":
        raise Conflict("Approve this content before linking it as a template.", code="content_review_required")
    require_accepted_translation(content)


@transaction.atomic
def link_reviewed_template(campaign, content_id, review_id, options, request):
    campaign, content, review = lock_review(campaign, content_id, review_id)
    require_publishable_review(content, review)

    if template_id := options.get("template_id"):
        template = get_object_or_404(MessageTemplate.objects.select_for_update(of=("self",)).select_related("language"),
                                     pk=template_id)
        channel = options.get("channel_hint", template.channel_hint)
        check_template_match(template, campaign, content, channel)
    else:
        if not user_has_permission(request.user, PermissionCode.TEMPLATES_WRITE):
            raise PermissionDenied()
        channel = options.get("channel_hint", ChannelHint.ANY)
        language_code = content.language or "en"
        serializer = MessageTemplateWriteSerializer(data={
            "name": options["name"], "language": language_code, "category": campaign.category,
            "channel_hint": channel, **reviewed_template_copy(content, channel),
        })
        serializer.is_valid(raise_exception=True)
        language = Language.objects.get(code=language_code)
        try:
            with transaction.atomic():
                template = MessageTemplate.objects.create(
                    **{**serializer.validated_data, "language": language}, created_by=request.user, updated_by=request.user,
                    requires_content_review=True,
                )
        except IntegrityError as exc:
            if MessageTemplate.objects.filter(name=options["name"], language=language).exists():
                raise Conflict("A template with this name and language already exists.", code="template_name_conflict") from exc
            raise
        record_audit_event(
            action=AuditAction.TEMPLATE_CREATE, actor=request.user, entity_type="template", entity_id=str(template.pk),
            request=request, changes={"language": language.code, "category": template.category, "content_review_id": review.pk},
        )
    link = link_template(campaign, template.pk, is_default=options["is_default"], content_review=review,
                         actor=request.user, request=request)
    audit_review(AuditAction.CONTENT_REVIEW_TEMPLATE_LINK, review, request, template_id=template.pk)
    return link


def validate_reviewed_links(campaign, links):
    """Check the provenance of AI-derived links before campaign transitions."""
    policy = current_policy()
    for link in links:
        if not link.content_review_id:
            continue
        review = link.content_review
        content = review.content
        fingerprint = review_fingerprint(content, campaign, policy)
        latest_id = content.quality_reviews.values_list("pk", flat=True).first()
        if not review_is_current(review, fingerprint, latest_id):
            raise Conflict("A linked AI template needs a current quality review.", code="stale_quality_report")
        if review.status != ContentReview.Status.APPROVED or review.report["status"] == "BLOCKED":
            raise Conflict("A linked AI template needs an approved content review.", code="content_review_required")
        require_accepted_translation(content)
        check_template_match(link.template, campaign, content, link.channel_hint_snapshot)
