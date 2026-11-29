"""The Celery jobs (W5-3): schedule, broker URL, partitions, retention; each task run twice.

No broker: the task functions are called directly, on the test database (``_engine`` patched).
"""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import SecretStr
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.orm import Session

from app.jobs import worker
from app.jobs.retention import delete_old_events, drop_old_partitions
from app.segments.partitions import ensure_partitions
from tests.helpers import TEST_DB_URL, insert_user, new_email, settings_for_tests

NOW = datetime.now(UTC)


@pytest.fixture
def engine(clean: None, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    assert TEST_DB_URL
    eng = create_engine(TEST_DB_URL)
    monkeypatch.setattr(worker, "_engine", lambda: eng)
    yield eng
    eng.dispose()


@pytest.fixture
def conn(engine: Engine) -> Iterator[Connection]:
    """Rolled back at the end, so dropped or created partitions come back or go."""
    with engine.connect() as connection:
        tx = connection.begin()
        try:
            yield connection
        finally:
            tx.rollback()


def _partitions(conn: Connection) -> set[str]:
    return set(
        conn.execute(
            text(
                "SELECT c.relname FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid "
                "WHERE i.inhparent = 'public.climb_segment'::regclass"
            )
        ).scalars()
    )


def _season(engine: Engine, lo: datetime, hi: datetime) -> int:
    with engine.begin() as c:
        value = c.execute(
            text(
                "INSERT INTO season (active_during) VALUES (tstzrange(CAST(:lo AS timestamptz), "
                "CAST(:hi AS timestamptz))) RETURNING id"
            ),
            {"lo": lo, "hi": hi},
        ).scalar_one()
    assert isinstance(value, int)
    return value


def _event(engine: Engine, season_id: int) -> None:
    with engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO game_event (kind, season_id, to_team) "
                "VALUES ('building_flipped', :s, 1)"
            ),
            {"s": season_id},
        )


def _count(engine: Engine, sql: str) -> int:
    with engine.connect() as c:
        value = c.execute(text(sql)).scalar_one()
    assert isinstance(value, int)
    return value


def test_broker_url_swaps_the_database_index() -> None:
    settings = settings_for_tests(valkey_url=SecretStr("redis://:pw@valkey:6379/0"))
    assert worker.broker_url(settings) == "redis://:pw@valkey:6379/1"
    no_path = settings_for_tests(valkey_url=SecretStr("redis://valkey:6379"), celery_valkey_db=3)
    assert worker.broker_url(no_path) == "redis://valkey:6379/3"
    assert worker.broker_url(settings_for_tests(valkey_url=None)) is None


def test_beat_schedules_every_job() -> None:
    schedule = worker.celery.conf.beat_schedule
    tasks = {entry["task"] for entry in schedule.values()}
    assert tasks == {
        "floorwars.close_seasons",
        "floorwars.ensure_partitions",
        "floorwars.retention",
    }
    assert tasks <= set(worker.celery.tasks)


def test_close_seasons_task_twice(engine: Engine) -> None:
    ended = _season(engine, NOW - timedelta(days=14), NOW - timedelta(minutes=1))
    _season(engine, NOW, NOW + timedelta(days=14))  # running: not closed
    assert worker.close_seasons(NOW) == 1
    assert worker.close_seasons(NOW) == 0
    assert _count(engine, "SELECT count(*) FROM season_result") == 1
    closed = _count(engine, "SELECT count(*) FROM season WHERE closed_at IS NOT NULL")
    assert closed == 1
    assert _count(engine, "SELECT min(season_id) FROM season_result") == ended


def test_partitions_task_twice_creates_ahead(engine: Engine) -> None:
    assert worker.make_partitions(NOW) == 4
    assert worker.make_partitions(NOW) == 4
    ahead = NOW.replace(day=1) + timedelta(days=62)  # two months on
    with engine.connect() as c:
        assert f"climb_segment_{ahead:%Y%m}" in _partitions(c)


def test_drop_old_partitions_boundary(conn: Connection) -> None:
    ensure_partitions(conn, months_ahead=0, now=datetime(2020, 2, 15, tzinfo=UTC))
    conn.execute(
        text(
            "CREATE TABLE public.climb_segment_keep PARTITION OF public.climb_segment "
            "FOR VALUES FROM ('2019-01-01') TO ('2019-02-01')"
        )
    )
    live = _partitions(conn) - {"climb_segment_202001", "climb_segment_202002"}
    # 2020-01 ends 2020-02-01: one microsecond short of 12 months, it stays.
    assert drop_old_partitions(conn, datetime(2021, 1, 31, 23, 59, 59, tzinfo=UTC)) == []
    assert drop_old_partitions(conn, datetime(2021, 2, 1, tzinfo=UTC)) == ["climb_segment_202001"]
    assert drop_old_partitions(conn, datetime(2021, 2, 1, tzinfo=UTC)) == []  # second run
    assert _partitions(conn) == live | {"climb_segment_202002"}  # other names never dropped


def test_delete_old_events_boundary(engine: Engine) -> None:
    ended_at = NOW - timedelta(days=40)
    old = _season(engine, ended_at - timedelta(days=14), ended_at)
    recent = _season(engine, NOW - timedelta(days=14), NOW - timedelta(days=1))
    _event(engine, old)
    _event(engine, recent)
    with Session(engine) as db:
        assert delete_old_events(db, ended_at + timedelta(days=30)) == 0  # exactly 30 days: kept
        assert delete_old_events(db, ended_at + timedelta(days=30, seconds=1)) == 1
        db.commit()
    assert _count(engine, "SELECT count(*) FROM game_event") == 1


def test_retention_task_twice_purges_and_deletes(engine: Engine) -> None:
    with Session(engine) as db:
        user_id = insert_user(db, new_email())
    with engine.begin() as c:
        for age_days in (40, 1):
            c.execute(
                text(
                    "INSERT INTO segment_receipt (device_id, id, user_id, status, reject_reason, "
                    "created_at) VALUES (:d, :i, :u, 'rejected', 'steps_range', :at)"
                ),
                {
                    "d": uuid.uuid4(),
                    "i": uuid.uuid4(),
                    "u": user_id,
                    "at": NOW - timedelta(days=age_days),
                },
            )
    old = _season(engine, NOW - timedelta(days=60), NOW - timedelta(days=31))
    _event(engine, old)
    first = worker.retention(NOW)
    assert first == {"partitions": 0, "receipts": 1, "flags": 0, "events": 1}
    assert worker.retention(NOW) == {"partitions": 0, "receipts": 0, "flags": 0, "events": 0}
    assert _count(engine, "SELECT count(*) FROM segment_receipt") == 1
