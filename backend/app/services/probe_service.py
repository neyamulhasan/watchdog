"""SSRF-safe HTTP/HTTPS probing engine with IP pinning, TLS inspection, and timing."""

import json
import ssl
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpcore
import httpx
from cryptography import x509
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.models.monitor import Monitor
from app.models.monitor_check import MonitorCheck
from app.repositories.check_repo import CheckRepository
from app.security.crypto import SENSITIVE_HEADER_NAMES, decrypt_headers
from app.security.ssrf import resolve_host_ips, validate_public_url
from app.services.alert_service import AlertService
from app.services.incident_service import IncidentService

REDIRECT_STATUS_CODES = frozenset({301, 302, 303, 307, 308})
SIMULATED_SCENARIOS: dict[str, tuple[str, int | None, float, str | None, str | None]] = {
    "http_200": ("up", 200, 42.0, None, None),
    "http_404": ("down", 404, 38.0, "status_mismatch", "Expected HTTP 200, received 404"),
    "http_500": ("down", 500, 61.0, "status_mismatch", "Expected HTTP 200, received 500"),
    "http_503": ("down", 503, 55.0, "status_mismatch", "Service unavailable (503)"),
    "slow": ("degraded", 200, 1450.0, None, None),
    "timeout": ("down", None, 10000.0, "timeout", "Simulated request timeout"),
    "outage": ("down", 503, 85.0, "status_mismatch", "Simulated service outage"),
    "recovery": ("up", 200, 48.0, None, None),
}


@dataclass
class NetworkProbeMetrics:
    """Mutable container populated by the pinned network backend during a probe."""

    connect_time_ms: float | None = None
    tls_time_ms: float | None = None
    tls_valid: bool | None = None
    tls_expires_at: datetime | None = None
    tls_issuer: str | None = None
    resolved_ips: list[str] = field(default_factory=list)


class _TimedTLSStream(httpcore.AsyncNetworkStream):
    """Wraps an httpcore stream to measure TLS handshake latency and extract X.509 cert."""

    def __init__(self, inner: httpcore.AsyncNetworkStream, metrics: NetworkProbeMetrics) -> None:
        self._inner = inner
        self._metrics = metrics

    async def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        return await self._inner.read(max_bytes, timeout=timeout)

    async def write(self, buffer: bytes, timeout: float | None = None) -> None:
        await self._inner.write(buffer, timeout=timeout)

    async def aclose(self) -> None:
        await self._inner.aclose()

    def get_extra_info(self, info: str) -> Any:
        return self._inner.get_extra_info(info)

    async def start_tls(
        self,
        ssl_context: ssl.SSLContext,
        server_hostname: str | None = None,
        timeout: float | None = None,
    ) -> httpcore.AsyncNetworkStream:
        t0 = time.perf_counter()
        tls_stream = await self._inner.start_tls(
            ssl_context, server_hostname=server_hostname, timeout=timeout
        )
        self._metrics.tls_time_ms = round((time.perf_counter() - t0) * 1000, 2)

        ssl_obj = tls_stream.get_extra_info("ssl_object")
        if ssl_obj is not None:
            der_cert = ssl_obj.getpeercert(binary_form=True)
            if der_cert:
                cert = x509.load_der_x509_certificate(der_cert)
                self._metrics.tls_valid = True
                self._metrics.tls_expires_at = cert.not_valid_after_utc
                self._metrics.tls_issuer = cert.issuer.rfc4514_string()[:255]
        return tls_stream


class PinnedNetworkBackend(httpcore.AsyncNetworkBackend):
    """Forces TCP sockets to connect to a validated pinned IP while preserving TLS SNI."""

    def __init__(
        self,
        pinned_ip: str,
        metrics: NetworkProbeMetrics,
        inner: httpcore.AsyncNetworkBackend | None = None,
    ) -> None:
        self._pinned_ip = pinned_ip
        self._metrics = metrics
        self._inner = inner or httpcore.AnyIOBackend()

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Iterable[Any] | None = None,
    ) -> httpcore.AsyncNetworkStream:
        t0 = time.perf_counter()
        stream = await self._inner.connect_tcp(
            self._pinned_ip,
            port,
            timeout=timeout,
            local_address=local_address,
            socket_options=socket_options,
        )
        self._metrics.connect_time_ms = round((time.perf_counter() - t0) * 1000, 2)
        return _TimedTLSStream(stream, self._metrics)

    async def connect_unix_socket(
        self, path: str, timeout: float | None = None, socket_options: Iterable[Any] | None = None
    ) -> httpcore.AsyncNetworkStream:
        raise RuntimeError("Unix domain sockets are forbidden by WatchDog SSRF policy.")

    async def sleep(self, seconds: float) -> None:
        await self._inner.sleep(seconds)


