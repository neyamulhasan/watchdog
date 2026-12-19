"""Tests for monitor CRUD, header masking, and cross-tenant isolation."""

from httpx import AsyncClient


async def _register_user(client: AsyncClient, email: str) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Monitor Tester",
            "password": "SuperSecurePassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def test_monitor_crud_masks_sensitive_headers_and_isolates_tenants(
    client: AsyncClient,
) -> None:
    user_a_headers = await _register_user(client, "owner@example.com")
    user_b_headers = await _register_user(client, "other@example.com")

    created = await client.post(
        "/api/v1/monitors",
        headers=user_a_headers,
        json={
            "name": "Public API",
            "url": "https://api.example.com/v1/health",
            "headers": {
                "Authorization": "Bearer top-secret-token",
                "Accept": "application/json",
            },
        },
    )
    assert created.status_code == 201
    data = created.json()
    monitor_id = data["id"]
    assert data["headers"]["Authorization"] == "***"
    assert data["headers"]["Accept"] == "application/json"

    # Cross-user access returns 404 (prevents ID enumeration)
    cross_get = await client.get(f"/api/v1/monitors/{monitor_id}", headers=user_b_headers)
    assert cross_get.status_code == 404

    # Pause & Resume
    paused = await client.post(f"/api/v1/monitors/{monitor_id}/pause", headers=user_a_headers)
    assert paused.status_code == 200
    assert paused.json()["is_active"] is False
    assert paused.json()["current_status"] == "paused"

    resumed = await client.post(f"/api/v1/monitors/{monitor_id}/resume", headers=user_a_headers)
    assert resumed.status_code == 200
    assert resumed.json()["is_active"] is True

    # Update name
    updated = await client.patch(
        f"/api/v1/monitors/{monitor_id}",
        headers=user_a_headers,
        json={"name": "Public API v2"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Public API v2"

    # Delete
    deleted = await client.delete(f"/api/v1/monitors/{monitor_id}", headers=user_a_headers)
    assert deleted.status_code == 204
    missing = await client.get(f"/api/v1/monitors/{monitor_id}", headers=user_a_headers)
    assert missing.status_code == 404
