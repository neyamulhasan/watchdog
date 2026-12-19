"""Alert rule and notification schemas."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

AlertRuleType = Literal["monitor_down", "monitor_recovered", "latency_threshold", "tls_expiring"]
AlertChannel = Literal["in_app", "email"]


class AlertRuleCreate(BaseModel):
    """Create an alert rule scoped to one monitor or all monitors."""

    model_config = ConfigDict(extra="forbid")

    monitor_id: UUID | None = None
    rule_type: AlertRuleType
    channel: AlertChannel = "in_app"
    target_config: dict[str, Any] = Field(default_factory=dict)
    threshold_value: int | None = Field(default=None, ge=1, le=30000)
    cooldown_minutes: int = Field(default=15, ge=0, le=10080)
    is_enabled: bool = True


class AlertRuleUpdate(BaseModel):
    """Update an existing alert rule."""

    model_config = ConfigDict(extra="forbid")

    threshold_value: int | None = Field(default=None, ge=1, le=30000)
    cooldown_minutes: int | None = Field(default=None, ge=0, le=10080)
    target_config: dict[str, Any] | None = None
    is_enabled: bool | None = None


class AlertRuleResponse(BaseModel):
    """Serialized alert rule."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    monitor_id: UUID | None
    rule_type: str
    channel: str
    target_config: dict[str, Any]
    threshold_value: int | None
    cooldown_minutes: int
    is_enabled: bool
    created_at: datetime
    updated_at: datetime


class NotificationResponse(BaseModel):
    """Serialized notification history record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    alert_rule_id: UUID | None
    monitor_id: UUID | None
    incident_id: UUID | None
    channel: str
    event_type: str
    title: str
    message: str
    delivery_status: str
    error_detail: str | None
    sent_at: datetime | None
    acknowledged_at: datetime | None
    created_at: datetime
