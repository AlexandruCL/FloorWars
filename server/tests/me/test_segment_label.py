"""``PUT /v1/me/segments/{segment_id}/label`` and ``is_stairs`` on ``GET /v1/me/segments``."""

import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.config import Settings
from app.main import create_app
from tests.helpers import auth_headers
from tests.me.contract import assert_matches
from tests.read.seed import World, add_segment, seed

CONTRACT = Path(__file__).resolve().parents[3] / "contracts" / "openapi.yaml"
NOW = datetime.now(UTC)
_LABELLED_AT = text("SELECT labelled_at FROM segment_label WHERE segment_id = :s")


def _headers(client: TestClient, world: World, team: str = "AC") -> dict[str, str]:
    return auth_headers(client.app, world.users[team])  # type: ignore[arg-type]


def _segments(client: TestClient, world: World, team: str = "AC") -> list[dict[str, Any]]:
    r = client.get("/v1/me/segments", headers=_headers(client, world, team))
    assert r.status_code == 200
    assert_matches(r.json(), "SegmentPage")
    items: list[dict[str, Any]] = r.json()["items"]
    return items


def _own_segment(client: TestClient, world: World, team: str = "AC", **kw: Any) -> str:
    with client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        add_segment(db, world, team, 0, 40, **kw)
    return str(_segments(client, world, team)[0]["id"])


def _put(client: TestClient, world: World, segment_id: str, body: Any, team: str = "AC") -> Any:
    return client.put(
        f"/v1/me/segments/{segment_id}/label", json=body, headers=_headers(client, world, team)
    )


def test_route_matches_contract() -> None:
    theirs = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))["paths"]
    theirs = theirs["/me/segments/{segment_id}/label"]["put"]
    ours = create_app(Settings(env="dev", log_level="WARNING")).openapi()["paths"]
    ours = ours["/v1/me/segments/{segment_id}/label"]["put"]
    assert ours["operationId"] == theirs["operationId"] == "labelMySegment"
    assert set(ours["responses"]) == set(theirs["responses"]) == {"204", "401", "404", "422"}
    assert ours["security"] == [{"bearerAuth": []}]


def test_unanswered_is_null_then_label_and_change(client: TestClient) -> None:
    world = seed(client)
    sid = _own_segment(client, world)
    assert _segments(client, world)[0]["is_stairs"] is None

    r = _put(client, world, sid, {"is_stairs": True})
    assert r.status_code == 204 and r.content == b""
    assert _segments(client, world)[0]["is_stairs"] is True
    with client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        first = db.execute(_LABELLED_AT, {"s": sid}).scalar_one()

    assert _put(client, world, sid, {"is_stairs": False}).status_code == 204
    assert _segments(client, world)[0]["is_stairs"] is False
    with client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        rows = db.execute(_LABELLED_AT, {"s": sid}).scalars().all()
    assert len(rows) == 1 and rows[0] > first  # one row per answer, its time moved on


def test_a_rejected_segment_can_be_labelled(client: TestClient) -> None:
    world = seed(client)
    sid = _own_segment(client, world, status="rejected")
    assert _put(client, world, sid, {"is_stairs": False}).status_code == 204
    assert _segments(client, world)[0]["is_stairs"] is False


def test_another_users_segment_is_404_and_left_alone(client: TestClient) -> None:
    world = seed(client)
    theirs = _own_segment(client, world, "ETC")
    r = _put(client, world, theirs, {"is_stairs": True}, team="AC")
    assert r.status_code == 404
    assert r.headers["content-type"].startswith("application/problem+json")
    assert _segments(client, world, "ETC")[0]["is_stairs"] is None


def test_unknown_segment_is_404(client: TestClient) -> None:
    world = seed(client)
    _own_segment(client, world)
    assert _put(client, world, str(uuid.uuid4()), {"is_stairs": True}).status_code == 404


def test_no_token_is_401(client: TestClient) -> None:
    world = seed(client)
    sid = _own_segment(client, world)
    r = client.put(f"/v1/me/segments/{sid}/label", json={"is_stairs": True})
    assert r.status_code == 401


@pytest.mark.parametrize(
    "body",
    [{}, {"is_stairs": True, "note": "x"}, {"is_stairs": "true"}, {"is_stairs": 1}, None],
    ids=["missing", "extra", "string", "number", "no-body"],
)
def test_bad_body_is_422(client: TestClient, body: Any) -> None:
    world = seed(client)
    sid = _own_segment(client, world)
    r = _put(client, world, sid, body)
    assert r.status_code == 422
    assert r.headers["content-type"].startswith("application/problem+json")
    assert _segments(client, world)[0]["is_stairs"] is None


def test_bad_segment_id_is_422(client: TestClient) -> None:
    world = seed(client)
    assert _put(client, world, "not-a-uuid", {"is_stairs": True}).status_code == 422


def test_labels_follow_the_segment_across_pages(client: TestClient) -> None:
    world = seed(client)
    for i in range(3):
        with client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
            add_segment(db, world, "AC", 0, 40, started_at=NOW - timedelta(minutes=30 - i))
    ids = [s["id"] for s in _segments(client, world)]
    assert _put(client, world, ids[1], {"is_stairs": True}).status_code == 204
    h = _headers(client, world)
    first = client.get("/v1/me/segments?limit=1", headers=h).json()
    second = client.get(f"/v1/me/segments?limit=2&cursor={first['next_cursor']}", headers=h).json()
    seen = {i["id"]: i["is_stairs"] for p in (first, second) for i in p["items"]}
    assert seen == {ids[0]: None, ids[1]: True, ids[2]: None}
