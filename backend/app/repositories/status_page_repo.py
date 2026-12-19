"""StatusPage and StatusPageMonitor repository."""

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.monitor import Monitor
from app.models.status_page import StatusPage, StatusPageMonitor


class StatusPageRepository:
    """Data access helpers for public status pages."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for_user(self, user_id: UUID) -> list[StatusPage]:
        stmt = (
            select(StatusPage)
            .where(StatusPage.user_id == user_id)
            .order_by(StatusPage.created_at.desc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_for_user(self, page_id: UUID, user_id: UUID) -> StatusPage | None:
        stmt = select(StatusPage).where(StatusPage.id == page_id, StatusPage.user_id == user_id)
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> StatusPage | None:
        stmt = select(StatusPage).where(StatusPage.slug == slug.strip().lower())
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def create(self, page: StatusPage) -> StatusPage:
        self._session.add(page)
        await self._session.flush()
        return page

    async def delete(self, page: StatusPage) -> None:
        await self._session.delete(page)
        await self._session.flush()

    async def list_page_monitors(self, page_id: UUID) -> list[tuple[StatusPageMonitor, Monitor]]:
        stmt = (
            select(StatusPageMonitor, Monitor)
            .join(Monitor, StatusPageMonitor.monitor_id == Monitor.id)
            .where(StatusPageMonitor.status_page_id == page_id)
            .order_by(StatusPageMonitor.display_order.asc(), StatusPageMonitor.created_at.asc())
        )
        return [(row[0], row[1]) for row in (await self._session.execute(stmt)).all()]

    async def replace_page_monitors(self, page_id: UUID, items: list[StatusPageMonitor]) -> None:
        await self._session.execute(
            delete(StatusPageMonitor).where(StatusPageMonitor.status_page_id == page_id)
        )
        for item in items:
            self._session.add(item)
        await self._session.flush()
