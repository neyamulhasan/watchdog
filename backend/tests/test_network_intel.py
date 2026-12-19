"""Tests for deterministic Network Intelligence rules and API endpoints."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import httpx
import pytest

from app.models.monitor import Monitor
from app.models.monitor_check import MonitorCheck
from app.services.network_intel_service import build_deterministic_findings


def test_deterministic_diagnostic_rules_detect_tls_dns_redirect_and_http_issues() -> None:
    now = datetime.now(UTC)
    http_mon = Monitor(user_id=uuid4(), name="Legacy Site", url="http://legacy.example.com")
    _, no_check_findings = build_deterministic_findings(http_mon, None, now=now)
    codes = {f.code for f in no_check_findings}
    assert "HTTP_NOT_ENCRYPTED" in codes
    assert "NO_CHECKS_YET" in codes

    https_mon = Monitor(user_id=uuid4(), name="Secure API", url="https://api.example.com")
    degraded_check = MonitorCheck(
        monitor_id=https_mon.id,
        checked_at=now,
        scheduled_at=now,
        status="up",
        http_status_code=200,
        dns_time_ms=Decimal("260.00"),
        connect_time_ms=Decimal("40.00"),
        tls_time_ms=Decimal("450.00"),
        ttfb_ms=Decimal("920.00"),
        total_time_ms=Decimal("1670.00"),
        redirect_count=4,
        tls_valid=True,
        tls_expires_at=now + timedelta(days=5),
    )
    days_left, warn_findings = build_deterministic_findings(https_mon, degraded_check, now=now)
    assert days_left in {4, 5}
    warn_codes = {f.code for f in warn_findings}
    assert {
        "TLS_EXPIRING_SOON",
        "HIGH_REDIRECT_COUNT",
        "SLOW_DNS_RESOLUTION",
        "SLOW_TLS_HANDSHAKE",
        "HIGH_TTFB",
    }.issubset(warn_codes)

    expired_check = MonitorCheck(
        monitor_id=https_mon.id,
        checked_at=now,
        scheduled_at=now,
        status="down",
        http_status_code=None,
        total_time_ms=Decimal("80.00"),
        tls_valid=False,
        tls_expires_at=now - timedelta(days=2),
        error_category="tls_error",
        error_message="Certificate expired",
    )
    _, crit_findings = build_deterministic_findings(https_mon, expired_check, now=now)
    crit_codes = {f.code for f in crit_findings}
    assert {"PROBE_FAILURE", "TLS_INVALID", "TLS_EXPIRED"}.issubset(crit_codes)

    healthy_check = MonitorCheck(
        monitor_id=https_mon.id,
        checked_at=now,
        scheduled_at=now,
        status="up",
        http_status_code=200,
        dns_time_ms=Decimal("8.00"),
        connect_time_ms=Decimal("14.00"),
        tls_time_ms=Decimal("22.00"),
        ttfb_ms=Decimal("45.00"),
        total_time_ms=Decimal("60.00"),
        redirect_count=0,
        tls_valid=True,
        tls_expires_at=now + timedelta(days=60),
    )
    _, healthy_findings = build_deterministic_findings(https_mon, healthy_check, now=now)
    assert [f.code for f in healthy_findings] == ["HEALTHY_CONNECTION"]


async def test_network_intelligence_api_and_on_demand_inspect(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    demo = await client.post("/api/v1/auth/demo")
    headers = {"Authorization": f"Bearer {demo.json()['access_token']}"}
    monitors = await client.get("/api/v1/monitors", headers=headers)
    sim_id = next(
        m["id"] for m in monitors.json()["items"] if m["name"] == "Sample API Gateway (Simulated)"
    )

    # Initial read before checks shows NO_CHECKS_YET
    initial = await client.get(f"/api/v1/network-intelligence/{sim_id}", headers=headers)
    assert initial.status_code == 200
    assert any(f["code"] == "NO_CHECKS_YET" for f in initial.json()["findings"])

    # Inspect executes live/simulated probe and populates DNS/TLS/timing findings
    monkeypatch.setattr(
        "app.services.network_intel_service.resolve_dns_records",
        lambda _h: {"a": ["203.0.113.10"], "aaaa": [], "cname": []},
    )
    inspected = await client.post(f"/api/v1/network-intelligence/{sim_id}/inspect", headers=headers)
    assert inspected.status_code == 200
    body = inspected.json()
    assert body["http_status_code"] == 200
    assert body["resolved_ip"] == "203.0.113.10"
    assert body["timing"]["total_time_ms"] > 0
    assert body["findings"][0]["code"] == "HEALTHY_CONNECTION"

    # Cross-tenant access returns 404
    other_demo = await client.post("/api/v1/auth/demo")
    other_headers = {"Authorization": f"Bearer {other_demo.json()['access_token']}"}
    cross = await client.get(f"/api/v1/network-intelligence/{sim_id}", headers=other_headers)
    assert cross.status_code == 404
