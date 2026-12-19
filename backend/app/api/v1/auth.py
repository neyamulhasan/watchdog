"""Authentication endpoints: register, login, demo, refresh, logout."""

from typing import Literal, cast

from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, get_redis
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.redis import RedisLike
from app.schemas.auth import LoginRequest, RefreshResponse, RegisterRequest, TokenResponse
from app.security.rate_limit import enforce_rate_limit
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE_NAME = "refresh_token"


def _set_refresh_cookie(response: Response, raw_token: str, settings: Settings) -> None:
    samesite = cast(Literal["lax", "strict", "none"], settings.cookie_samesite.lower())
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_token,
        max_age=settings.refresh_token_expire_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=samesite,
        path=f"{settings.watchdog_api_prefix}/auth",
    )


def _clear_refresh_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=f"{settings.watchdog_api_prefix}/auth",
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
    redis: RedisLike = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    ip = get_client_ip(request)
    await enforce_rate_limit(
        redis, bucket_key=f"rl:register:{ip or 'unknown'}", limit=10, window_seconds=300
    )
    service = AuthService(session, redis, settings)
    token_resp, raw_refresh = await service.register(
        payload,
        ip_address=ip,
        user_agent=request.headers.get("user-agent"),
    )
    _set_refresh_cookie(response, raw_refresh, settings)
    return token_resp


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
    redis: RedisLike = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    ip = get_client_ip(request)
    await enforce_rate_limit(
        redis, bucket_key=f"rl:login:{ip or 'unknown'}", limit=20, window_seconds=60
    )
    service = AuthService(session, redis, settings)
    token_resp, raw_refresh = await service.login(
        payload,
        ip_address=ip,
        user_agent=request.headers.get("user-agent"),
    )
    _set_refresh_cookie(response, raw_refresh, settings)
    return token_resp


@router.post("/demo", response_model=TokenResponse)
async def demo_login(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
    redis: RedisLike = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    ip = get_client_ip(request)
    await enforce_rate_limit(
        redis, bucket_key=f"rl:demo:{ip or 'unknown'}", limit=15, window_seconds=300
    )
    service = AuthService(session, redis, settings)
    token_resp, raw_refresh = await service.start_demo_session(
        ip_address=ip,
        user_agent=request.headers.get("user-agent"),
    )
    _set_refresh_cookie(response, raw_refresh, settings)
    return token_resp


@router.post("/refresh", response_model=RefreshResponse)
async def refresh(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    session: AsyncSession = Depends(get_db),
    redis: RedisLike = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> RefreshResponse:
    service = AuthService(session, redis, settings)
    refresh_resp, new_refresh = await service.refresh(refresh_token)
    _set_refresh_cookie(response, new_refresh, settings)
    return refresh_resp


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    session: AsyncSession = Depends(get_db),
    redis: RedisLike = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> None:
    service = AuthService(session, redis, settings)
    await service.logout(refresh_token)
    _clear_refresh_cookie(response, settings)
