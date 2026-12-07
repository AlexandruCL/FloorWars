"""Ground truth (Week 6): ``segment_label``, the user's answer to "was this a stair climb?".

Expand-only (plan 7.7): one new table. Primary key ``(user_id, segment_id)``, so a second answer
replaces the first. ``user_id`` cascades from ``user`` (GDPR delete). No foreign key to
``climb_segment``: it is partitioned, and a partition drop must never block (as ``fraud_flag``).
``SET LOCAL lock_timeout`` (W6-k): the FK takes a lock on ``user``; fail fast rather than queue
behind a long transaction.

Revision ID: 0011_segment_label
Revises: 0010_checkin_pick
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0011_segment_label"
down_revision: str | Sequence[str] | None = "0010_checkin_pick"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.create_table(
        "segment_label",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("segment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("is_stairs", sa.Boolean(), nullable=False),
        sa.Column(
            "labelled_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("user_id", "segment_id", name=op.f("pk_segment_label")),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user.id"],
            name=op.f("fk_segment_label_user_id_user"),
            ondelete="CASCADE",
        ),
    )


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.drop_table("segment_label")
