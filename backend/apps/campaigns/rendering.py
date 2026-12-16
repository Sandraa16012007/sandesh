"""Shared campaign inputs for template preview, reach and dispatch."""

import re

from django.conf import settings

from apps.organizations.models import Organization
from apps.templates.services import SAMPLE_PREVIEW_DATA, render_template


def omit_department(value):
    return re.sub(r"[ \t]*\{\{\s*department\s*\}\}", "", value)


def organization_render_values(overrides=None):
    organization = Organization.objects.filter(is_active=True).order_by("pk").values("name", "website").first() or {}
    return {
        "organization_name": settings.CAMPAIGN_ORGANIZATION_NAME.strip() or organization.get("name", ""),
        "contact_info": settings.CAMPAIGN_CONTACT_INFO.strip() or organization.get("website", ""),
        **{key: value for key, value in (overrides or {}).items() if value},
    }


def render_copy(subject, body, title, organization, member=None):
    if member is None:
        values = {**SAMPLE_PREVIEW_DATA, "email": "", **organization}
    else:
        values = {
            "recipient_name": member.full_name, "email": member.email or "", "city": member.city,
            "district": member.district.name if member.district_id else "", "state": member.state.name,
            "preferred_language": member.preferred_language.name,
            **organization,
            "organization_name": organization["organization_name"] or member.organization_name,
        }
    values["campaign_title"] = title
    rendered_subject, missing_subject = render_template(omit_department(subject), values)
    rendered_body, missing_body = render_template(omit_department(body), values)
    return rendered_subject, rendered_body, tuple(sorted(set(missing_subject + missing_body)))
