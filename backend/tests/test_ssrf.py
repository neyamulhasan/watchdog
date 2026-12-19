"""Tests for SSRF URL, hostname, and resolved IP blocking."""

import pytest

from app.core.exceptions import AppError
from app.security.ssrf import validate_public_url


@pytest.mark.parametrize(
    "blocked_url",
    [
        "file:///etc/passwd",
        "ftp://example.com/file",
        "http://user:pass@example.com/",
        "http://localhost:8000/health",
        "http://sub.localhost/",
        "http://db.internal/",
        "http://127.0.0.1:5432/",
        "http://0.0.0.0/",
        "http://10.0.0.1/",
        "http://172.16.5.4/",
        "http://192.168.1.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",
    ],
)
def test_blocks_unsafe_urls_and_ip_literals(blocked_url: str) -> None:
    with pytest.raises(AppError) as exc_info:
        validate_public_url(blocked_url, resolver_fn=lambda _h: ["93.184.216.34"])
    assert exc_info.value.code == "SSRF_TARGET_BLOCKED"


def test_blocks_domain_resolving_to_private_ip() -> None:
    with pytest.raises(AppError) as exc_info:
        validate_public_url(
            "https://rebind.attacker.example",
            resolver_fn=lambda _h: ["10.20.30.40"],
        )
    assert exc_info.value.code == "SSRF_TARGET_BLOCKED"


def test_allows_public_http_and_https_targets() -> None:
    ips = validate_public_url(
        "https://example.com/status",
        resolver_fn=lambda _h: ["93.184.216.34"],
    )
    assert ips == ["93.184.216.34"]
