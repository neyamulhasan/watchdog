"""M3 schema: incidents and incident_events tables.

Revision ID: 0003_incidents
Revises: 0002_monitor_checks
Create Date: 2026-12-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_incidents"
down_revision: str | Sequence[str] | None = "0002_monitor_checks"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "incidents",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "monitor_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("monitors.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(24), nullable=False, server_default="open"),
        sa.Column("severity", sa.String(16), nullable=False, server_default="major"),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("failure_summary", sa.Text(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "acknowledged_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("downtime_seconds", sa.Integer(), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("FALSE")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('open', 'acknowledged', 'resolved')", name="ck_incidents_status"
        ),
        sa.CheckConstraint(
            "severity IN ('minor', 'major', 'critical')", name="ck_incidents_severity"
        ),
    )
    op.create_index(
        "uq_incidents_one_open_per_monitor",
        "incidents",
        ["monitor_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('open', 'acknowledged')"),
        sqlite_where=sa.text("status IN ('open', 'acknowledged')"),
    )
    op.create_index("idx_incidents_monitor_started", "incidents", ["monitor_id", "started_at"])
    op.create_index("idx_incidents_status_started", "incidents", ["status", "started_at"])

    op.create_table(
        "incident_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "incident_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("incidents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(32), nullable=False),
        sa.Column(
            "actor_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "metadata",
            postgresql.JSONB().with_variant(sa.JSON(), "sqlite"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "event_type IN ('detected', 'confirmed', 'acknowledged', 'note_added', "
            "'flapping_detected', 'recovered', 'resolved')",
            name="ck_incident_events_type",
        ),
    )
    op.create_index(
        "idx_incident_events_timeline", "incident_events", ["incident_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_index("idx_incident_events_timeline", table_name="incident_events")
    op.drop_table("incident_events")
    op.drop_index("idx_incidents_status_started", table_name="incidents")
    op.drop_index("idx_incidents_monitor_started", table_name="incidents")
    op.drop_index("uq_incidents_one_open_per_monitor", table_name="incidents")
    op.drop_table("incidents")
