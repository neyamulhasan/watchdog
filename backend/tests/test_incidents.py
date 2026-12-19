"""Tests for automated incident confirmation, recovery, flapping, and API workflows."""

from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.models import Base
from app.models.incident import Incident
from app.models.monitor import Monitor
from app.models.user import User
from app.repositories.incident_repo import IncidentRepository
from app.security.passwords import hash_password
from app.services.probe_service import ProbeService


async def _setup_monitor(
    tmp_path: Any, name: str, **monitor_kwargs: Any
) -> tuple[Any, AsyncSession, User, Monitor]:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / name}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    session = factory()
    user = User(
        email="inc@example.com",
        full_name="Incident Tester",
        password_hash=hash_password("SuperSecurePassword123!"),
    )
    session.add(user)
    await session.flush()

    monitor = Monitor(
        user_id=user.id,
        name="Checkout API",
        url="https://api.example.com/checkout",
        failure_threshold=monitor_kwargs.pop("failure_threshold", 3),
        recovery_threshold=monitor_kwargs.pop("recovery_threshold", 2),
        **monitor_kwargs,
    )
    session.add(monitor)
    await session.flush()
    return engine, session, user, monitor


async def test_incident_confirmation_dedupe_and_recovery(tmp_path: Any) -> None:
    settings = Settings(
        watchdog_env="test",
        jwt_secret_key="test-jwt-secret-key-at-least-32-bytes-long",
    )
    engine, session, _user, monitor = await _setup_monitor(tmp_path, "inc_lifecycle.db")
    try:
        current_status_code = 503

        def handler(_req: httpx.Request) -> httpx.Response:
            return httpx.Response(current_status_code)

        probe = ProbeService(
            session,
            settings,
            resolver_fn=lambda _h: ["93.184.216.34"],
            transport_factory=lambda _ip, _m, _v: httpx.MockTransport(handler),
        )
        repo = IncidentRepository(session)

        # 1st and 2nd failures do NOT open an incident (threshold = 3)
        await probe.execute_probe(monitor)
        await probe.execute_probe(monitor)
        assert await repo.get_active_for_monitor(monitor.id) is None
        assert monitor.current_status != "down"

        # 3rd failure opens 1 incident
        await probe.execute_probe(monitor)
        inc = await repo.get_active_for_monitor(monitor.id)
        assert inc is not None
        assert inc.status == "open"
        assert inc.severity == "critical"
        assert monitor.current_status == "down"

        # 4th failure does NOT create a duplicate incident
        await probe.execute_probe(monitor)
        rows, _, _ = await repo.list_for_user(_user.id)
        assert len(rows) == 1

        # 1st success does NOT resolve yet (recovery_threshold = 2)
        current_status_code = 200
        await probe.execute_probe(monitor)
        still_open = await repo.get_active_for_monitor(monitor.id)
        assert still_open is not None

        # 2nd success resolves incident & computes downtime
        await probe.execute_probe(monitor)
        assert await repo.get_active_for_monitor(monitor.id) is None
        assert monitor.current_status == "operational"
        events = await repo.list_events(inc.id)
        assert [e.event_type for e in events] == ["confirmed", "resolved"]
        assert inc.downtime_seconds is not None and inc.downtime_seconds >= 0
    finally:
        await session.close()
        await engine.dispose()


async def test_flapping_detection_escalates_severity(tmp_path: Any) -> None:
    settings = Settings(
        watchdog_env="test",
        jwt_secret_key="test-jwt-secret-key-at-least-32-bytes-long",
    )
    engine, session, _user, monitor = await _setup_monitor(
        tmp_path, "inc_flapping.db", failure_threshold=1, recovery_threshold=1
    )
    try:
        # Seed 2 recently resolved incidents within 15 minutes
        now = datetime.now(UTC)
        for idx in range(2):
            session.add(
                Incident(
                    monitor_id=monitor.id,
                    status="resolved",
                    severity="major",
                    title=f"Prior outage {idx}",
                    failure_summary="404 Not Found",
                    started_at=now - timedelta(minutes=10 - idx * 3),
                    resolved_at=now - timedelta(minutes=9 - idx * 3),
                    downtime_seconds=60,
                )
            )
        await session.flush()

        probe = ProbeService(
            session,
            settings,
            resolver_fn=lambda _h: ["93.184.216.34"],
            transport_factory=lambda _ip, _m, _v: httpx.MockTransport(
                lambda _r: httpx.Response(404)
            ),
        )
        await probe.execute_probe(monitor)

        repo = IncidentRepository(session)
        active = await repo.get_active_for_monitor(monitor.id)
        assert active is not None
        assert active.severity == "critical"
        events = await repo.list_events(active.id)
        assert any(e.event_type == "flapping_detected" for e in events)
    finally:
        await session.close()
        await engine.dispose()


