"""Analytics endpoints for Command Center and per-monitor performance."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_scope
from app.core.database import get_db
from app.models.user import User
from app.schemas.analytics import (
    AnalyticsWindow,
    MonitorAnalyticsResponse,
    OverviewAnalyticsResponse,
)
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview", response_model=OverviewAnalyticsResponse)
async def get_analytics_overview(
    include_simulated: bool = Query(default=False),
    current_user: User = Depends(require_scope("monitors:read")),
    session: AsyncSession = Depends(get_db),
) -> OverviewAnalyticsResponse:
    return await AnalyticsService(session).get_overview(
        current_user, include_simulated=include_simulated
    )


@router.get("/monitors/{monitor_id}", response_model=MonitorAnalyticsResponse)
async def get_monitor_analytics(
    monitor_id: UUID,
    window: AnalyticsWindow = Query(default="24h"),
    include_simulated: bool = Query(default=False),
    current_user: User = Depends(require_scope("monitors:read")),
    session: AsyncSession = Depends(get_db),
) -> MonitorAnalyticsResponse:
    return await AnalyticsService(session).get_monitor_analytics(
        current_user,
        monitor_id,
        window=window,
        include_simulated=include_simulated,
    )
