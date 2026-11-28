"""Admin panel and classifier config (W5-1, W5-2).

Expand-only (plan 7.7): two boolean columns with a constant default (no table rewrite in
PostgreSQL 11+), one nullable text column and one new table; nothing existing changes meaning.

- ``user.is_admin``: admin panel access, set by SQL on the VM only;
- ``season.paused``: the pause switch, written only by ``app.seasons.state.set_paused``;
- ``fraud_flag.resolution_note``: the admin's note when resolving a flag (at most 500 characters,
  CHECK ``ck_fraud_flag_resolution_note_length``, added ``NOT VALID`` then validated);
- ``classifier_config``: versioned phone-classifier thresholds for ``GET /v1/config``. At most one
  active row (partial unique index ``ix_classifier_config_active``). Seeded with the plan 3.3
  starting values as ``rules-1`` (active).

The downgrade drops the table and the three columns: every stored threshold version and admin flag is
lost, a paused season runs again, and the resolution notes are lost.

Revision ID: 0008_w5_admin
Revises: 0006_landing_scan
Create Date: 2026-11-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008_w5_admin"
# The lead re-chains this onto 0007 (remote check-in) at merge.
down_revision: str | Sequence[str] | None = "0006_landing_scan"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Plan 3.3 starting thresholds. A literal on purpose: a migration never imports app code. A test
# checks that the keys equal ``app.config_store.THRESHOLD_BOUNDS``.
RULES_1 = {
    "stairs_vert_speed_min_mps": 0.1,
    "stairs_vert_speed_max_mps": 0.9,
    "elevator_vert_speed_min_mps": 0.5,
    "stairs_steps_per_m_min": 4,
    "stairs_steps_per_m_max": 10,
    "elevator_steps_per_m_max": 1,
    "stairs_window_min_s": 5,
    "stairs_window_max_s": 180,
}


def upgrade() -> None:
    op.add_column(
        "user",
        sa.Column("is_admin", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "season",
        sa.Column("paused", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column("fraud_flag", sa.Column("resolution_note", sa.Text(), nullable=True))
    # Every existing row is NULL, so validating at once is instant; split for the house rule.
    op.create_check_constraint(
        "resolution_note_length",
        "fraud_flag",
        "char_length(resolution_note) <= 500",
        postgresql_not_valid=True,
    )
    op.execute("ALTER TABLE fraud_flag VALIDATE CONSTRAINT ck_fraud_flag_resolution_note_length")
    table = op.create_table(
        "classifier_config",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("version", sa.Text(), nullable=False),
        sa.Column("thresholds", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by_hash", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_classifier_config")),
        sa.UniqueConstraint("version", name=op.f("uq_classifier_config_version")),
    )
    op.create_index(
        "ix_classifier_config_active",
        "classifier_config",
        ["active"],
        unique=True,
        postgresql_where=sa.text("active"),
    )
    op.bulk_insert(table, [{"version": "rules-1", "thresholds": RULES_1, "active": True}])


def downgrade() -> None:
    """Undo 0008. Drops every threshold version, the admin and pause flags and the notes."""
    op.drop_table("classifier_config")
    op.drop_column("fraud_flag", "resolution_note")
    op.drop_column("season", "paused")
    op.drop_column("user", "is_admin")
