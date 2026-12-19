"""Simple PostgreSQL-polled scheduler dispatching due monitors to Celery."""

import asyncio
import logging
import os
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_factory
from app.models.monitor import Monitor
from app.worker.tasks import check_monitor_task

logger = logging.getLogger("watchdog.scheduler")


async def claim_due_monitors_and_dispatch(
    session: AsyncSession,
    *,
    batch_size: int = 100,
    dispatch_fn: Callable[[str, str], object] | None = None,
) -> int:
    """Claim due active monitors atomically and enqueue Celery check tasks."""
    now = datetime.now(UTC)
    stmt = (
        select(Monitor)
        .where(Monitor.is_active.is_(True), Monitor.next_check_at <= now)
        .order_by(Monitor.next_check_at.asc())
        .limit(batch_size)
        .with_for_update(skip_locked=True)
    )
    due_monitors = list((await session.execute(stmt)).scalars().all())
    if not due_monitors:
        return 0

    enqueue = dispatch_fn or check_monitor_task.delay
    scheduled_iso = now.isoformat()
    dispatched: list[tuple[str, str]] = []

    for monitor in due_monitors:
        # Advance from `now` so downtime triggers a single catch-up check, not a backlog storm.
        monitor.next_check_at = now + timedelta(seconds=monitor.interval_seconds)
        dispatched.append((str(monitor.id), scheduled_iso))

    await session.commit()

    for monitor_id_str, sched_iso in dispatched:
        enqueue(monitor_id_str, sched_iso)
    return len(dispatched)


async def run_scheduler_loop() -> None:
    """Run continuous polling loop for due monitors."""
    poll_interval = int(os.getenv("SCHEDULER_POLL_INTERVAL_SECONDS", "10"))
    batch_size = int(os.getenv("SCHEDULER_BATCH_SIZE", "100"))
    logger.info("WatchDog scheduler started (poll=%ss, batch=%s)", poll_interval, batch_size)

    while True:
        try:
            async with async_session_factory() as session:
                count = await claim_due_monitors_and_dispatch(session, batch_size=batch_size)
                if count:
                    logger.info("Dispatched %d monitoring checks", count)
        except Exception:
            logger.exception("Scheduler iteration failed")
        await asyncio.sleep(poll_interval)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_scheduler_loop())
