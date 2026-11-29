"""``GET /v1/config`` (W5-2): the active classifier thresholds for the phone."""

from fastapi import APIRouter, Response

from app.api.deps import CurrentUser, DbSession
from app.api.problems import problem_doc
from app.config_store import ClassifierConfigOut, current_config

router = APIRouter(tags=["config"])


@router.get(
    "/config",
    response_model=ClassifierConfigOut,
    responses={401: problem_doc("Missing or invalid access token.")},
    operation_id="getClassifierConfig",
)
def get_config(_user: CurrentUser, db: DbSession, response: Response) -> ClassifierConfigOut:
    """The active thresholds. A new version reaches phones within the 5-minute cache."""
    response.headers["Cache-Control"] = "max-age=300"
    return current_config(db)
