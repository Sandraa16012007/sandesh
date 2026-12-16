"""Create immutable audience-specific branches of a saved campaign draft."""
import json
import re
from collections import Counter
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError

from apps.segments.models import Segment
from apps.segments.profiles import build_audience_profile

from .generation import get_generated_content
from .models import Campaign, COPY_EDITABLE_STATUSES, GeneratedContent, GenerationRequest
from .serializers import CampaignGenerateResponseSerializer
from .services import (
    AIServiceBadGateway,
    AIServiceTimeout,
    AIServiceUnavailable,
    Conflict,
)
from .translations import COPY_FIELDS, draft_texts, http_request, source_state

PLACEHOLDER = re.compile(r"\{\{\s*\w+\s*\}\}")
TEXT_LIMITS = {"campaign_title": 200, "subject": 200, "SMS.content": 160, "PUSH.content": 100}


def call_personalization(category, method, profiles, texts):
    data = {"category": category, "method": method, "audiences": profiles, "texts": texts}
    request = http_request("personalize", json.dumps(data).encode("utf-8"))
    try:
        with urlopen(request, timeout=settings.AI_SERVICE_TIMEOUT_SECONDS) as response:
            return json.load(response)
    except HTTPError as exc:
        exc.close()
        if exc.code in (400, 422):
            raise ValidationError({"detail": "The personalization service rejected the source copy."}) from exc
        if exc.code == 503:
            raise AIServiceUnavailable("The personalization service is temporarily unavailable.") from exc
        raise AIServiceBadGateway() from exc
    except (URLError, TimeoutError) as exc:
        if isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None), TimeoutError):
            raise AIServiceTimeout("The personalization request timed out.") from exc
        raise AIServiceBadGateway() from exc
    except ValueError as exc:
        raise AIServiceBadGateway() from exc


def validated_results(body, method, drafts, target_count):
    try:
        rules_version = body["rules_version"]
        results = body["results"]
        if (body["method"] != method or type(rules_version) is not int or rules_version < 1
                or not isinstance(results, list) or len(results) != target_count):
            raise ValueError
        for index, result in enumerate(results, start=1):
            texts = result["texts"]
            if type(result["target"]) is not int or result["target"] != index or texts.keys() != drafts.keys():
                raise ValueError
            for field, text in texts.items():
                original = drafts[field]
                limit = 200 if field.endswith(".subject") else TEXT_LIMITS.get(field, 10000)
                # Previously saved short-channel copy can exceed today's cap. Keep it within its original length.
                if (not isinstance(text, str) or not text.strip() or "\x00" in text
                        or len(text) > max(limit, len(original))
                        or Counter(PLACEHOLDER.findall(text)) != Counter(PLACEHOLDER.findall(original))):
                    raise ValueError
                text.encode("utf-8")
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise AIServiceBadGateway() from exc
    return rules_version, [result["texts"] for result in results]


def personalized_payload(source, drafts, texts, method, rules_version):
    variants = [dict(variant) for variant in source["variants"]]
    for variant in variants:
        for key in ("subject", "content"):
            field = f"{variant['channel']}.{key}"
            if field in texts:
                variant[key] = texts[field]
    payload = {
        **source,
        **{key: texts[key] for key in COPY_FIELDS},
        "variants": variants,
        "estimated_reading_time_seconds": max(1, len(texts["content"].split()) // 3),
        "provider": method,
        "model": f"sandesh-personalization-v{rules_version}",
        "metadata": {
            "rules_version": rules_version,
            "changed_fields": sorted(key for key in texts if texts[key] != drafts[key]),
        },
    }
    serializer = CampaignGenerateResponseSerializer(data=payload)
    if not serializer.is_valid():
        raise AIServiceBadGateway()
    return serializer.validated_data


@transaction.atomic
def save_personalizations(campaign, content_id, segment_ids, method, actor):
    campaign = get_object_or_404(Campaign.objects.select_for_update(), pk=campaign.pk)
    if campaign.status not in COPY_EDITABLE_STATUSES:
        raise ValidationError({"detail": "Personalization is only allowed before campaign approval."})
    source = get_generated_content(campaign, content_id)
    source_hash, source_version, superseded = source_state(source)
    if superseded or source.payload["category"] != campaign.category:
        raise Conflict("Use the latest version of a draft that matches the campaign category.", code="stale_version")

    segments = Segment.objects.filter(is_active=True).only("rules").in_bulk(segment_ids)
    if len(segments) != len(segment_ids):
        raise ValidationError({"segment_ids": "Every segment must exist and be active."})
    profiles = [build_audience_profile(segments[segment_id]) for segment_id in segment_ids]
    drafts = draft_texts(source.payload)
    body = call_personalization(campaign.category, method, profiles, drafts)
    rules_version, results = validated_results(body, method, drafts, len(segment_ids))

    latest = {
        item.generation_request.parameters["segment_id"]: item
        for item in source.personalizations.filter(
            generation_request__parameters__segment_id__in=segment_ids, next_version__isnull=True,
        ).select_related("generation_request")
    }
    versions = []
    for segment_id, profile, texts in zip(segment_ids, profiles, results):
        payload = personalized_payload(source.payload, drafts, texts, method, rules_version)
        generation_request = campaign.generation_requests.create(
            author=actor,
            operation=GenerationRequest.Operation.PERSONALIZE,
            parameters={"source_id": source.pk, "segment_id": segment_id, "audience_profile": profile, "method": method},
        )
        parent = latest.get(segment_id)
        versions.append(source.personalizations.create(
            campaign=campaign,
            generation_request=generation_request,
            parent=parent,
            version=parent.version + 1 if parent else 1,
            status=GeneratedContent.Status.PERSONALIZED,
            source_version=source_version,
            source_hash=source_hash,
            payload=payload,
        ))
    return versions
