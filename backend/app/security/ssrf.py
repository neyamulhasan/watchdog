"""SSRF protection for user-supplied monitor URLs and resolved IP addresses."""

import ipaddress
from collections.abc import Callable
from urllib.parse import urlsplit

import dns.exception
import dns.resolver
from fastapi import status

from app.core.exceptions import AppError

IPAddr = ipaddress.IPv4Address | ipaddress.IPv6Address
IPNet = ipaddress.IPv4Network | ipaddress.IPv6Network

BLOCKED_NETWORKS: tuple[IPNet, ...] = (
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.0.0.0/24"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("224.0.0.0/4"),
    ipaddress.ip_network("240.0.0.0/4"),
    ipaddress.ip_network("::/128"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
    ipaddress.ip_network("ff00::/8"),
)

BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata.google.internal",
        "metadata.goog",
    }
)


def is_ip_blocked(raw_ip: str) -> bool:
    """Return True if an IPv4 or IPv6 address belongs to a restricted internal range."""
    addr: IPAddr = ipaddress.ip_address(raw_ip)
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped
    if addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_multicast:
        return True
    if addr.is_reserved or addr.is_unspecified:
        return True
    return any(addr in network for network in BLOCKED_NETWORKS)


def resolve_dns_records(hostname: str) -> dict[str, list[str]]:
    """Resolve A, AAAA, and CNAME records for Network Intelligence diagnostics."""
    records: dict[str, list[str]] = {"a": [], "aaaa": [], "cname": []}
    resolver = dns.resolver.Resolver()
    resolver.lifetime = 3.0
    for rtype, key in (("A", "a"), ("AAAA", "aaaa"), ("CNAME", "cname")):
        try:
            answers = resolver.resolve(hostname, rtype)
            records[key] = [record.to_text().rstrip(".") for record in answers]
        except dns.resolver.NoAnswer, dns.resolver.NXDOMAIN, dns.exception.Timeout:
            continue
        except dns.exception.DNSException:
            continue
    return records


def resolve_host_ips(hostname: str) -> list[str]:
    """Resolve A and AAAA records for a hostname using dnspython."""
    resolved: list[str] = []
    resolver = dns.resolver.Resolver()
    resolver.lifetime = 3.0
    for rtype in ("A", "AAAA"):
        try:
            answers = resolver.resolve(hostname, rtype)
            for record in answers:
                resolved.append(record.to_text())
        except dns.resolver.NoAnswer, dns.resolver.NXDOMAIN, dns.exception.Timeout:
            continue
        except dns.exception.DNSException:
            continue
    return resolved


def validate_public_url(
    url: str,
    *,
    resolver_fn: Callable[[str], list[str]] | None = None,
    require_dns_resolution: bool = True,
) -> list[str]:
    """Validate URL scheme, hostname, and resolved IPs against SSRF attacks."""
    parsed = urlsplit(url.strip())
    if parsed.scheme.lower() not in {"http", "https"}:
        raise AppError(
            code="SSRF_TARGET_BLOCKED",
            message="Only HTTP and HTTPS targets are permitted.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=[{"field": "url", "reason": "Scheme must be http or https"}],
        )
    if parsed.username is not None or parsed.password is not None:
        raise AppError(
            code="SSRF_TARGET_BLOCKED",
            message="Embedded credentials in URLs are forbidden.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=[{"field": "url", "reason": "Remove username/password from URL"}],
        )
    hostname = (parsed.hostname or "").rstrip(".").lower()
    if not hostname:
        raise AppError(
            code="SSRF_TARGET_BLOCKED",
            message="Target URL must include a valid hostname.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=[{"field": "url", "reason": "Missing hostname"}],
        )
    if (
        hostname in BLOCKED_HOSTNAMES
        or hostname.endswith(".localhost")
        or hostname.endswith(".local")
        or hostname.endswith(".internal")
    ):
        raise AppError(
            code="SSRF_TARGET_BLOCKED",
            message="Monitoring local or internal hostnames is forbidden.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=[{"field": "url", "reason": f"Blocked hostname: {hostname}"}],
        )

    # Check if hostname is already an IP literal.
    try:
        ipaddress.ip_address(hostname)
    except ValueError:
        resolve = resolver_fn or resolve_host_ips
        ips = resolve(hostname)
        if require_dns_resolution and not ips:
            raise AppError(
                code="SSRF_TARGET_BLOCKED",
                message="Hostname could not be resolved via DNS.",
                status_code=status.HTTP_400_BAD_REQUEST,
                details=[{"field": "url", "reason": f"DNS resolution failed for {hostname}"}],
            ) from None
    else:
        ips = [hostname]

    for ip in ips:
        if is_ip_blocked(ip):
            raise AppError(
                code="SSRF_TARGET_BLOCKED",
                message="Target resolves to a restricted private, loopback, or metadata IP range.",
                status_code=status.HTTP_400_BAD_REQUEST,
                details=[{"field": "url", "reason": f"Blocked IP address: {ip}"}],
            )
    return ips
