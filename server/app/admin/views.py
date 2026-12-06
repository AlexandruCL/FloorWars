"""SQLAdmin views (W5-1, W5-2): buildings, seasons, teams, memberships, fraud flags, users,
classifier config.

Forms are explicit WTForms classes: SQLAdmin has no converter for ``Geometry`` or ``TSTZRANGE``,
and explicit fields keep columns nobody should edit (``season.paused``, ``user.is_admin``) out of
every form. A refused input raises ``ValueError`` in ``on_model_change``; SQLAdmin shows its text
on the form with a 400, never a 500. Nothing is deleted from the panel (a user leaves through
``DELETE /v1/me``).

Audit: every write logs one JSON line (``audit``): the admin's e-mail hash, the table, the row id
and the action, never field values.
"""

import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, ClassVar, TypeVar

import anyio
from geoalchemy2 import WKTElement
from sqladmin import ModelView, action
from sqladmin.audit import AuditBackend, AuditEntry
from sqladmin.filters import AllUniqueStringValuesFilter
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import NoResultFound
from sqlalchemy.orm import Session, with_expression
from sqlalchemy.sql import Select
from starlette.requests import Request
from starlette.responses import RedirectResponse, Response

# No stubs for WTForms (types-WTForms is not a dependency).
from wtforms import Form, StringField, TextAreaField  # type: ignore[import-untyped]
from wtforms.fields import (  # type: ignore[import-untyped]
    DateTimeLocalField,
    FloatField,
    IntegerField,
)
from wtforms.validators import (  # type: ignore[import-untyped]
    DataRequired,
    InputRequired,
    Length,
    NumberRange,
    Optional,
    Regexp,
)

from app import config_store
from app.db.models import (
    Building,
    ClassifierConfig,
    FraudFlag,
    Season,
    Team,
    TeamMembership,
    User,
)
from app.seasons import state

logger = logging.getLogger("floorwars.admin.audit")

T = TypeVar("T")

# Footprints must lie in Romania (lon 20.0 to 30.0, lat 43.5 to 48.5): catches swapped
# coordinates and projected (metre) values. shortcut: a fixed box; widen it if the game leaves RO.
BBOX = (20.0, 43.5, 30.0, 48.5)
RESOLUTION_NOTE_MAX = 500
MINUTES = ["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"]  # what <input type=datetime-local> sends


def audit(request: Request, table: str, pk: object, action_name: str) -> None:
    """One JSON line per panel write. No field values: they may hold personal data."""
    logger.info(
        "admin write",
        extra={
            "admin": request.session.get("admin"),
            "table": table,
            "row": str(pk),
            "action": action_name,
        },
    )


class JsonAuditBackend(AuditBackend):
    """SQLAdmin's create/update hook; drops ``entry.changes`` (the submitted values)."""

    async def log(self, entry: AuditEntry, request: Request) -> None:
        audit(request, entry.identity.replace("-", "_"), entry.pk, entry.action)


class _View(ModelView):
    can_delete = False  # nothing is deleted from the panel
    can_export = False

    def _run(self, fn: Callable[[Session], T]) -> T:
        with self.session_maker() as db:
            return fn(db)

    async def run(self, fn: Callable[[Session], T]) -> T:
        """``fn(db)`` on a fresh session in a worker thread (the database driver is sync)."""
        return await anyio.to_thread.run_sync(self._run, fn)

    def pks(self, request: Request) -> list[str]:
        return [pk for pk in request.query_params.get("pks", "").split(",") if pk]

    def back(self, request: Request) -> Response:
        return RedirectResponse(request.url_for("admin:list", identity=self.identity), 302)


# Buildings.


def footprint_wkt(raw: str) -> str:
    """A GeoJSON Polygon (or a Feature holding one) as WKT, or ``ValueError`` with the reason."""
    try:
        geo = json.loads(raw)
    except ValueError:
        raise ValueError("Footprint: not valid JSON.") from None
    if isinstance(geo, dict) and geo.get("type") == "Feature":
        geo = geo.get("geometry")
    if not isinstance(geo, dict) or geo.get("type") != "Polygon":
        raise ValueError("Footprint: must be a GeoJSON Polygon.")
    if "crs" in geo:
        raise ValueError("Footprint: must be WGS 84 (SRID 4326) without a crs member.")
    rings = geo.get("coordinates")
    if not isinstance(rings, list) or not rings:
        raise ValueError("Footprint: coordinates must be a list of rings.")
    parts = []
    for ring in rings:
        if not isinstance(ring, list) or len(ring) < 4:
            raise ValueError("Footprint: each ring needs at least 4 positions.")
        points = []
        for pos in ring:
            if not (
                isinstance(pos, list)
                and len(pos) in (2, 3)
                and all(isinstance(c, int | float) and not isinstance(c, bool) for c in pos)
            ):
                raise ValueError("Footprint: each position must be [longitude, latitude].")
            lon, lat = float(pos[0]), float(pos[1])
            if not (BBOX[0] <= lon <= BBOX[2] and BBOX[1] <= lat <= BBOX[3]):  # also NaN
                raise ValueError(
                    "Footprint: outside the allowed area (Romania); "
                    "positions are [longitude, latitude]."
                )
            points.append(f"{lon!r} {lat!r}")
        if ring[0][:2] != ring[-1][:2]:
            raise ValueError("Footprint: each ring must be closed (first position = last).")
        parts.append(f"({', '.join(points)})")
    return f"POLYGON({', '.join(parts)})"


