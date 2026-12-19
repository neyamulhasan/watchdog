"""User profile, password rotation, and API key management service."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models.api_key import APIKey
from app.models.user import User
from app.repositories.api_key_repo import APIKeyRepository
from app.repositories.audit_repo import AuditRepository
from app.schemas.user import (
    APIKeyCreatedResponse,
    APIKeyCreateRequest,
    APIKeyResponse,
    PasswordChangeRequest,
    UserProfileUpdate,
)
from app.security.passwords import hash_password, verify_password
from app.security.tokens import generate_api_key


class UserService:
    """Service for user profile updates, password changes, and API keys."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._keys = APIKeyRepository(session)
        self._audit = AuditRepository(session)

    async def update_profile(self, user: User, payload: UserProfileUpdate) -> User:
        user.full_name = payload.full_name.strip()
        await self._audit.log(
            action="user.profile_updated",
            resource_type="user",
            user_id=user.id,
            resource_id=str(user.id),
        )
        return user

    async def change_password(self, user: User, payload: PasswordChangeRequest) -> None:
        if not verify_password(payload.current_password, user.password_hash):
            raise AppError(
                code="AUTH_INVALID_CREDENTIALS",
                message="Current password is incorrect.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        user.password_hash = hash_password(payload.new_password)
        await self._audit.log(
            action="user.password_changed",
            resource_type="user",
            user_id=user.id,
            resource_id=str(user.id),
        )

    async def list_api_keys(self, user: User) -> list[APIKeyResponse]:
        keys = await self._keys.list_active_for_user(user.id)
        return [APIKeyResponse.model_validate(k) for k in keys]

    async def create_api_key(
        self, user: User, payload: APIKeyCreateRequest
    ) -> APIKeyCreatedResponse:
        full_key, prefix, key_hash = generate_api_key()
        api_key = APIKey(
            user_id=user.id,
            name=payload.name.strip(),
            key_prefix=prefix,
            key_hash=key_hash,
            scopes=payload.scopes,
        )
        await self._keys.create(api_key)
        await self._audit.log(
            action="api_key.created",
            resource_type="api_key",
            user_id=user.id,
            resource_id=str(api_key.id),
        )
        base = APIKeyResponse.model_validate(api_key)
        return APIKeyCreatedResponse(**base.model_dump(), secret_key=full_key)

    async def revoke_api_key(self, user: User, key_id: UUID) -> None:
        api_key = await self._keys.get_for_user(key_id, user.id)
        if api_key is None:
            raise AppError(
                code="RESOURCE_NOT_FOUND",
                message="API key not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        api_key.revoked_at = datetime.now(UTC)
        await self._audit.log(
            action="api_key.revoked",
            resource_type="api_key",
            user_id=user.id,
            resource_id=str(api_key.id),
        )
