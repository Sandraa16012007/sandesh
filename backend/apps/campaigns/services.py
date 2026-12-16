"""
Campaign services: status machine, CRUD, code generation and snapshots.

Implements PRD Sections 8.4, 8.5 and 9.8.

Status machine (PRD 8.5):
    new            -> DRAFT             (create)
    DRAFT          -> PENDING_APPROVAL  (submit; creator or campaigns.manage)
    PENDING_APPROVAL -> APPROVED        (approve; campaigns.manage; snapshots)
    PENDING_APPROVAL -> DRAFT           (reject/send back; reason required)
    APPROVED       -> DRAFT             (revert; reason required; clears snapshots)
    DRAFT/PENDING_APPROVAL/APPROVED -> CANCELLED (cancel; reason required)
    CANCELLED and COMPLETED are terminal.

Every successful transition writes a CampaignStatusLog and an audit log entry.
Invalid transitions raise Conflict -> HTTP 409 `invalid_transition`.
"""
from __future__ import annotations

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, Throttled, ValidationError
from rest_framework.exceptions import PermissionDenied

from apps.audit_logs.constants import AuditAction
from apps.accounts.permissions import PermissionCode, user_has_permission
from apps.audit_logs.services import record_audit_event
from apps.segments.models import Segment
from apps.segments.profiles import build_audience_profile

from .models import (
    COPY_EDITABLE_STATUSES,
    Campaign,
    CampaignCodeSequence,
    CampaignStatus,
    CampaignStatusLog,
    CampaignTemplate,
    ContentReview,
)

ENTITY_TYPE = "campaign"


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Conflict."
    default_code = "invalid_transition"

# ---------------------------------------------------------------------------
# Status transition rules (PRD 8.5)
# ---------------------------------------------------------------------------

# Allowed transitions: from_status -> (set of allowed to_statuses)
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    CampaignStatus.DRAFT: {
        CampaignStatus.PENDING_APPROVAL,
        CampaignStatus.CANCELLED,
    },
    CampaignStatus.PENDING_APPROVAL: {
        CampaignStatus.APPROVED,
        CampaignStatus.DRAFT,
        CampaignStatus.CANCELLED,
    },
    CampaignStatus.APPROVED: {
        CampaignStatus.DRAFT,
        CampaignStatus.CANCELLED,
    },
    CampaignStatus.CANCELLED: {CampaignStatus.DRAFT},
}

# Transitions that require a reason (note).
REASON_REQUIRED_TRANSITIONS = {
    (CampaignStatus.PENDING_APPROVAL, CampaignStatus.DRAFT),  # reject
    (CampaignStatus.APPROVED, CampaignStatus.DRAFT),          # revert
    (CampaignStatus.CANCELLED, CampaignStatus.DRAFT),         # restore for a new approval
    (CampaignStatus.DRAFT, CampaignStatus.CANCELLED),         # cancel
    (CampaignStatus.PENDING_APPROVAL, CampaignStatus.CANCELLED),
    (CampaignStatus.APPROVED, CampaignStatus.CANCELLED),
}

# Statuses that are terminal (no outgoing transitions allowed in M1).
TERMINAL_STATUSES = {CampaignStatus.COMPLETED}


# ---------------------------------------------------------------------------
# Code generation with database-backed locking
# ---------------------------------------------------------------------------

def generate_campaign_code() -> str:
    """
    Generate a unique ``CMP-YYYY-NNNNN`` code under a database lock.

    Uses ``select_for_update()`` on the per-year ``CampaignCodeSequence`` row so
    concurrent creations cannot produce duplicate codes. The counter row is
    created lazily; a concurrent first-of-year insert is handled by retrying the
    locked read after the unique primary-key violation.
    """
    year = timezone.localdate().year
    with transaction.atomic():
        sequence = (
            CampaignCodeSequence.objects.select_for_update()
            .filter(year=year)
            .first()
        )
        if sequence is None:
            try:
                with transaction.atomic():
                    sequence = CampaignCodeSequence.objects.create(
                        year=year, counter=1
                    )
                return f"CMP-{year}-{sequence.counter:05d}"
            except IntegrityError:
                # Another request created the row first; lock and increment it.
                sequence = CampaignCodeSequence.objects.select_for_update().get(
                    year=year
                )
        sequence.counter += 1
        sequence.save(update_fields=["counter"])
        return f"CMP-{year}-{sequence.counter:05d}"


