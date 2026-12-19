"""Analytics calculations based strictly on recorded checks and incidents."""

import math
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models.incident import Incident
from app.models.monitor import Monitor
from app.models.monitor_check import MonitorCheck
from app.models.user import User
from app.repositories.monitor_repo import MonitorRepository
from app.schemas.analytics import (
    AnalyticsWindow,
    MonitorAnalyticsResponse,
    MonitorTrendPoint,
    OverviewAnalyticsResponse,
    OverviewTrendPoint,
)

WINDOW_DELTAS: dict[AnalyticsWindow, timedelta] = {
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
    "90d": timedelta(days=90),
}


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt


def _percentile(sorted_values: list[float], pct: float) -> float | None:
    if not sorted_values:
        return None
    if len(sorted_values) == 1:
        return round(sorted_values[0], 2)
    rank = (pct / 100.0) * (len(sorted_values) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return round(sorted_values[low], 2)
    frac = rank - low
    val = sorted_values[low] + (sorted_values[high] - sorted_values[low]) * frac
    return round(val, 2)


def _uptime_pct(checks: list[MonitorCheck]) -> float | None:
    if not checks:
        return None
    passing = sum(1 for c in checks if c.status in {"up", "degraded"})
    return round((passing / len(checks)) * 100.0, 2)


def _bucket_label(dt: datetime, window: AnalyticsWindow) -> str:
    utc_dt = _as_utc(dt)
    if window == "24h":
        return utc_dt.strftime("%Y-%m-%d %H:00")
    return utc_dt.strftime("%Y-%m-%d")


class AnalyticsService:
    """Computes uptime, latency percentiles, MTTD, MTTR, and trends from real telemetry."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._monitors = MonitorRepository(session)

    async def get_overview(
        self, user: User, *, include_simulated: bool = False
    ) -> OverviewAnalyticsResponse:
        monitors, _ = await self._monitors.list_for_user(
            user.id,
            is_simulated=None if include_simulated else False,
            limit=100,
        )
        counts = {"operational": 0, "degraded": 0, "down": 0, "paused": 0, "unknown": 0}
        for m in monitors:
            if m.current_status in counts:
                counts[m.current_status] += 1

        now = datetime.now(UTC)
        since_24h = now - timedelta(hours=24)

        inc_stmt = (
            select(Incident)
            .join(Monitor, Incident.monitor_id == Monitor.id)
            .where(
                Monitor.user_id == user.id,
                Incident.status.in_(["open", "acknowledged"]),
            )
        )
        if not include_simulated:
            inc_stmt = inc_stmt.where(Incident.is_simulated.is_(False))
        open_incidents = len((await self._session.execute(inc_stmt)).scalars().all())

        checks_stmt = (
            select(MonitorCheck)
            .join(Monitor, MonitorCheck.monitor_id == Monitor.id)
            .where(Monitor.user_id == user.id, MonitorCheck.checked_at >= since_24h)
            .order_by(MonitorCheck.checked_at.asc())
        )
        if not include_simulated:
            checks_stmt = checks_stmt.where(MonitorCheck.is_simulated.is_(False))
        checks = list((await self._session.execute(checks_stmt)).scalars().all())

        avg_ms = (
            round(sum(float(c.total_time_ms) for c in checks) / len(checks), 2) if checks else None
        )

        buckets: dict[str, list[MonitorCheck]] = defaultdict(list)
        for c in checks:
            buckets[_bucket_label(c.checked_at, "24h")].append(c)

        trend = [
            OverviewTrendPoint(
                bucket=b_name,
                avg_latency_ms=round(
                    sum(float(c.total_time_ms) for c in b_checks) / len(b_checks), 2
                ),
                uptime_pct=_uptime_pct(b_checks),
                checks=len(b_checks),
            )
            for b_name, b_checks in sorted(buckets.items())
        ]

        return OverviewAnalyticsResponse(
            total_monitors=len(monitors),
            operational=counts["operational"],
            degraded=counts["degraded"],
            down=counts["down"],
            paused=counts["paused"],
            unknown=counts["unknown"],
            open_incidents=open_incidents,
            overall_availability_24h=_uptime_pct(checks),
            avg_response_time_ms=avg_ms,
            response_trend=trend,
        )

    async def get_monitor_analytics(
        self,
        user: User,
        monitor_id: UUID,
        *,
        window: AnalyticsWindow = "24h",
        include_simulated: bool = False,
    ) -> MonitorAnalyticsResponse:
        monitor = await self._monitors.get_for_user(monitor_id, user.id)
        if monitor is None:
            raise AppError(
                code="RESOURCE_NOT_FOUND",
                message="Monitor not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        now = datetime.now(UTC)
        since_90d = now - timedelta(days=90)
        checks_stmt = (
            select(MonitorCheck)
            .where(MonitorCheck.monitor_id == monitor.id, MonitorCheck.checked_at >= since_90d)
            .order_by(MonitorCheck.checked_at.asc())
        )
        if not include_simulated and not monitor.is_simulated:
            checks_stmt = checks_stmt.where(MonitorCheck.is_simulated.is_(False))

        all_checks = list((await self._session.execute(checks_stmt)).scalars().all())
        window_start = now - WINDOW_DELTAS[window]
        window_checks = [c for c in all_checks if _as_utc(c.checked_at) >= window_start]

        def checks_since(delta: timedelta) -> list[MonitorCheck]:
            cutoff = now - delta
            return [c for c in all_checks if _as_utc(c.checked_at) >= cutoff]

        latencies = sorted(float(c.total_time_ms) for c in window_checks)
        avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else None

        inc_stmt = select(Incident).where(
            Incident.monitor_id == monitor.id,
            Incident.started_at >= window_start,
        )
        incidents = list((await self._session.execute(inc_stmt)).scalars().all())

        ack_deltas = [
            max(0.0, (_as_utc(inc.acknowledged_at) - _as_utc(inc.started_at)).total_seconds())
            for inc in incidents
            if inc.acknowledged_at is not None
        ]
        mttd = round(sum(ack_deltas) / len(ack_deltas), 2) if ack_deltas else None

        resolved_downtimes = [
            inc.downtime_seconds for inc in incidents if inc.downtime_seconds is not None
        ]
        mttr = (
            round(sum(resolved_downtimes) / len(resolved_downtimes), 2)
            if resolved_downtimes
            else None
        )
        total_downtime = sum(resolved_downtimes)

        buckets: dict[str, list[MonitorCheck]] = defaultdict(list)
        for c in window_checks:
            buckets[_bucket_label(c.checked_at, window)].append(c)

        series = []
        for b_name, b_checks in sorted(buckets.items()):
            b_lat = sorted(float(c.total_time_ms) for c in b_checks)
            series.append(
                MonitorTrendPoint(
                    bucket=b_name,
                    avg_latency_ms=round(sum(b_lat) / len(b_lat), 2),
                    p95_latency_ms=_percentile(b_lat, 95.0),
                    uptime_pct=_uptime_pct(b_checks),
                    checks=len(b_checks),
                )
            )

        return MonitorAnalyticsResponse(
            monitor_id=monitor.id,
            monitor_name=monitor.name,
            window=window,
            uptime_24h=_uptime_pct(checks_since(timedelta(hours=24))),
            uptime_7d=_uptime_pct(checks_since(timedelta(days=7))),
            uptime_30d=_uptime_pct(checks_since(timedelta(days=30))),
            uptime_90d=_uptime_pct(all_checks),
            avg_latency_ms=avg_latency,
            p50_latency_ms=_percentile(latencies, 50.0),
            p95_latency_ms=_percentile(latencies, 95.0),
            p99_latency_ms=_percentile(latencies, 99.0),
            incident_frequency=len(incidents),
            mttd_seconds=mttd,
            mttr_seconds=mttr,
            total_downtime_seconds=total_downtime,
            series=series,
        )
