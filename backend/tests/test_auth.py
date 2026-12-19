"""Tests for authentication, refresh rotation, demo mode, and API keys."""

from httpx import AsyncClient


async def test_register_login_refresh_logout_flow(client: AsyncClient) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "Dev@Example.com",
            "full_name": "Alex Rivera",
            "password": "SuperSecurePassword123!",
        },
    )
    assert reg.status_code == 201
    body = reg.json()
    assert body["user"]["email"] == "dev@example.com"
    assert body["access_token"]
    assert "refresh_token" in reg.cookies

    # Duplicate email returns 409 Conflict
    dup = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "dev@example.com",
            "full_name": "Alex Rivera",
            "password": "SuperSecurePassword123!",
        },
    )
    assert dup.status_code == 409
    assert dup.json()["code"] == "CONFLICT_ALREADY_EXISTS"

    # Profile read works with Bearer token
    me = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["full_name"] == "Alex Rivera"

    # Refresh rotates cookie and issues new access token
    old_cookie = reg.cookies["refresh_token"]
    ref = await client.post("/api/v1/auth/refresh")
    assert ref.status_code == 200
    assert ref.json()["access_token"]
    assert ref.cookies["refresh_token"] != old_cookie

    # Reusing the old rotated refresh token is rejected
    client.cookies.set("refresh_token", old_cookie)
    stale = await client.post("/api/v1/auth/refresh")
    assert stale.status_code == 401

    # Logout clears session
    out = await client.post("/api/v1/auth/logout")
    assert out.status_code == 204


async def test_account_locks_after_repeated_failures(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "lock@example.com",
            "full_name": "Lock User",
            "password": "SuperSecurePassword123!",
        },
    )
    for _ in range(5):
        bad = await client.post(
            "/api/v1/auth/login",
            json={"email": "lock@example.com", "password": "wrong-password"},
        )
        assert bad.status_code == 401

    locked = await client.post(
        "/api/v1/auth/login",
        json={"email": "lock@example.com", "password": "SuperSecurePassword123!"},
    )
    assert locked.status_code == 423
    assert locked.json()["code"] == "ACCOUNT_LOCKED"


async def test_demo_login_and_api_key_lifecycle(client: AsyncClient) -> None:
    demo = await client.post("/api/v1/auth/demo")
    assert demo.status_code == 200
    token = demo.json()["access_token"]
    assert demo.json()["user"]["is_demo"] is True
    headers = {"Authorization": f"Bearer {token}"}

    # Demo user gets seeded monitors immediately
    monitors = await client.get("/api/v1/monitors", headers=headers)
    assert monitors.status_code == 200
    assert monitors.json()["total"] == 2

    # Demo monitor limit is enforced (limit = 3 in test_settings, 2 seeded -> 1 more allowed)
    ok_create = await client.post(
        "/api/v1/monitors",
        headers=headers,
        json={"name": "Third Monitor", "url": "https://example.com"},
    )
    assert ok_create.status_code == 201

    blocked_create = await client.post(
        "/api/v1/monitors",
        headers=headers,
        json={"name": "Fourth Monitor", "url": "https://example.org"},
    )
    assert blocked_create.status_code == 403
    assert blocked_create.json()["code"] == "DEMO_LIMIT_REACHED"

    # API key creation + read-only scope check
    key_resp = await client.post(
        "/api/v1/users/me/api-keys",
        headers=headers,
        json={"name": "CI Read Key", "scopes": ["monitors:read"]},
    )
    assert key_resp.status_code == 201
    secret = key_resp.json()["secret_key"]
    key_id = key_resp.json()["id"]

    api_read = await client.get("/api/v1/monitors", headers={"X-API-Key": secret})
    assert api_read.status_code == 200

    api_write = await client.post(
        "/api/v1/monitors",
        headers={"X-API-Key": secret},
        json={"name": "Blocked Write", "url": "https://example.com"},
    )
    assert api_write.status_code == 403

    revoked = await client.delete(f"/api/v1/users/me/api-keys/{key_id}", headers=headers)
    assert revoked.status_code == 204
