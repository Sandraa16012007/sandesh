"""Validate the exact copy presented for campaign approval and dispatch."""

import hashlib
import json
import re
from collections import Counter
from django.db.models import Count

from apps.segments.services import segment_members_queryset
from apps.templates.models import ChannelHint
from apps.templates.services import VALID_PLACEHOLDERS, extract_placeholders

from .models import CampaignStatus
from .rendering import organization_render_values
from .template_variants import draft_copies, frozen_copies

DELIVERY_CHANNELS = ("EMAIL", "SMS", "WHATSAPP", "PUSH")


def copy_fields(link, frozen):
    if frozen:
        return link.channel_hint_snapshot, link.subject_snapshot, link.content_snapshot
    return link.template.channel_hint, link.template.subject, link.template.content


def copy_revision(links, frozen, variants=None, render_values=None):
    values = [(link.template_id, link.language_id, link.is_default, *copy_fields(link, frozen),
               (variants or {}).get(link.pk))
              for link in sorted(links, key=lambda item: item.pk)]
    return hashlib.sha256(json.dumps([values, render_values], sort_keys=True).encode()).hexdigest()


def copy_problems(link, frozen, original=None):
    channel, subject, body = copy_fields(link, frozen)
    if frozen and not link.snapshot_at:
        yield "snapshot", "Approved copy is missing."
        return
    if channel not in ChannelHint.values:
        yield "channel", "Choose a supported channel."
    if not frozen and link.template.language_id != link.language_id:
        yield "language", "Relink the template with its current language."
    if not frozen and link.channel_hint_snapshot and channel != link.channel_hint_snapshot:
        yield "channel", "Relink the template with its current channel."
    if original is not None:
        subject, body = original["subject"], original["body"]
    yield from field_problems(channel, subject, body)


def field_problems(channel, subject, body):
    if not body.strip():
        yield "body", "Enter a message body."
    if channel == ChannelHint.EMAIL and not subject.strip():
        yield "subject", "Enter an email subject."
    if channel in {ChannelHint.EMAIL, ChannelHint.ANY} and ("\n" in subject or "\r" in subject):
        yield "subject", "Use a single line for the email subject."
    for field, value in (("subject", subject), ("body", body)):
        unknown = sorted(set(extract_placeholders(value)) - VALID_PLACEHOLDERS)
        if unknown:
            yield field, f"Replace unsupported placeholders {', '.join(unknown)}."
        if "\x00" in value or re.search(r"\{\{|\}\}", re.sub(r"\{\{\s*\w+\s*\}\}", "", value)):
            yield field, "Correct malformed placeholder syntax or invalid characters."


def missing_campaign_values(campaign, language, tokens, render_values):
    for token in sorted(tokens & {"organization_name", "contact_info"}):
        if render_values[token]:
            continue
        if token == "organization_name" and campaign.segment_id:
            members = segment_members_queryset(campaign.segment.rules).filter(preferred_language_id=language)
            if not members.filter(organization_name="").exists():
                continue
        yield token


def approval_problems(links, frozen, variants=None, campaign=None, render_values=None):
    if not links:
        return [{"channel": "", "language": "", "field": "templates", "message": "Link at least one message template."}]
    issues = []
    seen = set()
    for link in links:
        channel, _, _ = copy_fields(link, frozen)
        key = (channel, link.language_id)
        copies = variants[link.pk] if variants is not None else {}
        original = copies.get(link.language_id)
        problems = list(copy_problems(link, frozen, original))
        if key in seen:
            problems.append(("channel", "Keep one included version for this channel and language."))
        seen.add(key)
        issues.extend({"channel": channel, "language": link.language_id, "field": field, "message": message}
                      for field, message in problems)
        if variants is None:
            continue
        for language, copy in copies.items():
            if language != link.language_id:
                issues.extend({"channel": channel, "language": language, "field": field, "message": message}
                              for field, message in field_problems(channel, copy["subject"], copy["body"]))
            for field, value in copy.items():
                tokens = set(extract_placeholders(value))
                if language != link.language_id:
                    missing = Counter(extract_placeholders((original or {}).get(field, ""))) - Counter(extract_placeholders(value))
                    if missing:
                        issues.append({"channel": channel, "language": language, "field": field,
                                       "message": f"Restore the original placeholders {', '.join(sorted(missing))}."})
                if campaign and render_values is not None:
                    for token in missing_campaign_values(campaign, language, tokens, render_values):
                        issues.append({"channel": channel, "language": language, "field": field,
                                       "message": f"Supply {token} in Templates → Campaign placeholder values."})
    return issues


