"""FastAPI application factory and router registration."""

from fastapi import FastAPI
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


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the WatchDog FastAPI application."""
    cfg = settings or get_settings()
    show_docs = cfg.watchdog_env != "production" or cfg.demo_mode

    app = FastAPI(
        title=cfg.watchdog_app_name,
        version="0.2.0-alpha",
        openapi_url=f"{cfg.watchdog_api_prefix}/openapi.json",
        docs_url=f"{cfg.watchdog_api_prefix}/docs" if show_docs else None,
        redoc_url=f"{cfg.watchdog_api_prefix}/redoc" if show_docs else None,
    )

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
