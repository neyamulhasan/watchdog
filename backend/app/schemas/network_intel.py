"""Network Intelligence diagnostic schemas."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel

DiagnosticSeverity = Literal["info", "warning", "critical"]


class DiagnosticFinding(BaseModel):
    """Single deterministic network, DNS, TLS, or HTTP diagnostic finding."""

    code: str
    severity: DiagnosticSeverity
    title: str
    detail: str


class ConnectionTiming(BaseModel):
    """Granular connection timing breakdown in milliseconds."""

    dns_time_ms: float | None = None
    connect_time_ms: float | None = None
    tls_time_ms: float | None = None
    ttfb_ms: float | None = None
    total_time_ms: float | None = None


class NetworkIntelligenceResponse(BaseModel):
    """DNS, TLS, redirect chain, timing waterfall, and deterministic diagnostics."""

    monitor_id: UUID
    monitor_name: str
    url: str
    checked_at: datetime | None = None
    http_status_code: int | None = None
    resolved_ip: str | None = None
    dns_records: dict[str, Any] | None = None
    tls_valid: bool | None = None
    tls_issuer: str | None = None
    tls_expires_at: datetime | None = None
    tls_days_remaining: int | None = None
    redirect_count: int = 0
    redirect_chain: list[dict[str, Any]] = []
    timing: ConnectionTiming = ConnectionTiming()
    findings: list[DiagnosticFinding] = []
