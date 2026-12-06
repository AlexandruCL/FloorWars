"""Retention (plan 8, W5-3): raw climbs for 12 months, game events for 30 days after a season.

- ``drop_old_partitions``: drops each ``climb_segment_YYYYMM`` partition whose month ended at least
  12 months ago (a partition drop, not a slow ``DELETE``; needs the migrator role, as
  ``ensure_partitions`` does).
- ``delete_old_events``: deletes the ``game_event`` rows of seasons that ended more than 30 days
  ago (Week 4 decision 2026-11-20).
- Rejected receipts and fraud flags: ``app.segments.repository.purge_rejected``.

Each function is idempotent and leaves the commit to the caller.
"""

import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import Connection, delete, func, select, text
from sqlalchemy.orm import Session

from app.db.models import GameEvent, Season
from app.segments.partitions import _month_start

RAW_RETENTION_MONTHS = 12
EVENT_RETENTION = timedelta(days=30)
_PARTITION = re.compile(r"climb_segment_(\d{4})(\d{2})")


def drop_old_partitions(conn: Connection, now: datetime) -> list[str]:
    """Drop the partitions whose month ended at or before ``now`` minus 12 months; their names."""
    current = now.astimezone(UTC)
    # Partition bounds are month starts, so "end <= now - 12 months" is "end <= this month start".
    cutoff = _month_start(current.year - 1, current.month - 1)
    children = conn.execute(
        text(
            "SELECT c.relname FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid "
            "WHERE i.inhparent = 'public.climb_segment'::regclass ORDER BY c.relname"
        )
    ).scalars()
    dropped = []
    for name in children:
        match = _PARTITION.fullmatch(name)
        if match is None:
            continue  # not one of ours: never dropped
        year, month = int(match[1]), int(match[2])
        if _month_start(year, month) <= cutoff:  # month index ``month`` is the next month's start
            # The name matched the pattern above; DDL takes no bound parameters.
            # W5-10: the DROP locks the parent; never queue uploads behind a long reader.
            conn.execute(text("SET LOCAL lock_timeout = '5s'"))
            conn.execute(text(f"DROP TABLE public.{name}"))
            dropped.append(name)
    return dropped


def delete_old_events(db: Session, now: datetime) -> int:
    """Delete the events of seasons that ended more than 30 days before ``now``; the count."""
    ended = select(Season.id).where(func.upper(Season.active_during) < now - EVENT_RETENTION)
    result = db.execute(
        delete(GameEvent)
        .where(GameEvent.season_id.in_(ended))
        .execution_options(synchronize_session=False)
    )
    return int(getattr(result, "rowcount", 0) or 0)
