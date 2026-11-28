"""The feed fix (W5-3, Week 4 decision): a lower event id committed after a higher one."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, create_engine, text

from tests.helpers import TEST_DB_URL
from tests.segments.api_world import Climber, World, make_world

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


def test_a_later_commit_of_a_lower_id_is_not_skipped(world: World) -> None:
    user = world.climber()
    with transaction() as first, transaction() as second:
        low = _flip(first, world)
        high = _flip(second, world)
        second.commit()
        # The higher id is committed, but the lower one is still in flight: nothing yet.
        assert _ids(user) == []
        first.commit()
    assert low < high
    assert _ids(user) == [low, high]


@pytest.mark.xfail(
    strict=True,
    reason="known gap of the decided xmin filter: xid order differs from event id order "
    "(blocked, W5-3 report)",
)
def test_a_lower_id_from_a_younger_transaction_is_not_skipped(world: World) -> None:
    user = world.climber()
    with transaction() as older, transaction() as younger:
        older.execute(text("SELECT pg_current_xact_id()"))  # takes its xid first, like a claim
        low = _flip(younger, world)
        high = _flip(older, world)
        older.commit()
        seen = _ids(user)
        younger.commit()
    since = seen[-1] if seen else 0
    assert low in seen + _ids(user, since)
    assert low < high
