"""Shared Pytest fixtures using isolated SQLite DB and InMemoryStore."""

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.deps import get_redis
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.redis import InMemoryStore, set_redis_store
from app.main import create_app
from app.models import Base


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    db_path = tmp_path / "watchdog_test.db"
    return Settings(
        watchdog_env="test",
        database_url=f"sqlite+aiosqlite:///{db_path}",
        jwt_secret_key="test-jwt-secret-key-at-least-32-bytes-long",
        demo_mode=True,
        demo_max_monitors_per_session=3,
    )


@pytest.fixture
async def client(
    test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[AsyncClient]:
    # Deterministic DNS mock so monitor tests run cleanly offline.
    monkeypatch.setattr("app.security.ssrf.resolve_host_ips", lambda _host: ["93.184.216.34"])

    engine = create_async_engine(test_settings.database_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    store = InMemoryStore()
    set_redis_store(store)

    app = create_app(test_settings)

    async def _override_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async def _override_redis() -> InMemoryStore:
        return store

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_redis] = _override_redis
    app.dependency_overrides[get_settings] = lambda: test_settings

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac

    set_redis_store(None)
    await engine.dispose()
