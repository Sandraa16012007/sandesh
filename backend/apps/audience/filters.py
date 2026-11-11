"""
Server-side filtering for `GET /audience` (PRD Sections 9.5 and 10.7).

Age filters translate to date-of-birth ranges so members without a DOB are
excluded whenever an age bound is supplied:

    age_min = N  ->  dob <= today - N years
    age_max = M  ->  dob >  today - (M + 1) years
"""
from __future__ import annotations

import re
from datetime import date

from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.masters.models import State

from .models import AudienceMember
from .utils import shift_years

TRUE_VALUES = {"true", "1", "yes"}
FALSE_VALUES = {"false", "0", "no"}

ORDERING_MAP = {
    "full_name": "full_name",
    "created_at": "created_at",
    "date_of_birth": "date_of_birth",
    "state": "state__name",
    "updated_at": "updated_at",
    "email": "email",
}
DEFAULT_ORDERING = "-created_at"


def _bool_param(params, name: str):
    raw = params.get(name)
    if raw is None or raw == "":
        return None
    value = raw.strip().lower()
    if value in TRUE_VALUES:
        return True
    if value in FALSE_VALUES:
        return False
    raise ValidationError({name: ["Expected a boolean value (true/false)."]})


def _int_param(params, name: str):
    raw = params.get(name)
    if raw is None or raw == "":
        return None
    try:
        return int(raw)
    except (TypeError, ValueError) as exc:
        raise ValidationError({name: ["Expected an integer value."]}) from exc


def _date_param(params, name: str):
    raw = params.get(name)
    if raw is None or raw == "":
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError as exc:
        raise ValidationError({name: ["Expected an ISO date (YYYY-MM-DD)."]}) from exc


def _resolve_state(value: str):
    if value.isdigit():
        return State.objects.filter(pk=int(value)).first()
    return State.objects.filter(code__iexact=value).first()


def apply_audience_filters(queryset, params) -> "queryset":
    search = (params.get("search") or "").strip()
    if search:
        digits = re.sub(r"\D", "", search)
        query = Q(full_name__icontains=search) | Q(email__icontains=search)
        if digits:
            query |= Q(phone__icontains=digits)
        queryset = queryset.filter(query)

    state_value = (params.get("state") or "").strip()
    if state_value:
        state = _resolve_state(state_value)
        queryset = queryset.filter(state=state) if state else queryset.none()

    district_value = (params.get("district") or "").strip()
    if district_value:
        if district_value.isdigit():
            queryset = queryset.filter(district_id=int(district_value))
        else:
            queryset = queryset.filter(district__name__iexact=district_value)

    city = (params.get("city") or "").strip()
    if city:
        queryset = queryset.filter(city__icontains=city)

    language = (params.get("language") or "").strip()
    if language:
        queryset = queryset.filter(preferred_language_id__iexact=language)

    gender = (params.get("gender") or "").strip()
    if gender:
        queryset = queryset.filter(gender=gender.upper())

    occupation = _int_param(params, "occupation")
    if occupation is not None:
        queryset = queryset.filter(occupation_id=occupation)

    department = _int_param(params, "department")
    if department is not None:
        queryset = queryset.filter(department_id=department)

    age_min = _int_param(params, "age_min")
    age_max = _int_param(params, "age_max")
    if age_min is not None and age_max is not None and age_min > age_max:
        raise ValidationError({"age_min": ["age_min cannot be greater than age_max."]})

    today = timezone.localdate()
    if age_min is not None:
        queryset = queryset.filter(
            date_of_birth__isnull=False,
            date_of_birth__lte=shift_years(today, -age_min),
        )
    if age_max is not None:
        queryset = queryset.filter(
            date_of_birth__isnull=False,
            date_of_birth__gt=shift_years(today, -(age_max + 1)),
        )

    for name in ("is_active", "consent_given", "is_unsubscribed"):
        value = _bool_param(params, name)
        if value is not None:
            queryset = queryset.filter(**{name: value})

    source = (params.get("source") or "").strip()
    if source:
        queryset = queryset.filter(source=source.upper())

    created_from = _date_param(params, "created_from")
    if created_from is not None:
        queryset = queryset.filter(created_at__date__gte=created_from)

    created_to = _date_param(params, "created_to")
    if created_to is not None:
        queryset = queryset.filter(created_at__date__lte=created_to)

    return queryset


def apply_audience_ordering(queryset, params):
    raw = (params.get("ordering") or "").strip()
    if not raw:
        return queryset.order_by(DEFAULT_ORDERING, "-id")

    field = raw.lstrip("-")
    mapped = ORDERING_MAP.get(field)
    if mapped is None:
        raise ValidationError(
            {
                "ordering": [
                    "Unsupported ordering field. Allowed: "
                    + ", ".join(sorted(ORDERING_MAP))
                ]
            }
        )
    prefix = "-" if raw.startswith("-") else ""
    return queryset.order_by(f"{prefix}{mapped}", "-id")


def audience_stats(queryset) -> dict:
    """Header counts for the audience page (PRD 10.7)."""
    from django.db.models import Count, F

    base = queryset.order_by()
    total = base.count()
    active = base.filter(is_active=True).count()
    opted_out = base.filter(is_unsubscribed=True).count()
    no_consent = base.filter(consent_given=False).count()

    by_language = list(
        base.exclude(preferred_language__isnull=True)
        .values(
            code=F("preferred_language__code"),
            name=F("preferred_language__name"),
        )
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

    return {
        "total": total,
        "active": active,
        "inactive": total - active,
        "opted_out": opted_out,
        "no_consent": no_consent,
        "by_language": by_language,
        "by_state": by_state,
    }
