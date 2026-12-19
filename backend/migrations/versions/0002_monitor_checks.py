"""M2 schema: monitor_checks telemetry table.

Revision ID: 0002_monitor_checks
Revises: 0001_initial_schema
Create Date: 2026-12-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_monitor_checks"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "monitor_checks",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            primary_key=True,
            autoincrement=True,
            nullable=False,
        ),
        sa.Column(
            "monitor_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("monitors.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("http_status_code", sa.Integer(), nullable=True),
        sa.Column("dns_time_ms", sa.Numeric(10, 2), nullable=True),
        sa.Column("connect_time_ms", sa.Numeric(10, 2), nullable=True),
        sa.Column("tls_time_ms", sa.Numeric(10, 2), nullable=True),
        sa.Column("ttfb_ms", sa.Numeric(10, 2), nullable=True),
        sa.Column("total_time_ms", sa.Numeric(10, 2), nullable=False),
        sa.Column("response_size_bytes", sa.Integer(), nullable=True),
        sa.Column(
            "resolved_ip",
            postgresql.INET().with_variant(sa.String(45), "sqlite"),
            nullable=True,
        ),
        sa.Column("redirect_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "redirect_chain",
            postgresql.JSONB().with_variant(sa.JSON(), "sqlite"),
            nullable=True,
        ),
        sa.Column("tls_valid", sa.Boolean(), nullable=True),
        sa.Column("tls_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tls_issuer", sa.String(255), nullable=True),
        sa.Column(
            "dns_records",
            postgresql.JSONB().with_variant(sa.JSON(), "sqlite"),
            nullable=True,
        ),
        sa.Column("error_category", sa.String(50), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("worker_id", sa.String(64), nullable=True),
        sa.CheckConstraint("status IN ('up', 'degraded', 'down')", name="ck_monitor_checks_status"),
    )
    op.create_index("idx_checks_monitor_time", "monitor_checks", ["monitor_id", "checked_at"])
    op.create_index("idx_checks_simulated_time", "monitor_checks", ["is_simulated", "checked_at"])


def downgrade() -> None:
    op.drop_index("idx_checks_simulated_time", table_name="monitor_checks")
    op.drop_index("idx_checks_monitor_time", table_name="monitor_checks")
    op.drop_table("monitor_checks")
