"""Translate saved English drafts and track the freshness of the results."""
import hashlib
import json
import re
from collections import Counter
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from rest_framework.exceptions import ValidationError

from apps.audit_logs.constants import AuditAction
from apps.audit_logs.services import record_audit_event
from apps.templates.services import VALID_PLACEHOLDERS, extract_placeholders

from .generation import get_generated_content
from .models import Campaign, COPY_EDITABLE_STATUSES, GeneratedContent, GenerationRequest
from .services import AIServiceBadGateway, AIServiceTimeout, AIServiceUnavailable, Conflict

COPY_FIELDS = ("campaign_title", "subject", "content")
ERROR_CODES = {"model_unavailable", "text_too_long", "translation_failed", "translation_timeout", "model_changed"}
REVISION_PATTERN = re.compile(r"[0-9a-f]{40}")


class TranslationBusy(Exception):
    """The inference slot was occupied and this call never started."""


def http_request(path, data=None):
    headers = {"X-Service-Token": settings.AI_SERVICE_TOKEN}
    if data is not None:
        headers["Content-Type"] = "application/json"
    return Request(f"{settings.AI_SERVICE_URL.rstrip('/')}/v1/{path}", data=data, headers=headers)


def resolve_translation_profile():
    provider = settings.AI_TRANSLATION_PROVIDER
    if provider == "mock":
        return provider, "1"
    revision = settings.AI_TRANSLATION_EN_INDIC_REVISION
    if REVISION_PATTERN.fullmatch(revision):
        return provider, revision
    try:
        with urlopen(http_request("translation-profile"), timeout=3) as response:
            profile = json.load(response)
        if profile["provider"] == provider and REVISION_PATTERN.fullmatch(profile["revision"]):
            return provider, profile["revision"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    raise AIServiceUnavailable("The local translation model profile is unavailable.")


def source_fingerprint(source):
    payload = json.dumps(source.payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def source_state(source):
    superseded = GeneratedContent.objects.filter(parent=source).exists()
    return source_fingerprint(source), source.version, superseded


def draft_texts(payload):
    texts = {key: payload[key] for key in COPY_FIELDS}
    for variant in payload["variants"]:
        for key in ("subject", "content"):
            if variant.get(key):
                texts[f"{variant['channel']}.{key}"] = variant[key]
    return texts


def translated_payload(source, result):
    texts = result["texts"]
    content = texts["content"]
    variants = [dict(variant) for variant in source["variants"]]
    for variant in variants:
        for key in ("subject", "content"):
            field = f"{variant['channel']}.{key}"
            if field in texts:
                variant[key] = texts[field]
        variant["char_count"] = len(variant["content"])
    return {
        **{key: texts[key] for key in COPY_FIELDS},
        "variants": variants,
        "placeholders": source["placeholders"],
        "category": source["category"],
        "estimated_reading_time_seconds": max(1, len(content.split()) // 3),
        "provider": result["provider"],
        "model": " / ".join(model["id"] for model in result["models"]) or "identity",
        "metadata": {"source_language": "en", "models": result["models"]},
    }


def call_translation(texts, languages, *, provider, revision):
    budget = settings.AI_TRANSLATION_LANGUAGE_TIMEOUT_SECONDS
    data = {"source_language": "en", "target_languages": languages, "texts": texts, "time_budget_seconds": budget}
    if provider == "indictrans2":
        data["model_revision"] = revision
    request = http_request("translate", json.dumps(data).encode("utf-8"))
    try:
        with urlopen(request, timeout=budget + 30) as response:
            body = json.load(response)
    except HTTPError as exc:
        with exc:
            if exc.code == 503:
                try:
                    if json.load(exc) == {"detail": {"code": "translation_busy"}}:
                        raise TranslationBusy() from exc
                except ValueError:
                    pass
                raise AIServiceUnavailable("Translation service is temporarily unavailable.") from exc
        if exc.code == 422:
            raise ValidationError({"detail": "The translation service rejected the source text."}) from exc
        raise AIServiceBadGateway() from exc
    except (URLError, TimeoutError) as exc:
        if isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None), TimeoutError):
            raise AIServiceTimeout("Translation service request timed out.") from exc
        raise AIServiceBadGateway() from exc
    except ValueError as exc:
        raise AIServiceBadGateway() from exc

    results = {}
    try:
        if body["source_language"] != "en" or len(body["results"]) != len(languages):
            raise ValueError
        for result in body["results"]:
            language = result["language"]
            if language not in languages or language in results:
                raise ValueError
            if result["status"] == "ok":
                translated = result["texts"]
                if (translated.keys() != texts.keys() or
                        any(not isinstance(value, str) or not value.strip() for value in translated.values()) or
                        result["provider"] not in (provider, "identity") or
                        not isinstance(result["models"], list) or
                        any(not isinstance(model[key], str) or not model[key] for model in result["models"]
                            for key in ("id", "revision"))):
                    raise ValueError
                if result["provider"] != "identity" and not any(model["revision"] == revision for model in result["models"]):
                    result = {"language": language, "status": "error", "code": "model_changed"}
                for value in translated.values():
                    if "\x00" in value:
                        raise ValueError
                    value.encode("utf-8")  # Reject unpaired surrogates before JSONField writes.
                if any(Counter(extract_placeholders(translated[key])) != Counter(extract_placeholders(value))
                       for key, value in texts.items()):
                    result = {"language": language, "status": "error", "code": "placeholder_mismatch"}
            elif result["status"] != "error" or result["code"] not in ERROR_CODES:
                raise ValueError
            results[language] = result
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise AIServiceBadGateway() from exc
    return results


def check_source(campaign, state):
    if campaign.status not in COPY_EDITABLE_STATUSES:
        raise ValidationError({"detail": "Translations can only be written for draft campaigns."})
    if state[2]:
        raise Conflict("Use the latest version of this draft.", code="stale_version")


def profile_hash(provider, revision):
    return hashlib.sha256(f"{provider}:{revision if provider != 'mock' else ''}".encode()).hexdigest()


def cached_translations(source, state, languages, provider, revision):
    candidates = source.translations.select_related("generation_request", "next_version").filter(
        source_hash=state[0], source_version=state[1], language__in=languages, next_version__isnull=True,
    )
    cached = {}
    for item in candidates:
        # Day 3 previously keyed the cache by the configured alias (typically
        # "main"). Its stored model metadata still identifies the exact weights.
        models = item.payload.get("metadata", {}).get("models", [])
        if item.translation_profile == profile_hash(provider, revision) or (
            item.payload.get("provider") == provider and any(model.get("revision") == revision for model in models)
        ):
            cached.setdefault(item.language, item)
    return cached


def persist_translation(source, job, language, outcome):
    generation_request = source.campaign.generation_requests.create(
        author_id=job.requested_by_id,
        operation=GenerationRequest.Operation.TRANSLATE,
        parameters={"source_id": source.pk, "target_language": language},
    )
    return source.translations.create(
        campaign_id=source.campaign_id,
        generation_request=generation_request,
        source_version=job.source_version,
        source_hash=job.source_hash,
        language=language,
        translation_profile=profile_hash(job.provider, job.model_revision),
        review_status=GeneratedContent.ReviewStatus.PENDING,
        payload=translated_payload(source.payload, outcome),
    )


def lock_current_translation(campaign, source_id, translation_id):
    campaign = get_object_or_404(Campaign.objects.select_for_update(), pk=campaign.pk)
    source = get_generated_content(campaign, source_id)
    translation = get_object_or_404(source.translations.select_related("generation_request"), pk=translation_id)
    state = source_state(source)
    check_source(campaign, state)
    if (translation.source_hash, translation.source_version) != state[:2]:
        raise Conflict("This translation no longer matches its source.", code="stale_version")
    if hasattr(translation, "next_version"):
        raise Conflict(_("Use the latest revision of this translation."), code="stale_translation")
    return campaign, source, translation, state


@transaction.atomic
def review_translation(campaign, source_id, translation_id, decision, actor, request=None):
    _, _, translation, state = lock_current_translation(campaign, source_id, translation_id)
    review_status = decision["review_status"]
    notes = decision.get("review_notes", translation.review_notes)
    if translation.review_status != review_status or translation.review_notes != notes:
        translation.review_status = review_status
        translation.review_notes = notes
        translation.reviewed_at = timezone.now()
        translation.reviewed_by = actor
        translation.save(update_fields=["review_status", "review_notes", "reviewed_at", "reviewed_by"])
        record_audit_event(
            action=AuditAction.CAMPAIGN_TRANSLATION_REVIEW, actor=actor, request=request,
            entity_type="generated_content", entity_id=str(translation.pk),
            changes={"campaign_id": campaign.pk, "source_id": source_id, "status": review_status,
                     "language": translation.language},
        )
    return translation, state


@transaction.atomic
def revise_translation(campaign, source_id, translation_id, changes, actor):
    campaign, source, translation, state = lock_current_translation(campaign, source_id, translation_id)
    payload = {**translation.payload, "variants": [dict(variant) for variant in translation.payload["variants"]]}
    destination = payload
    original = source.payload
    if channel := changes.get("channel"):
        destination = next((variant for variant in payload["variants"] if variant["channel"] == channel), None)
        original = next((variant for variant in source.payload["variants"] if variant["channel"] == channel), None)
        if destination is None or original is None:
            raise ValidationError({"channel": _("This translation has no copy for that channel.")})

    edited = False
    for field in ("subject", "content"):
        if field in changes and changes[field] != destination.get(field):
            if field == "subject" and channel and not original.get("subject"):
                raise ValidationError({field: _("This channel does not have a subject to revise.")})
            unknown = sorted(set(extract_placeholders(changes[field])) - VALID_PLACEHOLDERS)
            if unknown:
                raise ValidationError({field: _("Replace unsupported placeholders: %(names)s.") % {"names": ", ".join(unknown)}})
            destination[field] = changes[field]
            edited = True
    if not edited:
        raise ValidationError({"detail": _("Change the subject or message before saving a revision.")})

    if channel:
        destination["char_count"] = len(destination["content"])
    else:
        payload["estimated_reading_time_seconds"] = max(1, len(payload["content"].split()) // 3)
    request = campaign.generation_requests.create(
        author=actor,
        operation=GenerationRequest.Operation.REVISE,
        parameters={"parent_id": translation.pk, "source_id": source.pk, "channel": changes.get("channel")},
    )
    revised = campaign.generated_content.create(
        generation_request=request,
        parent=translation,
        version=translation.version + 1,
        payload=payload,
        translation_source=source,
        source_version=translation.source_version,
        source_hash=translation.source_hash,
        language=translation.language,
        translation_profile=translation.translation_profile,
        review_status=GeneratedContent.ReviewStatus.PENDING,
    )
    return revised, state
