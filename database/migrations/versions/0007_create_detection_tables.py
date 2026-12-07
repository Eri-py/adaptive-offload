"""create detection_predictions and detect_requests tables

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-06 00:00:00.000000

Creates `detection_predictions` and `detect_requests`, the tables owned by
`database/common/models.py`'s `DetectionPrediction` (cached per-image
detections and their accuracy, keyed by dataset, image and model) and
`DetectRequest` (one row per request served by the detection endpoint, holding
payload size, image dimensions, detection count, confidence and timings).
Authored to match those models exactly; not applied here — see
`.claude/coding-guidelines.md` and this repo's `CLAUDE.md` for who runs
migrations. No enum columns, so none of migration `0002`'s `postgresql.ENUM`
pitfall applies here.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0007"
down_revision: str | Sequence[str] | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "detection_predictions",
        sa.Column("dataset", sa.String(), nullable=False),
        sa.Column("image_id", sa.String(), nullable=False),
        sa.Column("model_name", sa.String(), nullable=False),
        sa.Column("split", sa.String(), nullable=False),
        sa.Column("detections", postgresql.JSONB(), nullable=False),
        sa.Column("image_score", sa.Float(), nullable=False),
        sa.Column("accuracy", sa.Float(), nullable=False),
        sa.Column("num_ground_truth", sa.Integer(), nullable=False),
        sa.Column("compute_ms", sa.Float(), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("dataset", "image_id", "model_name"),
    )
    op.create_table(
        "detect_requests",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload_bytes", sa.Integer(), nullable=False),
        sa.Column("image_width", sa.Integer(), nullable=False),
        sa.Column("image_height", sa.Integer(), nullable=False),
        sa.Column("num_detections", sa.Integer(), nullable=False),
        sa.Column("image_score", sa.Float(), nullable=False),
        sa.Column("compute_ms", sa.Float(), nullable=False),
        sa.Column("total_ms", sa.Float(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("detect_requests")
    op.drop_table("detection_predictions")