class PinnedAsyncTransport(httpx.AsyncBaseTransport):
    """HTTPX AsyncBaseTransport backed by an IP-pinned httpcore connection pool."""

    def __init__(
        self,
        pinned_ip: str,
        metrics: NetworkProbeMetrics,
        *,
        verify_tls: bool = True,
    ) -> None:
        ssl_context = ssl.create_default_context()
        if not verify_tls:
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE
        self._pool = httpcore.AsyncConnectionPool(
            ssl_context=ssl_context,
            max_connections=4,
            max_keepalive_connections=0,
            http1=True,
            http2=False,
            retries=0,
            network_backend=PinnedNetworkBackend(pinned_ip, metrics),
        )

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        req = httpcore.Request(
            method=request.method,
            url=httpcore.URL(
                scheme=request.url.raw_scheme,
                host=request.url.raw_host,
                port=request.url.port,
                target=request.url.raw_path,
            ),
            headers=request.headers.raw,
            content=request.stream,
            extensions=request.extensions,
        )
        resp = await self._pool.handle_async_request(req)
        assert hasattr(resp.stream, "__aiter__")
        return httpx.Response(
            status_code=resp.status,
            headers=resp.headers,
            stream=resp.stream,  # type: ignore[arg-type]
            extensions=resp.extensions,
        )

    async def aclose(self) -> None:
        await self._pool.aclose()


def _extract_json_path(payload: Any, dotted_path: str) -> tuple[bool, Any]:
    """Walk a dotted JSON path such as `data.status` cleanly."""
    current = payload
    for part in dotted_path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            return False, None
    return True, current


def _evaluate_assertions(
    monitor: Monitor,
    status_code: int,
    body_bytes: bytes,
) -> tuple[str | None, str | None]:
    """Validate status code, keyword match, and JSON assertions against a response."""
    if status_code not in monitor.expected_status_codes:
        return (
            "status_mismatch",
            f"Expected status in {monitor.expected_status_codes}, got {status_code}.",
        )

    text = body_bytes.decode("utf-8", errors="replace")
    if monitor.keyword_match:
        match_type = monitor.keyword_match_type or "contains"
        present = monitor.keyword_match in text
        if match_type == "contains" and not present:
            return "body_mismatch", f"Response body missing keyword '{monitor.keyword_match}'."
        if match_type == "not_contains" and present:
            return "body_mismatch", f"Response body contained forbidden '{monitor.keyword_match}'."

    if monitor.json_assertions:
        try:
            parsed = json.loads(text)
        except ValueError:
            return "json_mismatch", "Response body is not valid JSON."
        for rule in monitor.json_assertions:
            path = str(rule.get("path", ""))
            op = str(rule.get("operator", "eq"))
            expected = rule.get("expected")
            found, actual = _extract_json_path(parsed, path)
            if op == "exists":
                if not found:
                    return "json_mismatch", f"JSON path '{path}' not found."
            elif not found:
                return "json_mismatch", f"JSON path '{path}' missing."
            elif op == "eq" and actual != expected:
                return "json_mismatch", f"JSON path '{path}' expected {expected!r}, got {actual!r}."
            elif op == "neq" and actual == expected:
                return "json_mismatch", f"JSON path '{path}' matched forbidden {expected!r}."
            elif op == "contains" and str(expected) not in str(actual):
                return "json_mismatch", f"JSON path '{path}' missing substring {expected!r}."

    return None, None


def _origin_tuple(url: str) -> tuple[str, str, int | None]:
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    host = (parts.hostname or "").lower()
    port = parts.port or (443 if scheme == "https" else 80)
    return scheme, host, port


def _strip_sensitive_headers(headers: dict[str, str]) -> dict[str, str]:
    return {
        k: v
        for k, v in headers.items()
        if k.lower() not in SENSITIVE_HEADER_NAMES
        and "token" not in k.lower()
        and "secret" not in k.lower()
    }


def _to_decimal(val: float | None) -> Decimal | None:
    if val is None:
        return None
    return Decimal(f"{val:.2f}")


