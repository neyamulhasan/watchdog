"""Incident and timeline event schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class IncidentEventResponse(BaseModel):
    """Single timeline entry on an incident."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    event_type: str
    actor_user_id: UUID | None
    message: str
    extra_metadata: dict[str, Any] | None = None
    created_at: datetime


class IncidentResponse(BaseModel):
    """Incident summary payload."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    monitor_id: UUID
    monitor_name: str | None = None
    status: str
    severity: str
    title: str
    failure_summary: str
    started_at: datetime
    acknowledged_at: datetime | None
    acknowledged_by: UUID | None
    resolved_at: datetime | None
    downtime_seconds: int | None
    is_simulated: bool
    created_at: datetime
    updated_at: datetime


class IncidentDetailResponse(IncidentResponse):
    """Incident payload including chronological timeline events."""

    events: list[IncidentEventResponse] = Field(default_factory=list)


class IncidentActionRequest(BaseModel):
    """Optional note when acknowledging or manually resolving an incident."""

    model_config = ConfigDict(extra="forbid")

    note: str | None = Field(default=None, min_length=1, max_length=2000)


class IncidentNoteRequest(BaseModel):
    """Operator timeline note payload."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=2000)
