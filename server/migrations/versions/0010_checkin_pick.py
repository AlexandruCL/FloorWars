"""Remote check-in (Week 5): ``checkin.method`` also accepts ``pick``.

Expand-only (plan 7.7): ``ck_checkin_method`` widens from ``('qr', 'geofence')`` to
``('qr', 'geofence', 'pick')``. The new constraint is added ``NOT VALID`` then validated (house
rule); every existing row already passes it.

The downgrade narrows it again. It fails on validation while any ``pick`` check-in exists, rather
than delete check-ins that segments and landing scans point to.

Revision ID: 0010_checkin_pick
Revises: 0009_w5_jobs
Create Date: 2026-11-29
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0010_checkin_pick"
down_revision: str | Sequence[str] | None = "0009_w5_jobs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _set_methods(methods: str) -> None:
    op.drop_constraint(op.f("ck_checkin_method"), "checkin", type_="check")
    op.create_check_constraint(
        "method", "checkin", f"method IN ({methods})", postgresql_not_valid=True
    )
    op.execute("ALTER TABLE checkin VALIDATE CONSTRAINT ck_checkin_method")


def upgrade() -> None:
    _set_methods("'qr', 'geofence', 'pick'")


def downgrade() -> None:
    _set_methods("'qr', 'geofence'")
