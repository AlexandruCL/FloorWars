"""POST /v1/checkins with method=pick, 24-hour check-ins and the building-switch lock (W5-2)."""

import re
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import Range

from tests.checkins.conftest import (
    CENTRE_LAT,
    CENTRE_LON,
    KEY_HEX,
    Ctx,
    insert_building,
    qr_body,
    token_for,
)
from tests.helpers import TEST_VALKEY_URL
from tests.me.contract import assert_matches
from tests.segments.api_world import climb_at, make_world, scalar, utcnow

P = "urn:floorwars:problem:"
DAY = timedelta(hours=24)


def _pick(ctx: Ctx, building_id: int) -> Any:
    return ctx.client.post(
        "/v1/checkins", json={"method": "pick", "building_id": building_id}, headers=ctx.headers
    )


def _qr(ctx: Ctx, building_id: int) -> Any:
    return ctx.client.post(
        "/v1/checkins", json=qr_body(token_for(building_id)), headers=ctx.headers
    )


def _created(response: Any) -> dict[str, Any]:
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    assert_matches(body, "Checkin")
    return body


def _at(body: dict[str, Any], field: str) -> datetime:
    return datetime.fromisoformat(body[field])


def _locked(response: Any) -> datetime:
    """Asserts a 403 building-locked problem; returns the unlock time from its detail."""
    assert response.status_code == 403, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert_matches(body, "Problem")
    assert body["type"] == P + "building-locked"
    found = re.search(r"\d{4}-\d\d-\d\dT[0-9:.]+\+00:00$", body["detail"])
    assert found, body["detail"]
    return datetime.fromisoformat(found.group())


def _days_pass(ctx: Ctx, delta: timedelta) -> None:
    """Move all of the user's check-ins ``delta`` into the past, as if that much time passed."""
    with ctx.client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        db.execute(
            text(
                "UPDATE checkin SET valid_during = tstzrange(lower(valid_during) - :d, "
                "upper(valid_during) - :d, '[)') WHERE user_id = :u"
            ),
            {"d": delta, "u": ctx.user_id},
        )
        db.commit()


@pytest.fixture
def other(ctx: Ctx) -> int:
    """A second building about 1.1 km north."""
    return insert_building(ctx.client, CENTRE_LAT + 0.01, CENTRE_LON)


def test_pick_is_201_with_24_hour_window(ctx: Ctx) -> None:
    body = _created(_pick(ctx, ctx.building_id))
    assert body["method"] == "pick"
    assert body["building_id"] == ctx.building_id
    assert _at(body, "valid_until") - _at(body, "valid_from") == DAY
    # The first check-in is a switch: the lock runs from now.
    assert _at(body, "switch_locked_until") == _at(body, "valid_from") + DAY
    with ctx.client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        assert db.execute(text("SELECT method FROM checkin")).scalar_one() == "pick"


def test_pick_unknown_building_is_403(ctx: Ctx) -> None:
    response = _pick(ctx, ctx.building_id + 1000)
    assert response.status_code == 403
    assert response.json()["type"] == P + "building-unknown"


@pytest.mark.parametrize(
    "body",
    [
        {"method": "pick"},
        {"method": "pick", "building_id": 0},
        {"method": "pick", "building_id": 2**31},
        {"method": "pick", "building_id": "1"},
        {"method": "pick", "building_id": 1, "latitude": 45.0},
    ],
)
def test_invalid_pick_body_is_422(ctx: Ctx, body: dict[str, object]) -> None:
    assert ctx.client.post("/v1/checkins", json=body, headers=ctx.headers).status_code == 422


@pytest.mark.parametrize("method", ["pick", "qr"])
def test_switch_inside_24_hours_is_locked(ctx: Ctx, other: int, method: str) -> None:
    first = _created(_pick(ctx, ctx.building_id))
    _days_pass(ctx, DAY - timedelta(minutes=1))
    response = _pick(ctx, other) if method == "pick" else _qr(ctx, other)
    unlock = _locked(response)
    assert unlock == _at(first, "switch_locked_until") - (DAY - timedelta(minutes=1))
    # Nothing changed: the first check-in is still the active one.
    with ctx.client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        rows = db.execute(text("SELECT building_id FROM checkin")).scalars().all()
    assert rows == [ctx.building_id]


def test_same_building_again_renews(ctx: Ctx) -> None:
    first = _created(_qr(ctx, ctx.building_id))
    second = _created(_pick(ctx, ctx.building_id))
    assert _at(second, "valid_from") > _at(first, "valid_from")
    assert _at(second, "valid_until") - _at(second, "valid_from") == DAY
    assert second["switch_locked_until"] == first["switch_locked_until"]
    with ctx.client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        active = db.execute(
            text("SELECT id::text FROM checkin WHERE valid_during @> clock_timestamp()")
        ).scalar_one()
    assert active == second["id"]


