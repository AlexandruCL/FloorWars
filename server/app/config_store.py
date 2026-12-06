"""Versioned phone-classifier thresholds (W5-2): the ``classifier_config`` table.

``THRESHOLD_BOUNDS`` is the ONE place that names the thresholds (contract ``ClassifierConfig``,
0.10.0-draft). Cristea's tuning pass 2 may rename them: change them here (and in a new migration
for the stored rows), nowhere else. The bounds are physical sanity limits for an admin edit, not the
server's plausibility rules: those stay code constants in ``segments/rules.py`` (decision Q7).

At most one row is active (partial unique index). ``activate`` switches in one transaction; the old
rows stay, so a rollback is one activation and needs no deploy (plan 9.3).
"""

from collections.abc import Mapping
from typing import Final

from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import ClassifierConfig

# name -> (lowest, highest) allowed, both inclusive; every value must also be above zero.
THRESHOLD_BOUNDS: Final[dict[str, tuple[float, float]]] = {
    "stairs_vert_speed_min_mps": (0.01, 5.0),
    "stairs_vert_speed_max_mps": (0.01, 5.0),
    "elevator_vert_speed_min_mps": (0.01, 5.0),
    "stairs_steps_per_m_min": (0.1, 20.0),
    "stairs_steps_per_m_max": (0.1, 20.0),
    "elevator_steps_per_m_max": (0.1, 20.0),
    "stairs_window_min_s": (1.0, 600.0),
    "stairs_window_max_s": (1.0, 600.0),
}
# Optional thresholds (contract 0.11.0): the app keeps its default when one is missing. Bounds
# equal the server's ascent rule (segments/rules.py), so a phone never uploads what the server
# would reject as too small or too large.
OPTIONAL_BOUNDS: Final[dict[str, tuple[float, float]]] = {
    "min_ascent_m": (2.0, 120.0),
    "max_ascent_m": (2.0, 120.0),
}
# (minimum, maximum) pairs: the minimum must be strictly below the maximum.
MIN_BELOW_MAX: Final = (
    ("stairs_vert_speed_min_mps", "stairs_vert_speed_max_mps"),
    ("stairs_steps_per_m_min", "stairs_steps_per_m_max"),
    ("stairs_window_min_s", "stairs_window_max_s"),
    ("min_ascent_m", "max_ascent_m"),
)
VERSION_MAX_LEN: Final = 64


class ClassifierConfigOut(BaseModel):
    """Contract ``ClassifierConfig``."""

    version: str
    thresholds: dict[str, float]


def check_thresholds(values: Mapping[str, object]) -> dict[str, float]:
    """The eight required thresholds plus any optional ones as floats, or ``ValueError`` with a
    message for the admin."""
    missing = set(THRESHOLD_BOUNDS) - set(values)
    unknown = set(values) - set(THRESHOLD_BOUNDS) - set(OPTIONAL_BOUNDS)
    if missing or unknown:
        raise ValueError(
            f"thresholds must be exactly: {', '.join(THRESHOLD_BOUNDS)}"
            f" (optional: {', '.join(OPTIONAL_BOUNDS)})"
        )
    out: dict[str, float] = {}
    bounds = {**THRESHOLD_BOUNDS, **{k: v for k, v in OPTIONAL_BOUNDS.items() if k in values}}
    for name, (low, high) in bounds.items():
        value = values[name]
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ValueError(f"{name} must be a number")
        if not low <= value <= high:  # also refuses NaN
            raise ValueError(f"{name} must be between {low} and {high}")
        out[name] = float(value)
    for low_name, high_name in MIN_BELOW_MAX:
        if low_name in out and high_name in out and out[low_name] >= out[high_name]:
            raise ValueError(f"{low_name} must be below {high_name}")
    return out


def current_config(db: Session) -> ClassifierConfigOut:
    """The active version. The migration seeds one and ``activate`` always leaves one."""
    row = db.execute(select(ClassifierConfig).where(ClassifierConfig.active)).scalar_one()
    return ClassifierConfigOut(version=row.version, thresholds=row.thresholds)


def activate(db: Session, config_id: int) -> None:
    """Make ``config_id`` the only active row, in one transaction. ``LookupError`` if unknown."""
    target = db.execute(
        select(ClassifierConfig).where(ClassifierConfig.id == config_id).with_for_update()
    ).scalar_one_or_none()
    if target is None:
        db.rollback()
        raise LookupError(f"classifier config {config_id} not found")
    # Off first: the partial unique index is not deferrable, so two active rows never exist.
    db.execute(
        update(ClassifierConfig)
        .where(ClassifierConfig.active, ClassifierConfig.id != config_id)
        .values(active=False)
    )
    target.active = True
    db.commit()
