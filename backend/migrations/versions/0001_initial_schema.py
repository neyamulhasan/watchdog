"""Initial M1 schema: users, monitors, api_keys, audit_logs.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.String(32), nullable=False, server_default="member"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("TRUE")),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failed_login_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('admin', 'member')", name="ck_users_role"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "monitors",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("http_method", sa.String(10), nullable=False, server_default="GET"),
        sa.Column("interval_seconds", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("timeout_ms", sa.Integer(), nullable=False, server_default="10000"),
        sa.Column(
            "expected_status_codes",
            postgresql.ARRAY(sa.Integer()).with_variant(sa.JSON(), "sqlite"),
            nullable=False,
        ),
        sa.Column("request_headers_encrypted", sa.Text(), nullable=True),
        sa.Column("request_body", sa.Text(), nullable=True),
        sa.Column("keyword_match", sa.String(255), nullable=True),
        sa.Column("keyword_match_type", sa.String(20), nullable=True),
        sa.Column(
            "json_assertions",
            postgresql.JSONB().with_variant(sa.JSON(), "sqlite"),
            nullable=True,
        ),
        sa.Column("follow_redirects", sa.Boolean(), nullable=False, server_default=sa.text("TRUE")),
        sa.Column("max_redirects", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("verify_tls", sa.Boolean(), nullable=False, server_default=sa.text("TRUE")),
        sa.Column("failure_threshold", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("recovery_threshold", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("degraded_latency_ms", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("TRUE")),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("simulation_scenario", sa.String(64), nullable=True),
        sa.Column("current_status", sa.String(20), nullable=False, server_default="unknown"),
        sa.Column("consecutive_failures", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("consecutive_successes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_check_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "http_method IN ('GET', 'HEAD', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS')",
            name="ck_monitors_http_method",
        ),
        sa.CheckConstraint(
            "interval_seconds BETWEEN 30 AND 86400",
            name="ck_monitors_interval_seconds",
        ),
        sa.CheckConstraint("timeout_ms BETWEEN 1000 AND 30000", name="ck_monitors_timeout_ms"),
        sa.CheckConstraint("max_redirects BETWEEN 0 AND 10", name="ck_monitors_max_redirects"),
        sa.CheckConstraint(
            "failure_threshold BETWEEN 1 AND 20", name="ck_monitors_failure_threshold"
        ),
        sa.CheckConstraint(
            "recovery_threshold BETWEEN 1 AND 20", name="ck_monitors_recovery_threshold"
        ),
        sa.CheckConstraint(
            "current_status IN ('operational', 'degraded', 'down', 'paused', 'unknown')",
            name="ck_monitors_current_status",
        ),
    )
    op.create_index(
        "idx_monitors_due",
        "monitors",
        ["next_check_at"],
        postgresql_where=sa.text("is_active = TRUE"),
    )
    op.create_index(
        "idx_monitors_user_status",
        "monitors",
        ["user_id", "current_status", "is_simulated"],
    )

    op.create_table(
        "api_keys",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("key_prefix", sa.String(16), nullable=False),
        sa.Column("key_hash", sa.CHAR(64), nullable=False),
        sa.Column(
            "scopes",
            postgresql.ARRAY(sa.Text()).with_variant(sa.JSON(), "sqlite"),
            nullable=False,
        ),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("key_hash", name="uq_api_keys_key_hash"),
    )
    op.create_index(
        "idx_api_keys_user",
        "api_keys",
        ["user_id"],
        postgresql_where=sa.text("revoked_at IS NULL"),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("resource_type", sa.String(48), nullable=False),
        sa.Column("resource_id", sa.String(64), nullable=True),
        sa.Column(
            "ip_address",
            postgresql.INET().with_variant(sa.String(45), "sqlite"),
            nullable=True,
        ),
        sa.Column("user_agent", sa.String(512), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSONB().with_variant(sa.JSON(), "sqlite"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("idx_audit_logs_user_time", "audit_logs", ["user_id", "created_at"])
    op.create_index("idx_audit_logs_action_time", "audit_logs", ["action", "created_at"])


def downgrade() -> None:
    op.drop_index("idx_audit_logs_action_time", table_name="audit_logs")
    op.drop_index("idx_audit_logs_user_time", table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_index("idx_api_keys_user", table_name="api_keys")
    op.drop_table("api_keys")
    op.drop_index("idx_monitors_user_status", table_name="monitors")
    op.drop_index("idx_monitors_due", table_name="monitors")
    op.drop_table("monitors")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
