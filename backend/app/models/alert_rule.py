"""AlertRule ORM model."""

from typing import Any
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONBType, TimestampMixin, UUIDPrimaryKeyMixin


class AlertRule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """User-configured alerting condition and notification channel."""

    __tablename__ = "alert_rules"
    __table_args__ = (
        CheckConstraint(
            "rule_type IN ('monitor_down', 'monitor_recovered', "
            "'latency_threshold', 'tls_expiring')",
            name="ck_alert_rules_type",
        ),
        CheckConstraint(
            "channel IN ('in_app', 'email', 'slack', 'discord', 'telegram')",
            name="ck_alert_rules_channel",
        ),
        CheckConstraint("cooldown_minutes >= 0", name="ck_alert_rules_cooldown"),
        Index(
            "idx_alert_rules_lookup",
            "user_id",
            "monitor_id",
            "rule_type",
            postgresql_where=text("is_enabled = TRUE"),
            sqlite_where=text("is_enabled = TRUE"),
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    monitor_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("monitors.id", ondelete="CASCADE"),
        nullable=True,
    )
    rule_type: Mapped[str] = mapped_column(String(32), nullable=False)
    channel: Mapped[str] = mapped_column(String(24), nullable=False, default="in_app")
    target_config: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    threshold_value: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cooldown_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
