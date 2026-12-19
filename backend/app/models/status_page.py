"""StatusPage and StatusPageMonitor ORM models."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONBType, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class StatusPage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Publishable status page definition with maintenance announcements."""

    __tablename__ = "status_pages"

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    slug: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    custom_domain: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True)
    maintenance_announcements: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONBType, nullable=False, default=list
    )


class StatusPageMonitor(UUIDPrimaryKeyMixin, Base):
    """Maps monitors into ordered service groups on a status page."""

    __tablename__ = "status_page_monitors"
    __table_args__ = (
        UniqueConstraint("status_page_id", "monitor_id", name="uq_status_page_monitor"),
    )

    status_page_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("status_pages.id", ondelete="CASCADE"),
        nullable=False,
    )
    monitor_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("monitors.id", ondelete="CASCADE"),
        nullable=False,
    )
    group_name: Mapped[str] = mapped_column(String(80), nullable=False, default="Services")
    display_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