class ProbeService:
    """Executes SSRF-safe HTTP/HTTPS checks and updates monitor state."""

    def __init__(
        self,
        session: AsyncSession,
        settings: Settings | None = None,
        *,
        resolver_fn: Callable[[str], list[str]] | None = None,
        transport_factory: Callable[[str, NetworkProbeMetrics, bool], httpx.AsyncBaseTransport]
        | None = None,
    ) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._resolver_fn = resolver_fn or resolve_host_ips
        self._transport_factory = transport_factory
        self._checks = CheckRepository(session)

    def _apply_monitor_state(
        self, monitor: Monitor, check_status: str, checked_at: datetime
    ) -> None:
        monitor.last_checked_at = checked_at
        if check_status == "down":
            monitor.consecutive_failures += 1
            monitor.consecutive_successes = 0
            if monitor.consecutive_failures >= monitor.failure_threshold:
                monitor.current_status = "down"
        else:
            monitor.consecutive_successes += 1
            monitor.consecutive_failures = 0
            if monitor.current_status == "down":
                if monitor.consecutive_successes >= monitor.recovery_threshold:
                    monitor.current_status = (
                        "degraded" if check_status == "degraded" else "operational"
                    )
            else:
                monitor.current_status = "degraded" if check_status == "degraded" else "operational"

    async def _run_simulated_probe(
        self,
        monitor: Monitor,
        scheduled_at: datetime,
        worker_id: str,
    ) -> MonitorCheck:
        scenario = monitor.simulation_scenario or "http_200"
        status_val, code, total_ms, err_cat, err_msg = SIMULATED_SCENARIOS.get(
            scenario, SIMULATED_SCENARIOS["http_200"]
        )
        checked_at = datetime.now(UTC)
        check = MonitorCheck(
            monitor_id=monitor.id,
            checked_at=checked_at,
            scheduled_at=scheduled_at,
            status=status_val,
            http_status_code=code,
            dns_time_ms=_to_decimal(4.2),
            connect_time_ms=_to_decimal(11.5),
            tls_time_ms=_to_decimal(16.0 if monitor.url.startswith("https://") else None),
            ttfb_ms=_to_decimal(total_ms * 0.8),
            total_time_ms=Decimal(f"{total_ms:.2f}"),
            response_size_bytes=512 if code == 200 else 128,
            resolved_ip="203.0.113.10",
            redirect_count=0,
            redirect_chain=[],
            tls_valid=True if monitor.url.startswith("https://") else None,
            dns_records={"a": ["203.0.113.10"], "aaaa": []},
            error_category=err_cat,
            error_message=err_msg,
            is_simulated=True,
            worker_id=worker_id,
        )
        await self._checks.create(check)
        prev_status = monitor.current_status
        self._apply_monitor_state(monitor, status_val, checked_at)
        incident = await IncidentService(self._session).process_check_outcome(monitor, check)
        await AlertService(self._session, self._settings).evaluate_check_alerts(
            monitor=monitor, check=check, incident=incident, previous_status=prev_status
        )
        return check

    async def execute_probe(
        self,
        monitor: Monitor,
        *,
        scheduled_at: datetime | None = None,
        worker_id: str = "api-on-demand",
    ) -> MonitorCheck:
        """Execute an HTTP/HTTPS check for `monitor`, persist telemetry, and update state."""
        sched = scheduled_at or datetime.now(UTC)
        if monitor.is_simulated:
            return await self._run_simulated_probe(monitor, sched, worker_id)

        headers = decrypt_headers(monitor.request_headers_encrypted, self._settings)
        headers.setdefault("User-Agent", "WatchDogMonitor/1.0")
        current_url = monitor.url
        method = monitor.http_method
        body_payload = monitor.request_body
        timeout_sec = monitor.timeout_ms / 1000.0
        max_bytes = self._settings.monitor_max_response_bytes
        max_hops = min(monitor.max_redirects, 10) if monitor.follow_redirects else 0

        redirect_chain: list[dict[str, Any]] = []
        metrics = NetworkProbeMetrics()
        dns_ms_total = 0.0
        resolved_ips: list[str] = []
        pinned_ip: str | None = None
        http_status: int | None = None
        response_size: int | None = None
        ttfb_ms: float | None = None
        error_category: str | None = None
        error_message: str | None = None
        body_buffer = bytearray()

        overall_t0 = time.perf_counter()
        try:
            for hop in range(max_hops + 1):
                dns_t0 = time.perf_counter()
                resolved_ips = validate_public_url(current_url, resolver_fn=self._resolver_fn)
                dns_ms_total += (time.perf_counter() - dns_t0) * 1000
                pinned_ip = resolved_ips[0]

                transport = (
                    self._transport_factory(pinned_ip, metrics, monitor.verify_tls)
                    if self._transport_factory is not None
                    else PinnedAsyncTransport(pinned_ip, metrics, verify_tls=monitor.verify_tls)
                )

                hop_t0 = time.perf_counter()
                async with (
                    httpx.AsyncClient(
                        transport=transport,
                        timeout=httpx.Timeout(timeout_sec),
                        follow_redirects=False,
                    ) as client,
                    client.stream(
                        method,
                        current_url,
                        headers=headers,
                        content=body_payload if method not in {"GET", "HEAD"} else None,
                    ) as resp,
                ):
                    ttfb_ms = round((time.perf_counter() - hop_t0) * 1000, 2)
                    http_status = resp.status_code

                    if resp.status_code in REDIRECT_STATUS_CODES and "location" in resp.headers:
                        if hop >= max_hops:
                            error_category = "too_many_redirects"
                            error_message = f"Exceeded max redirects ({max_hops})."
                            break

                        next_url = urljoin(current_url, resp.headers["location"])
                        redirect_chain.append(
                            {
                                "url": current_url,
                                "status_code": resp.status_code,
                                "duration_ms": ttfb_ms,
                            }
                        )
                        if _origin_tuple(current_url) != _origin_tuple(next_url):
                            headers = _strip_sensitive_headers(headers)
                        if resp.status_code in {301, 302, 303} and method not in {
                            "GET",
                            "HEAD",
                        }:
                            method = "GET"
                            body_payload = None
                        current_url = next_url
                        continue

                    content_len = resp.headers.get("content-length")
                    if content_len and content_len.isdigit() and int(content_len) > max_bytes:
                        error_category = "response_too_large"
                        error_message = f"Content-Length exceeds {max_bytes} byte cap."
                        break

                    body_buffer.clear()
                    async for chunk in resp.aiter_bytes():
                        body_buffer.extend(chunk)
                        if len(body_buffer) > max_bytes:
                            error_category = "response_too_large"
                            error_message = f"Response body exceeded {max_bytes} byte cap."
                            break

                    response_size = len(body_buffer)
                    if error_category is None:
                        error_category, error_message = _evaluate_assertions(
                            monitor, resp.status_code, bytes(body_buffer)
                        )
                    break

        except AppError as exc:
            error_category = (
                "ssrf_blocked" if exc.code == "SSRF_TARGET_BLOCKED" else "validation_error"
            )
            error_message = exc.message
        except httpx.TimeoutException as exc:
            error_category = "timeout"
            error_message = str(exc) or "Request timed out."
        except httpx.HTTPError as exc:
            error_category = "connection_error"
            error_message = str(exc) or "HTTP transport error."
        except ssl.SSLError as exc:
            error_category = "tls_error"
            error_message = str(exc) or "TLS handshake failed."
            metrics.tls_valid = False

        total_ms = round((time.perf_counter() - overall_t0) * 1000, 2)
        if error_category is not None:
            check_status = "down"
        elif monitor.degraded_latency_ms is not None and total_ms > monitor.degraded_latency_ms:
            check_status = "degraded"
        else:
            check_status = "up"

        checked_at = datetime.now(UTC)
        check = MonitorCheck(
            monitor_id=monitor.id,
            checked_at=checked_at,
            scheduled_at=sched,
            status=check_status,
            http_status_code=http_status,
            dns_time_ms=_to_decimal(dns_ms_total if dns_ms_total > 0 else None),
            connect_time_ms=_to_decimal(metrics.connect_time_ms),
            tls_time_ms=_to_decimal(metrics.tls_time_ms),
            ttfb_ms=_to_decimal(ttfb_ms),
            total_time_ms=Decimal(f"{total_ms:.2f}"),
            response_size_bytes=response_size,
            resolved_ip=pinned_ip,
            redirect_count=len(redirect_chain),
            redirect_chain=redirect_chain,
            tls_valid=metrics.tls_valid,
            tls_expires_at=metrics.tls_expires_at,
            tls_issuer=metrics.tls_issuer,
            dns_records={"ips": resolved_ips} if resolved_ips else None,
            error_category=error_category,
            error_message=error_message,
            is_simulated=False,
            worker_id=worker_id,
        )
        await self._checks.create(check)
        prev_status = monitor.current_status
        self._apply_monitor_state(monitor, check_status, checked_at)
        incident = await IncidentService(self._session).process_check_outcome(monitor, check)
        await AlertService(self._session, self._settings).evaluate_check_alerts(
            monitor=monitor, check=check, incident=incident, previous_status=prev_status
        )
        return check
