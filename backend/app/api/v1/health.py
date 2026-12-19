"""System liveness and readiness endpoints."""

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_redis
from app.core.database import get_db
from app.core.redis import RedisLike
from app.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Liveness probe for container orchestrators."""
    return HealthResponse(status="ok")


@router.get("/ready", response_model=HealthResponse)
async def ready(
    session: AsyncSession = Depends(get_db),
    redis: RedisLike = Depends(get_redis),
) -> HealthResponse | JSONResponse:
    """Readiness probe verifying PostgreSQL and Redis connectivity."""
    db_status = "ok"
    redis_status = "ok"
    healthy = True

    try:
        await session.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"
        healthy = False

    try:
        if not await redis.ping():
            redis_status = "error"
            healthy = False
    except Exception:
        redis_status = "error"
        healthy = False

    payload = HealthResponse(
        status="ok" if healthy else "degraded",
        database=db_status,
        redis=redis_status,
    )
    if not healthy:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=payload.model_dump()
        )
    return payload
