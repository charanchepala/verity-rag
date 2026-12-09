"""Add retained document removal and scoped benchmark runs."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "e842c631ad90"
down_revision = "62689729a287"


def upgrade():
    op.add_column("documents", sa.Column("deleted_at", sa.DateTime(timezone=True)))
    op.create_table(
        "benchmark_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("document_id", sa.Uuid(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("report", JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_benchmark_runs_document_id", "benchmark_runs", ["document_id"])


def downgrade():
    op.drop_table("benchmark_runs")
    op.drop_column("documents", "deleted_at")
