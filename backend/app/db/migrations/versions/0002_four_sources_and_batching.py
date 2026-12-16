"""Add 4-source product fields and durable batching columns on analysis_runs.

Revision ID: 0002_four_sources_and_batching
Revises: 0001_initial_schema
Create Date: 2026-12-15
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_four_sources_and_batching"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(inspector: sa.Inspector, table: str, col: str) -> bool:
    return any(c["name"] == col for c in inspector.get_columns(table))


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if not _has_column(insp, "products", "image_url"):
        op.add_column("products", sa.Column("image_url", sa.Text(), nullable=True))
    if not _has_column(insp, "products", "total_written_reviews_count"):
        op.add_column("products", sa.Column("total_written_reviews_count", sa.Integer(), nullable=True))

    run_cols = [
        ("target_mode", sa.String(16), False, "'count'"),
        ("unique_count", sa.Integer(), False, "0"),
        ("duplicate_count", sa.Integer(), False, "0"),
        ("quarantined_count", sa.Integer(), False, "0"),
        ("current_page", sa.Integer(), False, "1"),
        ("next_cursor", sa.String(255), True, None),
        ("current_batch", sa.Integer(), False, "0"),
        ("active_phase", sa.String(32), False, "'queued'"),
        ("stop_reason", sa.String(64), True, None),
        ("paused_requested", sa.Boolean(), False, "false"),
    ]
    for name, col_type, nullable, default_sql in run_cols:
        if not _has_column(insp, "analysis_runs", name):
            kwargs: dict = {"nullable": nullable}
            if default_sql is not None:
                kwargs["server_default"] = sa.text(default_sql)
            op.add_column("analysis_runs", sa.Column(name, col_type, **kwargs))

    if bind.dialect.name == "postgresql":
        op.alter_column("analysis_runs", "requested_limit", nullable=True)
        op.alter_column("analysis_runs", "progress_pct", nullable=True)


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    for name in [
        "paused_requested",
        "stop_reason",
        "active_phase",
        "current_batch",
        "next_cursor",
        "current_page",
        "quarantined_count",
        "duplicate_count",
        "unique_count",
        "target_mode",
    ]:
        if _has_column(insp, "analysis_runs", name):
            op.drop_column("analysis_runs", name)
    for name in ["total_written_reviews_count", "image_url"]:
        if _has_column(insp, "products", name):
            op.drop_column("products", name)
