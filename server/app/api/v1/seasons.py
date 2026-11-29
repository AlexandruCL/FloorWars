"""Seasons: ``GET /v1/seasons`` (newest ``starts_at`` first) and their closed results."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Path
from pydantic import BaseModel
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession
from app.api.problems import not_found, problem_doc
from app.api.v1.teams import SeasonOut
from app.constants import MAX_ID
from app.db.models import Season, SeasonResult

router = APIRouter(tags=["teams"])


@router.get(
    "/seasons",
    response_model=list[SeasonOut],
    responses={401: problem_doc("Missing or invalid access token.")},
    operation_id="listSeasons",
)
def list_seasons(_user: CurrentUser, db: DbSession) -> list[SeasonOut]:
    """Every season, newest ``starts_at`` first."""
    seasons = db.scalars(
        select(Season).order_by(func.lower(Season.active_during).desc(), Season.id.desc())
    )
    out = []
    for season in seasons:
        rng = season.active_during
        if rng.lower is None or rng.upper is None:
            raise RuntimeError("season range must be bounded")
        out.append(
            SeasonOut(id=season.id, starts_at=rng.lower, ends_at=rng.upper, paused=season.paused)
        )
    return out


class SeasonTeamResultOut(BaseModel):
    team_id: int
    code: str
    points: int
    buildings_owned: int
    rank: int


class SeasonBuildingResultOut(BaseModel):
    building_id: int
    owner_team_id: int | None


class SeasonResultsOut(BaseModel):
    season_id: int
    closed_at: datetime
    teams: list[SeasonTeamResultOut]
    buildings: list[SeasonBuildingResultOut]


@router.get(
    "/seasons/{id}/results",
    response_model=SeasonResultsOut,
    responses={
        401: problem_doc("Missing or invalid access token."),
        404: problem_doc("Unknown season, or not closed yet."),
    },
    operation_id="getSeasonResults",
)
def get_season_results(
    id: Annotated[int, Path(ge=1, le=MAX_ID)], _user: CurrentUser, db: DbSession
) -> SeasonResultsOut:
    """The snapshot written when the season closed (``app.seasons.close``); never recomputed."""
    result = db.get(SeasonResult, id)
    if result is None:
        raise not_found("No results for this season: unknown, or not closed yet.")
    return SeasonResultsOut.model_validate(
        {
            "season_id": result.season_id,
            "closed_at": result.closed_at,
            "teams": result.teams,
            "buildings": result.buildings,
        }
    )
