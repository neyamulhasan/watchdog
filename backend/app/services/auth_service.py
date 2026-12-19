"""Authentication, refresh token rotation, and portfolio demo session service."""

import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.core.redis import RedisLike
from app.models.monitor import Monitor
from app.models.user import User
from app.repositories.audit_repo import AuditRepository
from app.repositories.monitor_repo import MonitorRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import (
    LoginRequest,
    RefreshResponse,
    RegisterRequest,
    TokenResponse,
    UserSummary,
)
from app.security.passwords import hash_password, verify_password
from app.security.tokens import (
    create_access_token,
    generate_refresh_token,
    sha256_digest,
)

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt


class AuthService:
    """Handles user registration, authentication, refresh rotation, and demo sessions."""

    def __init__(
        self,
        session: AsyncSession,
        redis: RedisLike,
        settings: Settings | None = None,
    ) -> None:
        self._session = session
        self._redis = redis
        self._settings = settings or get_settings()
        self._users = UserRepository(session)
        self._monitors = MonitorRepository(session)
        self._audit = AuditRepository(session)

    def _refresh_redis_key(self, token_hash: str) -> str:
        return f"refresh:{token_hash}"

    async def _issue_session(self, user: User) -> tuple[TokenResponse, str]:
        access_token = create_access_token(user.id, user.role, self._settings)
        raw_refresh = generate_refresh_token()
        ttl_seconds = self._settings.refresh_token_expire_days * 86400
        await self._redis.set(
            self._refresh_redis_key(sha256_digest(raw_refresh)),
            str(user.id),
            ex=ttl_seconds,
        )
        token_resp = TokenResponse(
            access_token=access_token,
            expires_in=self._settings.access_token_expire_minutes * 60,
            user=UserSummary.model_validate(user),
        )
        return token_resp, raw_refresh

    async def register(
        self,
        payload: RegisterRequest,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> tuple[TokenResponse, str]:
        email = payload.email.strip().lower()
        existing = await self._users.get_by_email(email)
        if existing is not None:
            raise AppError(
                code="CONFLICT_ALREADY_EXISTS",
                message="An account with this email already exists.",
                status_code=status.HTTP_409_CONFLICT,
                details=[{"field": "email", "reason": "Email already registered"}],
            )
        user = User(
            email=email,
            full_name=payload.full_name.strip(),
            password_hash=hash_password(payload.password),
            role="member",
        )
        await self._users.create(user)
        await self._audit.log(
            action="auth.register",
            resource_type="user",
            user_id=user.id,
            resource_id=str(user.id),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return await self._issue_session(user)

    async def login(
        self,
        payload: LoginRequest,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> tuple[TokenResponse, str]:
        email = payload.email.strip().lower()
        user = await self._users.get_by_email(email)
        now = datetime.now(UTC)

        if user is not None and user.locked_until is not None and _as_utc(user.locked_until) > now:
            raise AppError(
                code="ACCOUNT_LOCKED",
                message="Account is temporarily locked due to failed login attempts.",
                status_code=status.HTTP_423_LOCKED,
            )

        if (
            user is None
            or not user.is_active
            or not verify_password(payload.password, user.password_hash)
        ):
            if user is not None:
                user.failed_login_attempts += 1
                if user.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
                    user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
                await self._audit.log(
                    action="auth.login.failed",
                    resource_type="user",
                    user_id=user.id,
                    resource_id=str(user.id),
                    ip_address=ip_address,
                    user_agent=user_agent,
                )
                await self._session.commit()
            raise AppError(
                code="AUTH_INVALID_CREDENTIALS",
                message="Invalid email or password.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login_at = now
        await self._audit.log(
            action="auth.login.success",
            resource_type="user",
            user_id=user.id,
            resource_id=str(user.id),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return await self._issue_session(user)

    async def start_demo_session(
        self,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> tuple[TokenResponse, str]:
        if not self._settings.demo_mode:
            raise AppError(
                code="DEMO_MODE_DISABLED",
                message="Demo mode is disabled in this environment.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        suffix = secrets.token_hex(4)
        demo_user = User(
            email=f"demo-{suffix}@demo.watchdog.local",
            full_name="Portfolio Demo Guest",
            password_hash=hash_password(secrets.token_urlsafe(24)),
            role="member",
            is_demo=True,
        )
        await self._users.create(demo_user)

        # Seed isolated simulated monitors so interviewers see realistic state immediately.
        seed_monitors = [
            Monitor(
                user_id=demo_user.id,
                name="Sample API Gateway (Simulated)",
                url="https://api.example.com/health",
                http_method="GET",
                interval_seconds=60,
                is_simulated=True,
                simulation_scenario="http_200",
                current_status="operational",
            ),
            Monitor(
                user_id=demo_user.id,
                name="Checkout Latency Probe (Simulated)",
                url="https://checkout.example.com/status",
                http_method="GET",
                interval_seconds=120,
                is_simulated=True,
                simulation_scenario="slow",
                current_status="degraded",
            ),
        ]
        for mon in seed_monitors:
            await self._monitors.create(mon)

        await self._audit.log(
            action="auth.demo.created",
            resource_type="user",
            user_id=demo_user.id,
            resource_id=str(demo_user.id),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return await self._issue_session(demo_user)

    async def refresh(self, raw_refresh_token: str | None) -> tuple[RefreshResponse, str]:
        if not raw_refresh_token:
            raise AppError(
                code="AUTH_INVALID_CREDENTIALS",
                message="Missing refresh token.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
        old_key = self._refresh_redis_key(sha256_digest(raw_refresh_token))
        user_id_str = await self._redis.get(old_key)
        if not user_id_str:
            raise AppError(
                code="AUTH_INVALID_CREDENTIALS",
                message="Refresh token is invalid or expired.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        await self._redis.delete(old_key)
        user = await self._users.get_by_id(UUID(user_id_str))
        if user is None or not user.is_active:
            raise AppError(
                code="AUTH_INVALID_CREDENTIALS",
                message="User account is inactive.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        new_refresh = generate_refresh_token()
        ttl_seconds = self._settings.refresh_token_expire_days * 86400
        await self._redis.set(
            self._refresh_redis_key(sha256_digest(new_refresh)),
            str(user.id),
            ex=ttl_seconds,
        )
        access_token = create_access_token(user.id, user.role, self._settings)
        return (
            RefreshResponse(
                access_token=access_token,
                expires_in=self._settings.access_token_expire_minutes * 60,
            ),
            new_refresh,
        )

    async def logout(self, raw_refresh_token: str | None) -> None:
        if raw_refresh_token:
            await self._redis.delete(self._refresh_redis_key(sha256_digest(raw_refresh_token)))