# ---------------------------------------------------------------------------
# Status machine
# ---------------------------------------------------------------------------

def _is_terminal(status: str) -> bool:
    return status in TERMINAL_STATUSES


def _require_reason(transition: tuple[str, str], reason: str) -> None:
    if transition in REASON_REQUIRED_TRANSITIONS and not (reason or "").strip():
        raise ValidationError(
            {"reason": "Reason is required for this status change."}
        )


def _check_transition(campaign: Campaign, new_status: str, reason: str) -> None:
    """Validate that ``campaign.status -> new_status`` is allowed."""
    current = campaign.status

    if _is_terminal(current):
        raise Conflict(
            f"Campaign is already {current.label.lower()} and cannot be changed."
        )
    allowed = ALLOWED_TRANSITIONS.get(current, set())
    if new_status not in allowed:
        raise Conflict(
            f"Invalid transition from {current} to {new_status}.",
        )
    _require_reason((current, new_status), reason)


def _log_status_change(
    campaign: Campaign,
    from_status: str,
    to_status: str,
    *,
    actor=None,
    request=None,
    note: str = "",
) -> CampaignStatusLog:
    log = CampaignStatusLog.objects.create(
        campaign=campaign,
        from_status=from_status,
        to_status=to_status,
        actor=actor,
        note=note or "",
    )
    record_audit_event(
        action=AuditAction.CAMPAIGN_STATUS_CHANGE,
        actor=actor,
        entity_type=ENTITY_TYPE,
        entity_id=str(campaign.pk),
        changes={
            "campaign_code": campaign.code,
            "from_status": from_status,
            "to_status": to_status,
            "reason": note or None,
        },
        request=request,
    )
    return log


def create_campaign(validated_data: dict, *, actor=None, request=None) -> Campaign:
    """Create a campaign in DRAFT with a generated code."""
    with transaction.atomic():
        code = generate_campaign_code()
        segment_id = validated_data.pop("segment", None)
        campaign = Campaign(
            code=code,
            created_by=actor,
            updated_by=actor,
            status=CampaignStatus.DRAFT,
            segment_id=segment_id,
            **validated_data,
        )
        campaign.full_clean()
        campaign.save()
    _log_status_change(
        campaign,
        from_status="",
        to_status=CampaignStatus.DRAFT,
        actor=actor,
        request=request,
        note="Campaign created as draft.",
    )
    record_audit_event(
        action=AuditAction.CAMPAIGN_CREATE,
        actor=actor,
        entity_type=ENTITY_TYPE,
        entity_id=str(campaign.pk),
        changes={"code": campaign.code, "title": campaign.title},
        request=request,
    )
    return campaign


def _lock_campaign(campaign):
    return get_object_or_404(Campaign.objects.select_for_update(), pk=campaign.pk)


@transaction.atomic
def update_campaign(
    campaign: Campaign,
    validated_data: dict,
    *,
    actor=None,
    request=None,
) -> Campaign:
    """Update a campaign. Only allowed while DRAFT."""
    campaign = _lock_campaign(campaign)
    if campaign.status != CampaignStatus.DRAFT:
        raise Conflict("Only draft campaigns can be updated.")
    changed = sorted(validated_data.keys())
    has_segment = "segment" in validated_data
    segment_id = validated_data.pop("segment", None)
    with transaction.atomic():
        for field, value in validated_data.items():
            setattr(campaign, field, value)
        if has_segment:
            # Explicit null clears the segment; an omitted key leaves it as-is.
            campaign.segment_id = segment_id
        campaign.updated_by = actor
        campaign.full_clean()
        campaign.save()
    record_audit_event(
        action=AuditAction.CAMPAIGN_UPDATE,
        actor=actor,
        entity_type=ENTITY_TYPE,
        entity_id=str(campaign.pk),
        changes={"fields": changed},
        request=request,
    )
    return campaign


