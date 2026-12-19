"""Symmetric Fernet encryption for sensitive monitor request headers."""

import base64
import hashlib
import json

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import Settings, get_settings

SENSITIVE_HEADER_NAMES = frozenset(
    {
        "authorization",
        "proxy-authorization",
        "x-api-key",
        "cookie",
        "set-cookie",
        "x-auth-token",
    }
)


def _get_fernet(settings: Settings | None = None) -> Fernet:
    cfg = settings or get_settings()
    if cfg.credentials_encryption_key:
        return Fernet(cfg.credentials_encryption_key.encode("utf-8"))
    if cfg.watchdog_env == "production":
        raise RuntimeError("CREDENTIALS_ENCRYPTION_KEY must be set in production.")
    # Derive deterministic dev/test Fernet key from jwt_secret_key when omitted locally.
    digest = hashlib.sha256(cfg.jwt_secret_key.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_headers(headers: dict[str, str] | None, settings: Settings | None = None) -> str | None:
    """Encrypt a monitor header mapping into a Fernet token."""
    if not headers:
        return None
    payload = json.dumps(headers, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return _get_fernet(settings).encrypt(payload).decode("utf-8")


def decrypt_headers(token: str | None, settings: Settings | None = None) -> dict[str, str]:
    """Decrypt stored monitor headers."""
    if not token:
        return {}
    try:
        raw = _get_fernet(settings).decrypt(token.encode("utf-8"))
        parsed = json.loads(raw.decode("utf-8"))
        if isinstance(parsed, dict):
            return {str(k): str(v) for k, v in parsed.items()}
    except InvalidToken, ValueError:
        return {}
    return {}


def mask_headers(headers: dict[str, str]) -> dict[str, str]:
    """Mask sensitive header values before returning monitor details via the API."""
    masked: dict[str, str] = {}
    for key, value in headers.items():
        if (
            key.lower() in SENSITIVE_HEADER_NAMES
            or "token" in key.lower()
            or "secret" in key.lower()
        ):
            masked[key] = "***"
        else:
            masked[key] = value
    return masked
