"""M6 schema: status_pages and status_page_monitors tables.

Revision ID: 0005_status_pages
Revises: 0004_alerts_and_notifications
Create Date: 2026-12-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_status_pages"
down_revision: str | Sequence[str] | None = "0004_alerts_and_notifications"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "status_pages",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("slug", sa.String(100), nullable=False),
        sa.Column("title", sa.String(150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("custom_domain", sa.String(255), nullable=True),
        sa.Column(
            "maintenance_announcements",
            postgresql.JSONB().with_variant(sa.JSON(), "sqlite"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("slug", name="uq_status_pages_slug"),
        sa.UniqueConstraint("custom_domain", name="uq_status_pages_custom_domain"),
    )
    op.create_index("ix_status_pages_slug", "status_pages", ["slug"], unique=True)

    op.create_table(
        "status_page_monitors",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "status_page_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("status_pages.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "monitor_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("monitors.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("group_name", sa.String(80), nullable=False, server_default="Services"),
        sa.Column("display_name", sa.String(120), nullable=True),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("status_page_id", "monitor_id", name="uq_status_page_monitor"),
    )


def downgrade() -> None:
    op.drop_table("status_page_monitors")
    op.drop_index("ix_status_pages_slug", table_name="status_pages")
    op.drop_table("status_pages")