@transaction.atomic
def delete_campaign(
    campaign: Campaign, *, actor=None, request=None
) -> None:
    """Remove a campaign and its owned history after sends have stopped."""
    from .distribution_models import CampaignDeliveryAttempt, DeliveryStatus
    from .distribution_schedules import has_open_runs

    campaign = _lock_campaign(campaign)
    if actor is not None and campaign.status != CampaignStatus.DRAFT and not user_has_permission(
        actor, PermissionCode.CAMPAIGNS_MANAGE,
    ):
        raise PermissionDenied()
    if has_open_runs(campaign) or CampaignDeliveryAttempt.objects.filter(
        message__occurrence__schedule__campaign=campaign, status=DeliveryStatus.SENDING,
    ).exists():
        raise Conflict("Cancel scheduled work and wait for active sends to finish before deleting.", code="open_schedule")
    campaign_id = campaign.pk
    code = campaign.code
    name = campaign.title
    with transaction.atomic():
        campaign.delete()
    record_audit_event(
        action=AuditAction.CAMPAIGN_DELETE,
        actor=actor,
        entity_type=ENTITY_TYPE,
        entity_id=str(campaign_id),
        changes={"code": code, "title": name},
        request=request,
    )


@transaction.atomic
def submit_for_approval(
    campaign: Campaign,
    *,
    actor=None,
    request=None,
) -> Campaign:
    """DRAFT -> PENDING_APPROVAL. Requires full validation (PRD 8.5)."""
    campaign = _lock_campaign(campaign)
    if campaign.status != CampaignStatus.DRAFT:
        raise Conflict("Only draft campaigns can be submitted for approval.")

    # --- Submission guards (PRD 8.5) ---
    if not campaign.title:
        raise ValidationError({"title": "Title is required."})
    if not campaign.category:
        raise ValidationError({"category": "Category is required."})
    if not (campaign.objectives or "").strip():
        raise ValidationError({"objectives": "Objectives are required to submit."})
    if not campaign.segment_id:
        raise ValidationError({"segment": "A target segment is required to submit."})
    try:
        segment = Segment.objects.only("pk", "is_active").get(pk=campaign.segment_id)
    except Segment.DoesNotExist:
        raise ValidationError({"segment": "Target segment does not exist."})
    if not segment.is_active:
        raise ValidationError({"segment": "Target segment must be active."})
    if not campaign.start_at or not campaign.end_at:
        raise ValidationError(
            {"start_at": "Start and end date/time are required to submit."}
        )
    if campaign.end_at <= campaign.start_at:
        raise ValidationError({"end_at": "End date/time must be after start date/time."})
    if campaign.start_at <= timezone.now():
        raise ValidationError({"start_at": "Start date/time must be in the future."})
    # Template dependency: at least one linked template (Day 5).
    if not campaign.linked_templates.exists():
        raise ValidationError(
            {
                "template": "At least one message template must be linked before submitting for approval.",
            }
        )
    if not campaign.linked_templates.filter(is_default=True).exists():
        raise ValidationError(
            {
                "template": "A default template must be selected before submitting for approval.",
            }
        )

    _check_transition(campaign, CampaignStatus.PENDING_APPROVAL, "")
    with transaction.atomic():
        old_status = campaign.status
        campaign.status = CampaignStatus.PENDING_APPROVAL
        campaign.submitted_at = timezone.now()
        campaign.updated_by = actor
        campaign.save()
    _log_status_change(
        campaign,
        from_status=old_status,
        to_status=CampaignStatus.PENDING_APPROVAL,
        actor=actor,
        request=request,
        note="Submitted for approval.",
    )
    record_audit_event(
        action=AuditAction.CAMPAIGN_SUBMIT,
        actor=actor,
        entity_type=ENTITY_TYPE,
        entity_id=str(campaign.pk),
        changes={"status": CampaignStatus.PENDING_APPROVAL},
        request=request,
    )
    return campaign


