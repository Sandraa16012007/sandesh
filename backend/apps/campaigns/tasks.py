import logging
from time import perf_counter, sleep

from celery import shared_task
from kombu.exceptions import OperationalError
from rest_framework.exceptions import ValidationError

from .models import TranslationJob
from .services import AIServiceBadGateway, AIServiceTimeout, AIServiceUnavailable
from .translation_jobs import DISPATCH_SECONDS, begin_step, finish_step, reserve_step
from .translations import TranslationBusy, call_translation, draft_texts

logger = logging.getLogger(__name__)


@shared_task(name="campaigns.dispatch_due_runs", ignore_result=True, acks_late=True, time_limit=120)
def dispatch_due_runs():
    from .distribution_worker import dispatch_due

    dispatch_due()


@shared_task(name="campaigns.dispatch_translation_step", ignore_result=True)
def dispatch_translation_step():
    reserved = reserve_step()
    if reserved:
        try:
            translate_job_step.apply_async(
                args=reserved, argsrepr=f"({reserved[0]}, <lease>)", expires=DISPATCH_SECONDS, retry=False,
            )
        except OperationalError as exc:
            # PostgreSQL retains the job. An uncertain broker delivery is
            # fenced off by the token and retried after the dispatch lease.
            logger.warning("Translation dispatch failed job=%s error=%s", reserved[0], type(exc).__name__)


def translate_language(job, source, language):
    for delay in (5, 10, None):
        try:
            return call_translation(
                draft_texts(source.payload), [language], provider=job.provider, revision=job.model_revision,
            )[language]
        except TranslationBusy:
            if delay is None:
                code = "translation_busy"
                break
            sleep(delay)
        except (AIServiceBadGateway, AIServiceUnavailable):
            code = "service_unavailable"
            break
        except AIServiceTimeout:
            code = "translation_timeout"
            break
        except ValidationError:
            code = "invalid_source"
            break
    return {"status": "error", "code": code}


@shared_task(name="campaigns.translate_job_step", ignore_result=True, acks_late=True, time_limit=700)
def translate_job_step(job_id, token):
    campaign_id = TranslationJob.objects.filter(pk=job_id).values_list("source__campaign_id", flat=True).first()
    if campaign_id is None:
        return
    step = begin_step(job_id, token, campaign_id)
    if step is None:
        return
    job, source, language = step
    started = perf_counter()
    outcome = translate_language(job, source, language)
    finish_step(job_id, token, campaign_id, language, outcome)
    logger.info("Translation job=%s language=%s status=%s code=%s elapsed_s=%.3f",
                job_id, language, outcome["status"], outcome.get("code", "-"), perf_counter() - started)
