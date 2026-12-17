"""Copy and eligibility shared by estimates and the send-time check."""

from collections import Counter
from dataclasses import dataclass, replace

from django.conf import settings
from django.utils import timezone

from apps.segments.services import segment_members_queryset

from .approval import field_problems, supports_channel, usable_frozen_links

from .engagement_links import TOKEN_LENGTH, tracking_url
from .models import CampaignStatus
from .rendering import organization_render_values, render_copy
from .services import Conflict
from .smoke_delivery import SmokeError, configured_provider, destination_for, live_destination_allowed, provider_credentials
from .template_variants import frozen_copies

CHANNELS = {"EMAIL": {"mailpit", "brevo"}, "SMS": {"mock"}, "WHATSAPP": {"mock"}, "PUSH": {"mock"}}
LANGUAGE_GAPS = {"MISSING_APPROVED_TRANSLATION", "NO_COMPATIBLE_APPROVED_COPY"}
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
    links = list(usable_frozen_links(campaign.linked_templates.order_by("pk")))
    if not links:
        raise Conflict("Revert to draft, fix the included copy, and submit for campaign approval again.", code="snapshot_required")
    return [{
        "id": link.pk, "language": language, "is_default": link.is_default and language == link.language_id,
        "channel": link.channel_hint_snapshot, **copy,
    } for link in links for language, copy in frozen_copies(link).items()
        if not list(field_problems(link.channel_hint_snapshot, copy["subject"], copy["body"]))]


def provider_readiness(channel):
    simulation_only = channel in {"WHATSAPP", "PUSH"}
    provider = "mock" if simulation_only else configured_provider(channel)
    reason = ""
    live = provider == "brevo" and channel == "EMAIL"
    config = {
        "mode": "live" if live else "local",
        "live_daily_cap": None if simulation_only else getattr(settings, f"CAMPAIGN_{channel}_LIVE_DAILY_CAP"),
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
    missing_placeholders: tuple[str, ...] = ()

    def with_tracking(self, channel, url):
        body = f"{self.body.rstrip()}\n\n{url}" if url else self.body
        encoding, segments = sms_size(body) if channel == "SMS" else ("", None)
        return replace(self, body=body, encoding=encoding, segments=segments)


def delivery_destination(member, channel, provider):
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
    if channel == "PUSH":
        destination = str(member.pk)
    else:
        raw = member.email if channel == "EMAIL" else member.phone
        if not raw or not raw.strip():
            return DeliveryChoice(reason="MISSING_CONTACT", preferred=preferred)
        try:
            destination = destination_for("email" if channel == "EMAIL" else "sms", raw)
        except SmokeError:
            return DeliveryChoice(reason="INVALID_CONTACT", preferred=preferred)
    if not provider["ready"]:
        return DeliveryChoice(reason=provider["reason_code"], preferred=preferred)
    if provider["provider"] == "brevo":
        try:
            live_destination_allowed("email", destination)
        except SmokeError:
            return DeliveryChoice(reason="DESTINATION_NOT_ALLOWLISTED", preferred=preferred)
    return DeliveryChoice(preferred=preferred, destination=destination)


def compatible_copy(variants, channel, language):
    return next((copy for hint in (channel, "ANY") for copy in variants
                 if copy["language"] == language and copy["channel"] == hint
                 and supports_channel(hint, copy["subject"], channel)), None)


def missing_english_channels(variants, channels):
    return [channel for channel in channels if compatible_copy(variants, channel, "en") is None]


def delivery_content(member, channel, variants, title, organization, *, fallback_to_english=False):
    preferred = member.preferred_language_id
    copy = compatible_copy(variants, channel, preferred)
    selection = "PREFERRED"
    if copy is None and fallback_to_english and preferred != "en":
        copy = compatible_copy(variants, channel, "en")
        selection = "DEFAULT"
    if not copy:
        reason = "NO_COMPATIBLE_APPROVED_COPY" if any(item["language"] == preferred for item in variants) else "MISSING_APPROVED_TRANSLATION"
        return DeliveryChoice(reason=reason, preferred=preferred)
    subject, body, placeholders = render_copy(
        copy["subject"] if channel in {"EMAIL", "PUSH"} else "", copy["body"], title, organization, member,
    )
    if placeholders:
        return DeliveryChoice(reason="MISSING_REQUIRED_PLACEHOLDER", preferred=preferred, missing_placeholders=placeholders)
    if channel == "EMAIL" and not subject.strip():
        return DeliveryChoice(reason="BLANK_EMAIL_SUBJECT", preferred=preferred)
    if channel == "EMAIL" and ("\r" in subject or "\n" in subject):
        return DeliveryChoice(reason="INVALID_EMAIL_SUBJECT", preferred=preferred)
    if not body.strip():
        return DeliveryChoice(reason="BLANK_MESSAGE_BODY", preferred=preferred)
    return DeliveryChoice(preferred=preferred, variant=copy, subject=subject, body=body, selection=selection)


def choose_delivery(member, channel, variants, title, organization, provider, *, link_url=None, fallback_to_english=False):
    eligibility = delivery_destination(member, channel, provider)
    if eligibility.reason:
        return eligibility
    content = delivery_content(member, channel, variants, title, organization, fallback_to_english=fallback_to_english)
    if content.reason:
        return content
    if link_url is None:
        link_url = tracking_url(channel, "x" * TOKEN_LENGTH)
    return replace(content, destination=eligibility.destination).with_tracking(channel, link_url)


def reach_estimate(campaign, channels, fallback_to_english=False):
    variants = approval_copy(campaign)
    organization = campaign.render_values_snapshot
    if organization is None:
        organization = organization_render_values(campaign.render_values)
    providers = {channel: provider_readiness(channel) for channel in channels}
    per_channel = {channel: {"reachable_count": 0, "preferred_count": 0, "fallback_count": 0,
                             "sms_segments": 0, "by_selected_language": Counter(), "excluded_by_reason": Counter(),
                             "missing_languages": Counter(), "missing_placeholders": Counter()}
                   for channel in channels}
    eligible_count = unique_reachable = 0
    missing_languages = Counter()
    for member in segment_members_queryset(campaign.segment.rules).iterator(chunk_size=500):
        eligible_count += 1
        reachable = False
        missing_language = False
        for channel, counts in per_channel.items():
            choice = choose_delivery(member, channel, variants, campaign.title, organization, providers[channel])
            if choice.reason in LANGUAGE_GAPS:
                counts["missing_languages"][choice.preferred] += 1
                missing_language = True
                if fallback_to_english:
                    choice = choose_delivery(member, channel, variants, campaign.title, organization, providers[channel],
                                             fallback_to_english=True)
            if choice.reason:
                counts["excluded_by_reason"][choice.reason] += 1
                counts["missing_placeholders"].update(choice.missing_placeholders)
                continue
            reachable = True
            counts["reachable_count"] += 1
            counts["by_selected_language"][choice.variant["language"]] += 1
            counts["preferred_count" if choice.selection == "PREFERRED" else "fallback_count"] += 1
            counts["sms_segments"] += choice.segments or 0
        unique_reachable += reachable
        if missing_language:
            missing_languages[member.preferred_language_id] += 1
    return {"campaign_id": campaign.pk, "segment_id": campaign.segment_id, "approval_revision": campaign.approved_at,
            "estimated_at": timezone.now(), "eligible_segment_count": eligible_count,
            "unique_reachable_count": unique_reachable, "channels": per_channel, "missing_languages": missing_languages,
            "missing_english_channels": missing_english_channels(variants, channels)}