def _get_links_for_approval(campaign):
    from apps.templates.models import MessageTemplate

    from .approval import approval_problems

    # Lock live templates while comparing their copy and capturing approval snapshots.
    templates = MessageTemplate.objects.select_for_update(of=("self",)).filter(campaign_links__campaign=campaign)
    list(templates.order_by("pk").values_list("pk", flat=True))
    links = list(campaign.linked_templates.select_related("template"))
    from .rendering import organization_render_values
    from .template_variants import draft_copies
    variants = draft_copies(campaign, links)
    values = organization_render_values(campaign.render_values)
    problems = approval_problems(links, False, variants, campaign, values)
    if problems:
        raise ValidationError({"copy": [f'{item["channel"] or "Campaign"} / {item["language"] or "all languages"} / '
                                        f'{item["field"]}: {item["message"]}' for item in problems]})
    return links, variants, values


@transaction.atomic
def approve_campaign(
    campaign: Campaign,
    *,
    actor=None,
    request=None,
    expected_copy_revision=None,
) -> Campaign:
    """PENDING_APPROVAL -> APPROVED. Takes template snapshots and audience count."""
    campaign = _lock_campaign(campaign)
    if campaign.status != CampaignStatus.PENDING_APPROVAL:
        raise Conflict("Only pending-approval campaigns can be approved.")

    _check_transition(campaign, CampaignStatus.APPROVED, "")
    if not campaign.segment_id or not campaign.segment.is_active:
        raise ValidationError({"segment": "Choose an active segment before approving."})
    links, variants, values = _get_links_for_approval(campaign)
    if expected_copy_revision:
        from .approval import copy_revision
        if expected_copy_revision != copy_revision(links, False, variants, values):
            raise Conflict("Included copy changed. Close this dialog, refresh the campaign, and review the updated copy.",
                           code="approval_copy_changed")

    # --- Audience count snapshot (live matching count of the segment) ---
    audience_count = 0
    if campaign.segment_id:
        # Compute the live eligible count via the segment rule engine.
        from apps.segments.services import apply_segment_rules
        from apps.audience.models import AudienceMember

        audience_count = apply_segment_rules(
            AudienceMember.objects.all(), campaign.segment.rules or {}
        ).count()

    # --- Template snapshot integration point (Day 5) ---
    with transaction.atomic():
        for ct in links:
            ct.variant_snapshots = variants[ct.pk]
            original = ct.variant_snapshots[ct.language_id]
            ct.subject_snapshot = original["subject"]
            ct.content_snapshot = original["body"]
            ct.template_name = ct.template.name
            ct.channel_hint_snapshot = ct.template.channel_hint
            ct.snapshot_at = timezone.now()
            ct.save(
                update_fields=[
                    "subject_snapshot",
                    "content_snapshot",
                    "template_name",
                    "channel_hint_snapshot",
                    "snapshot_at",
                    "variant_snapshots",
                ]
            )

        old_status = campaign.status
        campaign.status = CampaignStatus.APPROVED
        campaign.approved_by = actor
        campaign.approved_at = timezone.now()
        campaign.render_values_snapshot = values
        campaign.status_reason = ""
        campaign.audience_count_snapshot = audience_count
        campaign.updated_by = actor
        campaign.save()
    _log_status_change(
        campaign,
        from_status=old_status,
        to_status=CampaignStatus.APPROVED,
        actor=actor,
        request=request,
        note="Campaign approved. Template and audience snapshots captured.",
    )
    record_audit_event(
        action=AuditAction.CAMPAIGN_APPROVE,
        actor=actor,
        entity_type=ENTITY_TYPE,
        entity_id=str(campaign.pk),
        changes={
            "status": CampaignStatus.APPROVED,
            "audience_count_snapshot": audience_count,
            "template_snapshot_status": "captured",
        },
        request=request,
    )
    return campaign


