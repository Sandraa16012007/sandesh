"""
Placeholder engine for SANDESH message templates (PRD Day 5).

Supported placeholders (10 total):
  recipient_name, email, city, district, state, preferred_language,
  department, organization_name, campaign_title, contact_info

Syntax: ``{{placeholder_name}}`` with optional inner whitespace.
"""
from __future__ import annotations

import re

from django.core.exceptions import ValidationError
from django.utils import timezone

VALID_PLACEHOLDERS = frozenset([
    "recipient_name",
    "email",
    "city",
    "district",
    "state",
    "preferred_language",
    "department",
    "organization_name",
    "campaign_title",
    "contact_info",
])

PLACEHOLDER_DESCRIPTIONS = {
    "recipient_name": "Full name of the recipient",
    "email": "Recipient's email address",
    "city": "Recipient's city",
    "district": "Recipient's district",
    "state": "Recipient's state",
    "preferred_language": "Recipient's preferred language",
    "department": "Sender's department name",
    "organization_name": "Organization name",
    "campaign_title": "Title of the campaign",
    "contact_info": "Organization contact information",
}

SAMPLE_PREVIEW_DATA = {
    "recipient_name": "Priya Sharma",
    "email": "priya.sharma@example.com",
    "city": "Mumbai",
    "district": "Mumbai Suburban",
    "state": "Maharashtra",
    "preferred_language": "Hindi",
    "department": "Public Health Department",
    "organization_name": "Government of Maharashtra",
    "campaign_title": "Sample Campaign",
    "contact_info": "1800-XXX-XXXX",
}

_PLACEHOLDER_RE = re.compile(r"\{\{\s*(\w+)\s*\}\}")


def extract_placeholders(text: str) -> list[str]:
    """Return all placeholder names found in text (may include unknowns)."""
    if not text:
        return []
    return _PLACEHOLDER_RE.findall(text)


def validate_placeholders(text: str) -> list[str]:
    """
    Return list of UNKNOWN placeholder names found in text.

    Raises ValidationError on unknown placeholders (use on save).
    """
    if not text:
        return []
    found = extract_placeholders(text)
    bad = [p for p in found if p not in VALID_PLACEHOLDERS]
    if bad:
        raise ValidationError({"content": f"Unknown placeholders: {bad}"})
    return bad


def render_template(text: str, values: dict) -> tuple[str, list[str]]:
    """
    Replace each ``{{name}}`` with values.get(name, '').

    Returns (rendered_text, missing_names) where missing_names are placeholders
    that appeared in text but had no value (or empty string value).
    """
    if not text:
        return text, []
    missing: list[str] = []

    def replacer(match: re.Match) -> str:
        name = match.group(1)
        val = values.get(name, "")
        if not val:
            missing.append(name)
        return val or ""

    rendered = _PLACEHOLDER_RE.sub(replacer, text)
    return rendered, missing


def build_preview_values(recipient=None, campaign=None, organization=None) -> dict:
    """
    Build a values dict for rendering a preview.

    Resolves values from provided objects; falls back to SAMPLE_PREVIEW_DATA
    for each key not found. Never exposes email if recipient is None.
    """
    values: dict = {}

    # recipient fields
    if recipient is not None:
        values["recipient_name"] = getattr(recipient, "full_name", "") or SAMPLE_PREVIEW_DATA["recipient_name"]
        # only expose email when a real recipient is provided
        email = getattr(recipient, "email", "") or ""
        values["email"] = email if email else SAMPLE_PREVIEW_DATA["email"]
        values["city"] = getattr(recipient, "city", "") or SAMPLE_PREVIEW_DATA["city"]
        values["district"] = getattr(recipient, "district", "") or SAMPLE_PREVIEW_DATA["district"]
        values["state"] = getattr(recipient, "state", "") or SAMPLE_PREVIEW_DATA["state"]
        values["preferred_language"] = (
            getattr(recipient, "preferred_language", "") or SAMPLE_PREVIEW_DATA["preferred_language"]
        )
    else:
        # no email fallback for anonymous preview
        values["recipient_name"] = SAMPLE_PREVIEW_DATA["recipient_name"]
        values["city"] = SAMPLE_PREVIEW_DATA["city"]
        values["district"] = SAMPLE_PREVIEW_DATA["district"]
        values["state"] = SAMPLE_PREVIEW_DATA["state"]
        values["preferred_language"] = SAMPLE_PREVIEW_DATA["preferred_language"]

    # campaign fields
    if campaign is not None:
        values["campaign_title"] = getattr(campaign, "title", "") or SAMPLE_PREVIEW_DATA["campaign_title"]
    else:
        values["campaign_title"] = SAMPLE_PREVIEW_DATA["campaign_title"]

    # organization fields
    if organization is not None:
        values["organization_name"] = (
            getattr(organization, "name", "") or SAMPLE_PREVIEW_DATA["organization_name"]
        )
        values["department"] = SAMPLE_PREVIEW_DATA["department"]
        values["contact_info"] = SAMPLE_PREVIEW_DATA["contact_info"]
    else:
        values["organization_name"] = SAMPLE_PREVIEW_DATA["organization_name"]
        values["department"] = SAMPLE_PREVIEW_DATA["department"]
        values["contact_info"] = SAMPLE_PREVIEW_DATA["contact_info"]

    # fill any remaining keys from sample data
    for key in VALID_PLACEHOLDERS:
        if key not in values:
            values[key] = SAMPLE_PREVIEW_DATA[key]

    return values


def freeze_template_snapshot(campaign_template_obj) -> None:
    """
    Copy template subject/content into the CampaignTemplate snapshot fields.

    Called during campaign approval inside a transaction.atomic() block.
    """
    template = campaign_template_obj.template
    campaign_template_obj.subject_snapshot = template.subject
    campaign_template_obj.content_snapshot = template.content
    campaign_template_obj.snapshot_at = timezone.now()
    campaign_template_obj.save(
        update_fields=["subject_snapshot", "content_snapshot", "snapshot_at"]
    )
