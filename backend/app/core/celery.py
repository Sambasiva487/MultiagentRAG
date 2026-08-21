"""Celery Configuration for Background Tasks."""

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def create_celery_app() -> Celery:
    """Create and configure Celery application."""
    celery_app = Celery("multi_agent_rag")

    celery_app.conf.update(
        broker_url=settings.celery_broker_url,
        result_backend=settings.celery_result_backend,
        task_serializer=settings.celery_task_serializer,
        result_serializer=settings.celery_result_serializer,
        accept_content=settings.celery_accept_content,
        timezone=settings.celery_timezone,
        enable_utc=settings.celery_enable_utc,
        task_track_started=True,
        task_time_limit=3600,
        task_soft_time_limit=3300,
        worker_prefetch_multiplier=4,
        worker_max_tasks_per_child=1000,
        result_expires=86400,
        beat_schedule={
            "cleanup-expired-sessions": {
                "task": "app.tasks.cleanup.cleanup_expired_sessions",
                "schedule": crontab(hour=3, minute=0),
            },
            "cleanup-temp-files": {
                "task": "app.tasks.cleanup.cleanup_temp_files",
                "schedule": crontab(hour=4, minute=0),
            },
            "reindex-stale-documents": {
                "task": "app.tasks.maintenance.reindex_stale_documents",
                "schedule": crontab(hour=2, minute=0),
            },
        },
        task_routes={
            "app.tasks.ingestion.*": {"queue": "ingestion"},
            "app.tasks.rag.*": {"queue": "rag"},
            "app.tasks.cleanup.*": {"queue": "maintenance"},
            "app.tasks.maintenance.*": {"queue": "maintenance"},
        },
        task_annotations={
            "app.tasks.ingestion.process_document": {
                "rate_limit": "10/m",
                "time_limit": 1800,
            },
            "app.tasks.rag.generate_response": {
                "rate_limit": "30/m",
                "time_limit": 300,
            },
        },
    )

    # Auto-discover tasks
    celery_app.autodiscover_tasks([
        "app.tasks.ingestion",
        "app.tasks.rag",
        "app.tasks.cleanup",
        "app.tasks.maintenance",
    ])

    logger.info("Celery application configured")
    return celery_app


celery_app = create_celery_app()


@celery_app.task(bind=True, ignore_result=True)
def debug_task(self) -> None:
    """Debug task for testing Celery."""
    logger.info("Debug task executed", task_id=self.request.id)