@transaction.atomic
def reject_campaign(
    campaign: Campaign,
    *,
    reason: str,
    actor=None,
    request=None,
) -> Campaign:
    """PENDING_APPROVAL -> DRAFT (reject/send back). Reason required."""
    campaign = _lock_campaign(campaign)
    if campaign.status != CampaignStatus.PENDING_APPROVAL:
        raise Conflict("Only pending-approval campaigns can be rejected.")
    _check_transition(campaign, CampaignStatus.DRAFT, reason)

    with transaction.atomic():
        old_status = campaign.status
        campaign.status = CampaignStatus.DRAFT
        campaign.submitted_at = None
        campaign.approved_by = None
        campaign.approved_at = None
        campaign.audience_count_snapshot = None
        campaign.status_reason = (reason or "").strip()
        campaign.updated_by = actor
        campaign.save()
    _log_status_change(
        campaign,
        from_status=old_status,
        to_status=CampaignStatus.DRAFT,
        actor=actor,
        request=request,
        note=(reason or "").strip(),
    )
    record_audit_event(
        action=AuditAction.CAMPAIGN_REJECT,
        actor=actor,
        entity_type=ENTITY_TYPE,
        entity_id=str(campaign.pk),
        changes={
            "status": CampaignStatus.DRAFT,
            "reason": (reason or "").strip(),
        },
        request=request,
    )
    return campaign


@transaction.atomic
def revert_campaign(
    campaign: Campaign,
    *,
    reason: str,
    actor=None,
    request=None,
) -> Campaign:
    """APPROVED -> DRAFT. Reason required; clears snapshots."""
    campaign = _lock_campaign(campaign)
    if campaign.status not in {CampaignStatus.APPROVED, CampaignStatus.CANCELLED}:
        raise Conflict("Only approved or cancelled campaigns can be reverted to draft.")
    _check_transition(campaign, CampaignStatus.DRAFT, reason)
    from .distribution_schedules import has_open_runs

    if has_open_runs(campaign):
        raise Conflict("Cancel pending distribution before reverting approval.", code="open_schedule")

    # Clear template snapshots (PRD A3): editing a template later must not
    # silently change an approved campaign; reverting clears the snapshot.
    CampaignTemplate.objects.filter(campaign=campaign).update(
        subject_snapshot="",
        content_snapshot="",
        variant_snapshots={},
        snapshot_at=None,
    )

    with transaction.atomic():
        old_status = campaign.status
        campaign.status = CampaignStatus.DRAFT
        campaign.approved_by = None
        campaign.approved_at = None
        campaign.render_values_snapshot = None
        campaign.audience_count_snapshot = None
        campaign.status_reason = (reason or "").strip()
        campaign.updated_by = actor
        campaign.save()
    _log_status_change(
        campaign,
        from_status=old_status,
        to_status=CampaignStatus.DRAFT,
        actor=actor,
        request=request,
        note=(reason or "").strip(),
    )
    record_audit_event(
        action=AuditAction.CAMPAIGN_REVERT,
        actor=actor,
        entity_type=ENTITY_TYPE,
        entity_id=str(campaign.pk),
        changes={
            "status": CampaignStatus.DRAFT,
            "reason": (reason or "").strip(),
            "snapshots_cleared": True,
        },
        request=request,
    )
    return campaign


@transaction.atomic
def cancel_campaign(
    campaign: Campaign,
    *,
    reason: str,
    actor=None,
    request=None,
) -> Campaign:
    """DRAFT/PENDING_APPROVAL/APPROVED -> CANCELLED. Reason required."""
    campaign = _lock_campaign(campaign)
    if campaign.status not in {
        CampaignStatus.DRAFT,
        CampaignStatus.PENDING_APPROVAL,
        CampaignStatus.APPROVED,
    }:
        raise Conflict("Only non-terminal campaigns can be cancelled.")
    _check_transition(campaign, CampaignStatus.CANCELLED, reason)

    from .distribution_schedules import cancel_open_schedules_locked

    cancel_open_schedules_locked(campaign, request)

    with transaction.atomic():
        old_status = campaign.status
        campaign.status = CampaignStatus.CANCELLED
        campaign.status_reason = (reason or "").strip()
        campaign.updated_by = actor
        campaign.save()
    _log_status_change(
        campaign,
        from_status=old_status,
        to_status=CampaignStatus.CANCELLED,
        actor=actor,
        request=request,
        note=(reason or "").strip(),
    )
    record_audit_event(
        action=AuditAction.CAMPAIGN_CANCEL,
        actor=actor,
        entity_type=ENTITY_TYPE,
        entity_id=str(campaign.pk),
        changes={
            "status": CampaignStatus.CANCELLED,
            "reason": (reason or "").strip(),
        },
        request=request,
    )
    return campaign


