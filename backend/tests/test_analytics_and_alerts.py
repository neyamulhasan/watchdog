"""Tests for real uptime/percentile analytics, alert rules, cooldowns, and notifications."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.models import Base
from app.models.alert_rule import AlertRule
from app.models.incident import Incident
from app.models.monitor import Monitor
from app.models.monitor_check import MonitorCheck
from app.models.user import User
from app.security.passwords import hash_password
from app.services.alert_service import AlertService
from app.services.analytics_service import AnalyticsService


async def _seed_analytics_db(tmp_path: Any) -> tuple[Any, AsyncSession, User, Monitor, Monitor]:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'analytics.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    session = factory()
    user = User(
        email="ana@example.com",
        full_name="Analytics User",
        password_hash=hash_password("SuperSecurePassword123!"),
    )
    session.add(user)
    await session.flush()

    real_mon = Monitor(
        user_id=user.id,
        name="Core API",
        url="https://api.example.com",
        current_status="operational",
        is_simulated=False,
    )
    sim_mon = Monitor(
        user_id=user.id,
        name="Sim API",
        url="https://sim.example.com",
        current_status="down",
        is_simulated=True,
    )
    session.add_all([real_mon, sim_mon])
    await session.flush()
    return engine, session, user, real_mon, sim_mon


async def test_analytics_calculates_real_uptime_percentiles_and_excludes_simulated(
    tmp_path: Any,
) -> None:
    engine, session, user, real_mon, sim_mon = await _seed_analytics_db(tmp_path)
    try:
        now = datetime.now(UTC)
        # 10 checks in last 24h: 9 up (10..90 ms), 1 down (500 ms) -> 90% uptime
        latencies = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 500.0]
        for idx, lat in enumerate(latencies):
            session.add(
                MonitorCheck(
                    monitor_id=real_mon.id,
                    checked_at=now - timedelta(minutes=idx * 10),
                    scheduled_at=now - timedelta(minutes=idx * 10),
                    status="down" if lat == 500.0 else "up",
                    http_status_code=500 if lat == 500.0 else 200,
                    total_time_ms=Decimal(f"{lat:.2f}"),
                    is_simulated=False,
                )
            )

        # Older check (5 days ago) passing -> 7d uptime = 10/11 = 90.91%
        session.add(
            MonitorCheck(
                monitor_id=real_mon.id,
                checked_at=now - timedelta(days=5),
                scheduled_at=now - timedelta(days=5),
                status="up",
                http_status_code=200,
                total_time_ms=Decimal("25.00"),
                is_simulated=False,
            )
        )

        # Simulated failing check should NOT pollute real overview
        session.add(
            MonitorCheck(
                monitor_id=sim_mon.id,
                checked_at=now - timedelta(minutes=1),
                scheduled_at=now - timedelta(minutes=1),
                status="down",
                http_status_code=503,
                total_time_ms=Decimal("1000.00"),
                is_simulated=True,
            )
        )

        # Incident with 30s MTTD and 120s MTTR
        session.add(
            Incident(
                monitor_id=real_mon.id,
                status="resolved",
                severity="major",
                title="Brief outage",
                failure_summary="500",
                started_at=now - timedelta(minutes=40),
                acknowledged_at=now - timedelta(minutes=39, seconds=30),
                resolved_at=now - timedelta(minutes=38),
                downtime_seconds=120,
                is_simulated=False,
            )
        )
        await session.flush()

        svc = AnalyticsService(session)
        overview_real = await svc.get_overview(user, include_simulated=False)
        assert overview_real.total_monitors == 1
        assert overview_real.overall_availability_24h == 90.0

        overview_all = await svc.get_overview(user, include_simulated=True)
        assert overview_all.total_monitors == 2
        assert overview_all.overall_availability_24h is not None
        assert overview_all.overall_availability_24h < 90.0

        mon_stats = await svc.get_monitor_analytics(user, real_mon.id, window="24h")
        assert mon_stats.uptime_24h == 90.0
        assert mon_stats.uptime_7d == 90.91
        assert mon_stats.p50_latency_ms == 55.0
        assert mon_stats.p95_latency_ms is not None and mon_stats.p95_latency_ms > 200.0
        assert mon_stats.p99_latency_ms is not None and mon_stats.p99_latency_ms > 400.0
        assert mon_stats.incident_frequency == 1
        assert mon_stats.mttd_seconds == 30.0
        assert mon_stats.mttr_seconds == 120.0
        assert mon_stats.total_downtime_seconds == 120
    finally:
        await session.close()
        await engine.dispose()


async def test_alert_service_cooldown_tls_and_email_delivery(tmp_path: Any) -> None:
    engine, session, user, real_mon, _ = await _seed_analytics_db(tmp_path)
    sent_emails: list[dict[str, str]] = []
    settings = Settings(
        watchdog_env="test",
        jwt_secret_key="test-jwt-secret-key-at-least-32-bytes-long",
        smtp_host="smtp.example.local",
        smtp_port=587,
    )
    try:
        rule_down = AlertRule(
            user_id=user.id,
            monitor_id=real_mon.id,
            rule_type="monitor_down",
            channel="email",
            target_config={"email": "oncall@example.com"},
            cooldown_minutes=15,
        )
        rule_tls = AlertRule(
            user_id=user.id,
            monitor_id=real_mon.id,
            rule_type="tls_expiring",
            channel="in_app",
            target_config={},
            threshold_value=14,
            cooldown_minutes=60,
        )
        session.add_all([rule_down, rule_tls])
        await session.flush()

        svc = AlertService(
            session,
            settings,
            email_sender=lambda _cfg, **kw: sent_emails.append(kw),
        )
        now = datetime.now(UTC)
        inc = Incident(
            monitor_id=real_mon.id,
            status="open",
            severity="critical",
            title="Core API is down",
            failure_summary="503",
            started_at=now,
        )
        session.add(inc)
        await session.flush()

        check = MonitorCheck(
            monitor_id=real_mon.id,
            checked_at=now,
            scheduled_at=now,
            status="down",
            http_status_code=503,
            total_time_ms=Decimal("100.00"),
            tls_expires_at=now + timedelta(days=5),
        )
        real_mon.current_status = "down"

        notifs1 = await svc.evaluate_check_alerts(
            monitor=real_mon, check=check, incident=inc, previous_status="operational"
        )
        assert len(notifs1) == 2
        assert len(sent_emails) == 1
        assert sent_emails[0]["to_email"] == "oncall@example.com"

        # Second evaluation inside cooldown does NOT re-send TLS warning
        notifs2 = await svc.evaluate_check_alerts(
            monitor=real_mon, check=check, incident=inc, previous_status="down"
        )
        assert len(notifs2) == 0
    finally:
        await session.close()
        await engine.dispose()


async def test_analytics_and_alerts_api_endpoints(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "alerts@example.com",
            "full_name": "Alerts Owner",
            "password": "SuperSecurePassword123!",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    mon = await client.post(
        "/api/v1/monitors",
        headers=headers,
        json={"name": "Alerted Service", "url": "https://svc.example.com", "failure_threshold": 1},
    )
    mon_id = mon.json()["id"]

    # Create in-app alert rule for monitor_down
    rule = await client.post(
        "/api/v1/alerts/rules",
        headers=headers,
        json={
            "monitor_id": mon_id,
            "rule_type": "monitor_down",
            "channel": "in_app",
            "cooldown_minutes": 15,
        },
    )
    assert rule.status_code == 201
    rule_id = rule.json()["id"]

    # Trigger failing probe -> fires incident + in-app notification
    monkeypatch.setattr(
        "app.services.probe_service.PinnedAsyncTransport",
        lambda _ip, _m, verify_tls=True: httpx.MockTransport(lambda _r: httpx.Response(500)),
    )
    trig = await client.post(f"/api/v1/monitors/{mon_id}/trigger", headers=headers)
    assert trig.status_code == 200

    notifs = await client.get("/api/v1/alerts/notifications", headers=headers)
    assert notifs.status_code == 200
    items = notifs.json()["items"]
    assert len(items) == 1
    notif_id = items[0]["id"]
    assert items[0]["delivery_status"] == "sent"

    ack = await client.post(f"/api/v1/alerts/notifications/{notif_id}/acknowledge", headers=headers)
    assert ack.status_code == 200
    assert ack.json()["acknowledged_at"] is not None

    # Analytics endpoints reflect the recorded check
    overview = await client.get("/api/v1/analytics/overview", headers=headers)
    assert overview.status_code == 200
    assert overview.json()["down"] == 1
    assert overview.json()["overall_availability_24h"] == 0.0

    mon_ana = await client.get(f"/api/v1/analytics/monitors/{mon_id}?window=7d", headers=headers)
    assert mon_ana.status_code == 200
    assert mon_ana.json()["incident_frequency"] == 1

    # Toggle and delete rule
    toggled = await client.patch(
        f"/api/v1/alerts/rules/{rule_id}", headers=headers, json={"is_enabled": False}
    )
    assert toggled.status_code == 200
    assert toggled.json()["is_enabled"] is False
    deleted = await client.delete(f"/api/v1/alerts/rules/{rule_id}", headers=headers)
    assert deleted.status_code == 204
