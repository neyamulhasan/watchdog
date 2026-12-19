"""Public Status Page schemas."""

import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class MaintenanceAnnouncement(BaseModel):
    """Maintenance window notice displayed on a public status page."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=2, max_length=150)
    message: str = Field(min_length=2, max_length=1000)
    status: Literal["scheduled", "in_progress", "completed"] = "scheduled"
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None


class StatusPageMonitorInput(BaseModel):
    """Monitor mapping entry for status page creation/update."""

    model_config = ConfigDict(extra="forbid")

    monitor_id: UUID
    group_name: str = Field(default="Services", min_length=1, max_length=80)
    display_name: str | None = Field(default=None, max_length=120)
    display_order: int = Field(default=0, ge=0, le=1000)


class StatusPageCreate(BaseModel):
    """Create a status page."""

    model_config = ConfigDict(extra="forbid")

    slug: str = Field(min_length=2, max_length=100)
    title: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    is_public: bool = False
    monitors: list[StatusPageMonitorInput] = Field(default_factory=list, max_length=50)
    maintenance_announcements: list[MaintenanceAnnouncement] = Field(
        default_factory=list, max_length=20
    )

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, value: str) -> str:
        clean = value.strip().lower()
        if not SLUG_PATTERN.match(clean):
            raise ValueError("Slug must contain lowercase letters, digits, and hyphens only.")
        return clean


class StatusPageUpdate(BaseModel):
    """Update status page metadata, monitors, or maintenance banners."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    is_public: bool | None = None
    monitors: list[StatusPageMonitorInput] | None = Field(default=None, max_length=50)
    maintenance_announcements: list[MaintenanceAnnouncement] | None = Field(
        default=None, max_length=20
    )


class StatusPageMonitorItem(BaseModel):
    """Serialized monitor entry attached to a status page."""

    monitor_id: UUID
    group_name: str
    display_name: str | None
    display_order: int


class StatusPageResponse(BaseModel):
    """Owner view of a configured status page."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    slug: str
    title: str
    description: str | None
    is_public: bool
    maintenance_announcements: list[MaintenanceAnnouncement] = Field(default_factory=list)
    monitors: list[StatusPageMonitorItem] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class PublicServiceEntry(BaseModel):
    """Sanitized public service status (never exposes raw URLs or headers)."""

    name: str
    group_name: str
    status: str
    uptime_30d: float | None
    recent_statuses: list[str] = Field(default_factory=list)


class PublicIncidentEntry(BaseModel):
    """Sanitized public incident summary."""

    title: str
    status: str
    severity: str
    started_at: datetime
    resolved_at: datetime | None
    downtime_seconds: int | None


class PublicStatusPageResponse(BaseModel):
    """Unauthenticated public status page payload."""

    slug: str
    title: str
    description: str | None
    overall_status: str
    maintenance_announcements: list[MaintenanceAnnouncement] = Field(default_factory=list)
    services: list[PublicServiceEntry] = Field(default_factory=list)
    recent_incidents: list[PublicIncidentEntry] = Field(default_factory=list)