# ---------------------------------------------------------------------------
# Template linkage (integration point; Day 5 will wire message_templates FK)
# ---------------------------------------------------------------------------

def _resolve_language(value):
    """Resolve a language by code or primary key (Day 5 will pass a FK)."""
    from apps.masters.models import Language

    if isinstance(value, Language):
        return value
    language = Language.objects.filter(code=str(value)).first()
    if language is None and str(value).isdigit():
        language = Language.objects.filter(pk=int(value)).first()
    if language is None:
        raise ValidationError({"language": "Language does not exist."})
    return language


@transaction.atomic
def link_template(
    campaign: Campaign,
    template_id: int,
    language_id=None,
    *,
    is_default: bool = False,
    content_review: ContentReview | None = None,
    actor=None,
    request=None,
) -> CampaignTemplate:
    """Link a template to a campaign (draft only)."""
    campaign = _lock_campaign(campaign)
    if campaign.status not in COPY_EDITABLE_STATUSES:
        raise Conflict("Templates can only be linked before campaign approval.")

    from apps.templates.models import MessageTemplate

    try:
        template = MessageTemplate.objects.select_related("language").get(pk=template_id)
    except MessageTemplate.DoesNotExist:
        raise NotFound("Template does not exist.")

    if not template.is_active:
        raise Conflict("Inactive templates cannot be newly linked to campaigns.")

    language = template.language
    if language_id:
        provided_lang = _resolve_language(language_id)
        if provided_lang.pk != language.pk:
            raise ValidationError({"language": "Template language does not match provided language."})

    if CampaignTemplate.objects.filter(campaign=campaign, template_id=template_id).exists():
        raise Conflict("This template is already linked to the campaign.")
    if CampaignTemplate.objects.filter(campaign=campaign, language=language, channel_hint_snapshot=template.channel_hint).exists():
        raise Conflict("A template for this channel and language is already linked.")

    # If first template linked or explicitly requested, set as default
    is_first = not CampaignTemplate.objects.filter(campaign=campaign).exists()
    if is_first or is_default:
        is_default = True
        CampaignTemplate.objects.filter(campaign=campaign, is_default=True).update(is_default=False)

    with transaction.atomic():
        ct = CampaignTemplate.objects.create(
            campaign=campaign,
            template=template,
            content_review=content_review,
            template_name=template.name,
            channel_hint_snapshot=template.channel_hint,
            language=language,
            is_default=is_default,
        )
    record_audit_event(
        action=AuditAction.CAMPAIGN_TEMPLATE_LINK,
        actor=actor,
        entity_type=ENTITY_TYPE,
        entity_id=str(campaign.pk),
        changes={"template_id": template_id, "language": language.code, "is_default": is_default},
        request=request,
    )
    return ct


@transaction.atomic
def set_default_template(
    campaign: Campaign,
    template_id: int,
    *,
    actor=None,
    request=None,
) -> CampaignTemplate:
    """Mark a linked template as the campaign default (draft only)."""
    campaign = _lock_campaign(campaign)
    if campaign.status not in COPY_EDITABLE_STATUSES:
        raise Conflict("Templates can only be changed before campaign approval.")
    ct = CampaignTemplate.objects.filter(
        campaign=campaign, template_id=template_id
    ).first()
    if ct is None:
        raise NotFound("Template is not linked to this campaign.")
    with transaction.atomic():
        CampaignTemplate.objects.filter(campaign=campaign, is_default=True).update(
            is_default=False
        )
        ct.is_default = True
        ct.save(update_fields=["is_default"])
    record_audit_event(
        action=AuditAction.CAMPAIGN_TEMPLATE_LINK,
        actor=actor,
        entity_type=ENTITY_TYPE,
        entity_id=str(campaign.pk),
        changes={"template_id": template_id, "is_default": True},
        request=request,
    )
    return ct


