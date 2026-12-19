"""Tests for SSRF-safe probe engine, IP pinning, redirects, checks API, and scheduler."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpcore
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.models import Base
from app.models.monitor import Monitor
from app.models.user import User
from app.security.crypto import encrypt_headers
from app.security.passwords import hash_password
from app.services.probe_service import NetworkProbeMetrics, PinnedNetworkBackend, ProbeService
from app.worker.scheduler import claim_due_monitors_and_dispatch


class _DummyStream(httpcore.AsyncNetworkStream):
    def __init__(self) -> None:
        self.sni_host: str | None = None

    async def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        return b""

    async def write(self, buffer: bytes, timeout: float | None = None) -> None:
        return None

    async def aclose(self) -> None:
        return None

    async def start_tls(
        self,
        ssl_context: Any,
        server_hostname: str | None = None,
        timeout: float | None = None,
    ) -> httpcore.AsyncNetworkStream:
        self.sni_host = server_hostname
        return self


class _RecordingBackend(httpcore.AsyncNetworkBackend):
    def __init__(self) -> None:
        self.connected_host: str | None = None
        self.connected_port: int | None = None
        self.stream = _DummyStream()

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Any = None,
    ) -> httpcore.AsyncNetworkStream:
        self.connected_host = host
        self.connected_port = port
        return self.stream

    async def connect_unix_socket(
        self, path: str, timeout: float | None = None, socket_options: Any = None
    ) -> httpcore.AsyncNetworkStream:
        raise AssertionError("Should not connect unix socket")

    async def sleep(self, seconds: float) -> None:
        return None


async def test_pinned_network_backend_connects_to_ip_and_preserves_sni() -> None:
    recorder = _RecordingBackend()
    metrics = NetworkProbeMetrics()
    backend = PinnedNetworkBackend("93.184.216.34", metrics, inner=recorder)

    stream = await backend.connect_tcp("api.example.com", 443)
    assert recorder.connected_host == "93.184.216.34"
    assert recorder.connected_port == 443

    await stream.start_tls(None, server_hostname="api.example.com")  # type: ignore[arg-type]
    assert recorder.stream.sni_host == "api.example.com"
    assert metrics.connect_time_ms is not None


async def _make_db_session(tmp_path: Any, name: str) -> tuple[Any, AsyncSession, User]:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / name}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    session = factory()
    user = User(
        email="probe@example.com",
        full_name="Probe Tester",
        password_hash=hash_password("SuperSecurePassword123!"),
    )
    session.add(user)
    await session.flush()
    return engine, session, user


async def test_probe_validates_json_keywords_and_cross_origin_redirects(tmp_path: Any) -> None:
    settings = Settings(
        watchdog_env="test",
        jwt_secret_key="test-jwt-secret-key-at-least-32-bytes-long",
        monitor_max_response_bytes=1024,
    )
    engine, session, user = await _make_db_session(tmp_path, "probe_redirect.db")
    try:
        monitor = Monitor(
            user_id=user.id,
            name="JSON Endpoint",
            url="https://origin.example.com/start",
            expected_status_codes=[200],
            request_headers_encrypted=encrypt_headers(
                {"Authorization": "Bearer secret-val", "X-Custom": "keep-me"}, settings
            ),
            keyword_match="healthy",
            keyword_match_type="contains",
            json_assertions=[{"path": "data.status", "operator": "eq", "expected": "ok"}],
            failure_threshold=2,
        )
        session.add(monitor)
        await session.flush()

        seen_headers: list[dict[str, str]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen_headers.append({k.lower(): v for k, v in request.headers.items()})
            if str(request.url) == "https://origin.example.com/start":
                return httpx.Response(302, headers={"Location": "https://cdn.example.net/final"})
            return httpx.Response(200, json={"status": "healthy", "data": {"status": "ok"}})

        service = ProbeService(
            session,
            settings,
            resolver_fn=lambda _h: ["93.184.216.34"],
            transport_factory=lambda _ip, _m, _v: httpx.MockTransport(handler),
        )
        check = await service.execute_probe(monitor)

        assert check.status == "up"
        assert check.http_status_code == 200
        assert check.redirect_count == 1
        assert monitor.current_status == "operational"
        assert "authorization" in seen_headers[0]
        assert "authorization" not in seen_headers[1]
        assert seen_headers[1].get("x-custom") == "keep-me"
    finally:
        await session.close()
        await engine.dispose()


async def test_probe_blocks_ssrf_redirect_and_oversized_response_and_timeout(
    tmp_path: Any,
) -> None:
    settings = Settings(
        watchdog_env="test",
        jwt_secret_key="test-jwt-secret-key-at-least-32-bytes-long",
        monitor_max_response_bytes=1024,
    )
    engine, session, user = await _make_db_session(tmp_path, "probe_edge.db")
    try:
        # 1. SSRF redirect to cloud metadata
        ssrf_mon = Monitor(user_id=user.id, name="SSRF Hop", url="https://public.example.com/go")
        session.add(ssrf_mon)
        await session.flush()

        def ssrf_resolver(host: str) -> list[str]:
            return ["169.254.169.254"] if host == "169.254.169.254" else ["93.184.216.34"]

        svc_ssrf = ProbeService(
            session,
            settings,
            resolver_fn=ssrf_resolver,
            transport_factory=lambda _ip, _m, _v: httpx.MockTransport(
                lambda _req: httpx.Response(
                    302, headers={"Location": "http://169.254.169.254/latest/meta-data/"}
                )
            ),
        )
        ssrf_check = await svc_ssrf.execute_probe(ssrf_mon)
        assert ssrf_check.status == "down"
        assert ssrf_check.error_category == "ssrf_blocked"

        # 2. Oversized body (> 1024 bytes)
        big_mon = Monitor(
            user_id=user.id, name="Oversized", url="https://big.example.com", failure_threshold=2
        )
        session.add(big_mon)
        await session.flush()

        svc_big = ProbeService(
            session,
            settings,
            resolver_fn=lambda _h: ["93.184.216.34"],
            transport_factory=lambda _ip, _m, _v: httpx.MockTransport(
                lambda _req: httpx.Response(200, content=b"x" * 2048)
            ),
        )
        big_check = await svc_big.execute_probe(big_mon)
        assert big_check.status == "down"
        assert big_check.error_category == "response_too_large"
        # Single failure should not flip to down when failure_threshold == 2
        assert big_mon.current_status != "down"

        # 3. Timeout triggers threshold on consecutive failures
        def raise_timeout(_req: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("timed out")

        svc_timeout = ProbeService(
            session,
            settings,
            resolver_fn=lambda _h: ["93.184.216.34"],
            transport_factory=lambda _ip, _m, _v: httpx.MockTransport(raise_timeout),
        )
        t_check = await svc_timeout.execute_probe(big_mon)
        assert t_check.error_category == "timeout"
        assert big_mon.consecutive_failures == 2
        assert big_mon.current_status == "down"
    finally:
        await session.close()
        await engine.dispose()


async def test_scheduler_claims_due_monitors_once(tmp_path: Any) -> None:
    engine, session, user = await _make_db_session(tmp_path, "scheduler.db")
    try:
        past = datetime.now(UTC) - timedelta(seconds=30)
        future = datetime.now(UTC) + timedelta(minutes=5)
        due_mon = Monitor(
            user_id=user.id,
            name="Due",
            url="https://due.example.com",
            interval_seconds=60,
            is_active=True,
            next_check_at=past,
        )
        later_mon = Monitor(
            user_id=user.id,
            name="Later",
            url="https://later.example.com",
            interval_seconds=60,
            is_active=True,
            next_check_at=future,
        )
        session.add_all([due_mon, later_mon])
        await session.commit()

        dispatched: list[tuple[str, str]] = []
        count1 = await claim_due_monitors_and_dispatch(
            session, dispatch_fn=lambda mid, ts: dispatched.append((mid, ts))
        )
        assert count1 == 1
        assert dispatched[0][0] == str(due_mon.id)

        # Second immediate poll dispatches zero duplicates because next_check_at advanced
        count2 = await claim_due_monitors_and_dispatch(
            session, dispatch_fn=lambda mid, ts: dispatched.append((mid, ts))
        )
        assert count2 == 0

        refreshed = (
            await session.execute(select(Monitor).where(Monitor.id == due_mon.id))
        ).scalar_one()
        next_at = (
            refreshed.next_check_at.replace(tzinfo=UTC)
            if refreshed.next_check_at.tzinfo is None
            else refreshed.next_check_at
        )
        assert next_at > datetime.now(UTC)
    finally:
        await session.close()
        await engine.dispose()


async def test_trigger_and_check_history_endpoints(client: httpx.AsyncClient) -> None:
    demo = await client.post("/api/v1/auth/demo")
    assert demo.status_code == 200
    headers = {"Authorization": f"Bearer {demo.json()['access_token']}"}

    monitors_resp = await client.get("/api/v1/monitors", headers=headers)
    sim_monitor_id = monitors_resp.json()["items"][0]["id"]

    # Trigger immediate check on seeded simulated monitor
    trig = await client.post(f"/api/v1/monitors/{sim_monitor_id}/trigger", headers=headers)
    assert trig.status_code == 200
    trig_body = trig.json()
    assert trig_body["mode"] == "immediate"
    assert trig_body["check"]["status"] in {"up", "degraded"}
    check_id = trig_body["check"]["id"]

    # Second trigger gives 2 checks for cursor pagination
    trig2 = await client.post(f"/api/v1/monitors/{sim_monitor_id}/trigger", headers=headers)
    assert trig2.status_code == 200

    page1 = await client.get(f"/api/v1/monitors/{sim_monitor_id}/checks?limit=1", headers=headers)
    assert page1.status_code == 200
    assert page1.json()["has_more"] is True
    cursor = page1.json()["next_cursor"]

    page2 = await client.get(
        f"/api/v1/monitors/{sim_monitor_id}/checks?limit=1&cursor={cursor}",
        headers=headers,
    )
    assert page2.status_code == 200
    assert len(page2.json()["items"]) == 1
    assert page2.json()["items"][0]["id"] == check_id

    detail = await client.get(f"/api/v1/checks/{check_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["monitor_id"] == sim_monitor_id

    # Cross-user check access returns 404
    other_demo = await client.post("/api/v1/auth/demo")
    other_headers = {"Authorization": f"Bearer {other_demo.json()['access_token']}"}
    cross = await client.get(f"/api/v1/checks/{check_id}", headers=other_headers)
    assert cross.status_code == 404
    assert UUID(sim_monitor_id)
