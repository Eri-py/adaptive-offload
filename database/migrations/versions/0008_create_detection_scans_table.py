"""create detection_scans table

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-06 00:00:00.000000

Creates `detection_scans`, the table owned by `database/common/models.py`'s
`DetectionScan` (one row per photo scanned in the detection app, with its
routing decision, outcome, timings and per-run detection counts). Authored to
match that model exactly; not applied here — see `.claude/coding-guidelines.md`
and this repo's `CLAUDE.md` for who runs migrations. No enum columns, so none
of migration `0002`'s `postgresql.ENUM` pitfall applies here.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0008"
down_revision: str | Sequence[str] | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "detection_scans",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("photo_source", sa.String(), nullable=False),
        sa.Column("sample_image_id", sa.Integer(), nullable=True),
        sa.Column("image_width", sa.Integer(), nullable=False),
        sa.Column("image_height", sa.Integer(), nullable=False),
        sa.Column("payload_bytes", sa.Integer(), nullable=False),
        sa.Column("image_score", sa.Float(), nullable=False),
        sa.Column("threshold", sa.Float(), nullable=False),
        sa.Column("budget_ms", sa.Float(), nullable=True),
        sa.Column("phone_ms", sa.Float(), nullable=False),
        sa.Column("remaining_budget_ms", sa.Float(), nullable=True),
        sa.Column("predicted_round_trip_ms", sa.Float(), nullable=True),
        sa.Column("estimate_age_ms", sa.Float(), nullable=True),
        sa.Column("estimate_samples", sa.Integer(), nullable=False),
        sa.Column("estimate_offload_samples", sa.Integer(), nullable=False),
        sa.Column("estimate_probe_samples", sa.Integer(), nullable=False),
        sa.Column("probe_allowance_ms", sa.Float(), nullable=False),
        sa.Column("path", sa.String(), nullable=False),
        sa.Column("reason", sa.String(), nullable=False),
        sa.Column("escalation_failed", sa.Boolean(), nullable=False),
        sa.Column("failure_kind", sa.String(), nullable=True),
        sa.Column("failure_message", sa.String(), nullable=True),
        sa.Column("phone_prepare_ms", sa.Float(), nullable=False),
        sa.Column("phone_decode_ms", sa.Float(), nullable=False),
        sa.Column("phone_model_ms", sa.Float(), nullable=False),
        sa.Column("phone_postprocess_ms", sa.Float(), nullable=False),
        sa.Column("server_round_trip_ms", sa.Float(), nullable=True),
        sa.Column("server_compute_ms", sa.Float(), nullable=True),
        sa.Column("server_request_id", sa.String(), nullable=True),
        sa.Column("total_wait_ms", sa.Float(), nullable=False),
        sa.Column("budget_met", sa.Boolean(), nullable=False),
        sa.Column("phone_detections", sa.Integer(), nullable=False),
        sa.Column("phone_found", sa.Integer(), nullable=True),
        sa.Column("server_detections", sa.Integer(), nullable=True),
        sa.Column("server_image_score", sa.Float(), nullable=True),
        sa.Column("server_found", sa.Integer(), nullable=True),
        sa.Column("known_objects", sa.Integer(), nullable=True),
        sa.Column("other_path_recorded", sa.Boolean(), nullable=False),
        sa.Column("other_path_failure", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("detection_scans")