@transaction.atomic
def unlink_template(
    campaign: Campaign,
    template_id: int,
    *,
    actor=None,
    request=None,
) -> None:
    """Unlink a template (draft only)."""
    campaign = _lock_campaign(campaign)
    if campaign.status not in COPY_EDITABLE_STATUSES:
        raise Conflict("Templates can only be unlinked before campaign approval.")
    ct = CampaignTemplate.objects.filter(campaign=campaign, template_id=template_id).first()
    if not ct:
        raise NotFound("Template is not linked to this campaign.")
    was_default = ct.is_default
    ct.delete()
    if was_default:
        # Promote another linked template to default automatically (PRD 9.8).
        remaining = CampaignTemplate.objects.filter(campaign=campaign).first()
        if remaining:
            remaining.is_default = True
            remaining.save(update_fields=["is_default"])
    record_audit_event(
        action=AuditAction.CAMPAIGN_TEMPLATE_UNLINK,
        actor=actor,
        entity_type=ENTITY_TYPE,
        entity_id=str(campaign.pk),
        changes={"template_id": template_id, "was_default": was_default},
        request=request,
    )


# ---------------------------------------------------------------------------
# AI Campaign Content Generation (Milestone 2 Phase 2)
# ---------------------------------------------------------------------------

class AIServiceThrottled(Throttled):
    """Rate limit exceeded on upstream AI service (429 with Retry-After)."""

    def __init__(self, wait=60, detail=None, code=None):
        super().__init__(wait=wait, detail=detail, code=code)


class AIServiceBadGateway(APIException):
    status_code = 502
    default_detail = "Internal AI service returned an invalid response or authentication error."
    default_code = "bad_gateway"


class AIServiceUnavailable(APIException):
    status_code = 503
    default_detail = "AI content generation service is temporarily unavailable."
    default_code = "service_unavailable"


class AIServiceTimeout(APIException):
    status_code = 504
    default_detail = "AI content generation service request timed out."
    default_code = "gateway_timeout"


