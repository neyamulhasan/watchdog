"""MonitorCheck telemetry ORM model."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, InetType, JSONBType, utc_now

BigIntPKType = BigInteger().with_variant(Integer(), "sqlite")


class MonitorCheck(Base):
    """Single HTTP/HTTPS monitoring probe execution result."""

    __tablename__ = "monitor_checks"
    __table_args__ = (
        CheckConstraint("status IN ('up', 'degraded', 'down')", name="ck_monitor_checks_status"),
        Index("idx_checks_monitor_time", "monitor_id", "checked_at"),
        Index("idx_checks_simulated_time", "is_simulated", "checked_at"),
    )

    id: Mapped[int] = mapped_column(BigIntPKType, primary_key=True, autoincrement=True)
    monitor_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("monitors.id", ondelete="CASCADE"),
        nullable=False,
    )
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    http_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dns_time_ms: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    connect_time_ms: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    tls_time_ms: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    ttfb_ms: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    total_time_ms: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    response_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    resolved_ip: Mapped[str | None] = mapped_column(InetType, nullable=True)
    redirect_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    redirect_chain: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONBType, nullable=True)
    tls_valid: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    tls_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    tls_issuer: Mapped[str | None] = mapped_column(String(255), nullable=True)
    dns_records: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    error_category: Mapped[str | None] = mapped_column(String(50), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    worker_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
