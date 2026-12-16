"""A campaign template combines its original copy with saved Studio translations."""

from apps.templates.models import ChannelHint

from .rendering import omit_department


def studio_source(link, saved_sources):
    if link.studio_source_id:
        return link.studio_source
    if link.content_review_id:
        reviewed = link.content_review.content
        return reviewed if not reviewed.translation_source_id else None
    template = link.template
    for source in saved_sources:
        if (source.language or "en") != link.language_id:
            continue
        if studio_copy(source, template.channel_hint) == {"subject": template.subject, "body": template.content}:
            return source
    return None


def studio_copy(source, channel):
    payload = source.payload
    if channel != ChannelHint.ANY:
        payload = next((variant for variant in payload.get("variants", []) if variant.get("channel") == channel), {})
    return {"subject": (payload.get("subject") or "").strip(), "body": (payload.get("content") or "").strip()}


def draft_copies(campaign, links):
    saved_sources = list(campaign.generated_content.filter(
        translation_source__isnull=True, translations__isnull=False,
    ).distinct().order_by("-pk"))
    reserved = {(link.template.channel_hint, link.language_id) for link in links}
    claimed = set(reserved)
    copies = {}
    for link in sorted(links, key=lambda item: item.pk):
        template = link.template
        channel = template.channel_hint
        original = {"subject": template.subject, "body": template.content}
        variants = {link.language_id: link.draft_variants.get(link.language_id, original)}
        source = studio_source(link, saved_sources)
        if source:
            for translation in source.translations.order_by("-pk"):
                key = (channel, translation.language)
                if key in claimed:
                    continue
                claimed.add(key)
                variants[translation.language] = link.draft_variants.get(
                    translation.language, studio_copy(translation, channel),
                )
        copies[link.pk] = {
            language: {field: omit_department(value) for field, value in copy.items()}
            for language, copy in variants.items()
        }
    return copies


def frozen_copies(link):
    if not link.snapshot_at:
        return {}
    variants = link.variant_snapshots or {
        link.language_id: {"subject": link.subject_snapshot, "body": link.content_snapshot},
    }
    return {
        language: {field: omit_department(value) for field, value in copy.items()}
        for language, copy in variants.items()
    }
