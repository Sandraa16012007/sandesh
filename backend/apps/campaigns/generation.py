"""Persist campaign copy and serialize writes to the same campaign."""
import re

from django.db import OperationalError, ProgrammingError, transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import APIException, ValidationError

from .models import Campaign, COPY_EDITABLE_STATUSES, GeneratedContent, GenerationRequest
from .serializers import CampaignGenerateResponseSerializer
from .services import AIServiceBadGateway, Conflict, generate_campaign_content


class DraftStorageUnavailable(APIException):
    status_code = 503
    default_code = "draft_storage_unavailable"
    default_detail = "Saved draft storage is unavailable. Apply the campaign database migrations and try again."


def is_missing_draft_storage(exc):
    if not isinstance(exc, (OperationalError, ProgrammingError)):
        return False
    message = str(exc).splitlines()[0] if str(exc) else ""
    return any(
        message == f'relation "{table}" does not exist' or message == f"no such table: {table}"
        for table in (GenerationRequest._meta.db_table, GeneratedContent._meta.db_table)
    )


def get_generated_content(campaign, content_id):
    return get_object_or_404(
        campaign.generated_content.select_related("generation_request"),
        pk=content_id,
        translation_source__isnull=True,
        personalization_source__isnull=True,
        optimization_source__isnull=True,
    )


def get_idempotency_key(request):
    key = request.headers.get("Idempotency-Key")
    if key is not None and not re.fullmatch(r"[!-~]{1,128}", key):
        raise ValidationError({"idempotency_key": "Use 1 to 128 printable ASCII characters without spaces."})
    return key


@transaction.atomic
def save_generated_content(campaign, *, operation, options, content_id=None, request):
    # The lock covers replay lookup, the bounded upstream call and the save. A
    # duplicate worker cannot spend quota or append a second version meanwhile.
    campaign = get_object_or_404(Campaign.objects.select_for_update(), pk=campaign.pk)
    if campaign.status not in COPY_EDITABLE_STATUSES:
        raise ValidationError({"detail": "AI content generation and revision are only allowed before campaign approval."})

    key = get_idempotency_key(request)
    parameters = {"parent_id": content_id, **options}
    if key is not None:
        previous = campaign.generation_requests.select_related("result").filter(
            author=request.user, idempotency_key=key
        ).first()
        if previous:
            if previous.operation != operation or previous.parameters != parameters:
                raise Conflict("This idempotency key was already used for a different request.", code="idempotency_conflict")
            return previous.result

    parent = get_generated_content(campaign, content_id) if content_id is not None else None
    if parent and hasattr(parent, "next_version"):
        raise Conflict("Use the latest version of this draft.", code="stale_version")

    generation_options = dict(parent.generation_request.generation_options) if parent else {}
    if parent and "prompt_type" in parent.payload:
        generation_options.setdefault("prompt_type", parent.payload["prompt_type"])
    if operation != GenerationRequest.Operation.REVISE:
        generation_options.update(options)
    action_type = generation_options.pop("action_type", operation)

    # Reserve persistence before spending provider quota. The transaction rolls
    # this row back if the provider, validation, or version write fails.
    generation_request = campaign.generation_requests.create(
        author=request.user,
        operation=operation,
        idempotency_key=key,
        parameters=parameters,
        generation_options=generation_options,
    )
    if operation == GenerationRequest.Operation.REVISE:
        payload = {**parent.payload, **options}
        if "content" in options:
            payload["estimated_reading_time_seconds"] = max(1, len(payload["content"].split()) // 3)
        payload = CampaignGenerateResponseSerializer().normalize_content(payload)
    else:
        payload = generate_campaign_content(
            campaign, **generation_options, action_type=action_type, actor=request.user, request=request
        )
        serializer = CampaignGenerateResponseSerializer(data=payload)
        if not serializer.is_valid() or serializer.validated_data["category"] != campaign.category:
            raise AIServiceBadGateway()
        payload = serializer.validated_data
    return campaign.generated_content.create(
        generation_request=generation_request,
        parent=parent,
        version=parent.version + 1 if parent else 1,
        payload=payload,
    )
