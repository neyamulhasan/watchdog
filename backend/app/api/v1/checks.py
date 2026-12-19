"""Monitor check history endpoints with cursor pagination."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_scope
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.user import User
from app.repositories.check_repo import CheckRepository
from app.repositories.monitor_repo import MonitorRepository
from app.schemas.check import MonitorCheckResponse
from app.schemas.common import PaginatedResponse

router = APIRouter(tags=["checks"])


@router.get("/checks", response_model=PaginatedResponse[MonitorCheckResponse])
async def list_recent_checks(
    monitor_id: UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    is_simulated: bool | None = Query(default=None),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(require_scope("monitors:read")),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[MonitorCheckResponse]:
    rows, next_cursor, has_more = await CheckRepository(session).list_for_user(
        current_user.id,
        monitor_id=monitor_id,
        status=status_filter,
        is_simulated=is_simulated,
        cursor=cursor,
        limit=limit,
    )
    return PaginatedResponse(
        items=[MonitorCheckResponse.model_validate(row) for row in rows],
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.get(
    "/monitors/{monitor_id}/checks",
    response_model=PaginatedResponse[MonitorCheckResponse],
)
async def list_monitor_checks(
    monitor_id: UUID,
    status_filter: str | None = Query(default=None, alias="status"),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(require_scope("monitors:read")),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[MonitorCheckResponse]:
    monitor = await MonitorRepository(session).get_for_user(monitor_id, current_user.id)
    if monitor is None:
        raise AppError(
            code="RESOURCE_NOT_FOUND",
            message="Monitor not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    rows, next_cursor, has_more = await CheckRepository(session).list_for_user(
        current_user.id,
        monitor_id=monitor_id,
        status=status_filter,
        cursor=cursor,
        limit=limit,
    )
    return PaginatedResponse(
        items=[MonitorCheckResponse.model_validate(row) for row in rows],
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.get("/checks/{check_id}", response_model=MonitorCheckResponse)
async def get_check_detail(
    check_id: int,
    current_user: User = Depends(require_scope("monitors:read")),
    session: AsyncSession = Depends(get_db),
) -> MonitorCheckResponse:
    check = await CheckRepository(session).get_for_user(check_id, current_user.id)
    if check is None:
        raise AppError(
            code="RESOURCE_NOT_FOUND",
            message="Check record not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return MonitorCheckResponse.model_validate(check)