def supports_channel(channel, subject, desired):
    return channel in {ChannelHint.ANY, desired} and (desired != ChannelHint.EMAIL or bool(subject.strip()))


def usable_frozen_links(links):
    seen = set()
    for link in links:
        key = (link.channel_hint_snapshot, link.language_id)
        if key not in seen and not list(copy_problems(link, frozen=True)):
            seen.add(key)
            yield link


def delivery_warnings(campaign, copies, values):
    from .distribution_copy import delivery_content, delivery_destination, provider_readiness

    if not campaign.segment or not campaign.segment.is_active:
        return [{"reason": "SEGMENT_UNAVAILABLE"}]
    # Scheduling chooses channels later, so check only channels represented by the included copy.
    variants = [copy for copy in copies if copy["usable"]]
    providers = {channel: provider_readiness(channel) for channel in DELIVERY_CHANNELS
                 if any(copy["channel"] in {ChannelHint.ANY, channel} for copy in variants)}
    counts = Counter()
    has_members = False
    for member in segment_members_queryset(campaign.segment.rules).iterator(chunk_size=500):
        has_members = True
        for channel, provider in providers.items():
            eligibility = delivery_destination(member, channel, provider)
            if eligibility.reason:
                counts[channel, eligibility.preferred, eligibility.reason, ()] += 1
            content = delivery_content(member, channel, variants, campaign.title, values)
            if content.reason and (not eligibility.reason or content.missing_placeholders):
                counts[channel, content.preferred, content.reason, content.missing_placeholders] += 1
    if not has_members:
        return [{"reason": "EMPTY_SEGMENT"}]
    return [{"channel": channel, "language": language, "reason": reason, "count": count,
             "placeholders": placeholders}
            for (channel, language, reason, placeholders), count in sorted(counts.items())]


def approval_summary(campaign):
    frozen = campaign.status == CampaignStatus.APPROVED
    links = list(campaign.linked_templates.select_related("template", "language").order_by("pk"))
    variants = {link.pk: frozen_copies(link) for link in links} if frozen else draft_copies(campaign, links)
    values = (campaign.render_values_snapshot if frozen else None)
    if values is None:
        values = organization_render_values(campaign.render_values)
    problems = approval_problems(links, frozen, variants, campaign, values)
    usable = {link.pk for link in usable_frozen_links(links)} if frozen else {link.pk for link in links}
    copies = []
    for link in links:
        channel, _, _ = copy_fields(link, frozen)
        for language, copy in variants[link.pk].items():
            copies.append({"template_id": link.template_id, "channel": channel, "language": language, **copy,
                           "usable": link.pk in usable and not list(field_problems(channel, copy["subject"], copy["body"]))})
    coverage = Counter()
    segment = campaign.segment
    if segment and segment.is_active:
        for channel in DELIVERY_CHANNELS:
            supported = {item["language"] for item in copies if item["usable"] and item["body"].strip()
                         and supports_channel(item["channel"], item["subject"], channel)}
            members = segment_members_queryset(segment.rules).filter(**{f"consent_{channel.lower()}": True})
            counts = members.exclude(preferred_language_id__in=supported).order_by().values("preferred_language_id").annotate(
                count=Count("pk"),
            )
            for row in counts:
                coverage[channel, row["preferred_language_id"]] = row["count"]
    warnings = delivery_warnings(campaign, copies, values) if campaign.status == CampaignStatus.PENDING_APPROVAL else []
    return {"copies": copies, "issues": problems, "copy_revision": copy_revision(links, frozen, variants, values),
            "delivery_warnings": warnings,
            "gaps": [{"channel": channel, "language": language, "count": count}
                     for (channel, language), count in sorted(coverage.items())],
            "ready": bool(frozen and campaign.approved_at and segment and segment.is_active and usable)}
