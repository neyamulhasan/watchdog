"""Deterministic Network Intelligence diagnostics and on-demand inspection."""

from datetime import UTC, datetime
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.models.monitor import Monitor
from app.models.monitor_check import MonitorCheck
from app.models.user import User
from app.repositories.check_repo import CheckRepository
from app.repositories.monitor_repo import MonitorRepository
from app.schemas.network_intel import (
    ConnectionTiming,
    DiagnosticFinding,
    NetworkIntelligenceResponse,
)
from app.security.ssrf import resolve_dns_records
from app.services.probe_service import ProbeService


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt


def build_deterministic_findings(
    monitor: Monitor,
    check: MonitorCheck | None,
    *,
    now: datetime | None = None,
) -> tuple[int | None, list[DiagnosticFinding]]:
    """Run deterministic diagnostic rules over the latest check telemetry."""
    ref_now = now or datetime.now(UTC)
    findings: list[DiagnosticFinding] = []
    days_remaining: int | None = None

    if not monitor.url.lower().startswith("https://"):
        findings.append(
            DiagnosticFinding(
                code="HTTP_NOT_ENCRYPTED",
                severity="warning",
                title="Plaintext HTTP endpoint",
                detail="Monitor targets unencrypted http:// instead of https://.",
            )
        )

    if check is None:
        findings.append(
            DiagnosticFinding(
                code="NO_CHECKS_YET",
                severity="info",
                title="No probe telemetry yet",
                detail="Run an inspection or check to populate DNS, TLS, and timing diagnostics.",
            )
        )
        return days_remaining, findings

    if check.error_category is not None:
        findings.append(
            DiagnosticFinding(
                code="PROBE_FAILURE",
                severity="critical",
                title=f"Probe failed ({check.error_category})",
                detail=check.error_message or "The latest check did not pass validation.",
            )
        )

    if check.tls_valid is False:
        findings.append(
            DiagnosticFinding(
                code="TLS_INVALID",
                severity="critical",
                title="TLS handshake or certificate validation failed",
                detail=check.error_message or "Certificate validation did not succeed.",
            )
        )

    if check.tls_expires_at is not None:
        delta_days = int((_as_utc(check.tls_expires_at) - ref_now).total_seconds() // 86400)
        days_remaining = delta_days
        if delta_days < 0:
            findings.append(
                DiagnosticFinding(
                    code="TLS_EXPIRED",
                    severity="critical",
                    title="TLS certificate expired",
                    detail=f"Certificate expired {abs(delta_days)} day(s) ago.",
                )
            )
        elif delta_days <= 3:
            findings.append(
                DiagnosticFinding(
                    code="TLS_EXPIRING_CRITICAL",
                    severity="critical",
                    title="TLS certificate expiring critically soon",
                    detail=f"Certificate expires in {delta_days} day(s).",
                )
            )
        elif delta_days <= 14:
            findings.append(
                DiagnosticFinding(
                    code="TLS_EXPIRING_SOON",
                    severity="warning",
                    title="TLS certificate renewal recommended",
                    detail=f"Certificate expires in {delta_days} day(s).",
                )
            )

    if (check.redirect_count or 0) >= 3:
        findings.append(
            DiagnosticFinding(
                code="HIGH_REDIRECT_COUNT",
                severity="warning",
                title="Long redirect chain",
                detail=f"Endpoint required {check.redirect_count} redirect hops.",
            )
        )

    if check.dns_time_ms is not None and float(check.dns_time_ms) > 200.0:
        findings.append(
            DiagnosticFinding(
                code="SLOW_DNS_RESOLUTION",
                severity="warning",
                title="Slow DNS resolution",
                detail=f"DNS resolution took {float(check.dns_time_ms):.1f} ms (> 200 ms).",
            )
        )

    if check.tls_time_ms is not None and float(check.tls_time_ms) > 400.0:
        findings.append(
            DiagnosticFinding(
                code="SLOW_TLS_HANDSHAKE",
                severity="warning",
                title="Slow TLS handshake",
                detail=f"TLS negotiation took {float(check.tls_time_ms):.1f} ms (> 400 ms).",
            )
        )

    if check.ttfb_ms is not None and float(check.ttfb_ms) > 800.0:
        findings.append(
            DiagnosticFinding(
                code="HIGH_TTFB",
                severity="warning",
                title="Elevated Time to First Byte",
                detail=f"Server TTFB reached {float(check.ttfb_ms):.1f} ms (> 800 ms).",
            )
        )

    if not any(f.severity in {"warning", "critical"} for f in findings):
        findings.append(
            DiagnosticFinding(
                code="HEALTHY_CONNECTION",
                severity="info",
                title="Healthy network & TLS profile",
                detail="DNS, TCP, TLS, and HTTP response metrics are within healthy thresholds.",
            )
        )

    return days_remaining, findings


class NetworkIntelService:
    """Provides DNS, TLS, redirect, timing waterfall, and deterministic diagnostics."""

    def __init__(self, session: AsyncSession, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._monitors = MonitorRepository(session)
        self._checks = CheckRepository(session)

    async def _require_monitor(self, user: User, monitor_id: UUID) -> Monitor:
        monitor = await self._monitors.get_for_user(monitor_id, user.id)
        if monitor is None:
            raise AppError(
                code="RESOURCE_NOT_FOUND",
                message="Monitor not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return monitor

    def _serialize(
        self, monitor: Monitor, check: MonitorCheck | None
    ) -> NetworkIntelligenceResponse:
        days_remaining, findings = build_deterministic_findings(monitor, check)
        if check is None:
            return NetworkIntelligenceResponse(
                monitor_id=monitor.id,
                monitor_name=monitor.name,
                url=monitor.url,
                findings=findings,
            )
        return NetworkIntelligenceResponse(
            monitor_id=monitor.id,
            monitor_name=monitor.name,
            url=monitor.url,
            checked_at=check.checked_at,
            http_status_code=check.http_status_code,
            resolved_ip=check.resolved_ip,
            dns_records=check.dns_records,
            tls_valid=check.tls_valid,
            tls_issuer=check.tls_issuer,
            tls_expires_at=check.tls_expires_at,
            tls_days_remaining=days_remaining,
            redirect_count=check.redirect_count,
            redirect_chain=check.redirect_chain or [],
            timing=ConnectionTiming(
                dns_time_ms=float(check.dns_time_ms) if check.dns_time_ms is not None else None,
                connect_time_ms=(
                    float(check.connect_time_ms) if check.connect_time_ms is not None else None
                ),
                tls_time_ms=float(check.tls_time_ms) if check.tls_time_ms is not None else None,
                ttfb_ms=float(check.ttfb_ms) if check.ttfb_ms is not None else None,
                total_time_ms=float(check.total_time_ms),
            ),
            findings=findings,
        )

    async def get_intelligence(self, user: User, monitor_id: UUID) -> NetworkIntelligenceResponse:
        monitor = await self._require_monitor(user, monitor_id)
        rows, _, _ = await self._checks.list_for_user(user.id, monitor_id=monitor.id, limit=1)
        latest = rows[0] if rows else None
        return self._serialize(monitor, latest)

    async def inspect_now(self, user: User, monitor_id: UUID) -> NetworkIntelligenceResponse:
        monitor = await self._require_monitor(user, monitor_id)
        check = await ProbeService(self._session, self._settings).execute_probe(
            monitor, worker_id="network-intel"
        )
        if not monitor.is_simulated and (check.dns_records is None or "a" not in check.dns_records):
            host = (urlsplit(monitor.url).hostname or "").strip()
            if host:
                try:
                    dns_map = resolve_dns_records(host)
                    if any(dns_map.values()):
                        check.dns_records = dns_map
                except Exception:
                    pass
        return self._serialize(monitor, check)
