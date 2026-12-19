"""Monitor check response schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class MonitorCheckResponse(BaseModel):
    """Serialized monitoring check telemetry record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    monitor_id: UUID
    checked_at: datetime
    scheduled_at: datetime
    status: str
    http_status_code: int | None
    dns_time_ms: float | None
    connect_time_ms: float | None
    tls_time_ms: float | None
    ttfb_ms: float | None
    total_time_ms: float
    response_size_bytes: int | None
    resolved_ip: str | None
    redirect_count: int
    redirect_chain: list[dict[str, Any]] | None
    tls_valid: bool | None
    tls_expires_at: datetime | None
    tls_issuer: str | None
    dns_records: dict[str, Any] | None
    error_category: str | None
    error_message: str | None
    is_simulated: bool
    worker_id: str | None


class TriggerCheckResponse(BaseModel):
    """Response returned by on-demand monitor trigger."""

    mode: str
    check: MonitorCheckResponse | None = None
    task_id: str | None = None
