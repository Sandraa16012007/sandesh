"""
Service layer for audience members.

All writes funnel through these helpers so audit logging and duplicate
detection stay consistent between the API, admin and future import jobs.
Duplicate detection is defensive: the serializer performs a friendly
pre-check, and the database partial unique indexes are the concurrency
backstop (PRD Section 10.7).
"""
from __future__ import annotations

from typing import Any, Iterable, Optional

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit_logs.constants import AuditAction
from apps.audit_logs.services import record_audit_event

from .exceptions import DuplicateContactError
from .models import AudienceMember

ENTITY_TYPE = "audience_member"


def _find_duplicate_field(
    *, email: Optional[str], phone: Optional[str], exclude_pk: Optional[int] = None
) -> Optional[str]:
    qs = AudienceMember.objects.all()
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    if email and qs.filter(email__iexact=email).exists():
        return "email"
    if phone and qs.filter(phone=phone).exists():
        return "phone"
    return None


def _raise_duplicate(
    *, email: Optional[str], phone: Optional[str], exclude_pk: Optional[int] = None
) -> None:
    field = _find_duplicate_field(email=email, phone=phone, exclude_pk=exclude_pk)
    if field is None:
        # Unknown collision (e.g. a constraint we do not model yet).
        field = "email" if email else "phone"
        raise DuplicateContactError(
            field, "An audience member with these contact details already exists."
        )
    if field == "email":
        raise DuplicateContactError(
            "email", "An audience member with this email address already exists."
        )
    raise DuplicateContactError(
        "phone", "An audience member with this phone number already exists."
    )


def _audit(
    action: str,
    member: AudienceMember,
    *,
    actor: Any = None,
    request: Any = None,
    changes: Optional[dict] = None,
) -> None:
    record_audit_event(
        action=action,
        actor=actor,
        entity_type=ENTITY_TYPE,
        entity_id=str(member.pk),
        changes=changes or {},
        request=request,
    )


def create_audience_member(
    validated_data: dict, *, actor: Any = None, request: Any = None
) -> AudienceMember:
    data = dict(validated_data)
    data["created_by"] = actor

    try:
        with transaction.atomic():
            member = AudienceMember(**data)
            member.save()
    except IntegrityError as exc:
        _raise_duplicate(
            email=data.get("email"),
            phone=data.get("phone"),
        )
        raise exc  # pragma: no cover - _raise_duplicate always raises

    _audit(
        AuditAction.AUDIENCE_CREATE,
        member,
        actor=actor,
        request=request,
        changes={"full_name": member.full_name},
    )
    return member


def update_audience_member(
    member: AudienceMember,
    validated_data: dict,
    *,
    actor: Any = None,
    request: Any = None,
) -> AudienceMember:
    changed = sorted(validated_data.keys())

    try:
        with transaction.atomic():
            for field, value in validated_data.items():
                setattr(member, field, value)
            member.save()
    except IntegrityError as exc:
        _raise_duplicate(
            email=validated_data.get("email", member.email),
            phone=validated_data.get("phone", member.phone),
            exclude_pk=member.pk,
        )
        raise exc  # pragma: no cover

    _audit(
        AuditAction.AUDIENCE_UPDATE,
        member,
        actor=actor,
        request=request,
        changes={"fields": changed},
    )
    return member


def set_audience_status(
    member: AudienceMember,
    *,
    is_active: bool,
    actor: Any = None,
    request: Any = None,
) -> AudienceMember:
    if member.is_active != is_active:
        member.is_active = is_active
        member.save(update_fields=["is_active", "deactivated_at", "updated_at"])
        _audit(
            AuditAction.AUDIENCE_ACTIVATE
            if is_active
            else AuditAction.AUDIENCE_DEACTIVATE,
            member,
            actor=actor,
            request=request,
        )
    return member


def set_audience_opt_out(
    member: AudienceMember,
    *,
    is_unsubscribed: bool = True,
    actor: Any = None,
    request: Any = None,
) -> AudienceMember:
    if member.is_unsubscribed != is_unsubscribed:
        member.is_unsubscribed = is_unsubscribed
        member.save(update_fields=["is_unsubscribed", "unsubscribed_at", "updated_at"])
        _audit(
            AuditAction.AUDIENCE_OPT_OUT
            if is_unsubscribed
            else AuditAction.AUDIENCE_OPT_IN,
            member,
            actor=actor,
            request=request,
        )
    return member


def bulk_set_audience_status(
    ids: Iterable[int],
    *,
    is_active: bool,
    actor: Any = None,
    request: Any = None,
) -> int:
    """Activate/deactivate up to 500 members in one statement (PRD 10.7)."""
    now = timezone.now()
    qs = AudienceMember.objects.filter(pk__in=list(ids))
    with transaction.atomic():
        updated = qs.update(
            is_active=is_active,
            deactivated_at=None if is_active else now,
            updated_at=now,
        )
    record_audit_event(
        action=AuditAction.AUDIENCE_BULK_STATUS,
        actor=actor,
        entity_type=ENTITY_TYPE,
        entity_id="",
        changes={
            "count": updated,
            "is_active": is_active,
            "ids": list(ids)[:500],
        },
        request=request,
    )
    return updated


def delete_audience_member(
    member: AudienceMember, *, actor: Any = None, request: Any = None
) -> None:
    member_id = member.pk
    with transaction.atomic():
        member.delete()
        record_audit_event(
            action=AuditAction.AUDIENCE_DELETE,
            actor=actor,
            entity_type=ENTITY_TYPE,
            entity_id=str(member_id),
            request=request,
        )
