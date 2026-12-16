"""Durable translation steps. PostgreSQL is the job store and dispatch outbox."""
import hashlib
import json
from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from django.db import connection, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import Throttled

from .generation import get_generated_content
from .models import Campaign, COPY_EDITABLE_STATUSES, TranslationJob
from .translations import cached_translations, check_source, persist_translation, source_state

ACTIVE = (TranslationJob.Status.QUEUED, TranslationJob.Status.RUNNING)
QUEUE_CAPACITY = 50
DISPATCH_SECONDS = 30
DISPATCH_LEASE_SECONDS = 45


def lock_queue():
    # Serialize admission and dispatch across API and Celery processes. The
    # lock lasts only for a short DB transaction, never during inference.
    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [72307691])


def result_row(status, **values):
    return {"status": status, **values}


def cached_row(translation):
    return result_row("ok", translation_id=translation.pk, cached=True)


def update_status(job):
    statuses = {row["status"] for row in job.results.values()}
    if "queued" in statuses or "running" in statuses:
        job.status = TranslationJob.Status.RUNNING if statuses - {"queued"} else TranslationJob.Status.QUEUED
    else:
        job.status = TranslationJob.Status.COMPLETED if "ok" in statuses else TranslationJob.Status.FAILED


def release_step(job):
    job.lease_until = None
    job.lease_token = None
    update_status(job)
    job.save(update_fields=["status", "results", "lease_until", "lease_token", "updated_at"])


def queued_jobs():
    return TranslationJob.objects.filter(status__in=ACTIVE)


@transaction.atomic
def enqueue_translation(campaign, source, languages, profile, actor, retry_failed=False):
    lock_queue()
    campaign = get_object_or_404(Campaign.objects.select_for_update(), pk=campaign.pk)
    source = get_generated_content(campaign, source.pk)
    state = source_state(source)
    check_source(campaign, state)
    targets = sorted(languages)
    provider, revision = profile
    signature = json.dumps([source.pk, state[0], state[1], targets, provider, revision])
    key = hashlib.sha256(signature.encode()).hexdigest()
    job = source.translation_jobs.select_for_update().filter(request_key=key).first()
    if job and job.status in ACTIVE:
        return job

    cached = cached_translations(source, state, targets, provider, revision)
    results = {
        language: cached_row(cached[language]) if language in cached
        else job.results[language] if job and (job.results[language]["status"] == "ok" or not retry_failed)
        else result_row("queued")
        for language in targets
    }
    if any(row["status"] == "queued" for row in results.values()) and queued_jobs().count() >= QUEUE_CAPACITY:
        raise Throttled(wait=5, detail="The translation queue is full. Try again shortly.")
    if not job:
        job = TranslationJob(
            source=source, source_version=state[1], source_hash=state[0], request_key=key,
            requested_by=actor, targets=targets, provider=provider, model_revision=revision,
        )
    elif job.results == results:
        return job
    job.results = results
    update_status(job)
    job.save()
    return job


@transaction.atomic
def reserve_step():
    lock_queue()
    now = timezone.now()
    jobs = queued_jobs()
    if jobs.filter(lease_until__gt=now).exists():
        return None
    job = jobs.select_for_update().order_by("id").first()
    if job is None or (job.lease_until and job.lease_until > now):
        return None
    for language, row in job.results.items():
        if row["status"] == "running":
            # A dead worker may have started inference before losing its reply.
            # Keep prior successes and move on without guessing whether to rerun.
            job.results[language] = result_row("error", code="worker_interrupted")
    update_status(job)
    if job.status not in ACTIVE:
        release_step(job)
        return None
    job.lease_token = uuid4()
    job.lease_until = now + timedelta(seconds=DISPATCH_LEASE_SECONDS)
    job.save(update_fields=["status", "results", "lease_token", "lease_until", "updated_at"])
    return job.pk, str(job.lease_token)


def locked_job(job_id, token, campaign_id):
    campaign = Campaign.objects.select_for_update().filter(pk=campaign_id).first()
    if campaign is None:
        return None, None
    job = TranslationJob.objects.select_for_update().filter(pk=job_id, lease_token=token).first()
    if job is None or job.lease_until <= timezone.now():
        return None, None
    return campaign, job


def verify_source(campaign, job, source):
    state = source_state(source)
    if campaign.status not in COPY_EDITABLE_STATUSES:
        code = "campaign_not_draft"
    elif state[2] or state[:2] != (job.source_hash, job.source_version):
        code = "stale_version"
    else:
        return state
    for language, result in job.results.items():
        if result["status"] in ("queued", "running"):
            job.results[language] = result_row("error", code=code)
    release_step(job)
    return None


@transaction.atomic
def begin_step(job_id, token, campaign_id):
    campaign, job = locked_job(job_id, token, campaign_id)
    if job is None or any(row["status"] == "running" for row in job.results.values()):
        return None
    source = job.source
    state = verify_source(campaign, job, source)
    if state is None:
        return None
    pending = [target for target in job.targets if job.results[target]["status"] == "queued"]
    cached = cached_translations(source, state, pending, job.provider, job.model_revision)
    for target, record in cached.items():
        job.results[target] = cached_row(record)
    language = next((target for target in pending if target not in cached), None)
    if language is None:
        release_step(job)
        return None
    job.results[language] = result_row("running")
    job.status = TranslationJob.Status.RUNNING
    job.lease_until = timezone.now() + timedelta(seconds=settings.AI_TRANSLATION_LANGUAGE_TIMEOUT_SECONDS + 80)
    job.save(update_fields=["status", "results", "lease_until", "updated_at"])
    return job, source, language


@transaction.atomic
def finish_step(job_id, token, campaign_id, language, outcome):
    campaign, job = locked_job(job_id, token, campaign_id)
    if job is None:
        return
    source = job.source
    state = verify_source(campaign, job, source)
    if state is None:
        return
    saved = cached_translations(source, state, [language], job.provider, job.model_revision).get(language)
    if saved:
        job.results[language] = cached_row(saved)
    elif outcome["status"] == "ok":
        record = persist_translation(source, job, language, outcome)
        job.results[language] = result_row("ok", translation_id=record.pk, cached=False)
    else:
        job.results[language] = result_row("error", code=outcome["code"])
    release_step(job)
