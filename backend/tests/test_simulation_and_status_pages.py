"""Tests for Simulation Lab and Public Status Pages."""

import httpx


async def test_simulation_lab_scenario_switching_and_analytics_isolation(
    client: httpx.AsyncClient,
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "sim@example.com",
            "full_name": "Sim User",
            "password": "SuperSecurePassword123!",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Create simulated outage monitor -> immediately executes check and opens simulated incident
    sim = await client.post(
        "/api/v1/simulation/monitors",
        headers=headers,
        json={
            "name": "Payment Gateway Sim",
            "scenario": "outage",
            "failure_threshold": 1,
            "recovery_threshold": 1,
            "run_initial_check": True,
        },
    )
    assert sim.status_code == 201
    sim_data = sim.json()
    assert sim_data["is_simulated"] is True
    assert sim_data["current_status"] == "down"
    sim_id = sim_data["id"]

    # Simulated incident exists
    inc_sim = await client.get("/api/v1/incidents?is_simulated=true", headers=headers)
    assert inc_sim.status_code == 200
    assert len(inc_sim.json()["items"]) == 1

    # Switch scenario to recovery -> check passes and incident resolves
    rec = await client.post(
        f"/api/v1/simulation/monitors/{sim_id}/scenario",
        headers=headers,
        json={"scenario": "recovery", "run_check_now": True},
    )
    assert rec.status_code == 200
    assert rec.json()["current_status"] == "operational"

    inc_resolved = await client.get("/api/v1/incidents?status=resolved", headers=headers)
    assert len(inc_resolved.json()["items"]) == 1

    # Real overview analytics (include_simulated=false) remains completely clean
    overview = await client.get("/api/v1/analytics/overview", headers=headers)
    assert overview.status_code == 200
    assert overview.json()["total_monitors"] == 0

    # Target simulator endpoint returns expected status code
    target_503 = await client.get("/api/v1/simulation/targets/http_503")
    assert target_503.status_code == 503


async def test_public_status_page_lifecycle_and_data_sanitization(
    client: httpx.AsyncClient,
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "status@example.com",
            "full_name": "Status Owner",
            "password": "SuperSecurePassword123!",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    mon = await client.post(
        "/api/v1/monitors",
        headers=headers,
        json={
            "name": "Internal Secret Endpoint",
            "url": "https://secret-internal.example.com/private-path?token=abc",
            "headers": {"Authorization": "Bearer super-secret"},
        },
    )
    mon_id = mon.json()["id"]

    # Create private status page
    created = await client.post(
        "/api/v1/status-pages",
        headers=headers,
        json={
            "slug": "acme-status",
            "title": "Acme Platform Status",
            "description": "Live availability for core services",
            "is_public": False,
            "monitors": [
                {
                    "monitor_id": mon_id,
                    "group_name": "Core APIs",
                    "display_name": "Public Gateway",
                    "display_order": 0,
                }
            ],
            "maintenance_announcements": [
                {
                    "title": "DB Maintenance",
                    "message": "Planned upgrade window",
                    "status": "scheduled",
                }
            ],
        },
    )
    assert created.status_code == 201
    page_id = created.json()["id"]

    # Duplicate slug returns 409
    dup = await client.post(
        "/api/v1/status-pages",
        headers=headers,
        json={"slug": "acme-status", "title": "Duplicate"},
    )
    assert dup.status_code == 409

    # Private page returns 404 publicly
    priv_get = await client.get("/api/v1/status-pages/public/acme-status")
    assert priv_get.status_code == 404

    # Publish page
    pub = await client.patch(
        f"/api/v1/status-pages/{page_id}",
        headers=headers,
        json={"is_public": True},
    )
    assert pub.status_code == 200

    # Public endpoint works unauthenticated and NEVER leaks monitor URL or secrets
    public_resp = await client.get("/api/v1/status-pages/public/acme-status")
    assert public_resp.status_code == 200
    body = public_resp.json()
    assert body["title"] == "Acme Platform Status"
    assert body["services"][0]["name"] == "Public Gateway"
    assert body["services"][0]["group_name"] == "Core APIs"
    assert body["maintenance_announcements"][0]["title"] == "DB Maintenance"
    raw_json = public_resp.text
    assert "secret-internal.example.com" not in raw_json
    assert "super-secret" not in raw_json
    assert "status@example.com" not in raw_json
