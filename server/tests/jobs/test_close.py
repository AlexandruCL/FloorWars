"""Season close (``app.seasons.close``) and ``GET /v1/seasons/{id}/results`` (W5-3)."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import Season, SeasonResult
from app.seasons.close import close_due_seasons, close_season, ranked
from tests.helpers import auth_headers, insert_user, new_email
from tests.me.contract import assert_matches

ENDS = datetime(2026, 10, 15, tzinfo=UTC)
AFTER = ENDS + timedelta(minutes=1)
SQUARE = "SRID=4326;POLYGON((21.2 45.7,21.21 45.7,21.21 45.71,21.2 45.71,21.2 45.7))"


@dataclass
class Ended:
    client: TestClient
    season_id: int
    teams: dict[str, int]
    buildings: list[int]
    user_id: uuid.UUID
    checkin_id: uuid.UUID

    def db(self) -> Session:
        session: Session = self.client.app.state.sessionmaker()  # type: ignore[attr-defined]
        return session

    def sql(self, sql: str, **params: Any) -> Any:
        with self.db() as db:
            result = db.execute(text(sql), params)
            value = result.scalar() if result.returns_rows else None
            db.commit()
        return value

    def scan(self, team: str, building: int, points: int) -> None:
        self.sql(
            "INSERT INTO landing_scan (user_id, building_id, season_id, team_id, checkin_id, "
            "points, scanned_at) VALUES (:u, :b, :s, :t, :c, :p, :at)",
            u=self.user_id,
            b=building,
            s=self.season_id,
            t=self.teams[team],
            c=self.checkin_id,
            p=points,
            at=ENDS - timedelta(days=1),
        )

    def own(self, building: int, team: str | None) -> None:
        self.sql(
            "INSERT INTO building_claim (season_id, building_id, team_id) VALUES (:s, :b, :t)",
            s=self.season_id,
            b=building,
            t=None if team is None else self.teams[team],
        )

    def results(self, season_id: int | None = None) -> Any:
        return self.client.get(
            f"/v1/seasons/{self.season_id if season_id is None else season_id}/results",
            headers=auth_headers(self.client.app, self.user_id),  # type: ignore[arg-type]
        )


def _season(db: Session, lo: datetime, hi: datetime) -> int:
    value = db.execute(
        text(
            "INSERT INTO season (active_during) VALUES (tstzrange(CAST(:lo AS timestamptz), "
            "CAST(:hi AS timestamptz))) RETURNING id"
        ),
        {"lo": lo, "hi": hi},
    ).scalar_one()
    assert isinstance(value, int)
    return value


@pytest.fixture
def ended(make_app: Callable[..., TestClient]) -> Ended:
    """A season that ended at ``ENDS``: teams AC, ETC, MEC; three buildings; one scanner."""
    client = make_app()
    with client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        season_id = _season(db, ENDS - timedelta(days=14), ENDS)
        teams = {
            code: db.execute(
                text("INSERT INTO team (code, color_hex) VALUES (:c, '#112233') RETURNING id"),
                {"c": code},
            ).scalar_one()
            for code in ("MEC", "ETC", "AC")
        }
        buildings = [
            db.execute(
                text(
                    "INSERT INTO building (name, footprint) "
                    "VALUES (:n, ST_GeomFromEWKT(:f)) RETURNING id"
                ),
                {"n": f"B{i}", "f": SQUARE},
            ).scalar_one()
            for i in range(3)
        ]
        db.commit()
        user_id = insert_user(db, new_email())
        checkin_id = db.execute(
            text(
                "INSERT INTO checkin (user_id, building_id, method, valid_during) VALUES "
                "(:u, :b, 'qr', tstzrange(CAST(:lo AS timestamptz), CAST(:hi AS timestamptz))) "
                "RETURNING id"
            ),
            {"u": user_id, "b": buildings[0], "lo": ENDS - timedelta(days=2), "hi": ENDS},
        ).scalar_one()
        db.commit()
    return Ended(client, season_id, teams, buildings, user_id, checkin_id)


def _tie(world: Ended) -> None:
    """AC and ETC tie on 40 points and one building each; MEC has nothing."""
    b0, b1, b2 = world.buildings
    world.scan("AC", b0, 40)
    world.scan("ETC", b1, 20)
    world.scan("ETC", b1, 20)
    world.own(b0, "AC")
    world.own(b1, "ETC")
    world.own(b2, None)


def test_ranked_uses_competition_rank() -> None:
    rows = ranked([(1, "A", 10, 0), (2, "B", 30, 1), (3, "C", 30, 2), (4, "D", 5, 0)])
    assert [(r["code"], r["rank"]) for r in rows] == [("C", 1), ("B", 1), ("A", 3), ("D", 4)]


def test_close_snapshots_ties_and_is_idempotent(ended: Ended) -> None:
    _tie(ended)
    with ended.db() as db:
        assert close_season(db, ended.season_id, AFTER) is True
    with ended.db() as db:
        assert close_season(db, ended.season_id, AFTER + timedelta(hours=1)) is False
    with ended.db() as db:
        result = db.get(SeasonResult, ended.season_id)
        season = db.get(Season, ended.season_id)
        assert result is not None and season is not None
        assert season.closed_at == AFTER == result.closed_at
        ids = ended.teams
        assert result.teams == [
            {"team_id": ids["AC"], "code": "AC", "points": 40, "buildings_owned": 1, "rank": 1},
            {"team_id": ids["ETC"], "code": "ETC", "points": 40, "buildings_owned": 1, "rank": 1},
            {"team_id": ids["MEC"], "code": "MEC", "points": 0, "buildings_owned": 0, "rank": 3},
        ]
        b0, b1, b2 = ended.buildings
        assert result.buildings == [
            {"building_id": b0, "owner_team_id": ids["AC"]},
            {"building_id": b1, "owner_team_id": ids["ETC"]},
            {"building_id": b2, "owner_team_id": None},
        ]


def test_close_refuses_a_running_or_unknown_season(ended: Ended) -> None:
    with ended.db() as db:
        with pytest.raises(ValueError, match="has not ended"):
            close_season(db, ended.season_id, ENDS - timedelta(seconds=1))
        db.rollback()
        with pytest.raises(LookupError):
            close_season(db, ended.season_id + 100, AFTER)
        db.rollback()
    assert ended.sql("SELECT count(*) FROM season_result") == 0


def test_close_due_closes_only_ended_seasons_once(ended: Ended) -> None:
    with ended.db() as db:
        running = _season(db, AFTER, AFTER + timedelta(days=14))
        db.commit()
    with ended.db() as db:
        assert close_due_seasons(db, AFTER) == 1
    with ended.db() as db:
        assert close_due_seasons(db, AFTER) == 0  # a second (duplicate) run changes nothing
        assert db.get(SeasonResult, running) is None


def test_a_closed_season_cannot_be_paused_or_resumed(
    ended: Ended, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W5-10: resuming a closed season published season_state with a past ends_at."""
    from app.seasons import state

    monkeypatch.setattr(state, "_publish", lambda *_: None)
    with ended.db() as db:
        assert close_season(db, ended.season_id, AFTER)
    with ended.db() as db:
        state.set_paused(db, ended.season_id, True, AFTER)
    with ended.db() as db:
        assert db.get(Season, ended.season_id).paused is False  # type: ignore[union-attr]
        kinds = "SELECT count(*) FROM game_event WHERE kind = 'season_state'"
        assert db.execute(text(kinds)).scalar_one() == 0


