"""IncidentEvent ORM model."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONBType, UUIDPrimaryKeyMixin, utc_now


class IncidentEvent(UUIDPrimaryKeyMixin, Base):
    """Immutable timeline entry recording incident transitions and operator notes."""

    __tablename__ = "incident_events"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('detected', 'confirmed', 'acknowledged', 'note_added', "
            "'flapping_detected', 'recovered', 'resolved')",
            name="ck_incident_events_type",
        ),
        Index("idx_incident_events_timeline", "incident_id", "created_at"),
    )

    incident_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="CASCADE"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    extra_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        "metadata", JSONBType, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
