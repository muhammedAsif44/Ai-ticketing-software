"""Celery: background jobs. The worker runs them; beat starts the timed ones.

Docker runs both (see docker-compose.yml). To run them on Windows by hand,
the worker needs the solo pool:
    uv run celery -A app.worker.celery_app worker --pool=solo --loglevel=INFO
    uv run celery -A app.worker.celery_app beat --loglevel=INFO
"""

from typing import Any

from celery import Celery, signals

from app.core.config import get_settings
from app.core.logs import configure_logging
from app.core.monitoring import init_sentry

settings = get_settings()

celery_app = Celery(
    "ticketing", broker=settings.redis_url, include=["app.worker.tasks"]
)
celery_app.conf.update(
    # A job leaves the queue only when it finished: a worker that dies
    # mid-job does not lose it.
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_ignore_result=True,
    timezone="UTC",
    enable_utc=True,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "read-support-mailbox": {
            "task": "app.worker.tasks.read_mailbox",
            "schedule": float(settings.mail_poll_seconds),
            # A missed run is not worth doing late: the next one reads the same.
            "options": {"expires": float(settings.mail_poll_seconds)},
        },
        "resend-waiting-emails": {
            "task": "app.worker.tasks.resend_waiting_emails",
            "schedule": 300.0,
            "options": {"expires": 300.0},
        },
    },
)


# Celery calls these when a worker or beat starts. Connecting setup_logging
# also stops Celery from installing its own log format.
def _setup_logging(**_: Any) -> None:
    configure_logging(settings)


def _start_monitoring(**_: Any) -> None:
    init_sentry(settings)


signals.setup_logging.connect(_setup_logging, weak=False)
signals.celeryd_init.connect(_start_monitoring, weak=False)
signals.beat_init.connect(_start_monitoring, weak=False)
