"""Season close (W5-3, plan 2 "Season close"): one transaction snapshots the final results.

``close_season`` locks the season row (the lock ``set_paused`` and the uploads' pause check take),
then every ``building_claim`` row of the season in ascending ``building_id`` order (the claim
path's order), writes one ``season_result`` row and sets ``season.closed_at``. The snapshot is the
source of truth afterwards: ``GET /v1/seasons/{id}/results`` reads only that row. No
``season_state`` event is written on close (decided 2026-11-28, Q14).

Teams: every ``team`` row (teams are faculties, not per season), with the season points from
``leaderboards.POINTS_SOURCE`` (the same source as the boards and season-stats) and the buildings
they own at the close. Rank is the competition rank by points (ties share a rank: 1, 1, 3); within
a tie, more buildings first, then the team code.
"""

import logging
from collections import Counter
from datetime import datetime

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.db.models import Building, BuildingClaim, Season, SeasonResult, Team
from app.leaderboards import POINTS_SOURCE

logger = logging.getLogger("floorwars.seasons")

_TEAM_POINTS = text(
    "SELECT team_id, sum(points)::bigint AS points FROM "  # noqa: S608
    f"{POINTS_SOURCE} WHERE season_id = :s GROUP BY team_id"
)


def ranked(teams: list[tuple[int, str, int, int]]) -> list[dict[str, int | str]]:
    """``(team_id, code, points, buildings_owned)`` rows, best first, with the competition rank."""
    out: list[dict[str, int | str]] = []
    rank = 0
    for i, (team_id, code, points, owned) in enumerate(sorted(teams, key=_order)):
        if i == 0 or points != out[-1]["points"]:
            rank = i + 1
        out.append(
            {
                "team_id": team_id,
                "code": code,
                "points": points,
                "buildings_owned": owned,
                "rank": rank,
            }
        )
    return out


def _order(team: tuple[int, str, int, int]) -> tuple[int, int, str]:
    return (-team[2], -team[3], team[1])


def close_season(db: Session, season_id: int, now: datetime) -> bool:
    """Close an ended season and commit. False if it is already closed (idempotent).

    Raises ``LookupError`` for an unknown season and ``ValueError`` before its ``ends_at``.
    """
    season = db.scalars(select(Season).where(Season.id == season_id).with_for_update()).first()
    if season is None:
        raise LookupError(f"season {season_id} does not exist")
    if season.closed_at is not None:
        db.rollback()
        return False
    ends_at = season.active_during.upper
    if ends_at is None or ends_at > now:
        raise ValueError(f"season {season_id} has not ended")

    claims = db.execute(
        select(BuildingClaim.building_id, BuildingClaim.team_id)
        .where(BuildingClaim.season_id == season_id)
        .order_by(BuildingClaim.building_id)
        .with_for_update()
    )
    owners = {r.building_id: r.team_id for r in claims}
    points = {r.team_id: int(r.points) for r in db.execute(_TEAM_POINTS, {"s": season_id})}
    owned = Counter(team for team in owners.values() if team is not None)
    teams = ranked(
        [
            (team_id, code, points.get(team_id, 0), owned[team_id])
            for team_id, code in db.execute(select(Team.id, Team.code))
        ]
    )
    buildings = [
        {"building_id": b, "owner_team_id": owners.get(b)}
        for b in db.scalars(select(Building.id).order_by(Building.id))
    ]
    db.add(SeasonResult(season_id=season_id, closed_at=now, teams=teams, buildings=buildings))
    season.closed_at = now
    db.commit()
    return True


def close_due_seasons(db: Session, now: datetime) -> int:
    """Close every season whose ``ends_at`` has passed and that is not closed yet; the count."""
    due = list(
        db.scalars(
            select(Season.id)
            .where(Season.closed_at.is_(None), func.upper(Season.active_during) <= now)
            .order_by(Season.id)
        )
    )
    closed = 0
    for season_id in due:
        try:
            closed += close_season(db, season_id, now)
        except (LookupError, ValueError):  # W5-10: moved or removed since the query; next run
            db.rollback()
            logger.warning("season not closed", extra={"season_id": season_id})
    return closed