class BuildingForm(Form):  # type: ignore[misc]
    name = StringField("Name", validators=[DataRequired(), Length(max=200)])
    footprint = TextAreaField(
        "Footprint (GeoJSON Polygon, [longitude, latitude], WGS 84)",
        validators=[DataRequired(), Length(max=100_000)],
        render_kw={"rows": 8},
    )


class BuildingView(_View, model=Building):
    name_plural = "Buildings"
    form = BuildingForm
    can_delete = False
    column_list: ClassVar[Any] = [Building.id, Building.name]
    column_details_list: ClassVar[Any] = [Building.id, Building.name]
    column_searchable_list: ClassVar[Any] = [Building.name]

    async def get_form_data_for_edit(self, obj: Any) -> dict[str, Any]:
        geojson = await self.run(
            lambda db: db.scalar(
                select(func.ST_AsGeoJSON(Building.footprint)).where(Building.id == obj.id)
            )
        )
        return {"name": obj.name, "footprint": geojson}

    async def on_model_change(
        self, data: dict[str, Any], model: Any, is_created: bool, request: Request
    ) -> None:
        wkt = footprint_wkt(data["footprint"])
        geom = func.ST_GeomFromText(wkt, 4326)
        reason = await self.run(
            lambda db: db.scalar(select(func.ST_IsValidReason(geom)).where(~func.ST_IsValid(geom)))
        )
        if reason is not None:
            raise ValueError(f"Footprint: not a valid polygon ({reason}).")
        data["footprint"] = WKTElement(wkt, srid=4326)


# Seasons.


class SeasonForm(Form):  # type: ignore[misc]
    starts_at = DateTimeLocalField("Starts at (UTC)", format=MINUTES, validators=[DataRequired()])
    ends_at = DateTimeLocalField("Ends at (UTC)", format=MINUTES, validators=[DataRequired()])


def _range_text(model: Any, _attr: Any) -> str:
    rng = model.active_during
    return f"{rng.lower:%Y-%m-%d %H:%M} to {rng.upper:%Y-%m-%d %H:%M} UTC"


class SeasonView(_View, model=Season):
    name_plural = "Seasons"
    form = SeasonForm
    can_delete = False
    column_list: ClassVar[Any] = [Season.id, Season.active_during, Season.paused]
    column_details_list: ClassVar[Any] = [Season.id, Season.active_during, Season.paused]
    column_labels: ClassVar[Any] = {Season.active_during: "Runs"}
    column_formatters: ClassVar[Any] = {Season.active_during: _range_text}
    column_formatters_detail: ClassVar[Any] = {Season.active_during: _range_text}
    column_default_sort: ClassVar[Any] = [(Season.id, True)]

    async def get_form_data_for_edit(self, obj: Any) -> dict[str, Any]:
        rng = obj.active_during
        return {
            "starts_at": rng.lower.astimezone(UTC).replace(tzinfo=None),
            "ends_at": rng.upper.astimezone(UTC).replace(tzinfo=None),
        }

    async def on_model_change(
        self, data: dict[str, Any], model: Any, is_created: bool, request: Request
    ) -> None:
        if not is_created and model.closed_at is not None:
            raise ValueError("A closed season cannot be edited: its results are final.")
        starts = data.pop("starts_at").replace(tzinfo=UTC)
        ends = data.pop("ends_at").replace(tzinfo=UTC)
        if starts >= ends:
            raise ValueError("A season must end after it starts.")
        rng = Range(starts, ends, bounds="[)")
        clash = await self.run(
            lambda db: db.scalar(
                select(Season.id)
                .where(Season.active_during.overlaps(rng), Season.id != model.id)
                .limit(1)
            )
        )
        if clash is not None:
            raise ValueError(f"Overlaps season {clash}: seasons may not overlap.")
        data["active_during"] = rng

    async def _set_paused(self, request: Request, paused: bool) -> Response:
        now = datetime.now(UTC)
        for pk in self.pks(request):

            def write(db: Session, season_id: int = int(pk)) -> None:
                state.set_paused(db, season_id, paused, now)

            await self.run(write)
            audit(request, "season", pk, "pause" if paused else "resume")
        return self.back(request)

    @action(name="pause", label="Pause", confirmation_message="Pause the selected season?")
    async def pause(self, request: Request) -> Response:
        return await self._set_paused(request, True)

    @action(name="resume", label="Resume", confirmation_message="Resume the selected season?")
    async def resume(self, request: Request) -> Response:
        return await self._set_paused(request, False)


