"""Admin views (W5-1, W5-2): validation, actions and the audit line."""

import json
import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import text

from app.admin.views import VIEWS
from app.config_store import THRESHOLD_BOUNDS
from tests.admin.conftest import Admin, add_user
from tests.admin.test_config import RULES_1

# A small square in Timisoara, [longitude, latitude].
SQUARE = [[21.2260, 45.7470], [21.2270, 45.7470], [21.2270, 45.7477], [21.2260, 45.7477]]


def polygon(ring: list[list[float]], close: bool = True) -> str:
    coords = [*ring, ring[0]] if close else ring
    return json.dumps({"type": "Polygon", "coordinates": [coords]})


def q(admin: Admin, sql: str, **params: Any) -> Any:
    with admin.client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        return db.execute(text(sql), params).scalar()


def post(admin: Admin, path: str, data: dict[str, Any]) -> Any:
    return admin.client.post(f"/admin/{path}", data=data)


def refused(response: Any, message: str) -> None:
    assert response.status_code == 400, response.text[:300]
    assert message in response.text


def add_season(admin: Admin, starts: str, ends: str) -> Any:
    return post(admin, "season/create", {"starts_at": starts, "ends_at": ends})


@pytest.mark.parametrize("view", VIEWS)
def test_every_page_renders(admin: Admin, view: Any) -> None:
    assert admin.client.get(f"/admin/{view.identity}/list").status_code == 200
    create = admin.client.get(f"/admin/{view.identity}/create")
    assert create.status_code == (200 if view.can_create else 403)


def test_building_create_and_edit(admin: Admin) -> None:
    response = post(admin, "building/create", {"name": "ASPC", "footprint": polygon(SQUARE)})
    assert response.status_code == 302, response.text[:300]
    building_id = q(admin, "SELECT id FROM building WHERE name = 'ASPC'")
    assert q(admin, "SELECT ST_SRID(footprint) FROM building") == 4326
    assert q(admin, "SELECT ST_NPoints(footprint) FROM building") == 5
    edit = admin.client.get(f"/admin/building/edit/{building_id}")
    assert edit.status_code == 200
    assert "21.226" in edit.text and "Polygon" in edit.text
    moved = [[x + 0.001, y] for x, y in SQUARE]
    response = post(
        admin, f"building/edit/{building_id}", {"name": "ASPC", "footprint": polygon(moved)}
    )
    assert response.status_code == 302, response.text[:300]
    assert q(admin, "SELECT ST_XMin(footprint) FROM building") == pytest.approx(21.227)


@pytest.mark.parametrize(
    ("footprint", "message"),
    [
        ("not json", "not valid JSON"),
        (json.dumps({"type": "Point", "coordinates": [21.2, 45.7]}), "GeoJSON Polygon"),
        (polygon(SQUARE, close=False), "closed"),
        (polygon(SQUARE[:2]), "at least 4"),
        (polygon([[y, x] for x, y in SQUARE]), "outside the allowed area"),
        (polygon([[x * 1e5, y * 1e5] for x, y in SQUARE]), "outside the allowed area"),
        (
            json.dumps(
                {
                    "type": "Polygon",
                    "crs": {"type": "name", "properties": {"name": "EPSG:3857"}},
                    "coordinates": [[*SQUARE, SQUARE[0]]],
                }
            ),
            "SRID 4326",
        ),
        # A bow tie: closed and in the box, but self-intersecting.
        (polygon([SQUARE[0], SQUARE[2], SQUARE[1], SQUARE[3]]), "not a valid polygon"),
        (polygon([[21.2, 45.7], ["a", 45.7], [21.3, 45.8], [21.2, 45.8]]), "[longitude, latitude]"),
    ],
)
def test_bad_footprint_refused(admin: Admin, footprint: str, message: str) -> None:
    refused(post(admin, "building/create", {"name": "x", "footprint": footprint}), message)
    assert q(admin, "SELECT count(*) FROM building") == 0


