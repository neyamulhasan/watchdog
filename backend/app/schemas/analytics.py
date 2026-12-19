"""Analytics response schemas."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel

AnalyticsWindow = Literal["24h", "7d", "30d", "90d"]


class OverviewTrendPoint(BaseModel):
    """Single time bucket for Command Center charts."""

    bucket: str
    avg_latency_ms: float | None
    uptime_pct: float | None
    checks: int


class OverviewAnalyticsResponse(BaseModel):
    """Command Center global analytics summary."""

    total_monitors: int
    operational: int
    degraded: int
    down: int
    paused: int
    unknown: int
    open_incidents: int
    overall_availability_24h: float | None
    avg_response_time_ms: float | None
    response_trend: list[OverviewTrendPoint]


class MonitorTrendPoint(BaseModel):
    """Bucketed latency and availability point for a single monitor."""

    bucket: str
    avg_latency_ms: float | None
    p95_latency_ms: float | None
    uptime_pct: float | None
    checks: int


class MonitorAnalyticsResponse(BaseModel):
    """Detailed uptime, latency percentile, and incident reliability metrics."""

    monitor_id: UUID
    monitor_name: str
    window: AnalyticsWindow
    uptime_24h: float | None
    uptime_7d: float | None
    uptime_30d: float | None
    uptime_90d: float | None
    avg_latency_ms: float | None
    p50_latency_ms: float | None
    p95_latency_ms: float | None
    p99_latency_ms: float | None
    incident_frequency: int
    mttd_seconds: float | None
    mttr_seconds: float | None
    total_downtime_seconds: int
    series: list[MonitorTrendPoint]
