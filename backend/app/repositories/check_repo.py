"""MonitorCheck repository with cursor pagination scoped by monitor ownership."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.monitor import Monitor
from app.models.monitor_check import MonitorCheck


def encode_check_cursor(checked_at: datetime, check_id: int) -> str:
    """Encode `(checked_at, id)` cursor string."""
    return f"{checked_at.isoformat()}|{check_id}"


def decode_check_cursor(cursor: str) -> tuple[datetime, int]:
    """Decode `(checked_at, id)` cursor string."""
    ts_str, id_str = cursor.split("|", 1)
    return datetime.fromisoformat(ts_str), int(id_str)


class CheckRepository:
    """Data access helpers for monitor check history."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, check: MonitorCheck) -> MonitorCheck:
        self._session.add(check)
        await self._session.flush()
        return check

    async def list_for_user(
        self,
        user_id: UUID,
        *,
        monitor_id: UUID | None = None,
        status: str | None = None,
        is_simulated: bool | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[MonitorCheck], str | None, bool]:
        stmt = (
            select(MonitorCheck)
            .join(Monitor, MonitorCheck.monitor_id == Monitor.id)
            .where(Monitor.user_id == user_id)
        )
        if monitor_id is not None:
            stmt = stmt.where(MonitorCheck.monitor_id == monitor_id)
        if status is not None:
            stmt = stmt.where(MonitorCheck.status == status)
        if is_simulated is not None:
            stmt = stmt.where(MonitorCheck.is_simulated == is_simulated)
        if cursor:
            cursor_ts, cursor_id = decode_check_cursor(cursor)
            stmt = stmt.where(
                or_(
                    MonitorCheck.checked_at < cursor_ts,
                    and_(MonitorCheck.checked_at == cursor_ts, MonitorCheck.id < cursor_id),
                )
            )

        stmt = stmt.order_by(MonitorCheck.checked_at.desc(), MonitorCheck.id.desc()).limit(
            limit + 1
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        has_more = len(rows) > limit
        items = rows[:limit]
        next_cursor = (
            encode_check_cursor(items[-1].checked_at, items[-1].id) if has_more and items else None
        )
        return items, next_cursor, has_more

    async def get_for_user(self, check_id: int, user_id: UUID) -> MonitorCheck | None:
        stmt = (
            select(MonitorCheck)
            .join(Monitor, MonitorCheck.monitor_id == Monitor.id)
            .where(MonitorCheck.id == check_id, Monitor.user_id == user_id)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()
