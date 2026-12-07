"""``GET /v1/me/segments``: keyset pagination on ``(started_at, id)``, newest first, with the
user's answer from ``segment_label``. ``PUT /v1/me/segments/{segment_id}/label``: store it."""

import base64
import binascii
import uuid
from datetime import datetime

from sqlalchemy import and_, exists, func, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.api.problems import ProblemError, not_found
from app.db.models import ClimbSegment, SegmentLabel


def encode_cursor(started_at: datetime, segment_id: uuid.UUID) -> str:
    raw = f"{started_at.isoformat()}|{segment_id}".encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode()
        at, _, sid = raw.partition("|")
        started_at = datetime.fromisoformat(at)
        if started_at.tzinfo is None:
            raise ValueError("naive cursor time")
        return started_at, uuid.UUID(sid)
    except (ValueError, binascii.Error):
        raise ProblemError(422, detail="Invalid cursor.") from None


def page(
    db: Session, user_id: uuid.UUID, limit: int, cursor: str | None
) -> tuple[list[tuple[ClimbSegment, bool | None]], str | None]:
    """At most ``limit`` rows of the user, each with its ``is_stairs`` answer (None when not
    answered), and the cursor of the next page (None on the last)."""
    query = (
        select(ClimbSegment, SegmentLabel.is_stairs)
        .outerjoin(
            SegmentLabel,
            and_(
                SegmentLabel.user_id == ClimbSegment.user_id,
                SegmentLabel.segment_id == ClimbSegment.id,
            ),
        )
        .where(ClimbSegment.user_id == user_id)
    )
    if cursor is not None:
        started_at, segment_id = decode_cursor(cursor)
        query = query.where(
            tuple_(ClimbSegment.started_at, ClimbSegment.id) < (started_at, segment_id)
        )
    query = query.order_by(ClimbSegment.started_at.desc(), ClimbSegment.id.desc()).limit(limit + 1)
    rows: list[tuple[ClimbSegment, bool | None]] = [(r[0], r[1]) for r in db.execute(query)]
    if len(rows) <= limit:
        return rows, None
    rows = rows[:limit]
    last = rows[-1][0]
    return rows, encode_cursor(last.started_at, last.id)


def label(db: Session, user_id: uuid.UUID, segment_id: uuid.UUID, is_stairs: bool) -> None:
    """Store or replace the user's answer. 404 unless a segment with that id belongs to the user,
    in any status. Commits."""
    owned = db.scalar(
        select(exists().where(ClimbSegment.id == segment_id, ClimbSegment.user_id == user_id))
    )
    if not owned:
        raise not_found("No segment with that id belongs to you.")
    db.execute(
        insert(SegmentLabel)
        .values(user_id=user_id, segment_id=segment_id, is_stairs=is_stairs)
        .on_conflict_do_update(
            index_elements=[SegmentLabel.user_id, SegmentLabel.segment_id],
            set_={"is_stairs": is_stairs, "labelled_at": func.now()},
        )
    )
    db.commit()
