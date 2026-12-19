"""Network Intelligence diagnostic endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_redis, require_scope
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.redis import RedisLike
from app.models.user import User
from app.schemas.network_intel import NetworkIntelligenceResponse
from app.security.rate_limit import enforce_rate_limit
from app.services.network_intel_service import NetworkIntelService

router = APIRouter(prefix="/network-intelligence", tags=["network-intelligence"])


@router.get("/{monitor_id}", response_model=NetworkIntelligenceResponse)
async def get_network_intelligence(
    monitor_id: UUID,
    current_user: User = Depends(require_scope("monitors:read")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> NetworkIntelligenceResponse:
    return await NetworkIntelService(session, settings).get_intelligence(current_user, monitor_id)


@router.post("/{monitor_id}/inspect", response_model=NetworkIntelligenceResponse)
async def inspect_network_intelligence(
    monitor_id: UUID,
    current_user: User = Depends(require_scope("monitors:write")),
    session: AsyncSession = Depends(get_db),
    redis: RedisLike = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> NetworkIntelligenceResponse:
    await enforce_rate_limit(
        redis,
        bucket_key=f"rl:inspect:{current_user.id}",
        limit=10,
        window_seconds=60,
    )
    return await NetworkIntelService(session, settings).inspect_now(current_user, monitor_id)
