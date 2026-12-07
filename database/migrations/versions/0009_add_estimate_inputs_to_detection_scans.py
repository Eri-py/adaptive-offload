"""add estimate inputs to detection_scans

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-07 00:00:00.000000

Adds `ping_ms`, `idle_ms`, `estimator` and `estimator_model_id` to
`detection_scans` (see `DetectionScan` in `database/common/models.py`). All are
nullable so rows recorded before this migration stay valid. Not applied here —
see `.claude/coding-guidelines.md` and this repo's `CLAUDE.md` for who runs
migrations.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0009"
down_revision: str | Sequence[str] | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("detection_scans", sa.Column("ping_ms", sa.Float(), nullable=True))
    op.add_column("detection_scans", sa.Column("idle_ms", sa.Float(), nullable=True))
    op.add_column("detection_scans", sa.Column("estimator", sa.String(), nullable=True))
    op.add_column("detection_scans", sa.Column("estimator_model_id", sa.String(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("detection_scans", "estimator_model_id")
    op.drop_column("detection_scans", "estimator")
    op.drop_column("detection_scans", "idle_ms")
    op.drop_column("detection_scans", "ping_ms")