def test_season_create_edit_and_overlap(admin: Admin) -> None:
    assert add_season(admin, "2027-01-01T00:00", "2027-02-01T00:00").status_code == 302
    season_id = q(admin, "SELECT id FROM season")
    assert q(admin, "SELECT lower(active_during) FROM season") == datetime(2027, 1, 1, tzinfo=UTC)
    assert q(admin, "SELECT paused FROM season") is False

    refused(add_season(admin, "2027-01-20T00:00", "2027-03-01T00:00"), "may not overlap")
    refused(add_season(admin, "2027-05-01T00:00", "2027-04-01T00:00"), "end after it starts")
    # Back to back is fine: the range is [start, end).
    assert add_season(admin, "2027-02-01T00:00", "2027-03-01T00:00").status_code == 302

    edit = admin.client.get(f"/admin/season/edit/{season_id}")
    assert edit.status_code == 200 and "2027-01-01T00:00" in edit.text
    response = post(
        admin,
        f"season/edit/{season_id}",
        {"starts_at": "2026-12-15T00:00", "ends_at": "2027-02-01T00:00"},
    )
    assert response.status_code == 302, response.text[:300]
    refused(
        post(
            admin,
            f"season/edit/{season_id}",
            {"starts_at": "2027-01-01T00:00", "ends_at": "2027-02-15T00:00"},
        ),
        "may not overlap",
    )


