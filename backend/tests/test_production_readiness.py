"""Production readiness tests: secret redaction, security headers, prod validation, retention."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx
import pytest
from sqlalchemy import NullPool, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.core.logging import redact_sensitive_text
from app.models import Base
from app.models.monitor import Monitor
from app.models.monitor_check import MonitorCheck
from app.models.user import User
from app.security.passwords import hash_password
from app.worker.tasks import _prune_expired_checks


def test_secret_redaction_scrubs_tokens_keys_and_passwords() -> None:
    line = (
        "Failed request Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.abc "
        "X-API-Key=wd_live_a1b2c3d4_supersecretkey password=MyPassword123"
    )
    redacted = redact_sensitive_text(line)
    assert "eyJhbGciOiJIUzI1NiJ9" not in redacted
    assert "supersecretkey" not in redacted
    assert "MyPassword123" not in redacted
    assert "[REDACTED]" in redacted


def test_production_config_rejects_default_secrets() -> None:
    bad = Settings(
        watchdog_env="production",
        jwt_secret_key="dev-only-insecure-secret",
        credentials_encryption_key="",
    )
    with pytest.raises(ValueError):
        bad.validate_production_secrets()


async def test_security_headers_and_request_id_on_responses(client: httpx.AsyncClient) -> None:
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"
    assert resp.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert resp.headers["x-request-id"]


async def test_prune_expired_checks_deletes_old_rows_only(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'retention.db'}"
    engine = create_async_engine(db_url, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        user = User(
            email="ret@example.com",
            full_name="Retention Tester",
            password_hash=hash_password("SuperSecurePassword123!"),
        )
        session.add(user)
        await session.flush()

        mon = Monitor(user_id=user.id, name="Retention Mon", url="https://example.com")
        session.add(mon)
        await session.flush()

        now = datetime.now(UTC)
        session.add_all(
            [
                MonitorCheck(
                    monitor_id=mon.id,
                    checked_at=now - timedelta(days=100),
                    scheduled_at=now - timedelta(days=100),
                    status="up",
                    total_time_ms=Decimal("20.00"),
                ),
                MonitorCheck(
                    monitor_id=mon.id,
                    checked_at=now - timedelta(days=5),
                    scheduled_at=now - timedelta(days=5),
                    status="up",
                    total_time_ms=Decimal("22.00"),
                ),
            ]
        )
        await session.commit()
    await engine.dispose()

    monkeypatch.setattr(
        "app.worker.tasks.get_settings",
        lambda: Settings(watchdog_env="test", database_url=db_url),
    )
    deleted_count = await _prune_expired_checks(retention_days=90, batch_size=100)
    assert deleted_count == 1

    verify_engine = create_async_engine(db_url, poolclass=NullPool)
    verify_factory = async_sessionmaker(verify_engine, expire_on_commit=False, class_=AsyncSession)
    async with verify_factory() as session:
        remaining = list((await session.execute(select(MonitorCheck))).scalars().all())
        assert len(remaining) == 1
    await verify_engine.dispose()