def test_one_failing_season_does_not_stop_the_run(
    ended: Ended, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.seasons.close as close

    real = close.close_season
    calls: list[int] = []

    def flaky(db: Session, season_id: int, now: datetime) -> bool:
        calls.append(season_id)
        if len(calls) == 1:
            raise ValueError("ends_at moved")
        return real(db, season_id, now)

    with ended.db() as db:
        later = _season(db, ENDS - timedelta(days=30), ENDS - timedelta(days=16))
        db.commit()
    monkeypatch.setattr(close, "close_season", flaky)
    with ended.db() as db:
        assert close.close_due_seasons(db, AFTER) == 1
    assert len(calls) == 2 and later in calls


def test_close_exactly_at_ends_at(ended: Ended) -> None:
    with ended.db() as db:
        assert close_due_seasons(db, ENDS) == 1


def test_results_404_before_close_and_200_after(ended: Ended) -> None:
    _tie(ended)
    response = ended.results()
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    with ended.db() as db:
        close_season(db, ended.season_id, AFTER)
    response = ended.results()
    assert response.status_code == 200, response.text
    body = response.json()
    assert_matches(body, "SeasonResults")
    assert body["season_id"] == ended.season_id
    assert datetime.fromisoformat(body["closed_at"]) == AFTER
    assert [t["rank"] for t in body["teams"]] == [1, 1, 3]
    assert body["buildings"][2]["owner_team_id"] is None


def test_results_never_change_after_close(ended: Ended) -> None:
    _tie(ended)
    with ended.db() as db:
        close_season(db, ended.season_id, AFTER)
    before = ended.results().json()
    ended.scan("MEC", ended.buildings[2], 500)  # a late write after the close
    ended.sql(
        "UPDATE building_claim SET team_id = :t WHERE season_id = :s",
        t=ended.teams["MEC"],
        s=ended.season_id,
    )
    assert ended.results().json() == before


def test_results_404_unknown_401_422(ended: Ended) -> None:
    assert ended.results(ended.season_id + 100).status_code == 404
    assert ended.client.get(f"/v1/seasons/{ended.season_id}/results").status_code == 401
    assert ended.results(0).status_code == 422
    assert ended.results(2**31).status_code == 422