def test_season_pause_action(admin: Admin, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.seasons import state

    published: list[str] = []
    monkeypatch.setattr(state, "_publish", published.append)
    now = datetime.now(UTC)
    add_season(
        admin,
        f"{now - timedelta(days=1):%Y-%m-%dT%H:%M}",
        f"{now + timedelta(days=9):%Y-%m-%dT%H:%M}",
    )
    season_id = q(admin, "SELECT id FROM season")
    response = admin.client.get(f"/admin/season/action/pause?pks={season_id}")
    assert response.status_code == 302
    assert q(admin, "SELECT paused FROM season") is True
    admin.client.get(f"/admin/season/action/pause?pks={season_id}")  # no second event
    admin.client.get(f"/admin/season/action/resume?pks={season_id}")
    kinds = "SELECT count(*) FROM game_event WHERE kind = 'season_state'"
    assert q(admin, kinds) == 2 and len(published) == 2
    assert q(admin, "SELECT paused FROM season") is False


@pytest.mark.parametrize("site", ["same-site", "cross-site"])
def test_actions_from_other_sites_are_refused(
    admin: Admin, site: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W5-10: a link on api. or grafana. (same site, other origin) cannot pause a season."""
    from app.seasons import state

    monkeypatch.setattr(state, "_publish", lambda *_: None)
    now = datetime.now(UTC)
    add_season(
        admin,
        f"{now - timedelta(days=1):%Y-%m-%dT%H:%M}",
        f"{now + timedelta(days=9):%Y-%m-%dT%H:%M}",
    )
    season_id = q(admin, "SELECT id FROM season")
    response = admin.client.get(
        f"/admin/season/action/pause?pks={season_id}", headers={"Sec-Fetch-Site": site}
    )
    assert response.status_code in (302, 303)  # to the login page
    assert q(admin, "SELECT paused FROM season") is False
    same = admin.client.get(
        f"/admin/season/action/pause?pks={season_id}", headers={"Sec-Fetch-Site": "same-origin"}
    )
    assert same.status_code == 302 and q(admin, "SELECT paused FROM season") is True


def test_season_paused_is_not_a_form_field(admin: Admin) -> None:
    add_season(admin, "2027-01-01T00:00", "2027-02-01T00:00")
    season_id = q(admin, "SELECT id FROM season")
    response = post(
        admin,
        f"season/edit/{season_id}",
        {"starts_at": "2027-01-01T00:00", "ends_at": "2027-02-01T00:00", "paused": "y"},
    )
    assert response.status_code == 302
    assert q(admin, "SELECT paused FROM season") is False
    assert q(admin, "SELECT count(*) FROM game_event") == 0


def test_team_colour_and_code(admin: Admin) -> None:
    assert post(admin, "team/create", {"code": "AC", "color_hex": "#1A2b3C"}).status_code == 302
    for bad in ("red", "#12345", "#1234567", "#GGGGGG", "#123456\n"):
        refused(post(admin, "team/create", {"code": "ETC", "color_hex": bad}), "#RRGGBB")
    refused(post(admin, "team/create", {"code": "AC", "color_hex": "#000000"}), "another team")
    assert q(admin, "SELECT count(*) FROM team") == 1


def test_membership_assign_and_move(admin: Admin) -> None:
    add_season(admin, "2027-01-01T00:00", "2027-02-01T00:00")
    post(admin, "team/create", {"code": "AC", "color_hex": "#111111"})
    post(admin, "team/create", {"code": "ETC", "color_hex": "#222222"})
    season = q(admin, "SELECT id FROM season")
    ac = q(admin, "SELECT id FROM team WHERE code = 'AC'")
    etc = q(admin, "SELECT id FROM team WHERE code = 'ETC'")
    user_id, _ = add_user(admin.client, admin=False)
    row = {"user_id": str(user_id), "season_id": season, "team_id": ac}
    assert post(admin, "team-membership/create", row).status_code == 302
    refused(post(admin, "team-membership/create", row), "already has a team")
    refused(
        post(admin, "team-membership/create", {**row, "user_id": str(uuid.uuid4())}), "no such user"
    )
    refused(post(admin, "team-membership/create", {**row, "team_id": 9999}), "no such team")
    refused(post(admin, "team-membership/create", {**row, "season_id": 9999}), "no such season")

    pk = f"{user_id};{season}"
    assert admin.client.get(f"/admin/team-membership/edit/{pk}").status_code == 200
    moved = {**row, "team_id": etc, "season_id": 9999}  # the key cannot change on a move
    assert post(admin, f"team-membership/edit/{pk}", moved).status_code == 302
    assert q(admin, "SELECT team_id FROM team_membership") == etc
    assert q(admin, "SELECT season_id FROM team_membership") == season


def test_fraud_flags_resolve_once_with_a_note(
    admin: Admin, caplog: pytest.LogCaptureFixture
) -> None:
    user_id, _ = add_user(admin.client, admin=False)
    with admin.client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        ids = [
            db.execute(
                text(
                    "INSERT INTO fraud_flag (segment_id, segment_started_at, user_id, rule, "
                    "resolved_at) VALUES (gen_random_uuid(), now(), :u, :r, "
                    "CASE WHEN :x THEN now() END) RETURNING id"
                ),
                {"u": user_id, "r": rule, "x": resolved},
            ).scalar_one()
            for rule, resolved in (("speed", True), ("device_burst", False), ("speed", False))
        ]
        db.commit()
    listing = admin.client.get("/admin/fraud-flag/list").text
    # Unresolved first (newest first), the resolved one last.
    positions = [listing.index(f"/admin/fraud-flag/details/{i}") for i in (ids[2], ids[1], ids[0])]
    assert positions == sorted(positions)
    filtered = admin.client.get("/admin/fraud-flag/list?rule=device_burst")
    assert filtered.status_code == 200

    note = "Checked the climb by hand: two phones on one stair, not fraud."
    refused(post(admin, f"fraud-flag/edit/{ids[1]}", {"resolution_note": "x" * 501}), "500")
    with caplog.at_level(logging.INFO, logger="floorwars.admin.audit"):
        response = post(admin, f"fraud-flag/edit/{ids[1]}", {"resolution_note": note})
    assert response.status_code == 302, response.text[:300]
    assert q(admin, "SELECT resolution_note FROM fraud_flag WHERE id = :i", i=ids[1]) == note
    first = q(admin, "SELECT resolved_at FROM fraud_flag WHERE id = :i", i=ids[1])
    assert first is not None
    refused(
        post(admin, f"fraud-flag/edit/{ids[1]}", {"resolution_note": "again"}), "already resolved"
    )
    assert q(admin, "SELECT resolved_at FROM fraud_flag WHERE id = :i", i=ids[1]) == first

    audits = [r for r in caplog.records if r.name == "floorwars.admin.audit"]
    assert len(audits) == 1
    line = audits[0].__dict__
    assert (line["table"], line["row"], line["action"]) == ("fraud_flag", str(ids[1]), "update")
    assert line["admin"] and admin.email not in str(line["admin"])
    assert all(note not in str(v) for v in line.values())


def test_note_length_enforced_by_the_database(admin: Admin) -> None:
    user_id, _ = add_user(admin.client, admin=False)
    with pytest.raises(Exception, match="resolution_note_length"):
        q(
            admin,
            "INSERT INTO fraud_flag (segment_id, segment_started_at, user_id, rule, "
            "resolution_note) VALUES (gen_random_uuid(), now(), :u, 'speed', :n) RETURNING id",
            u=user_id,
            n="x" * 501,
        )


def test_users_are_read_only_with_flag_counts(admin: Admin) -> None:
    user_id, email = add_user(admin.client, admin=False)
    with admin.client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        for _ in range(3):
            db.execute(
                text(
                    "INSERT INTO fraud_flag (segment_id, segment_started_at, user_id, rule) "
                    "VALUES (gen_random_uuid(), now(), :u, 'speed')"
                ),
                {"u": user_id},
            )
        db.commit()
    details = admin.client.get(f"/admin/user/details/{user_id}")
    assert details.status_code == 200 and email in details.text
    assert admin.email not in details.text  # the right user, not the first row
    assert ">3<" in details.text.replace(" ", "").replace("\n", "")
    assert admin.client.get(f"/admin/user/edit/{user_id}").status_code == 403
    assert admin.client.get("/admin/user/create").status_code == 403
    assert admin.client.delete(f"/admin/user/delete?pks={user_id}").status_code in (403, 405)
    is_admin = 'SELECT is_admin FROM "user" WHERE id = :u'
    assert q(admin, is_admin, u=user_id) is False


def test_classifier_config_versions(admin: Admin, caplog: pytest.LogCaptureFixture) -> None:
    with admin.client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        db.execute(
            text(
                "INSERT INTO classifier_config (version, thresholds, active) "
                "VALUES ('rules-1', CAST(:t AS jsonb), true)"
            ),
            {"t": json.dumps(RULES_1)},
        )
        db.commit()
    # The create form starts as a copy of the active version.
    form = admin.client.get("/admin/classifier-config/create").text
    for name in THRESHOLD_BOUNDS:
        assert name in form
    assert 'value="0.9"' in form and 'value="180.0"' in form

    new = {"version": "rules-2", **RULES_1, "stairs_vert_speed_max_mps": 1.1}
    refused(post(admin, "classifier-config/create", {**new, "stairs_window_max_s": 9999}), "")
    refused(post(admin, "classifier-config/create", {**new, "stairs_steps_per_m_min": 12}), "below")
    refused(post(admin, "classifier-config/create", {**new, "stairs_vert_speed_min_mps": 0}), "")
    refused(
        post(admin, "classifier-config/create", {**new, "version": "rules-1"}), "already exists"
    )
    refused(post(admin, "classifier-config/create", {**new, "version": "Bad Name"}), "Version")
    assert q(admin, "SELECT count(*) FROM classifier_config") == 1

    assert post(admin, "classifier-config/create", new).status_code == 302
    row = "SELECT {} FROM classifier_config WHERE version = 'rules-2'"
    assert q(admin, row.format("active")) is False  # created inactive
    assert q(admin, row.format("thresholds->>'stairs_vert_speed_max_mps'")) == "1.1"
    assert q(admin, row.format("created_by_hash"))  # the admin's hash, not the e-mail
    assert admin.email not in q(admin, row.format("created_by_hash"))
    assert q(admin, row.format("thresholds->>'min_ascent_m' IS NULL")) is True  # empty: left out
    with_ascent = {**new, "version": "rules-3", "min_ascent_m": 3, "max_ascent_m": 60}
    assert post(admin, "classifier-config/create", with_ascent).status_code == 302
    rules_3 = row.replace("rules-2", "rules-3")
    assert q(admin, rules_3.format("thresholds->>'min_ascent_m'")) == "3.0"
    too_low = {**new, "version": "r4", "min_ascent_m": 1}
    refused(post(admin, "classifier-config/create", too_low), "")
    new_id = q(admin, row.format("id"))
    with caplog.at_level(logging.INFO, logger="floorwars.admin.audit"):
        assert (
            admin.client.get(f"/admin/classifier-config/action/activate?pks={new_id}").status_code
            == 302
        )
    assert q(admin, "SELECT version FROM classifier_config WHERE active") == "rules-2"
    assert [r.__dict__["action"] for r in caplog.records if r.name == "floorwars.admin.audit"] == [
        "activate"
    ]
    assert admin.client.get(f"/admin/classifier-config/edit/{new_id}").status_code == 403