# Teams and memberships.


class TeamForm(Form):  # type: ignore[misc]
    code = StringField("Code", validators=[DataRequired(), Length(max=32)])
    color_hex = StringField(
        "Colour (#RRGGBB)",
        validators=[
            DataRequired(),
            Regexp(r"^#[0-9A-Fa-f]{6}\Z", message="Colour must be #RRGGBB."),
        ],
    )


class TeamView(_View, model=Team):
    name_plural = "Teams"
    form = TeamForm
    can_delete = False
    column_list: ClassVar[Any] = [Team.id, Team.code, Team.color_hex]

    async def on_model_change(
        self, data: dict[str, Any], model: Any, is_created: bool, request: Request
    ) -> None:
        taken = await self.run(
            lambda db: db.scalar(
                select(Team.id).where(Team.code == data["code"], Team.id != model.id)
            )
        )
        if taken is not None:
            raise ValueError("Code: another team has it.")


class MembershipForm(Form):  # type: ignore[misc]
    user_id = StringField(
        "User id (from Users)",
        validators=[
            DataRequired(),
            Regexp(r"^[0-9a-fA-F-]{36}\Z", message="User id must be a UUID."),
        ],
    )
    season_id = IntegerField("Season id", validators=[InputRequired(), NumberRange(min=1)])
    team_id = IntegerField("Team id", validators=[InputRequired(), NumberRange(min=1)])


class TeamMembershipView(_View, model=TeamMembership):
    """Assign a user to a team in a season, or move them (edit: only the team changes)."""

    name = "Team membership"
    name_plural = "Team memberships"
    form = MembershipForm
    can_delete = False
    column_list: ClassVar[Any] = [
        TeamMembership.user_id,
        TeamMembership.season_id,
        TeamMembership.team_id,
        TeamMembership.created_at,
    ]

    async def on_model_change(
        self, data: dict[str, Any], model: Any, is_created: bool, request: Request
    ) -> None:
        if not is_created:  # a move: the key (user, season) stays
            data.pop("user_id")
            data.pop("season_id")
        user_id, season_id = data.get("user_id"), data.get("season_id")

        def missing(db: Session) -> str | None:
            if db.get(Team, data["team_id"]) is None:
                return "Team id: no such team."
            if is_created:
                if db.scalar(select(User.id).where(User.id == user_id)) is None:
                    return "User id: no such user."
                if db.get(Season, season_id) is None:
                    return "Season id: no such season."
                if db.get(TeamMembership, (user_id, season_id)) is not None:
                    return "This user already has a team in this season; edit that row."
            return None

        message = await self.run(missing)
        if message is not None:
            raise ValueError(message)


# Fraud flags.


class ResolveForm(Form):  # type: ignore[misc]
    resolution_note = TextAreaField(
        "Resolution note (no personal data beyond what the review needs)",
        validators=[Optional(), Length(max=RESOLUTION_NOTE_MAX)],
        render_kw={"rows": 4},
    )


class FraudFlagView(_View, model=FraudFlag):
    """Unresolved flags first. Editing a flag resolves it, once, with an optional note."""

    name_plural = "Fraud flags"
    form = ResolveForm
    can_create = False
    can_delete = False
    column_list: ClassVar[Any] = [
        FraudFlag.id,
        FraudFlag.rule,
        FraudFlag.user_id,
        FraudFlag.created_at,
        FraudFlag.resolved_at,
    ]
    column_filters: ClassVar[Any] = [AllUniqueStringValuesFilter(FraudFlag.rule)]
    # Descending puts NULL first in PostgreSQL: unresolved flags on top, newest first.
    column_default_sort: ClassVar[Any] = [(FraudFlag.resolved_at, True), (FraudFlag.id, True)]

    async def on_model_change(
        self, data: dict[str, Any], model: Any, is_created: bool, request: Request
    ) -> None:
        if model.resolved_at is not None:
            raise ValueError("This flag is already resolved.")
        data["resolution_note"] = (data.get("resolution_note") or "").strip() or None
        data["resolved_at"] = datetime.now(UTC)


