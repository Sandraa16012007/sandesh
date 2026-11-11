"""
Segment services: rule evaluation, preview, breakdowns, reach counts and CRUD.

Implements PRD Sections 9.7 (segment rules schema v1) and 10.8 (segment API).

Rule semantics
--------------
- Mandatory eligibility (`is_active=true`, `consent_given=true`,
  `is_unsubscribed=false`) is always applied independently of the caller's
  rules and can never be removed or overridden via JSON (PRD 8.4).
- Across filter keys: AND. Within a list-valued key: OR.
- Empty / missing rules match every eligible member ("all eligible").
- `engagement` is evaluated but is a placeholder until Milestone 3 populates
  the engagement fields; the UI renders that control disabled.

Channel reach is reported via `consent_email` / `consent_sms` /
`consent_whatsapp`.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Optional

from django.db import transaction
from django.db.models import Count, F, Q
from django.db.models.functions import Lower
from django.utils import timezone

from apps.audit_logs.constants import AuditAction
from apps.audit_logs.services import record_audit_event
from apps.audience.models import AudienceMember, Gender
from apps.audience.utils import shift_years
from apps.masters.models import District, Language, Occupation, State
from apps.organizations.models import Department

from .models import Segment

ENTITY_TYPE = "segment"


# ---------------------------------------------------------------------------
# Rule evaluation / query builder
# ---------------------------------------------------------------------------

def _department_descendant_ids(department: Department) -> set[int]:
    """Collect a department and every descendant ID (breadth-first)."""
    ids: set[int] = {department.pk}
    seen: set[int] = {department.pk}
    queue: list[Department] = [department]
    while queue:
        current = queue.pop(0)
        for child in current.children.all():
            if child.pk not in seen:
                seen.add(child.pk)
                ids.add(child.pk)
                queue.append(child)
    return ids


def apply_segment_rules(queryset, rules: Optional[dict]):
    """
    Apply segment filter rules to an ``AudienceMember`` queryset.

    Mandatory eligibility is applied first and can never be lifted by the
    rules, so callers can safely pass an unfiltered queryset.
    """
    filters = rules.get("filters") or {} if isinstance(rules, dict) else {}
    today: date = timezone.localdate()

    # --- Mandatory eligibility: always applied, never overridable (PRD 8.4). ---
    queryset = queryset.eligible()

    # --- Age range (derived from date_of_birth) --- #
    age_min = filters.get("age_min")
    age_max = filters.get("age_max")
    if age_min is not None:
        queryset = queryset.filter(
            date_of_birth__isnull=False,
            date_of_birth__lte=shift_years(today, -int(age_min)),
        )
    if age_max is not None:
        queryset = queryset.filter(
            date_of_birth__isnull=False,
            date_of_birth__gt=shift_years(today, -(int(age_max) + 1)),
        )

    # --- Genders: OR within the list --- #
    genders = filters.get("genders") or []
    if genders:
        queryset = queryset.filter(gender__in=[str(g).upper() for g in genders])

    # --- Preferred languages: OR within the list (language codes) --- #
    languages = filters.get("languages") or []
    if languages:
        queryset = queryset.filter(preferred_language__code__in=languages)

    # --- State IDs: OR within the list --- #
    state_ids = filters.get("state_ids") or []
    if state_ids:
        queryset = queryset.filter(state_id__in=[int(s) for s in state_ids])

    # --- District IDs: OR within the list --- #
    district_ids = filters.get("district_ids") or []
    if district_ids:
        queryset = queryset.filter(district_id__in=[int(d) for d in district_ids])

    # --- Cities: OR within the list, case-insensitive exact --- #
    cities = filters.get("cities") or []
    if cities:
        queryset = queryset.annotate(_lower_city=Lower("city")).filter(
            _lower_city__in=[str(c).lower() for c in cities]
        )

    # --- Occupation IDs: OR within the list --- #
    occupation_ids = filters.get("occupation_ids") or []
    if occupation_ids:
        queryset = queryset.filter(occupation_id__in=[int(o) for o in occupation_ids])

    # --- Department IDs: OR within the list, optional sub-departments --- #
    department_ids = filters.get("department_ids") or []
    include_sub = bool(filters.get("include_sub_departments", False))
    if department_ids:
        dept_ids: set[int] = set()
        for did in department_ids:
            try:
                dept = Department.objects.only("pk").get(pk=int(did))
            except (Department.DoesNotExist, ValueError, TypeError):
                continue
            dept_ids.add(int(did))
            if include_sub:
                dept_ids.update(_department_descendant_ids(dept))
        if dept_ids:
            queryset = queryset.filter(department_id__in=sorted(dept_ids))

    # --- Engagement: placeholder, evaluated but yields no useful results yet --- #
    engagement = filters.get("engagement") or {}
    if engagement:
        min_score = engagement.get("min_score")
        max_score = engagement.get("max_score")
        if min_score is not None:
            queryset = queryset.filter(engagement_score__gte=int(min_score))
        if max_score is not None:
            queryset = queryset.filter(engagement_score__lte=int(max_score))
        engaged_within = engagement.get("engaged_within_days")
        if engaged_within is not None:
            cutoff = today - timedelta(days=int(engaged_within))
            queryset = queryset.filter(last_engaged_at__date__gte=cutoff)
        if bool(engagement.get("never_engaged", False)):
            queryset = queryset.filter(last_engaged_at__isnull=True)

    return queryset


# ---------------------------------------------------------------------------
# Preview / breakdowns / reach counts
# ---------------------------------------------------------------------------

def segment_preview(rules: Optional[dict]) -> dict:
    """
    Count and breakdowns for a set of rules without saving a segment.

    Returns ``{"count", "by_language", "by_state", "reach_by_channel"}``.
    """
    queryset = apply_segment_rules(AudienceMember.objects.all(), rules or {})
    base = queryset.order_by()

    count = base.count()

    by_language = list(
        base.exclude(preferred_language__isnull=True)
        .values(code=F("preferred_language__code"), name=F("preferred_language__name"))
        .annotate(count=Count("id"))
        .order_by("-count", "name")
    )
    by_state = list(
        base.values("state_id", "state__name")
        .annotate(count=Count("id"))
        .order_by("-count", "state__name")
    )
    by_state = [
        {"id": row["state_id"], "name": row["state__name"], "count": row["count"]}
        for row in by_state
    ]

    reach_by_channel = {
        "email": base.filter(consent_email=True).count(),
        "sms": base.filter(consent_sms=True).count(),
        "whatsapp": base.filter(consent_whatsapp=True).count(),
    }

    return {
        "count": count,
        "by_language": by_language,
        "by_state": by_state,
        "reach_by_channel": reach_by_channel,
    }


def segment_members_queryset(rules: Optional[dict]):
    """Eligible members matching the rules, ordered newest first (for sampling)."""
    return apply_segment_rules(AudienceMember.objects.with_related(), rules or {})


# ---------------------------------------------------------------------------
# Segment CRUD
# ---------------------------------------------------------------------------

def _check_campaign_usage(segment: Segment) -> bool:
    """
    Return True if any campaign references this segment.

    The campaigns app is not built yet, so this safely returns False and is
    ready to be wired to ``apps.campaigns.models.Campaign`` once it exists.
    """
    try:
        from apps.campaigns.models import Campaign  # noqa: WPS433
    except ImportError:
        return False
    return Campaign.objects.filter(segment=segment).exists()


def _audit(action: str, segment: Segment, *, actor=None, request=None, changes=None):
    record_audit_event(
        action=action,
        actor=actor,
        entity_type=ENTITY_TYPE,
        entity_id=str(segment.pk),
        changes=changes or {},
        request=request,
    )


def recompute_segment_count(segment: Segment) -> Segment:
    """Recompute and cache ``last_count`` / ``last_count_at`` for a segment."""
    count = apply_segment_rules(AudienceMember.objects.all(), segment.rules or {}).count()
    segment.last_count = count
    segment.last_count_at = timezone.now()
    segment.save(update_fields=["last_count", "last_count_at", "updated_at"])
    return segment


def create_segment(validated_data: dict, *, actor=None, request=None) -> Segment:
    with transaction.atomic():
        segment = Segment(**validated_data)
        segment.created_by = actor
        segment.updated_by = actor
        segment.save()
    _audit(
        AuditAction.SEGMENT_CREATE,
        segment,
        actor=actor,
        request=request,
        changes={"name": segment.name},
    )
    recompute_segment_count(segment)
    segment.refresh_from_db()
    return segment


def update_segment(
    segment: Segment,
    validated_data: dict,
    *,
    actor=None,
    request=None,
) -> Segment:
    changed = sorted(validated_data.keys())
    with transaction.atomic():
        for field, value in validated_data.items():
            setattr(segment, field, value)
        segment.updated_by = actor
        segment.save()
    _audit(
        AuditAction.SEGMENT_UPDATE,
        segment,
        actor=actor,
        request=request,
        changes={"fields": changed},
    )
    if "rules" in validated_data or "is_active" in validated_data:
        recompute_segment_count(segment)
        segment.refresh_from_db()
    return segment


def archive_segment(
    segment: Segment, *, actor=None, request=None
) -> Segment:
    """Archive (deactivate) a segment. Archived segments cannot be selected for campaigns."""
    if segment.is_active:
        segment.is_active = False
        segment.save(update_fields=["is_active", "updated_at"])
        _audit(
            AuditAction.SEGMENT_ARCHIVE,
            segment,
            actor=actor,
            request=request,
        )
    recompute_segment_count(segment)
    segment.refresh_from_db()
    return segment


def restore_segment(
    segment: Segment, *, actor=None, request=None
) -> Segment:
    """Restore an archived segment."""
    if not segment.is_active:
        segment.is_active = True
        segment.save(update_fields=["is_active", "updated_at"])
        _audit(
            AuditAction.SEGMENT_UPDATE,
            segment,
            actor=actor,
            request=request,
            changes={"is_active": True},
        )
    recompute_segment_count(segment)
    segment.refresh_from_db()
    return segment


def delete_segment(
    segment: Segment, *, actor=None, request=None
) -> None:
    """Hard-delete a segment; raises if it is in use by any campaign (409)."""
    if _check_campaign_usage(segment):
        from rest_framework.exceptions import Conflict

        raise Conflict("Segment is in use by one or more campaigns and cannot be deleted.")
    segment_id = segment.pk
    name = segment.name
    with transaction.atomic():
        segment.delete()
        _audit(
            AuditAction.SEGMENT_DELETE,
            segment,
            actor=actor,
            request=request,
            changes={"name": name, "id": str(segment_id)},
        )


def duplicate_segment(
    segment: Segment, *, actor=None, request=None
) -> Segment:
    """Duplicate a segment as 'Copy of <name>' with the same rules."""
    new_segment = Segment(
        name=f"Copy of {segment.name}",
        description=segment.description,
        rules=dict(segment.rules or {}),
        rules_version=segment.rules_version,
        is_active=segment.is_active,
        created_by=actor,
        updated_by=actor,
    )
    with transaction.atomic():
        new_segment.save()
    _audit(
        AuditAction.SEGMENT_DUPLICATE,
        new_segment,
        actor=actor,
        request=request,
        changes={"source_segment_id": str(segment.pk), "name": new_segment.name},
    )
    recompute_segment_count(new_segment)
    new_segment.refresh_from_db()
    return new_segment
