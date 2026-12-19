"""API key repository queries."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.api_key import APIKey


class APIKeyRepository:
    """Data access helpers for user API keys."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_active_for_user(self, user_id: UUID) -> list[APIKey]:
        stmt = (
            select(APIKey)
            .where(APIKey.user_id == user_id, APIKey.revoked_at.is_(None))
            .order_by(APIKey.created_at.desc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_for_user(self, key_id: UUID, user_id: UUID) -> APIKey | None:
        stmt = select(APIKey).where(
            APIKey.id == key_id,
            APIKey.user_id == user_id,
            APIKey.revoked_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_hash(self, key_hash: str) -> APIKey | None:
        stmt = select(APIKey).where(APIKey.key_hash == key_hash, APIKey.revoked_at.is_(None))
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(self, api_key: APIKey) -> APIKey:
        self._session.add(api_key)
        await self._session.flush()
        return api_key
