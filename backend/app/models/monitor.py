"""Monitor ORM model."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import (
    Base,
    IntArrayType,
    JSONBType,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    utc_now,
)


class Monitor(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """HTTP/HTTPS website or API endpoint monitor configuration and current state."""

    __tablename__ = "monitors"
    __table_args__ = (
        CheckConstraint(
            "http_method IN ('GET', 'HEAD', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS')",
            name="ck_monitors_http_method",
        ),
        CheckConstraint(
            "interval_seconds BETWEEN 30 AND 86400",
            name="ck_monitors_interval_seconds",
        ),
        CheckConstraint(
            "timeout_ms BETWEEN 1000 AND 30000",
            name="ck_monitors_timeout_ms",
        ),
        CheckConstraint(
            "max_redirects BETWEEN 0 AND 10",
            name="ck_monitors_max_redirects",
        ),
        CheckConstraint(
            "failure_threshold BETWEEN 1 AND 20",
            name="ck_monitors_failure_threshold",
        ),
        CheckConstraint(
            "recovery_threshold BETWEEN 1 AND 20",
            name="ck_monitors_recovery_threshold",
        ),
        CheckConstraint(
            "current_status IN ('operational', 'degraded', 'down', 'paused', 'unknown')",
            name="ck_monitors_current_status",
        ),
        Index(
            "idx_monitors_due",
            "next_check_at",
            postgresql_where=text("is_active = TRUE"),
        ),
        Index("idx_monitors_user_status", "user_id", "current_status", "is_simulated"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    http_method: Mapped[str] = mapped_column(String(10), nullable=False, default="GET")
    interval_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    timeout_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=10000)
    expected_status_codes: Mapped[list[int]] = mapped_column(
        IntArrayType, nullable=False, default=lambda: [200]
    )
    request_headers_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    request_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    keyword_match: Mapped[str | None] = mapped_column(String(255), nullable=True)
    keyword_match_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    json_assertions: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONBType, nullable=True)
    follow_redirects: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    max_redirects: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    verify_tls: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    failure_threshold: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    recovery_threshold: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    degraded_latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    simulation_scenario: Mapped[str | None] = mapped_column(String(64), nullable=True)
    current_status: Mapped[str] = mapped_column(String(20), nullable=False, default="unknown")
    consecutive_failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    consecutive_successes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    next_check_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
