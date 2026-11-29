"""A closed season takes no more points (W5-3, Ionut 2026-11-29): ``state.blocked_seasons``."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from tests.checkins.conftest import KEY_HEX
from tests.helpers import TEST_VALKEY_URL
from tests.landing.test_landing_api import post_scan
from tests.segments.api_world import World, climb, make_world, scalar


@pytest.fixture
def world(make_app: Callable[..., TestClient]) -> World:
    if not TEST_VALKEY_URL:
        pytest.skip("FLOORWARS_TEST_VALKEY_URL not set")
    return make_world(make_app(qr_hmac_key=KEY_HEX))


def _close(world: World) -> None:
    # The flag alone (close_season needs an ended season; this one still runs for the upload).
    with world.client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        db.execute(
            text("UPDATE season SET closed_at = now() WHERE id = :s"), {"s": world.season_id}
        )
        db.commit()


def test_late_upload_into_a_closed_season_is_season_inactive(world: World) -> None:
    user = world.climber()
    _close(world)
    body = user.ok(climb(minutes_ago=3))
    assert body["accepted"] == []
    assert [r["reason"] for r in body["rejected"]] == ["season_inactive"]
    assert scalar(world.client, "SELECT count(*) FROM team_building_score") == 0
    assert scalar(world.client, "SELECT count(*) FROM building_claim") == 0


def test_landing_scan_into_a_closed_season_is_403(world: World) -> None:
    user = world.climber()
    _close(world)
    response = post_scan(user)
    assert response.status_code == 403, response.text
    assert response.json()["type"] == "urn:floorwars:problem:season-inactive"
    assert scalar(world.client, "SELECT count(*) FROM landing_scan") == 0