# Users (read-only).


class UserView(_View, model=User):
    name_plural = "Users"
    can_create = False
    can_edit = False
    can_delete = False
    column_list: ClassVar[Any] = [User.id, User.email, User.created_at, "flags"]
    column_details_list: ClassVar[Any] = [User.id, User.email, User.created_at, "flags"]
    column_searchable_list: ClassVar[Any] = [User.email]
    column_sortable_list: ClassVar[Any] = [User.created_at]
    column_default_sort: ClassVar[Any] = [(User.created_at, True)]

    def list_query(self, request: Request) -> Select[Any]:
        return select(User).options(with_expression(User.flags, _FLAGS_COUNT))

    def details_query(self, request: Request) -> Select[Any]:
        # super() filters by the primary key; the list query has no filter.
        return super().details_query(request).options(with_expression(User.flags, _FLAGS_COUNT))


_FLAGS_COUNT = (
    select(func.count(FraudFlag.id)).where(FraudFlag.user_id == User.id).scalar_subquery()
)


# Classifier config (W5-2).


def _config_form(defaults: dict[str, float]) -> type[Form]:
    """A form with the version and one bounded number per threshold, prefilled from ``defaults``
    (the active version): a new version starts as a copy of the live one."""
    fields: dict[str, Any] = {
        "version": StringField(
            "Version (e.g. rules-2)",
            validators=[
                DataRequired(),
                Length(max=config_store.VERSION_MAX_LEN),
                Regexp(r"^[a-z0-9][a-z0-9._-]*\Z", message="Version: a-z, 0-9, '.', '_', '-'."),
            ],
        )
    }
    for name, (low, high) in config_store.THRESHOLD_BOUNDS.items():
        fields[name] = FloatField(
            name,
            default=defaults.get(name),
            validators=[InputRequired(), NumberRange(min=low, max=high)],
        )
    for name, (low, high) in config_store.OPTIONAL_BOUNDS.items():
        fields[name] = FloatField(
            f"{name} (optional: empty keeps the app's default)",
            default=defaults.get(name),
            validators=[Optional(), NumberRange(min=low, max=high)],
        )
    return type("ClassifierConfigForm", (Form,), fields)


class ClassifierConfigView(_View, model=ClassifierConfig):
    """New versions start as a copy of the active one; rows are never edited, only activated."""

    name = "Classifier config"
    name_plural = "Classifier config"
    can_edit = False
    can_delete = False
    column_list: ClassVar[Any] = [
        ClassifierConfig.id,
        ClassifierConfig.version,
        ClassifierConfig.active,
        ClassifierConfig.created_at,
    ]
    column_details_list: ClassVar[Any] = [
        ClassifierConfig.id,
        ClassifierConfig.version,
        ClassifierConfig.active,
        ClassifierConfig.thresholds,
        ClassifierConfig.created_at,
        ClassifierConfig.created_by_hash,
    ]
    column_default_sort: ClassVar[Any] = [(ClassifierConfig.id, True)]

    async def scaffold_form(self, rules: list[str] | None = None) -> type[Form]:
        def active(db: Session) -> dict[str, float]:
            try:
                return config_store.current_config(db).thresholds
            except NoResultFound:  # no active row: only after manual SQL
                return {}

        return _config_form(await self.run(active))

    async def on_model_change(
        self, data: dict[str, Any], model: Any, is_created: bool, request: Request
    ) -> None:
        values = {name: data.pop(name) for name in config_store.THRESHOLD_BOUNDS}
        for name in config_store.OPTIONAL_BOUNDS:
            if (value := data.pop(name, None)) is not None:
                values[name] = value
        data["thresholds"] = config_store.check_thresholds(values)
        version = data["version"]
        taken = await self.run(
            lambda db: db.scalar(
                select(ClassifierConfig.id).where(ClassifierConfig.version == version)
            )
        )
        if taken is not None:
            raise ValueError("Version: already exists.")
        data["active"] = False
        data["created_by_hash"] = request.session.get("admin")

    @action(
        name="activate",
        label="Activate",
        confirmation_message="Phones pick this version up within 5 minutes. Activate it?",
    )
    async def activate(self, request: Request) -> Response:
        pks = self.pks(request)
        if len(pks) == 1:
            await self.run(lambda db: config_store.activate(db, int(pks[0])))
            audit(request, "classifier_config", pks[0], "activate")
        return self.back(request)


VIEWS = (
    BuildingView,
    SeasonView,
    TeamView,
    TeamMembershipView,
    FraudFlagView,
    UserView,
    ClassifierConfigView,
)
