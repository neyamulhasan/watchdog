"""Monitor CRUD endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_scope
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.monitor import MonitorCreate, MonitorResponse, MonitorUpdate
from app.services.monitor_service import MonitorService

router = APIRouter(prefix="/monitors", tags=["monitors"])


@router.get("", response_model=PaginatedResponse[MonitorResponse])
async def list_monitors(
    status_filter: str | None = Query(default=None, alias="status"),
    is_active: bool | None = Query(default=None),
    is_simulated: bool | None = Query(default=None),
    search: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_scope("monitors:read")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PaginatedResponse[MonitorResponse]:
    items, total = await MonitorService(session, settings).list_monitors(
        current_user,
        status_filter=status_filter,
        is_active=is_active,
        is_simulated=is_simulated,
        search=search,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=items,
        total=total,
        has_more=(offset + len(items)) < total,
    )


@router.post("", response_model=MonitorResponse, status_code=status.HTTP_201_CREATED)
async def create_monitor(
    payload: MonitorCreate,
    current_user: User = Depends(require_scope("monitors:write")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MonitorResponse:
    return await MonitorService(session, settings).create_monitor(current_user, payload)


@router.get("/{monitor_id}", response_model=MonitorResponse)
async def get_monitor(
    monitor_id: UUID,
    current_user: User = Depends(require_scope("monitors:read")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MonitorResponse:
    return await MonitorService(session, settings).get_monitor(current_user, monitor_id)


@router.patch("/{monitor_id}", response_model=MonitorResponse)
async def update_monitor(
    monitor_id: UUID,
    payload: MonitorUpdate,
    current_user: User = Depends(require_scope("monitors:write")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MonitorResponse:
    return await MonitorService(session, settings).update_monitor(current_user, monitor_id, payload)


@router.delete("/{monitor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_monitor(
    monitor_id: UUID,
    current_user: User = Depends(require_scope("monitors:write")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> None:
    await MonitorService(session, settings).delete_monitor(current_user, monitor_id)


@router.post("/{monitor_id}/pause", response_model=MonitorResponse)
async def pause_monitor(
    monitor_id: UUID,
    current_user: User = Depends(require_scope("monitors:write")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MonitorResponse:
    return await MonitorService(session, settings).pause_monitor(current_user, monitor_id)


@router.post("/{monitor_id}/resume", response_model=MonitorResponse)
async def resume_monitor(
    monitor_id: UUID,
    current_user: User = Depends(require_scope("monitors:write")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MonitorResponse:
    return await MonitorService(session, settings).resume_monitor(current_user, monitor_id)
