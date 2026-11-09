"""
Celery background tasks for the core app.
"""
import logging
from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name="apps.core.tasks.test_celery_task", bind=True)
def test_celery_task(self, x: int = 5, y: int = 7) -> dict:
    """
    Test task to verify Celery broker, worker discovery, and execution.
    Returns structured execution result.
    """
    result = x + y
    task_id = self.request.id
    logger.info("Celery test task %s executed: %d + %d = %d", task_id, x, y, result)
    return {
        "task_id": task_id,
        "x": x,
        "y": y,
        "result": result,
        "status": "SUCCESS",
    }

