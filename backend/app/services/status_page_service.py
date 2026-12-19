"""Status page management and sanitized public view rendering."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models.incident import Incident
from app.models.monitor import Monitor
from app.models.monitor_check import MonitorCheck
from app.models.status_page import StatusPage, StatusPageMonitor
from app.models.user import User
from app.repositories.monitor_repo import MonitorRepository
from app.repositories.status_page_repo import StatusPageRepository
from app.schemas.status_page import (
    MaintenanceAnnouncement,
    PublicIncidentEntry,
    PublicServiceEntry,
    PublicStatusPageResponse,
    StatusPageCreate,
    StatusPageMonitorInput,
    StatusPageMonitorItem,
    StatusPageResponse,
    StatusPageUpdate,
)


class StatusPageService:
    """Manages status pages and computes sanitized public service/incident payloads."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._pages = StatusPageRepository(session)
        self._monitors = MonitorRepository(session)

    async def _validate_monitor_ownership(
        self, user: User, entries: list[StatusPageMonitorInput]
    ) -> list[StatusPageMonitor]:
        seen: set[UUID] = set()
        mappings: list[StatusPageMonitor] = []
        for idx, entry in enumerate(entries):
            if entry.monitor_id in seen:
                continue
            seen.add(entry.monitor_id)
            mon = await self._monitors.get_for_user(entry.monitor_id, user.id)
            if mon is None:
                raise AppError(
                    code="RESOURCE_NOT_FOUND",
                    message="Referenced monitor not found.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            mappings.append(
                StatusPageMonitor(
                    monitor_id=mon.id,
                    group_name=entry.group_name.strip(),
                    display_name=entry.display_name.strip() if entry.display_name else None,
                    display_order=entry.display_order or idx,
                )
            )
        return mappings

    async def _serialize(self, page: StatusPage) -> StatusPageResponse:
        rows = await self._pages.list_page_monitors(page.id)
        monitors = [
            StatusPageMonitorItem(
                monitor_id=spm.monitor_id,
                group_name=spm.group_name,
                display_name=spm.display_name,
                display_order=spm.display_order,
            )
            for spm, _ in rows
        ]
        announcements = [
            MaintenanceAnnouncement.model_validate(item)
            for item in (page.maintenance_announcements or [])
        ]
        return StatusPageResponse(
            id=page.id,
            user_id=page.user_id,
            slug=page.slug,
            title=page.title,
            description=page.description,
            is_public=page.is_public,
            maintenance_announcements=announcements,
            monitors=monitors,
            created_at=page.created_at,
            updated_at=page.updated_at,
        )

    async def list_pages(self, user: User) -> list[StatusPageResponse]:
        pages = await self._pages.list_for_user(user.id)
        return [await self._serialize(p) for p in pages]

    async def create_page(self, user: User, payload: StatusPageCreate) -> StatusPageResponse:
        existing = await self._pages.get_by_slug(payload.slug)
        if existing is not None:
            raise AppError(
                code="CONFLICT_ALREADY_EXISTS",
                message="A status page with this slug already exists.",
                status_code=status.HTTP_409_CONFLICT,
                details=[{"field": "slug", "reason": "Slug already in use"}],
            )

        mappings = await self._validate_monitor_ownership(user, payload.monitors)
        page = StatusPage(
            user_id=user.id,
            slug=payload.slug,
            title=payload.title.strip(),
            description=payload.description.strip() if payload.description else None,
            is_public=payload.is_public,
            maintenance_announcements=[
                a.model_dump(mode="json") for a in payload.maintenance_announcements
            ],
        )
        await self._pages.create(page)
        for m in mappings:
            m.status_page_id = page.id
        if mappings:
            await self._pages.replace_page_monitors(page.id, mappings)
        return await self._serialize(page)

    async def update_page(
        self, user: User, page_id: UUID, payload: StatusPageUpdate
    ) -> StatusPageResponse:
        page = await self._pages.get_for_user(page_id, user.id)
        if page is None:
            raise AppError(
                code="RESOURCE_NOT_FOUND",
                message="Status page not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        updates = payload.model_dump(exclude_unset=True)
        if "monitors" in updates and payload.monitors is not None:
            mappings = await self._validate_monitor_ownership(user, payload.monitors)
            for m in mappings:
                m.status_page_id = page.id
            await self._pages.replace_page_monitors(page.id, mappings)
            updates.pop("monitors")

        if "maintenance_announcements" in updates and payload.maintenance_announcements is not None:
            page.maintenance_announcements = [
                a.model_dump(mode="json") for a in payload.maintenance_announcements
            ]
            updates.pop("maintenance_announcements")

        for field, value in updates.items():
            if isinstance(value, str):
                value = value.strip()
            setattr(page, field, value)

        return await self._serialize(page)

    async def delete_page(self, user: User, page_id: UUID) -> None:
        page = await self._pages.get_for_user(page_id, user.id)
        if page is None:
            raise AppError(
                code="RESOURCE_NOT_FOUND",
                message="Status page not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        await self._pages.delete(page)

    async def get_public_page(self, slug: str) -> PublicStatusPageResponse:
        page = await self._pages.get_by_slug(slug)
        if page is None or not page.is_public:
            raise AppError(
                code="RESOURCE_NOT_FOUND",
                message="Status page not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        rows = await self._pages.list_page_monitors(page.id)
        since_30d = datetime.now(UTC) - timedelta(days=30)
        services: list[PublicServiceEntry] = []
        monitor_ids: list[UUID] = []
        statuses: list[str] = []

        for spm, mon in rows:
            monitor_ids.append(mon.id)
            statuses.append(mon.current_status)
            checks_stmt = (
                select(MonitorCheck)
                .where(MonitorCheck.monitor_id == mon.id, MonitorCheck.checked_at >= since_30d)
                .order_by(MonitorCheck.checked_at.desc())
                .limit(200)
            )
            checks = list((await self._session.execute(checks_stmt)).scalars().all())
            uptime_30d: float | None = None
            if checks:
                passing = sum(1 for c in checks if c.status in {"up", "degraded"})
                uptime_30d = round((passing / len(checks)) * 100.0, 2)
            recent_statuses = [c.status for c in reversed(checks[:20])]
            services.append(
                PublicServiceEntry(
                    name=spm.display_name or mon.name,
                    group_name=spm.group_name,
                    status=mon.current_status,
                    uptime_30d=uptime_30d,
                    recent_statuses=recent_statuses,
                )
            )

        recent_incidents: list[PublicIncidentEntry] = []
        if monitor_ids:
            inc_stmt = (
                select(Incident, Monitor.name)
                .join(Monitor, Incident.monitor_id == Monitor.id)
                .where(Incident.monitor_id.in_(monitor_ids))
                .order_by(Incident.started_at.desc())
                .limit(10)
            )
            inc_rows = list((await self._session.execute(inc_stmt)).all())
            recent_incidents = [
                PublicIncidentEntry(
                    title=inc.title,
                    status=inc.status,
                    severity=inc.severity,
                    started_at=inc.started_at,
                    resolved_at=inc.resolved_at,
                    downtime_seconds=inc.downtime_seconds,
                )
                for inc, _mon_name in inc_rows
            ]

        announcements = [
            MaintenanceAnnouncement.model_validate(item)
            for item in (page.maintenance_announcements or [])
        ]
        if any(a.status == "in_progress" for a in announcements):
            overall = "maintenance"
        elif any(s == "down" for s in statuses):
            overall = "major_outage"
        elif any(s == "degraded" for s in statuses):
            overall = "degraded"
        else:
            overall = "operational"

        return PublicStatusPageResponse(
            slug=page.slug,
            title=page.title,
            description=page.description,
            overall_status=overall,
            maintenance_announcements=announcements,
            services=services,
            recent_incidents=recent_incidents,
        )
