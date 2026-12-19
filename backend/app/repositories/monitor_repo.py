"""Monitor repository queries with strict tenant scoping."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.monitor import Monitor


class MonitorRepository:
    """Data access helpers for monitors scoped to owning user."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for_user(
        self,
        user_id: UUID,
        *,
        status: str | None = None,
        is_active: bool | None = None,
        is_simulated: bool | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Monitor], int]:
        filters = [Monitor.user_id == user_id]
        if status is not None:
            filters.append(Monitor.current_status == status)
        if is_active is not None:
            filters.append(Monitor.is_active == is_active)
        if is_simulated is not None:
            filters.append(Monitor.is_simulated == is_simulated)
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(Monitor.name.ilike(pattern) | Monitor.url.ilike(pattern))

        count_stmt = select(func.count(Monitor.id)).where(*filters)
        total = int((await self._session.execute(count_stmt)).scalar_one())

        stmt = (
            select(Monitor)
            .where(*filters)
            .order_by(Monitor.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        return rows, total

    async def count_for_user(self, user_id: UUID) -> int:
        stmt = select(func.count(Monitor.id)).where(Monitor.user_id == user_id)
        return int((await self._session.execute(stmt)).scalar_one())

    async def get_for_user(self, monitor_id: UUID, user_id: UUID) -> Monitor | None:
        stmt = select(Monitor).where(Monitor.id == monitor_id, Monitor.user_id == user_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(self, monitor: Monitor) -> Monitor:
        self._session.add(monitor)
        await self._session.flush()
        return monitor

    async def delete(self, monitor: Monitor) -> None:
        await self._session.delete(monitor)
        await self._session.flush()
