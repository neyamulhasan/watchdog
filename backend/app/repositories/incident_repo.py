"""Incident and IncidentEvent repository scoped by monitor ownership."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.incident import Incident
from app.models.incident_event import IncidentEvent
from app.models.monitor import Monitor


def encode_incident_cursor(started_at: datetime, incident_id: UUID) -> str:
    """Encode `(started_at, id)` cursor string."""
    return f"{started_at.isoformat()}|{incident_id}"


def decode_incident_cursor(cursor: str) -> tuple[datetime, UUID]:
    """Decode `(started_at, id)` cursor string."""
    ts_str, id_str = cursor.split("|", 1)
    return datetime.fromisoformat(ts_str), UUID(id_str)


class IncidentRepository:
    """Data access helpers for incidents and their timeline events."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_active_for_monitor(self, monitor_id: UUID) -> Incident | None:
        stmt = select(Incident).where(
            Incident.monitor_id == monitor_id,
            Incident.status.in_(["open", "acknowledged"]),
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def count_recent_resolved(self, monitor_id: UUID, since: datetime) -> int:
        stmt = select(func.count(Incident.id)).where(
            Incident.monitor_id == monitor_id,
            Incident.status == "resolved",
            Incident.resolved_at >= since,
        )
        return int((await self._session.execute(stmt)).scalar_one())

    async def create(self, incident: Incident) -> Incident:
        self._session.add(incident)
        await self._session.flush()
        return incident

    async def add_event(self, event: IncidentEvent) -> IncidentEvent:
        self._session.add(event)
        await self._session.flush()
        return event

    async def list_for_user(
        self,
        user_id: UUID,
        *,
        status: str | None = None,
        severity: str | None = None,
        monitor_id: UUID | None = None,
        is_simulated: bool | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[tuple[Incident, str]], str | None, bool]:
        stmt = (
            select(Incident, Monitor.name)
            .join(Monitor, Incident.monitor_id == Monitor.id)
            .where(Monitor.user_id == user_id)
        )
        if status is not None:
            stmt = stmt.where(Incident.status == status)
        if severity is not None:
            stmt = stmt.where(Incident.severity == severity)
        if monitor_id is not None:
            stmt = stmt.where(Incident.monitor_id == monitor_id)
        if is_simulated is not None:
            stmt = stmt.where(Incident.is_simulated == is_simulated)
        if cursor:
            cursor_ts, cursor_id = decode_incident_cursor(cursor)
            stmt = stmt.where(
                or_(
                    Incident.started_at < cursor_ts,
                    and_(Incident.started_at == cursor_ts, Incident.id < cursor_id),
                )
            )

        stmt = stmt.order_by(Incident.started_at.desc(), Incident.id.desc()).limit(limit + 1)
        rows = list((await self._session.execute(stmt)).all())
        has_more = len(rows) > limit
        trimmed = [(row[0], str(row[1])) for row in rows[:limit]]
        next_cursor = (
            encode_incident_cursor(trimmed[-1][0].started_at, trimmed[-1][0].id)
            if has_more and trimmed
            else None
        )
        return trimmed, next_cursor, has_more

    async def get_for_user(self, incident_id: UUID, user_id: UUID) -> tuple[Incident, str] | None:
        stmt = (
            select(Incident, Monitor.name)
            .join(Monitor, Incident.monitor_id == Monitor.id)
            .where(Incident.id == incident_id, Monitor.user_id == user_id)
        )
        row = (await self._session.execute(stmt)).one_or_none()
        if row is None:
            return None
        return row[0], str(row[1])

    async def list_events(self, incident_id: UUID) -> list[IncidentEvent]:
        stmt = (
            select(IncidentEvent)
            .where(IncidentEvent.incident_id == incident_id)
            .order_by(IncidentEvent.created_at.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())
