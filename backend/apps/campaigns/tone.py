"""Analyze saved copy and append optimization candidates for human review."""
import hashlib
import json
import math
from collections import Counter
from datetime import timedelta
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, urlopen

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .generation import get_idempotency_key
from .models import (
    Campaign,
    COPY_EDITABLE_STATUSES,
    ContentAnalysis,
    GeneratedContent,
    GenerationRequest,
)
from apps.templates.services import VALID_PLACEHOLDERS, extract_placeholders

from .personalization import PLACEHOLDER
from .smoke_delivery import NoRedirect
from .serializers import CampaignGenerateResponseSerializer
from .services import (
    AIServiceBadGateway,
    AIServiceThrottled,
    AIServiceTimeout,
    AIServiceUnavailable,
    Conflict,
)
from .tone_serializers import (
    AnalysisPayloadSerializer,
    OptimizationPayloadSerializer,
    primary_copy,
)
from .translations import http_request, source_fingerprint

ANALYZER_PROFILE = "tone-v1:cbx-f93ae7ff:english-rules-v1"
FALLBACK_TTL = timedelta(minutes=10)


def request_copy_service(path, data, serializer_class, *, allow_redirects=True, timeout=None):
    request = http_request(path, json.dumps(data).encode("utf-8"))
    opener = urlopen if allow_redirects else build_opener(NoRedirect()).open
    try:
        with opener(request, timeout=timeout or settings.AI_SERVICE_TIMEOUT_SECONDS) as response:
            payload = json.load(response)
    except HTTPError as exc:
        with exc:
            if exc.code == 429:
                try:
                    wait = max(1, int(exc.headers.get("Retry-After", "60")))
                except (TypeError, ValueError):
                    wait = 60
                raise AIServiceThrottled(wait=wait) from exc
            if exc.code == 503:
                raise AIServiceUnavailable("The requested content service is unavailable.") from exc
            if exc.code in (400, 422):
                raise ValidationError({"detail": "The service rejected the source copy."}) from exc
            raise AIServiceBadGateway() from exc
    except (URLError, TimeoutError) as exc:
        if isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None), TimeoutError):
            raise AIServiceTimeout("The content service request timed out.") from exc
        raise AIServiceBadGateway() from exc
    except ValueError as exc:
        raise AIServiceBadGateway() from exc
    serializer = serializer_class(data=payload)
    if not serializer.is_valid():
        raise AIServiceBadGateway()
    return serializer.validated_data


def get_review_content(campaign, content_id, *, source_only=False):
    contents = campaign.generated_content.select_related(
        "generation_request", "optimization_source", "parent", "translation_source", "personalization_source",
    )
    if source_only:
        contents = contents.filter(optimization_source__isnull=True)
    return get_object_or_404(contents, pk=content_id)


def tone_input(content):
    return {"language": content.language or "en", "category": content.payload["category"], "copy": primary_copy(content)}


def analyze_copy(content):
    source_hash = source_fingerprint(content)
    profile = json.dumps([
        source_hash, content.language, ANALYZER_PROFILE, settings.AI_SENTIMENT_USE_MODEL,
        settings.AI_TRANSLATION_PROVIDER, settings.AI_TRANSLATION_INDIC_EN_REVISION,
    ])
    key = hashlib.sha256(profile.encode("utf-8")).hexdigest()
    record = content.analysis_reports.filter(fingerprint=key).first()
    now = timezone.now()
    if record and (record.expires_at is None or record.expires_at > now):
        return {**record.report, "content_id": content.pk, "source_hash": source_hash, "cached": True}

    data = tone_input(content)
    report = request_copy_service("sentiment", data, AnalysisPayloadSerializer)
    finding = report["sentiment"]
    modeled = finding["method"] == "multilingual_model"
    confidence = finding["confidence"]
    if (report["language"] != data["language"] or modeled != (confidence is not None)
            or modeled != (finding["confidence_kind"] == "uncalibrated_model_score")
            or (modeled and (not math.isfinite(confidence) or finding["analysis_language"] != data["language"]))):
        raise AIServiceBadGateway()
    expires_at = None if modeled else timezone.now() + FALLBACK_TTL
    record, created = ContentAnalysis.objects.get_or_create(
        content=content, fingerprint=key, defaults={"report": report, "expires_at": expires_at},
    )
    if not created:
        updated = ContentAnalysis.objects.filter(pk=record.pk, expires_at__lte=now).update(
            report=report, expires_at=expires_at,
        )
        if not updated:
            record.refresh_from_db()
            return {**record.report, "content_id": content.pk, "source_hash": source_hash, "cached": True}
    return {**report, "content_id": content.pk, "source_hash": source_hash, "cached": False}


