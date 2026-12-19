"""FastAPI application factory, security middleware, and router registration."""

import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import (
    alerts,
    analytics,
    auth,
    checks,
    health,
    incidents,
    monitors,
    network_intel,
    simulation,
    status_pages,
    users,
)
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the WatchDog FastAPI application."""
    cfg = settings or get_settings()
    cfg.validate_production_secrets()
    configure_logging(cfg.watchdog_log_level)
    show_docs = cfg.watchdog_env != "production" or cfg.demo_mode

    app = FastAPI(
        title=cfg.watchdog_app_name,
        version="1.0.0",
        openapi_url=f"{cfg.watchdog_api_prefix}/openapi.json",
        docs_url=f"{cfg.watchdog_api_prefix}/docs" if show_docs else None,
        redoc_url=f"{cfg.watchdog_api_prefix}/redoc" if show_docs else None,
    )

    @app.middleware("http")
    async def security_headers_and_request_id(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-API-Key"],
    )

    register_exception_handlers(app)

    # Root health probes + versioned /api/v1 routes
    app.include_router(health.router)
    app.include_router(auth.router, prefix=cfg.watchdog_api_prefix)
    app.include_router(users.router, prefix=cfg.watchdog_api_prefix)
    app.include_router(monitors.router, prefix=cfg.watchdog_api_prefix)
    app.include_router(checks.router, prefix=cfg.watchdog_api_prefix)
    app.include_router(incidents.router, prefix=cfg.watchdog_api_prefix)
    app.include_router(analytics.router, prefix=cfg.watchdog_api_prefix)
    app.include_router(alerts.router, prefix=cfg.watchdog_api_prefix)
    app.include_router(network_intel.router, prefix=cfg.watchdog_api_prefix)
    app.include_router(status_pages.router, prefix=cfg.watchdog_api_prefix)
    app.include_router(simulation.router, prefix=cfg.watchdog_api_prefix)

    return app


app = create_app()
