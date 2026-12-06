"""The season pause switch (W5-1, decision Q4) and the one read that every scoring path uses.

``set_paused`` is the ONE writer of ``season_state`` events, so their payload always holds
``paused`` and ``ends_at`` and the row its ``season_id`` (``events.feed.event_json`` needs them).

While a season is paused, uploads are rejected ``season_inactive`` (receipt only, so a resend after
the pause stays rejected), landing scans answer 403 ``season-inactive``, joins and check-ins still
work, and ownership freezes (no points, no flips). ``blocked_seasons`` reads the season rows
``FOR SHARE``: a pause (``FOR UPDATE``) waits for uploads that already read the flag, and later
uploads see it. Lock order everywhere: user, season, ``building_claim``, then the feed lock
(``events.feed.lock_feed``, taken last, right before a ``game_event`` insert).
"""

import json
import logging
from collections.abc import Collection
from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import GameEvent, Season
from app.events.feed import event_json, lock_feed
from app.leaderboards import EVENTS_CHANNEL
from app.valkey import ValkeyClient, ValkeyError

logger = logging.getLogger("floorwars.seasons")


def blocked_seasons(db: Session, season_ids: Collection[int]) -> set[int]:
    """The ids among ``season_ids`` where nothing may score now (paused, or closed by
    ``seasons.close``: its results are final), read ``FOR SHARE``."""
    if not season_ids:
        return set()
    rows = db.execute(
        select(Season.id, or_(Season.paused, Season.closed_at.is_not(None)).label("blocked"))
        .where(Season.id.in_(sorted(season_ids)))
        .order_by(Season.id)
        .with_for_update(read=True)
    ).all()
    return {row.id for row in rows if row.blocked}


def _publish(message: str) -> None:
    """Publish after commit; the stored event still reaches ``/me/events`` if this fails."""
    url = get_settings().valkey_url
    if url is None:
        logger.warning("season_state not published: no valkey url")
        return
    client = ValkeyClient(url.get_secret_value())
    try:
        client.execute("PUBLISH", EVENTS_CHANNEL, message)
    except ValkeyError:
        logger.error("season_state publish failed")
    finally:
        client.close()


def set_paused(db: Session, season_id: int, paused: bool, now: datetime) -> None:
    """Pause or resume a season: one ``season_state`` event, committed, then published.

    No event when the flag already has that value or the season is closed (W5-10: a resumed
    closed season looked running). Raises ``LookupError`` for an unknown season.
    """
    season = db.execute(
        select(Season).where(Season.id == season_id).with_for_update()
    ).scalar_one_or_none()
    if season is None:
        db.rollback()
        raise LookupError(f"season {season_id} not found")
    if season.paused == paused or season.closed_at is not None:
        db.rollback()
        return
    ends_at = season.active_during.upper
    if ends_at is None:
        raise RuntimeError("season range must be bounded")
    season.paused = paused
    lock_feed(db)  # no other lock is taken after this one
    event = GameEvent(
        kind="season_state",
        season_id=season_id,
        payload={"paused": paused, "ends_at": ends_at.astimezone(UTC).isoformat()},
        created_at=now,
    )
    db.add(event)
    db.flush()
    message = {**event_json(event, {}), "season_id": season_id}
    db.commit()
    logger.info("season paused" if paused else "season resumed", extra={"season_id": season_id})
    _publish(json.dumps(message, separators=(",", ":")))
