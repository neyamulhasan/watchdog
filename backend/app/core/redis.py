"""Redis client and lightweight in-memory test fallback."""

import time
from collections.abc import Awaitable
from typing import Protocol, cast

import redis.asyncio as aioredis

from app.core.config import get_settings


class RedisLike(Protocol):
    """Minimal async key/value interface shared by Redis and test store."""

    async def get(self, key: str) -> str | None: ...
    async def set(self, key: str, value: str, ex: int | None = None) -> bool: ...
    async def delete(self, *keys: str) -> int: ...
    async def incr(self, key: str) -> int: ...
    async def expire(self, key: str, seconds: int) -> bool: ...
    async def ping(self) -> bool: ...


class InMemoryStore:
    """Simple TTL-aware in-memory fallback for isolated unit tests."""

    def __init__(self) -> None:
        self._data: dict[str, tuple[str, float | None]] = {}

    def _evict_if_expired(self, key: str) -> None:
        entry = self._data.get(key)
        if entry is not None and entry[1] is not None and time.monotonic() >= entry[1]:
            self._data.pop(key, None)

    async def get(self, key: str) -> str | None:
        self._evict_if_expired(key)
        entry = self._data.get(key)
        return entry[0] if entry is not None else None

    async def set(self, key: str, value: str, ex: int | None = None) -> bool:
        expires_at = time.monotonic() + ex if ex is not None else None
        self._data[key] = (value, expires_at)
        return True

    async def delete(self, *keys: str) -> int:
        removed = 0
        for key in keys:
            if key in self._data:
                self._data.pop(key, None)
                removed += 1
        return removed

    async def incr(self, key: str) -> int:
        self._evict_if_expired(key)
        current = self._data.get(key)
        next_val = int(current[0]) + 1 if current is not None else 1
        expires_at = current[1] if current is not None else None
        self._data[key] = (str(next_val), expires_at)
        return next_val

    async def expire(self, key: str, seconds: int) -> bool:
        entry = self._data.get(key)
        if entry is None:
            return False
        self._data[key] = (entry[0], time.monotonic() + seconds)
        return True

    async def ping(self) -> bool:
        return True


class RedisClientAdapter:
    """Typed wrapper around redis.asyncio.Redis."""

    def __init__(self, client: aioredis.Redis) -> None:
        self._client = client

    async def get(self, key: str) -> str | None:
        val = await self._client.get(key)
        if val is None:
            return None
        return val.decode("utf-8") if isinstance(val, bytes) else str(val)

    async def set(self, key: str, value: str, ex: int | None = None) -> bool:
        result = await self._client.set(key, value, ex=ex)
        return bool(result)

    async def delete(self, *keys: str) -> int:
        if not keys:
            return 0
        return int(await self._client.delete(*keys))

    async def incr(self, key: str) -> int:
        return int(await self._client.incr(key))

    async def expire(self, key: str, seconds: int) -> bool:
        return bool(await self._client.expire(key, seconds))

    async def ping(self) -> bool:
        ping_call = cast(Awaitable[bool], self._client.ping())
        return bool(await ping_call)


_redis_store: RedisLike | None = None


def get_redis_store() -> RedisLike:
    """Return a singleton Redis client (or InMemoryStore in test mode)."""
    global _redis_store
    if _redis_store is None:
        settings = get_settings()
        if settings.watchdog_env == "test":
            _redis_store = InMemoryStore()
        else:
            client = aioredis.from_url(settings.redis_url, decode_responses=True)
            _redis_store = RedisClientAdapter(client)
    return _redis_store


def set_redis_store(store: RedisLike | None) -> None:
    """Override the active Redis store (used by tests)."""
    global _redis_store
    _redis_store = store
