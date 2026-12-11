from celery import Celery
from celery.schedules import crontab

from src.core.config import settings

celery_app = Celery("app", broker=settings.CELERY_BROKER_URL)

celery_app.conf.update(
    # Tasks live in src/apps/<app>/tasks.py and src/services/tasks.py
    include=["src.services.tasks", "src.apps.auth.tasks", "src.apps.ai.tasks"],
    timezone="UTC",
    task_ignore_result=True,
    # Reliability: a task is acknowledged only after it finished.
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_time_limit=300,
    task_soft_time_limit=270,
    # Memory leaks: a worker process is replaced after 500 tasks or 300 MB.
    worker_max_tasks_per_child=500,
    worker_max_memory_per_child=300_000,
    # An unreachable broker must not hang an API request.
    broker_transport_options={"confirm_publish": True},
    broker_connection_timeout=3,
    broker_connection_retry_on_startup=True,
    task_publish_retry_policy={"max_retries": 2, "interval_start": 0.2, "interval_max": 0.5},
    # Queues: slow work in its own queue does not block the rest.
    task_default_queue="default",
    task_routes={
        "src.services.tasks.send_email": {"queue": "email"},
        "src.apps.ai.tasks.generate": {"queue": "ai"},
    },
    beat_schedule={
        "delete-unverified-users": {
            "task": "src.apps.auth.tasks.delete_unverified_users",
            "schedule": crontab(hour=3, minute=0),
        },
        "fail-stuck-generations": {
            "task": "src.apps.ai.tasks.fail_stuck_generations",
            "schedule": crontab(minute="*/10"),
        },
    },
)
