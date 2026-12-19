"""Celery tasks for executing monitor checks and periodic data retention cleanup."""

import asyncio
import socket
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID

from sqlalchemy import CursorResult, NullPool, delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.models.monitor import Monitor
from app.models.monitor_check import MonitorCheck
from app.services.probe_service import ProbeService
from app.worker.celery_app import celery_app


async def _execute_monitor_check(
    monitor_id: UUID, scheduled_at: datetime, worker_id: str
) -> int | None:
    settings = get_settings()
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    try:
        async with session_factory() as session:
            stmt = select(Monitor).where(Monitor.id == monitor_id)
            monitor = (await session.execute(stmt)).scalar_one_or_none()
            if monitor is None or not monitor.is_active:
                return None
            check = await ProbeService(session, settings).execute_probe(
                monitor, scheduled_at=scheduled_at, worker_id=worker_id
            )
            await session.commit()
            return check.id
    finally:
        await engine.dispose()


@celery_app.task(name="app.worker.tasks.check_monitor_task", max_retries=1)  # type: ignore[untyped-decorator]
def check_monitor_task(monitor_id_str: str, scheduled_at_iso: str) -> int | None:
    """Execute one HTTP/HTTPS monitoring probe in a dedicated worker process."""
    worker_id = f"celery-{socket.gethostname()}"
    return asyncio.run(
        _execute_monitor_check(
            UUID(monitor_id_str),
            datetime.fromisoformat(scheduled_at_iso),
            worker_id,
        )
    )


async def _prune_expired_checks(retention_days: int = 90, batch_size: int = 5000) -> int:
    settings = get_settings()
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    cutoff = datetime.now(UTC) - timedelta(days=retention_days)
    try:
        async with session_factory() as session:
            subq = select(MonitorCheck.id).where(MonitorCheck.checked_at < cutoff).limit(batch_size)
            result = cast(
                CursorResult[Any],
                await session.execute(delete(MonitorCheck).where(MonitorCheck.id.in_(subq))),
            )
            await session.commit()
            return int(result.rowcount or 0)
    finally:
        await engine.dispose()


@celery_app.task(name="app.worker.tasks.prune_old_checks_task")  # type: ignore[untyped-decorator]
def prune_old_checks_task(retention_days: int = 90) -> int:
    """Delete raw monitor checks older than `retention_days` in bounded batches."""
    return asyncio.run(_prune_expired_checks(retention_days=retention_days))
