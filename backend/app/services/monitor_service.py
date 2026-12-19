"""Monitor CRUD, ownership enforcement, SSRF validation, and header masking."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.models.monitor import Monitor
from app.models.user import User
from app.repositories.audit_repo import AuditRepository
from app.repositories.monitor_repo import MonitorRepository
from app.schemas.monitor import MonitorCreate, MonitorResponse, MonitorUpdate
from app.security.crypto import decrypt_headers, encrypt_headers, mask_headers
from app.security.ssrf import validate_public_url


class MonitorService:
    """Domain service managing monitor lifecycle and SSRF constraints."""

    def __init__(self, session: AsyncSession, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._monitors = MonitorRepository(session)
        self._audit = AuditRepository(session)

    def to_response(self, monitor: Monitor) -> MonitorResponse:
        """Convert ORM monitor into API schema with masked sensitive headers."""
        decrypted = decrypt_headers(monitor.request_headers_encrypted, self._settings)
        response = MonitorResponse.model_validate(monitor)
        response.headers = mask_headers(decrypted)
        return response

    async def list_monitors(
        self,
        user: User,
        *,
        status_filter: str | None = None,
        is_active: bool | None = None,
        is_simulated: bool | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[MonitorResponse], int]:
        rows, total = await self._monitors.list_for_user(
            user.id,
            status=status_filter,
            is_active=is_active,
            is_simulated=is_simulated,
            search=search,
            limit=limit,
            offset=offset,
        )
        return [self.to_response(row) for row in rows], total

    async def create_monitor(self, user: User, payload: MonitorCreate) -> MonitorResponse:
        if user.is_demo:
            current_count = await self._monitors.count_for_user(user.id)
            if current_count >= self._settings.demo_max_monitors_per_session:
                raise AppError(
                    code="DEMO_LIMIT_REACHED",
                    message=(
                        f"Demo sessions are limited to "
                        f"{self._settings.demo_max_monitors_per_session} monitors."
                    ),
                    status_code=status.HTTP_403_FORBIDDEN,
                )

        validate_public_url(payload.url)
        encrypted_headers = encrypt_headers(payload.headers, self._settings)

        monitor = Monitor(
            user_id=user.id,
            name=payload.name.strip(),
            url=payload.url.strip(),
            http_method=payload.http_method,
            interval_seconds=payload.interval_seconds,
            timeout_ms=payload.timeout_ms,
            expected_status_codes=payload.expected_status_codes,
            request_headers_encrypted=encrypted_headers,
            request_body=payload.request_body,
            keyword_match=payload.keyword_match,
            keyword_match_type=payload.keyword_match_type,
            json_assertions=payload.json_assertions,
            follow_redirects=payload.follow_redirects,
            max_redirects=payload.max_redirects,
            verify_tls=payload.verify_tls,
            failure_threshold=payload.failure_threshold,
            recovery_threshold=payload.recovery_threshold,
            degraded_latency_ms=payload.degraded_latency_ms,
        )
        await self._monitors.create(monitor)
        await self._audit.log(
            action="monitor.created",
            resource_type="monitor",
            user_id=user.id,
            resource_id=str(monitor.id),
        )
        return self.to_response(monitor)

    async def _require_owned_monitor(self, monitor_id: UUID, user: User) -> Monitor:
        monitor = await self._monitors.get_for_user(monitor_id, user.id)
        if monitor is None:
            raise AppError(
                code="RESOURCE_NOT_FOUND",
                message="Monitor not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return monitor

    async def get_monitor(self, user: User, monitor_id: UUID) -> MonitorResponse:
        monitor = await self._require_owned_monitor(monitor_id, user)
        return self.to_response(monitor)

    async def update_monitor(
        self, user: User, monitor_id: UUID, payload: MonitorUpdate
    ) -> MonitorResponse:
        monitor = await self._require_owned_monitor(monitor_id, user)
        updates = payload.model_dump(exclude_unset=True)

        if "url" in updates and updates["url"] is not None:
            validate_public_url(updates["url"])
            updates["url"] = updates["url"].strip()

        if "headers" in updates:
            raw_headers = updates.pop("headers")
            monitor.request_headers_encrypted = encrypt_headers(raw_headers, self._settings)

        for field, value in updates.items():
            if field == "name" and isinstance(value, str):
                value = value.strip()
            setattr(monitor, field, value)

        await self._audit.log(
            action="monitor.updated",
            resource_type="monitor",
            user_id=user.id,
            resource_id=str(monitor.id),
        )
        return self.to_response(monitor)

    async def delete_monitor(self, user: User, monitor_id: UUID) -> None:
        monitor = await self._require_owned_monitor(monitor_id, user)
        await self._monitors.delete(monitor)
        await self._audit.log(
            action="monitor.deleted",
            resource_type="monitor",
            user_id=user.id,
            resource_id=str(monitor_id),
        )

    async def pause_monitor(self, user: User, monitor_id: UUID) -> MonitorResponse:
        monitor = await self._require_owned_monitor(monitor_id, user)
        monitor.is_active = False
        monitor.current_status = "paused"
        return self.to_response(monitor)

    async def resume_monitor(self, user: User, monitor_id: UUID) -> MonitorResponse:
        monitor = await self._require_owned_monitor(monitor_id, user)
        monitor.is_active = True
        monitor.current_status = "unknown"
        monitor.next_check_at = datetime.now(UTC)
        return self.to_response(monitor)
