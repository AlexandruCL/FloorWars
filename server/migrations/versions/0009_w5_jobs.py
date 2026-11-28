"""Season close and the feed fix: ``season_result``, ``season.closed_at``, ``game_event.txid``.

Expand-only (plan 7.7): one new table and two new columns, nothing existing changes meaning.

- ``season.closed_at``: set once by ``app.seasons.close.close_season``; NULL while not closed.
- ``season_result``: one row per closed season, the snapshot ``GET /v1/seasons/{id}/results``
  returns (teams with points, buildings owned and rank; each building's final owner). The primary
  key makes a second close impossible. No user data.
- ``game_event.txid``: the writing transaction's id (``xid8``). ``events_after`` returns only rows
  whose ``txid`` is below the reader's snapshot ``xmin``, so a lower id that commits after a higher
  one is not skipped by a poll (Week 4 decision 2026-11-20). Adding a column with this volatile
  default rewrites ``game_event`` once and gives the existing rows the migration's own (committed)
  id, so they stay visible.

The downgrade drops the table and both columns, and with them every season result.

Revision ID: 0009_w5_jobs
Revises: 0006_landing_scan
Create Date: 2026-11-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009_w5_jobs"
# TODO(lead, merge): re-chain onto 0008_w5_admin (Cristea's check-in is 0007).
down_revision: str | Sequence[str] | None = "0006_landing_scan"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("season", sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        "season_result",
        sa.Column("season_id", sa.Integer(), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("teams", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("buildings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.ForeignKeyConstraint(
            ["season_id"], ["season.id"], name=op.f("fk_season_result_season_id_season")
        ),
        sa.PrimaryKeyConstraint("season_id", name=op.f("pk_season_result")),
    )
    # SQLAlchemy has no xid8 type (the model uses ``app.db.models.Xid8``).
    op.execute("ALTER TABLE game_event ADD COLUMN txid xid8 NOT NULL DEFAULT pg_current_xact_id()")


def downgrade() -> None:
    op.drop_column("game_event", "txid")
    op.drop_table("season_result")
    op.drop_column("season", "closed_at")
