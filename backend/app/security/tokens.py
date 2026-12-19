"""JWT access tokens, opaque refresh tokens, and API key hashing."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt

from app.core.config import Settings, get_settings


def create_access_token(
    user_id: UUID,
    role: str,
    settings: Settings | None = None,
) -> str:
    """Issue a short-lived signed JWT access token."""
    cfg = settings or get_settings()
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=cfg.access_token_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, cfg.jwt_secret_key, algorithm=cfg.jwt_algorithm)


def decode_access_token(token: str, settings: Settings | None = None) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    cfg = settings or get_settings()
    decoded = jwt.decode(
        token,
        cfg.jwt_secret_key,
        algorithms=[cfg.jwt_algorithm],
        options={"require": ["sub", "exp", "type"]},
    )
    if decoded.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return dict(decoded)


def generate_refresh_token() -> str:
    """Generate a high-entropy opaque refresh token."""
    return secrets.token_urlsafe(32)


def generate_api_key() -> tuple[str, str, str]:
    """Return `(plaintext_key, key_prefix, sha256_hash)` for a new API key."""
    prefix = secrets.token_hex(4)
    secret = secrets.token_urlsafe(24)
    full_key = f"wd_live_{prefix}_{secret}"
    return full_key, f"wd_live_{prefix}", sha256_digest(full_key)


def sha256_digest(value: str) -> str:
    """Compute hex SHA-256 digest for tokens and API keys."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