def generate_campaign_content(
    campaign: Campaign,
    *,
    instructions: str = "",
    action_type: str = "generate",
    channels: list[str] | None = None,
    tone: str = "informative",
    prompt_type: str | None = None,
    actor=None,
    request=None,
) -> dict:
    """
    Generate structured campaign messages and channel variants via the AI service.

    Enforces:
    - Campaign must be in DRAFT status.
    - Campaign brief and a coarse audience group without audience member records.
    - Internal service-token authentication and explicit timeout.
    - Rate limit propagation (429 Retry-After, no retries).
    - Structured response returned to the caller for validation and persistence.
    """
    import json
    import socket
    import urllib.error
    import urllib.request
    from django.conf import settings

    if campaign.status not in COPY_EDITABLE_STATUSES:
        raise ValidationError({"detail": "AI content generation is only allowed before campaign approval."})

    # 1. Assemble the campaign brief and use only an aggregate audience profile.
    # Combine title, description, and objectives for rich generation context
    context_parts: list[str] = []
    if campaign.title:
        context_parts.append(f"Title: {campaign.title}")
    if campaign.description and campaign.description.strip():
        context_parts.append(f"Description: {campaign.description.strip()[:2500]}")
    if campaign.objectives and campaign.objectives.strip():
        context_parts.append(f"Objectives: {campaign.objectives.strip()}")

    base_objective = "\n".join(context_parts) if context_parts else campaign.title
    if len(base_objective) < 5:
        base_objective = f"Public communication for {campaign.title}"

    key_points: list[str] = []
    if action_type == "shorten":
        key_points.append(
            "CRITICAL: Make the message significantly shorter, more concise, and direct while preserving all essential dates, requirements, and contact info."
        )
    elif action_type == "expand":
        key_points.append(
            "CRITICAL: Provide a comprehensive, expanded message with detailed context, step-by-step instructions, and thorough guidance."
        )
    elif action_type == "regenerate":
        key_points.append(
            "CRITICAL: Generate a fresh, alternative creative framing and variation of this communication with compelling phrasing."
        )

    if instructions and instructions.strip():
        key_points.append(f"User instructions: {instructions.strip()}")

    audience_profile = None
    if campaign.segment:
        audience_profile = {
            "target_group": build_audience_profile(campaign.segment)["group"].replace("_", " "),
            "language": "en",
        }

    selected_channels = channels or ["EMAIL", "SMS", "WHATSAPP"]

    payload = {
        "objective": base_objective[:5000],
        "category": campaign.category,
        "audience_profile": audience_profile,
        "channels": selected_channels,
        "tone": tone or "informative",
        "key_points": key_points if key_points else None,
    }
    if prompt_type is not None:
        payload["prompt_type"] = prompt_type

    # 2. Call FastAPI AI Service with service-token and explicit timeout
    ai_url = f"{getattr(settings, 'AI_SERVICE_URL', 'http://ai-service:8001').rstrip('/')}/v1/generate"
    token = getattr(settings, "AI_SERVICE_TOKEN", "sandesh-ai-service-token-dev-secret")
    timeout = getattr(settings, "AI_SERVICE_TIMEOUT_SECONDS", 30.0)

    req = urllib.request.Request(
        ai_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-Service-Token": token,
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            res_data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as http_err:
        status_code = http_err.code
        upstream_code = None
        with http_err:
            try:
                error = json.loads(http_err.read(4096))
                detail = error.get("detail") if isinstance(error, dict) else None
                if isinstance(detail, dict):
                    upstream_code = detail.get("code")
            except (OSError, ValueError):
                pass
        if status_code == 429:
            upstream_quota = upstream_code == "gemini_quota_exhausted"
            try:
                wait_sec = max(1, int(http_err.headers.get("Retry-After", "")))
            except ValueError:
                wait_sec = None if upstream_quota else 60
            if upstream_quota:
                raise AIServiceThrottled(
                    wait=wait_sec,
                    detail="Gemini’s project quota or rate limit is exhausted. Check Gemini API usage and try again when quota is available.",
                    code=upstream_code,
                ) from http_err
            raise AIServiceThrottled(
                wait=wait_sec,
                detail="SANDESH’s Gemini request limit is reached. Please wait before trying again.",
            )
        elif status_code in (401, 403):
            raise AIServiceBadGateway("Failed to authenticate with internal AI service.")
        elif status_code in (400, 422):
            raise ValidationError({"detail": "AI service rejected the generation input."})
        elif status_code == 504:
            raise AIServiceTimeout("Gemini took too long to generate copy. Try again.", code="gemini_timeout") from http_err
        elif status_code == 503:
            messages = {
                "gemini_configuration": "Gemini generation is unavailable. Ask an administrator to check the API key and model access.",
                "gemini_unavailable": "Gemini is temporarily unavailable. Try again in a moment.",
                "gemini_limiter_unavailable": "The Gemini request limiter is temporarily unavailable. Try again in a moment.",
            }
            if isinstance(upstream_code, str) and upstream_code in messages:
                raise AIServiceUnavailable(messages[upstream_code], code=upstream_code) from http_err
            raise AIServiceUnavailable() from http_err
        else:
            raise AIServiceBadGateway()
    except ValueError as exc:
        raise AIServiceBadGateway() from exc
    except (urllib.error.URLError, TimeoutError, socket.timeout) as net_err:
        if isinstance(getattr(net_err, "reason", None), socket.timeout) or isinstance(net_err, TimeoutError):
            raise AIServiceTimeout("AI service request timed out.")
        raise AIServiceBadGateway("Could not connect to internal AI service.")

    record_audit_event(
        action=AuditAction.CAMPAIGN_AI_GENERATE,
        actor=actor,
        entity_type=ENTITY_TYPE,
        entity_id=str(campaign.pk),
        changes={
            "action_type": action_type,
            "channels": selected_channels,
            "tone": tone,
        },
        request=request,
    )

    return res_data