def verify_copy_changes(original, revised, method):
    for name, text in revised.items():
        original_text = original[name]
        limit = 200 if name == "subject" else 10000
        if len(text) > max(limit, len(original_text)):
            if method != "manual":
                raise AIServiceBadGateway()
            raise ValidationError({name: "Stay within the copy length limit."})
        if method != "manual":
            if Counter(PLACEHOLDER.findall(text)) != Counter(PLACEHOLDER.findall(original_text)):
                raise AIServiceBadGateway()
        else:
            unknown = sorted(set(extract_placeholders(text)) - VALID_PLACEHOLDERS)
            if unknown:
                raise ValidationError({name: f"Replace unsupported placeholders {', '.join(unknown)}."})
    return [name for name in original if original[name] != revised[name]]


@transaction.atomic
def save_optimization(campaign, content_id, options, request):
    campaign = get_object_or_404(Campaign.objects.select_for_update(), pk=campaign.pk)
    if campaign.status not in COPY_EDITABLE_STATUSES:
        raise ValidationError({"detail": "Optimization is only allowed before campaign approval."})
    source = get_review_content(campaign, content_id, source_only=True)
    operation = GenerationRequest.Operation.OPTIMIZE
    key = get_idempotency_key(request)
    parameters = {"source_id": source.pk, **options}
    if key is not None:
        previous = campaign.generation_requests.select_related(
            "result__optimization_source", "result__parent", "result__generation_request",
        ).filter(author=request.user, idempotency_key=key).first()
        if previous:
            if previous.operation != operation or previous.parameters != parameters:
                raise Conflict("This idempotency key belongs to a different request.", code="idempotency_conflict")
            return previous.result

    upstream_draft = source.translation_source or source.personalization_source
    if (source.payload["category"] != campaign.category or hasattr(source, "next_version")
            or (upstream_draft and hasattr(upstream_draft, "next_version"))):
        raise Conflict("Use current copy that matches the campaign category.", code="stale_version")
    latest = source.optimizations.filter(next_version__isnull=True).first()
    method = options["method"]
    if method == "manual":
        if options.get("parent_id") != (latest.pk if latest else None):
            raise Conflict("Edit the latest optimization version.", code="stale_version")
        basis = latest or source
        revised = options["copy"]
        model = "manual"
        metadata = {}
    else:
        basis = source
        result = request_copy_service("optimize", {**tone_input(source), "method": method}, OptimizationPayloadSerializer)
        if (result["method"] != method or len(result["applied_rules"]) != len(set(result["applied_rules"]))
                or bool(result["applied_rules"]) != (result["copy"] != primary_copy(source))):
            raise AIServiceBadGateway()
        revised, model = result["copy"], result["model"]
        metadata = {name: result[name] for name in ("rules_version", "applied_rules", "before_tone", "after_tone")}

    changed = verify_copy_changes(primary_copy(basis), revised, method)
    if not changed:
        raise ValidationError({"detail": "No applicable style changes were found. Save a manual edit to revise the copy."})
    payload = CampaignGenerateResponseSerializer().normalize_content({
        **basis.payload,
        **revised,
        "provider": method,
        "model": model,
        "estimated_reading_time_seconds": max(1, len(revised["content"].split()) // 3),
        "metadata": {**metadata, "changed_fields": changed},
    })
    generation_request = campaign.generation_requests.create(
        author=request.user, operation=operation, idempotency_key=key, parameters=parameters,
    )
    return source.optimizations.create(
        campaign=campaign, generation_request=generation_request, parent=latest,
        version=latest.version + 1 if latest else 1, status=GeneratedContent.Status.OPTIMIZED,
        source_version=source.version, source_hash=source_fingerprint(source), language=source.language or "en", payload=payload,
    )
