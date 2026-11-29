"""The pause switch (W5-1, Q4): ``app.seasons.state`` and its checks on the scoring paths."""

import json
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
import valkey
from fastapi.testclient import TestClient
from sqlalchemy.dialects.postgresql import Range

from app.leaderboards import EVENTS_CHANNEL
from app.seasons import state
from tests.checkins.conftest import KEY_HEX, qr_body, token_for
from tests.helpers import TEST_VALKEY_URL, settings_for_tests
from tests.landing.test_landing_api import post_scan
from tests.me.contract import assert_matches
from tests.segments.api_world import World, climb, make_world, scalar


@pytest.fixture
def world(make_app: Callable[..., TestClient]) -> World:
    if not TEST_VALKEY_URL:
        pytest.skip("FLOORWARS_TEST_VALKEY_URL not set")
    return make_world(make_app(qr_hmac_key=KEY_HEX))


@pytest.fixture
def published(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Subscribe to the events channel; ``set_paused`` publishes through the test Valkey."""
    assert TEST_VALKEY_URL
    monkeypatch.setattr(state, "get_settings", lambda: settings_for_tests())
    client = valkey.Valkey.from_url(TEST_VALKEY_URL)
    sub = client.pubsub()
    sub.subscribe(EVENTS_CHANNEL)
    sub.get_message(timeout=1)  # subscribe confirmation

    def take() -> dict[str, Any] | None:
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            msg = sub.get_message(timeout=0.2)
            if msg and msg["type"] == "message":
                loaded: dict[str, Any] = json.loads(msg["data"])
                return loaded
        return None

    yield take
    sub.close()
    client.close()


def pause(world: World, paused: bool) -> None:
    with world.client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        state.set_paused(db, world.season_id, paused, datetime.now(UTC))


def events(world: World) -> int:
    return int(scalar(world.client, "SELECT count(*) FROM game_event WHERE kind = 'season_state'"))


def test_pause_and_resume_write_one_event_each(world: World, published: Any) -> None:
    user = world.climber()
    pause(world, True)
    message = published()
    assert message is not None
    assert message["season_id"] == world.season_id  # for the hub, which strips it
    assert scalar(world.client, "SELECT paused FROM season") is True
    assert events(world) == 1

    pause(world, True)  # already paused: no second event
    assert events(world) == 1
    assert published() is None

    # /me/events serialises the stored row exactly as it was published.
    page = user.client.get("/v1/me/events", headers=user.headers).json()
    assert page["items"] == [{k: v for k, v in message.items() if k != "season_id"}]
    assert page["items"][0]["paused"] is True
    assert_matches(page["items"][0], "SeasonStateEvent")
    ends_at = scalar(world.client, "SELECT upper(active_during) FROM season")
    assert datetime.fromisoformat(page["items"][0]["ends_at"]) == ends_at

    pause(world, False)
    resumed = published()
    assert resumed is not None and resumed["paused"] is False
    assert events(world) == 2
    assert scalar(world.client, "SELECT paused FROM season") is False


def test_unknown_season(world: World) -> None:
    with (
        world.client.app.state.sessionmaker() as db,  # type: ignore[attr-defined]
        pytest.raises(LookupError),
    ):
        state.set_paused(db, world.season_id + 1000, True, datetime.now(UTC))


def test_season_out_shows_paused(world: World, published: Any) -> None:
    user = world.climber()
    assert user.client.get("/v1/seasons/active").json()["paused"] is False
    pause(world, True)
    active = user.client.get("/v1/seasons/active").json()
    assert active["paused"] is True
    assert_matches(active, "Season")
    listed = user.client.get("/v1/seasons", headers=user.headers).json()
    assert [s["paused"] for s in listed] == [True]


def test_paused_season_rejects_upload_then_scores_after_resume(
    world: World, published: Any
) -> None:
    user = world.climber()
    pause(world, True)
    paused_climb = climb(minutes_ago=3)
    body = user.ok(paused_climb, key="a")
    assert body["accepted"] == []
    assert [r["reason"] for r in body["rejected"]] == ["season_inactive"]
    assert body["flips"] == []
    assert scalar(world.client, "SELECT count(*) FROM team_building_score") == 0
    assert scalar(world.client, "SELECT count(*) FROM fraud_flag") == 0

    pause(world, False)
    # The receipt keeps the rejection: a resend after the pause stays rejected.
    again = user.ok(paused_climb, key="b")
    assert [r["reason"] for r in again["rejected"]] == ["season_inactive"]
    fresh = user.ok(climb(minutes_ago=1), key="c")
    assert len(fresh["accepted"]) == 1
    assert scalar(world.client, "SELECT count(*) FROM team_building_score") == 1


def test_paused_season_refuses_landing_scan(world: World, published: Any) -> None:
    user = world.climber()
    pause(world, True)
    response = post_scan(user)
    assert response.status_code == 403, response.text
    assert response.json()["type"] == "urn:floorwars:problem:season-inactive"
    assert scalar(world.client, "SELECT count(*) FROM landing_scan") == 0
    pause(world, False)
    # The refused scan took no per-building cooldown.
    assert post_scan(user).status_code == 201


def test_paused_season_still_allows_checkin_and_join(world: World, published: Any) -> None:
    pause(world, True)
    old = Range(datetime.now(UTC) - timedelta(hours=5), datetime.now(UTC) - timedelta(hours=4))
    user = world.climber(team=None, valid_during=old)
    checkin = user.client.post(
        "/v1/checkins", json=qr_body(token_for(world.building_id)), headers=user.headers
    )
    assert checkin.status_code == 201, checkin.text
    join = user.client.post(
        f"/v1/seasons/{world.season_id}/join",
        json={"team_id": world.team_ids["AC"]},
        headers=user.headers,
    )
    assert join.status_code == 201, join.text
