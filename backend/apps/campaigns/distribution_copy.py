"""Copy and eligibility shared by estimates and the send-time check."""

from collections import Counter
from dataclasses import dataclass

from django.conf import settings
from django.utils import timezone

from apps.organizations.models import Organization
from apps.segments.services import segment_members_queryset
from apps.templates.services import render_template

from .models import CampaignStatus
from .services import Conflict
from .smoke_delivery import SmokeError, configured_provider, destination_for, live_destination_allowed, provider_credentials

CHANNELS = {"EMAIL": {"mailpit", "brevo"}, "SMS": {"mock"}}
GSM_BASIC = frozenset(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
GSM_EXTENDED = frozenset("\f^{}\\[~]|€")


def sms_size(text):
    if all(char in GSM_BASIC or char in GSM_EXTENDED for char in text):
        units = [2 if char in GSM_EXTENDED else 1 for char in text]
        encoding, single, multipart = "GSM-7", 160, 153
    else:
        units = [2 if ord(char) > 0xFFFF else 1 for char in text]
        encoding, single, multipart = "UCS-2", 70, 67
    if sum(units) <= single:
        return encoding, 1
    segments, used = 1, 0
    for size in units:
        if used + size > multipart:
            segments += 1
            used = 0
        used += size
    return encoding, segments


def approval_copy(campaign):
    if campaign.status != CampaignStatus.APPROVED or not campaign.approved_at or not campaign.segment_id:
        raise Conflict("Campaign approval and a target segment are required.", code="approval_required")
    if not campaign.segment.is_active:
        raise Conflict("The target segment must be active.", code="segment_unavailable")
    links = list(campaign.linked_templates.select_related("language").order_by("pk"))
    if not links or any(not link.snapshot_at for link in links):
        raise Conflict("Campaign approval must include frozen templates.", code="snapshot_required")
    return [{
        "id": link.pk, "language": link.language.code, "is_default": link.is_default,
        "channel": link.channel_hint_snapshot, "subject": link.subject_snapshot, "body": link.content_snapshot,
    } for link in links]


def organization_name():
    return Organization.objects.filter(is_active=True).order_by("pk").values_list("name", flat=True).first() or ""


def provider_readiness(channel):
    provider = configured_provider(channel)
    reason = ""
    live = provider == "brevo" and channel == "EMAIL"
    config = {
        "mode": "live" if live else "local",
        "live_daily_cap": getattr(settings, f"CAMPAIGN_{channel}_LIVE_DAILY_CAP"),
        "allowlist_configured": bool(settings.CAMPAIGN_EMAIL_LIVE_ALLOWLIST) if live else None,
    }
    if provider not in CHANNELS[channel]:
        return {"provider": "disabled", "ready": False, "reason_code": "PROVIDER_DISABLED", **config, "mode": "disabled"}
    if provider == "brevo":
        try:
            provider_credentials(provider)
        except SmokeError:
            reason = "PROVIDER_CONFIGURATION"
        if not reason and not settings.CAMPAIGN_EMAIL_LIVE_ALLOWLIST:
            reason = "LIVE_ALLOWLIST_EMPTY"
        if not reason and settings.CAMPAIGN_EMAIL_LIVE_DAILY_CAP != 1:
            reason = "LIVE_CAP_DISABLED"
    return {"provider": provider, "ready": not reason, "reason_code": reason, **config}


@dataclass(frozen=True)
class DeliveryChoice:
    reason: str = ""
    preferred: str = ""
    variant: dict | None = None
    selection: str = ""
    destination: str = ""
    subject: str = ""
    body: str = ""
    encoding: str = ""
    segments: int | None = None


def choose_delivery(member, channel, variants, title, organization, provider):
    if member is None:
        return DeliveryChoice(reason="RECIPIENT_MISSING")
    preferred = member.preferred_language.code
    if member.is_unsubscribed:
        return DeliveryChoice(reason="GLOBAL_OPT_OUT", preferred=preferred)
    if not member.is_active:
        return DeliveryChoice(reason="INACTIVE", preferred=preferred)
    if not member.consent_given:
        return DeliveryChoice(reason="GENERAL_CONSENT_MISSING", preferred=preferred)
    if not getattr(member, f"consent_{channel.lower()}"):
        return DeliveryChoice(reason="CHANNEL_CONSENT_MISSING", preferred=preferred)
    raw = member.email if channel == "EMAIL" else member.phone
    if not raw or not raw.strip():
        return DeliveryChoice(reason="MISSING_CONTACT", preferred=preferred)
    try:
        destination = destination_for(channel.lower(), raw)
    except SmokeError:
        return DeliveryChoice(reason="INVALID_CONTACT", preferred=preferred)
    if not provider["ready"]:
        return DeliveryChoice(reason=provider["reason_code"], preferred=preferred)
    if provider["provider"] == "brevo":
        try:
            live_destination_allowed("email", destination)
        except SmokeError:
            return DeliveryChoice(reason="DESTINATION_NOT_ALLOWLISTED", preferred=preferred)

    compatible = [copy for copy in variants if copy["channel"] in {channel, "ANY"}
                  and copy["body"].strip() and (channel != "EMAIL" or copy["subject"].strip())]
    candidates = [copy for copy in compatible if copy["language"] == preferred]
    candidates.extend(copy for copy in compatible if copy["is_default"] and copy not in candidates)
    values = {
        "recipient_name": member.full_name, "email": member.email or "", "city": member.city,
        "district": member.district.name if member.district_id else "", "state": member.state.name,
        "preferred_language": member.preferred_language.name,
        "department": member.department.name if member.department_id else "",
        "organization_name": member.organization_name or organization, "campaign_title": title,
    }
    for copy in candidates:
        body, missing = render_template(copy["body"], values)
        subject, subject_missing = render_template(copy["subject"], values) if channel == "EMAIL" else ("", [])
        if missing or subject_missing or not body.strip():
            continue
        if channel == "EMAIL" and (not subject.strip() or "\r" in subject or "\n" in subject):
            continue
        encoding, segments = sms_size(body) if channel == "SMS" else ("", None)
        return DeliveryChoice(preferred=preferred, variant=copy, destination=destination, subject=subject, body=body,
                              selection="PREFERRED" if copy["language"] == preferred else "DEFAULT",
                              encoding=encoding, segments=segments)
    return DeliveryChoice(reason="RENDER_FAILED" if candidates else "NO_COMPATIBLE_APPROVED_COPY", preferred=preferred)


def reach_estimate(campaign, channels):
    variants = approval_copy(campaign)
    organization = organization_name()
    providers = {channel: provider_readiness(channel) for channel in channels}
    per_channel = {channel: {"reachable_count": 0, "preferred_count": 0, "fallback_count": 0,
                             "sms_segments": 0, "by_selected_language": Counter(), "excluded_by_reason": Counter()}
                   for channel in channels}
    eligible_count = unique_reachable = 0
    for member in segment_members_queryset(campaign.segment.rules).iterator(chunk_size=500):
        eligible_count += 1
        reachable = False
        for channel, counts in per_channel.items():
            choice = choose_delivery(member, channel, variants, campaign.title, organization, providers[channel])
            if choice.reason:
                counts["excluded_by_reason"][choice.reason] += 1
                continue
            reachable = True
            counts["reachable_count"] += 1
            counts["by_selected_language"][choice.variant["language"]] += 1
            counts["preferred_count" if choice.selection == "PREFERRED" else "fallback_count"] += 1
            counts["sms_segments"] += choice.segments or 0
        unique_reachable += reachable
    return {"campaign_id": campaign.pk, "segment_id": campaign.segment_id, "approval_revision": campaign.approved_at,
            "estimated_at": timezone.now(), "eligible_segment_count": eligible_count,
            "unique_reachable_count": unique_reachable, "channels": per_channel}
