"""Incident lifecycle, flapping detection, acknowledgement, and resolution service."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models.incident import Incident
from app.models.incident_event import IncidentEvent
from app.models.monitor import Monitor
from app.models.monitor_check import MonitorCheck
from app.models.user import User
from app.repositories.audit_repo import AuditRepository
from app.repositories.incident_repo import IncidentRepository
from app.schemas.incident import (
    IncidentDetailResponse,
    IncidentEventResponse,
    IncidentResponse,
)

FLAPPING_WINDOW_MINUTES = 15
FLAPPING_MIN_RESOLVED_INCIDENTS = 2


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt


def _determine_severity(check: MonitorCheck, *, is_flapping: bool) -> str:
    if is_flapping or check.error_category in {"ssrf_blocked", "tls_error", "timeout"}:
        return "critical"
    if check.http_status_code is not None and check.http_status_code >= 500:
        return "critical"
    return "major"


class IncidentService:
    """Manages automated incident transitions and operator workflows."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._incidents = IncidentRepository(session)
        self._audit = AuditRepository(session)

    def _to_response(self, incident: Incident, monitor_name: str) -> IncidentResponse:
        resp = IncidentResponse.model_validate(incident)
        resp.monitor_name = monitor_name
        return resp

    async def process_check_outcome(self, monitor: Monitor, check: MonitorCheck) -> Incident | None:
        """Open, update, or resolve incidents based on confirmed check thresholds."""
        active = await self._incidents.get_active_for_monitor(monitor.id)

        if check.status == "down":
            if monitor.consecutive_failures < monitor.failure_threshold:
                return active

            if active is not None:
                return active

            since = _as_utc(check.checked_at) - timedelta(minutes=FLAPPING_WINDOW_MINUTES)
            recent_resolved = await self._incidents.count_recent_resolved(monitor.id, since)
            is_flapping = recent_resolved >= FLAPPING_MIN_RESOLVED_INCIDENTS

            severity = _determine_severity(check, is_flapping=is_flapping)
            summary = check.error_message or (
                f"Check failed ({check.error_category or 'unexpected_status'})"
            )
            incident = Incident(
                monitor_id=monitor.id,
                status="open",
                severity=severity,
                title=f"{monitor.name} is down",
                failure_summary=summary,
                started_at=check.checked_at,
                is_simulated=monitor.is_simulated,
            )
            try:
                async with self._session.begin_nested():
                    await self._incidents.create(incident)
            except IntegrityError:
                # Concurrent worker already created the active incident for this monitor.
                return await self._incidents.get_active_for_monitor(monitor.id)

            await self._incidents.add_event(
                IncidentEvent(
                    incident_id=incident.id,
                    event_type="confirmed",
                    message=(
                        f"Failure confirmed after {monitor.consecutive_failures} consecutive "
                        f"failed checks: {summary}"
                    ),
                    extra_metadata={"http_status_code": check.http_status_code},
                )
            )
            if is_flapping:
                await self._incidents.add_event(
                    IncidentEvent(
                        incident_id=incident.id,
                        event_type="flapping_detected",
                        message=(
                            f"Detected {recent_resolved + 1} outages within "
                            f"{FLAPPING_WINDOW_MINUTES} minutes; escalated severity to critical."
                        ),
                    )
                )
            return incident

        if active is not None and monitor.consecutive_successes >= monitor.recovery_threshold:
            downtime = max(
                0,
                int((_as_utc(check.checked_at) - _as_utc(active.started_at)).total_seconds()),
            )
            active.status = "resolved"
            active.resolved_at = check.checked_at
            active.downtime_seconds = downtime
            await self._incidents.add_event(
                IncidentEvent(
                    incident_id=active.id,
                    event_type="resolved",
                    message=(
                        f"Monitor recovered after {monitor.consecutive_successes} passing "
                        f"checks (downtime: {downtime}s)."
                    ),
                )
            )
            return active

        return active

    async def list_incidents(
        self,
        user: User,
        *,
        status_filter: str | None = None,
        severity: str | None = None,
        monitor_id: UUID | None = None,
        is_simulated: bool | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[IncidentResponse], str | None, bool]:
        rows, next_cursor, has_more = await self._incidents.list_for_user(
            user.id,
            status=status_filter,
            severity=severity,
            monitor_id=monitor_id,
            is_simulated=is_simulated,
            cursor=cursor,
            limit=limit,
        )
        return (
            [self._to_response(inc, mon_name) for inc, mon_name in rows],
            next_cursor,
            has_more,
        )

    async def _require_owned_incident(self, incident_id: UUID, user: User) -> tuple[Incident, str]:
        row = await self._incidents.get_for_user(incident_id, user.id)
        if row is None:
            raise AppError(
                code="RESOURCE_NOT_FOUND",
                message="Incident not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return row

    async def get_incident_detail(self, user: User, incident_id: UUID) -> IncidentDetailResponse:
        incident, monitor_name = await self._require_owned_incident(incident_id, user)
        events = await self._incidents.list_events(incident.id)
        base = self._to_response(incident, monitor_name)
        return IncidentDetailResponse(
            **base.model_dump(),
            events=[IncidentEventResponse.model_validate(e) for e in events],
        )

    async def acknowledge_incident(
        self, user: User, incident_id: UUID, note: str | None = None
    ) -> IncidentDetailResponse:
        incident, _ = await self._require_owned_incident(incident_id, user)
        if incident.status == "resolved":
            raise AppError(
                code="INVALID_STATE_TRANSITION",
                message="Resolved incidents cannot be acknowledged.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if incident.status == "acknowledged":
            raise AppError(
                code="INVALID_STATE_TRANSITION",
                message="Incident is already acknowledged.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        now = datetime.now(UTC)
        incident.status = "acknowledged"
        incident.acknowledged_at = now
        incident.acknowledged_by = user.id
        await self._incidents.add_event(
            IncidentEvent(
                incident_id=incident.id,
                event_type="acknowledged",
                actor_user_id=user.id,
                message=note or f"Acknowledged by {user.full_name}.",
            )
        )
        await self._audit.log(
            action="incident.acknowledged",
            resource_type="incident",
            user_id=user.id,
            resource_id=str(incident.id),
        )
        return await self.get_incident_detail(user, incident_id)

    async def add_note(self, user: User, incident_id: UUID, message: str) -> IncidentEventResponse:
        incident, _ = await self._require_owned_incident(incident_id, user)
        event = await self._incidents.add_event(
            IncidentEvent(
                incident_id=incident.id,
                event_type="note_added",
                actor_user_id=user.id,
                message=message.strip(),
            )
        )
        return IncidentEventResponse.model_validate(event)

    async def resolve_incident(
        self, user: User, incident_id: UUID, note: str | None = None
    ) -> IncidentDetailResponse:
        incident, _ = await self._require_owned_incident(incident_id, user)
        if incident.status == "resolved":
            raise AppError(
                code="INVALID_STATE_TRANSITION",
                message="Incident is already resolved.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        now = datetime.now(UTC)
        downtime = max(0, int((now - _as_utc(incident.started_at)).total_seconds()))
        incident.status = "resolved"
        incident.resolved_at = now
        incident.downtime_seconds = downtime
        await self._incidents.add_event(
            IncidentEvent(
                incident_id=incident.id,
                event_type="resolved",
                actor_user_id=user.id,
                message=note or f"Manually resolved by {user.full_name}.",
            )
        )
        await self._audit.log(
            action="incident.resolved",
            resource_type="incident",
            user_id=user.id,
            resource_id=str(incident.id),
        )
        return await self.get_incident_detail(user, incident_id)
