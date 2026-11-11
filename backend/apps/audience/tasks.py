"""Celery tasks for CSV audience imports (PRD Section 8.3)."""
from __future__ import annotations

from celery import shared_task

from .import_service import process_import_job


@shared_task(name="audience.process_import_job", bind=True)
def process_import_job_task(self, job_id: int) -> int:
    """
    Process one queued import job.

    The service is idempotent per row (database unique indexes) and marks the
    job FAILED itself if anything goes wrong, so Celery retries cannot create
    duplicate audience members. The task returns the job id for logs/tests.
    """
    process_import_job(job_id)
    return job_id