async def test_partial_unique_index_prevents_two_open_incidents(tmp_path: Any) -> None:
    engine, session, _user, monitor = await _setup_monitor(tmp_path, "inc_unique.db")
    try:
        now = datetime.now(UTC)
        session.add(
            Incident(
                monitor_id=monitor.id,
                status="open",
                severity="major",
                title="First",
                failure_summary="Down",
                started_at=now,
            )
        )
        await session.flush()

        session.add(
            Incident(
                monitor_id=monitor.id,
                status="acknowledged",
                severity="major",
                title="Duplicate active",
                failure_summary="Down",
                started_at=now,
            )
        )
        with pytest.raises(IntegrityError):
            await session.flush()
        await session.rollback()
    finally:
        await session.close()
        await engine.dispose()


async def test_incident_api_acknowledge_note_resolve_and_isolation(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "ops@example.com",
            "full_name": "Ops Lead",
            "password": "SuperSecurePassword123!",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Patch PinnedAsyncTransport to return HTTP 500 so trigger creates a real incident via API
    monkeypatch.setattr(
        "app.services.probe_service.PinnedAsyncTransport",
        lambda _ip, _m, verify_tls=True: httpx.MockTransport(lambda _r: httpx.Response(500)),
    )

    mon = await client.post(
        "/api/v1/monitors",
        headers=headers,
        json={
            "name": "Failing API",
            "url": "https://down.example.com/health",
            "failure_threshold": 1,
        },
    )
    assert mon.status_code == 201
    mon_id = mon.json()["id"]

    trig = await client.post(f"/api/v1/monitors/{mon_id}/trigger", headers=headers)
    assert trig.status_code == 200
    assert trig.json()["check"]["status"] == "down"

    # Incident is now listed as open
    inc_list = await client.get("/api/v1/incidents?status=open", headers=headers)
    assert inc_list.status_code == 200
    items = inc_list.json()["items"]
    assert len(items) == 1
    inc_id = items[0]["id"]
    assert items[0]["monitor_name"] == "Failing API"

    # Acknowledge incident
    ack = await client.post(
        f"/api/v1/incidents/{inc_id}/acknowledge",
        headers=headers,
        json={"note": "Investigating upstream 500s"},
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"

    # Re-acknowledging returns 400 invalid transition
    re_ack = await client.post(f"/api/v1/incidents/{inc_id}/acknowledge", headers=headers)
    assert re_ack.status_code == 400
    assert re_ack.json()["code"] == "INVALID_STATE_TRANSITION"

    # Add operator note
    note = await client.post(
        f"/api/v1/incidents/{inc_id}/notes",
        headers=headers,
        json={"message": "Restarted upstream pod"},
    )
    assert note.status_code == 201
    assert note.json()["event_type"] == "note_added"

    # Cross-user access returns 404
    demo = await client.post("/api/v1/auth/demo")
    other_headers = {"Authorization": f"Bearer {demo.json()['access_token']}"}
    cross = await client.get(f"/api/v1/incidents/{inc_id}", headers=other_headers)
    assert cross.status_code == 404

    # Manual resolve computes downtime and records event timeline
    res = await client.post(
        f"/api/v1/incidents/{inc_id}/resolve",
        headers=headers,
        json={"note": "Service stabilized"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "resolved"
    assert body["downtime_seconds"] is not None
    assert [e["event_type"] for e in body["events"]] == [
        "confirmed",
        "acknowledged",
        "note_added",
        "resolved",
    ]
