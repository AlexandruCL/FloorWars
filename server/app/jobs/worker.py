"""The Celery app: one worker running beat in the same process (decided 2026-11-28, Q8)::

    celery -A app.jobs.worker worker -B --concurrency 1 -s /tmp/celerybeat-schedule

Broker and result backend: Valkey (``redis://``; kombu has no Valkey transport) at
``celery_valkey_db``. A known kombu issue can deliver a task twice on Valkey 8, so every task is
idempotent: closing a closed season, creating an existing partition or deleting what is already
gone changes nothing. Each task opens short transactions of its own and logs counts only.

The worker needs the migrator role's database URL: partitions are created and dropped with DDL.
"""

import logging
from datetime import UTC, datetime
from functools import cache
from typing import Any
from urllib.parse import urlsplit

from celery import Celery  # type: ignore[import-untyped]
from celery.schedules import crontab  # type: ignore[import-untyped]
from celery.signals import setup_logging  # type: ignore[import-untyped]
from sqlalchemy import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings
from app.db.session import database_url, make_engine
from app.jobs.retention import delete_old_events, drop_old_partitions
from app.logging_config import configure_logging
from app.seasons.close import close_due_seasons
from app.segments.partitions import ensure_partitions
from app.segments.repository import purge_rejected

logger = logging.getLogger("floorwars.jobs")


def broker_url(settings: Settings) -> str | None:
    """``valkey_url`` with its database index replaced by ``celery_valkey_db``."""
    if settings.valkey_url is None:
        return None
    parts = urlsplit(settings.valkey_url.get_secret_value())
    return parts._replace(path=f"/{settings.celery_valkey_db}").geturl()


_settings = get_settings()
celery = Celery("floorwars")
celery.conf.update(
    broker_url=broker_url(_settings),
    result_backend=broker_url(_settings),
    result_expires=86_400,
    broker_connection_retry_on_startup=True,
    timezone="UTC",
    enable_utc=True,
    worker_hijack_root_logger=False,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    beat_schedule={
        # ends_at passes at any minute; results appear within a minute.
        "close-seasons": {"task": "floorwars.close_seasons", "schedule": 60.0},
        "ensure-partitions": {
            "task": "floorwars.ensure_partitions",
            "schedule": crontab(minute=0, hour=3),
        },
        "retention": {"task": "floorwars.retention", "schedule": crontab(minute=30, hour=3)},
    },
)


@setup_logging.connect  # type: ignore[untyped-decorator]
def _logging(**_: Any) -> None:
    """The API's JSON log format for the worker too (Celery's own setup is skipped)."""
    configure_logging(get_settings().log_level)


@cache
def _engine() -> Engine:
    return make_engine(database_url())


def _session() -> Session:
    return sessionmaker(_engine(), expire_on_commit=False)()


def close_seasons(now: datetime | None = None) -> int:
    """Close every ended season (``app.seasons.close``)."""
    with _session() as db:
        closed = close_due_seasons(db, now or datetime.now(UTC))
    logger.info("seasons closed", extra={"count": closed})
    return closed


def make_partitions(now: datetime | None = None) -> int:
    """The daily run of ``ensure_partitions`` (the CLI stays for deploys)."""
    with _engine().begin() as conn:
        names = ensure_partitions(conn, now=now)
    logger.info("partitions present", extra={"count": len(names)})
    return len(names)


def retention(now: datetime | None = None) -> dict[str, int]:
    """Drop old partitions, purge old rejections, delete old events: three transactions."""
    at = now or datetime.now(UTC)
    try:
        with _engine().begin() as conn:
            partitions = len(drop_old_partitions(conn, at))
    except OperationalError:  # lock_timeout: a long reader held the parent; tomorrow's run retries
        logger.warning("partition drop skipped: lock timeout")
        partitions = 0
    with _session() as db:
        receipts, flags = purge_rejected(db, at)
        db.commit()
    with _session() as db:
        events = delete_old_events(db, at)
        db.commit()
    counts = {
        "partitions": partitions,
        "receipts": receipts,
        "flags": flags,
        "events": events,
    }
    logger.info("retention done", extra=counts)
    return counts


celery.task(name="floorwars.close_seasons")(close_seasons)
celery.task(name="floorwars.ensure_partitions")(make_partitions)
celery.task(name="floorwars.retention")(retention)