def test_switch_after_24_hours_is_allowed(ctx: Ctx, other: int) -> None:
    _created(_pick(ctx, ctx.building_id))
    _days_pass(ctx, DAY + timedelta(seconds=1))
    switched = _created(_qr(ctx, other))
    assert switched["building_id"] == other
    assert _at(switched, "switch_locked_until") == _at(switched, "valid_from") + DAY
    # Locked again: back to the first building inside 24 hours is refused.
    assert _locked(_pick(ctx, ctx.building_id)) == _at(switched, "switch_locked_until")


def test_switch_locked_until_kept_by_renewals(ctx: Ctx, other: int) -> None:
    _created(_pick(ctx, ctx.building_id))
    _days_pass(ctx, timedelta(hours=30))
    switched = _created(_pick(ctx, other))
    _days_pass(ctx, timedelta(hours=2))
    renewed = _created(_qr(ctx, other))
    _days_pass(ctx, timedelta(hours=2))
    again = _created(_pick(ctx, other))
    expected = _at(switched, "switch_locked_until") - timedelta(hours=4)
    assert _at(renewed, "switch_locked_until") == expected + timedelta(hours=2)
    assert _at(again, "switch_locked_until") == expected
    assert _locked(_pick(ctx, ctx.building_id)) == expected


def test_renewal_after_lock_expired_reports_past_unlock(ctx: Ctx) -> None:
    first = _created(_pick(ctx, ctx.building_id))
    _days_pass(ctx, timedelta(days=3))
    again = _created(_pick(ctx, ctx.building_id))
    assert _at(again, "switch_locked_until") == _at(first, "switch_locked_until") - timedelta(
        days=3
    )
    assert _at(again, "switch_locked_until") < _at(again, "valid_from")


@pytest.mark.skipif(not TEST_VALKEY_URL, reason="FLOORWARS_TEST_VALKEY_URL not set")
def test_climb_after_pick_is_verified(make_app: Callable[..., TestClient]) -> None:
    """End to end: an old QR check-in at the faculty, a pick of a far building, a climb there."""
    world = make_world(make_app(qr_hmac_key=KEY_HEX))
    old = utcnow() - timedelta(days=3)
    user = world.climber(valid_during=Range(old, old + timedelta(hours=1)))
    far = insert_building(world.client, CENTRE_LAT + 1.0, CENTRE_LON)
    response = world.client.post(
        "/v1/checkins", json={"method": "pick", "building_id": far}, headers=user.headers
    )
    picked = response.json()
    assert response.status_code == 201, picked
    # Ten minutes pass.
    with world.client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        db.execute(
            text(
                "UPDATE checkin SET valid_during = tstzrange(lower(valid_during) - "
                "interval '10 minutes', upper(valid_during) - interval '10 minutes', '[)') "
                "WHERE id = :i"
            ),
            {"i": picked["id"]},
        )
        db.commit()
    item = climb_at(utcnow() - timedelta(minutes=5))
    result = user.ok({**item, "checkin_id": picked["id"], "building_id": far})
    assert [a["id"] for a in result["accepted"]] == [item["id"]], result
    status = scalar(world.client, "SELECT status FROM climb_segment WHERE id = :i", i=item["id"])
    assert status == "verified"


@pytest.mark.skipif(not TEST_VALKEY_URL, reason="FLOORWARS_TEST_VALKEY_URL not set")
def test_checkins_are_rate_limited(ctx: Ctx, monkeypatch: pytest.MonkeyPatch) -> None:
    """W5-10: a renewal loop gets 429 after CHECKINS_PER_HOUR calls and stores no more rows."""
    from app.checkins import service

    monkeypatch.setattr(service, "CHECKINS_PER_HOUR", 2)
    assert _pick(ctx, ctx.building_id).status_code == 201
    assert _pick(ctx, ctx.building_id).status_code == 201
    response = _pick(ctx, ctx.building_id)
    assert response.status_code == 429, response.text
    assert int(response.headers["Retry-After"]) >= 1
    with ctx.client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        rows = db.execute(
            text("SELECT count(*) FROM checkin WHERE user_id = :u"), {"u": ctx.user_id}
        ).scalar_one()
    assert rows == 2


def test_checkin_limit_fails_open_without_a_limiter() -> None:
    from app.checkins import service

    service.enforce_checkin_limit(None, uuid.uuid4())  # no exception: check-in stays available
