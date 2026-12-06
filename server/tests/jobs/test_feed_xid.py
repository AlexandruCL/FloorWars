"""The feed fix (W5-3, Week 4 decision): a lower event id committed after a higher one."""

import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, create_engine, text

from app.events.feed import lock_feed
from app.seasons import state
from app.segments import claim
from tests.helpers import TEST_DB_URL
from tests.segments.api_world import Climber, World, climb, make_world

INSERT = (
    "INSERT INTO game_event (kind, season_id, building_id, to_team) "
    "VALUES ('building_flipped', :s, :b, :t) RETURNING id"
)


@pytest.fixture
def world(make_app: Callable[..., TestClient]) -> World:
    return make_world(make_app())


@contextmanager
def transaction() -> Iterator[Connection]:
    """An open transaction on its own connection; rolled back unless the test commits it."""
    assert TEST_DB_URL
    engine = create_engine(TEST_DB_URL)
    try:
        with engine.connect() as conn:
            try:
                yield conn
            finally:
                conn.rollback()  # a leaked writer would hold xmin back for every later test
    finally:
        engine.dispose()


def _flip(conn: Connection, world: World) -> int:
    params = {"s": world.season_id, "b": world.building_id, "t": world.team_ids["AC"]}
    value = conn.execute(text(INSERT), params).scalar_one()
    assert isinstance(value, int)
    return value


def _ids(user: Climber, since: int = 0) -> list[int]:
    response = user.client.get("/v1/me/events", params={"since": since}, headers=user.headers)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return [item["event_id"] for item in body["items"]]


def test_an_open_transaction_between_two_writers_does_not_hide_an_event(world: World) -> None:
    """W5-10 review: xids older < middle < younger; the younger writer commits id N, the older one
    commits N+1, the middle one stays open. The former ``txid < xmin`` filter returned only N+1
    and the next poll (since=N+1) never saw N."""
    user = world.climber()
    with transaction() as older, transaction() as middle, transaction() as younger:
        for conn in (older, middle, younger):  # xids in this order
            conn.execute(text("SELECT pg_current_xact_id()"))
        lock_feed(younger)
        low = _flip(younger, world)
        younger.commit()
        lock_feed(older)
        high = _flip(older, world)
        older.commit()
        assert _ids(user) == [low, high]  # middle is still open
    assert _ids(user, high) == []


def test_an_older_transaction_cannot_insert_behind_a_younger_one(world: World) -> None:
    """The case the xmin filter alone misses: the older transaction (lower xid) would insert
    the higher id and commit first. The feed lock makes it wait for the younger one's commit."""
    user = world.climber()
    inserted: list[int] = []
    with transaction() as older, transaction() as younger:
        older.execute(text("SELECT pg_current_xact_id()"))  # takes its xid first, like a claim
        lock_feed(younger)
        low = _flip(younger, world)

        def write_older() -> None:
            lock_feed(older)
            inserted.append(_flip(older, world))
            older.commit()

        writer = threading.Thread(target=write_older)
        writer.start()
        writer.join(timeout=1)  # with the lock it is still waiting here
        seen = _ids(user)
        younger.commit()
        writer.join(timeout=10)
    assert not writer.is_alive()
    since = seen[-1] if seen else 0
    assert low in seen + _ids(user, since)
    assert inserted and low < inserted[0]


def test_every_event_writer_takes_the_feed_lock(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    def spy(name: str) -> Callable[[Any], None]:
        def take(db: Any) -> None:
            calls.append(name)
            lock_feed(db)

        return take

    monkeypatch.setattr(claim, "lock_feed", spy("claim"))
    monkeypatch.setattr(state, "lock_feed", spy("pause"))
    body = world.climber().ok(climb(minutes_ago=1))  # first points: a flip to AC
    assert len(body["flips"]) == 1
    with world.client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        state.set_paused(db, world.season_id, True, datetime.now(UTC))
    assert calls == ["claim", "pause"]
