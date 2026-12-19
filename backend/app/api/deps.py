"""FastAPI dependencies for authentication, authorization, and infrastructure."""

from datetime import UTC, datetime
from uuid import UUID

import jwt
from fastapi import Depends, Header, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.redis import RedisLike, get_redis_store
from app.models.user import User
from app.repositories.api_key_repo import APIKeyRepository
from app.repositories.user_repo import UserRepository
from app.security.tokens import decode_access_token, sha256_digest


async def get_redis() -> RedisLike:
    """FastAPI dependency returning active Redis store."""
    return get_redis_store()


def get_client_ip(request: Request) -> str | None:
    """Extract client IP respecting X-Forwarded-For when behind proxy."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


async def _authenticate_bearer(
    token: str, session: AsyncSession, settings: Settings
) -> tuple[User, list[str]]:
    try:
        payload = decode_access_token(token, settings)
        user_id = UUID(str(payload["sub"]))
    except jwt.InvalidTokenError, ValueError, KeyError:
        raise AppError(
            code="AUTH_INVALID_CREDENTIALS",
            message="Invalid or expired access token.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from None

    user = await UserRepository(session).get_by_id(user_id)
    if user is None or not user.is_active:
        raise AppError(
            code="AUTH_INVALID_CREDENTIALS",
            message="User account is inactive or missing.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return user, ["*"]


async def _authenticate_api_key(raw_key: str, session: AsyncSession) -> tuple[User, list[str]]:
    api_key = await APIKeyRepository(session).get_by_hash(sha256_digest(raw_key))
    if api_key is None:
        raise AppError(
            code="AUTH_INVALID_CREDENTIALS",
            message="Invalid or revoked API key.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    if api_key.expires_at is not None:
        exp = (
            api_key.expires_at.replace(tzinfo=UTC)
            if api_key.expires_at.tzinfo is None
            else api_key.expires_at
        )
        if exp <= datetime.now(UTC):
            raise AppError(
                code="AUTH_INVALID_CREDENTIALS",
                message="API key has expired.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

    user = await UserRepository(session).get_by_id(api_key.user_id)
    if user is None or not user.is_active:
        raise AppError(
            code="AUTH_INVALID_CREDENTIALS",
            message="User account is inactive or missing.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    api_key.last_used_at = datetime.now(UTC)
    return user, api_key.scopes


async def get_auth_context(
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> tuple[User, list[str]]:
    """Authenticate caller via Bearer JWT or X-API-Key."""
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        return await _authenticate_bearer(token, session, settings)
    if x_api_key:
        return await _authenticate_api_key(x_api_key.strip(), session)
    raise AppError(
        code="AUTH_INVALID_CREDENTIALS",
        message="Authentication credentials were not provided.",
        status_code=status.HTTP_401_UNAUTHORIZED,
    )


async def get_current_user(
    auth_ctx: tuple[User, list[str]] = Depends(get_auth_context),
) -> User:
    """Return authenticated WatchDog user."""
    return auth_ctx[0]


def require_scope(required_scope: str):  # type: ignore[no-untyped-def]
    """Dependency enforcing API key scope (Bearer tokens have full user access)."""

    async def _check(auth_ctx: tuple[User, list[str]] = Depends(get_auth_context)) -> User:
        user, scopes = auth_ctx
        if "*" not in scopes and required_scope not in scopes:
            raise AppError(
                code="INSUFFICIENT_SCOPE",
                message=f"Missing required scope: {required_scope}",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return user

    return _check
