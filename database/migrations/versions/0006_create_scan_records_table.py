"""create scan_records table

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-27 00:00:00.000000

Creates `scan_records`, the table owned by `database/common/models.py`'s
`ScanRecord`: one row per photo scan routed on the phone, holding the routing
decision, the offload attempt and fallback outcome, the user-visible wait, and
the prediction from the chosen path and (when run) the other path. Authored to
match `ScanRecord` exactly; not applied here — see
`.claude/coding-guidelines.md` and this repo's `CLAUDE.md` for who runs
migrations. No enum columns, so none of migration `0002`'s `postgresql.ENUM`
pitfall applies here.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "scan_records",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("budget_ms", sa.Float(), nullable=True),
        sa.Column("predicted_offload_ms", sa.Float(), nullable=True),
        sa.Column("estimate_age_ms", sa.Float(), nullable=True),
        sa.Column("estimate_samples", sa.Integer(), nullable=False),
        sa.Column("estimate_offload_samples", sa.Integer(), nullable=False),
        sa.Column("estimate_probe_samples", sa.Integer(), nullable=False),
        sa.Column("probe_allowance_ms", sa.Float(), nullable=False),
        sa.Column("payload_bytes", sa.Integer(), nullable=False),
        sa.Column("chosen_path", sa.String(), nullable=False),
        sa.Column("offload_attempted", sa.Boolean(), nullable=False),
        sa.Column("offload_failed", sa.Boolean(), nullable=False),
        sa.Column("fell_back_to_local", sa.Boolean(), nullable=False),
        sa.Column("failure_reason", sa.String(), nullable=True),
        sa.Column("total_waited_ms", sa.Float(), nullable=False),
        sa.Column("budget_met", sa.Boolean(), nullable=False),
        sa.Column("chosen_predicted_label", sa.Integer(), nullable=True),
        sa.Column("chosen_predicted_name", sa.String(), nullable=True),
        sa.Column("chosen_max_probability", sa.Float(), nullable=True),
        sa.Column("chosen_top2_margin", sa.Float(), nullable=True),
        sa.Column("chosen_latency_ms", sa.Float(), nullable=True),
        sa.Column("chosen_model_ms", sa.Float(), nullable=True),
        sa.Column("chosen_correct", sa.Boolean(), nullable=True),
        sa.Column("other_path_recorded", sa.Boolean(), nullable=False),
        sa.Column("other_predicted_label", sa.Integer(), nullable=True),
        sa.Column("other_predicted_name", sa.String(), nullable=True),
        sa.Column("other_max_probability", sa.Float(), nullable=True),
        sa.Column("other_top2_margin", sa.Float(), nullable=True),
        sa.Column("other_latency_ms", sa.Float(), nullable=True),
        sa.Column("other_correct", sa.Boolean(), nullable=True),
        sa.Column("true_label", sa.Integer(), nullable=True),
        sa.Column("true_species", sa.String(), nullable=True),
        sa.Column("photo_source", sa.String(), nullable=False),
        sa.Column("photo_file", sa.String(), nullable=True),
        sa.Column("classify_request_id", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("scan_records")
