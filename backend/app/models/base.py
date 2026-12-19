"""Shared SQLAlchemy base class and PostgreSQL/SQLite compatible column types."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import JSON, DateTime, Integer, String, Text, Uuid
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    """Return timezone-aware current UTC datetime."""
    return datetime.now(UTC)


JSONBType = postgresql.JSONB().with_variant(JSON(), "sqlite")
IntArrayType = postgresql.ARRAY(Integer).with_variant(JSON(), "sqlite")
StrArrayType = postgresql.ARRAY(Text).with_variant(JSON(), "sqlite")
InetType = postgresql.INET().with_variant(String(45), "sqlite")


class Base(DeclarativeBase):
    """Declarative base for all WatchDog ORM models."""


class UUIDPrimaryKeyMixin:
    """UUID primary key column."""

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)


class TimestampMixin:
    """UTC created_at and updated_at timestamp columns."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )
