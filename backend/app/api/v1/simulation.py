"""Controlled Simulation Lab endpoints for demonstrating monitoring and incidents."""

from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.monitor import Monitor
from app.models.user import User
from app.repositories.monitor_repo import MonitorRepository
from app.schemas.monitor import MonitorResponse
from app.schemas.simulation import (
    SimulationMonitorCreate,
    SimulationScenario,
    SimulationScenarioUpdate,
)
from app.services.monitor_service import MonitorService
from app.services.probe_service import ProbeService

router = APIRouter(prefix="/simulation", tags=["simulation"])


def _require_lab_enabled(settings: Settings) -> None:
    if not settings.simulation_lab_enabled:
        raise AppError(
            code="SIMULATION_DISABLED",
            message="Simulation Lab is disabled in this environment.",
            status_code=status.HTTP_403_FORBIDDEN,
        )


@router.post("/monitors", response_model=MonitorResponse, status_code=status.HTTP_201_CREATED)
async def create_simulated_monitor(
    payload: SimulationMonitorCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MonitorResponse:
    _require_lab_enabled(settings)
    repo = MonitorRepository(session)
    if current_user.is_demo:
        current_count = await repo.count_for_user(current_user.id)
        if current_count >= settings.demo_max_monitors_per_session:
            raise AppError(
                code="DEMO_LIMIT_REACHED",
                message=(
                    f"Demo sessions are limited to "
                    f"{settings.demo_max_monitors_per_session} monitors."
                ),
                status_code=status.HTTP_403_FORBIDDEN,
            )

    monitor = Monitor(
        user_id=current_user.id,
        name=payload.name.strip(),
        url=f"https://sim.watchdog.local/scenarios/{payload.scenario}",
        http_method="GET",
        interval_seconds=payload.interval_seconds,
        failure_threshold=payload.failure_threshold,
        recovery_threshold=payload.recovery_threshold,
        is_simulated=True,
        simulation_scenario=payload.scenario,
    )
    await repo.create(monitor)
    if payload.run_initial_check:
        await ProbeService(session, settings).execute_probe(monitor, worker_id="simulation-lab")
    return MonitorService(session, settings).to_response(monitor)


@router.post("/monitors/{monitor_id}/scenario", response_model=MonitorResponse)
async def switch_simulation_scenario(
    monitor_id: UUID,
    payload: SimulationScenarioUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MonitorResponse:
    _require_lab_enabled(settings)
    monitor = await MonitorRepository(session).get_for_user(monitor_id, current_user.id)
    if monitor is None or not monitor.is_simulated:
        raise AppError(
            code="RESOURCE_NOT_FOUND",
            message="Simulated monitor not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    monitor.simulation_scenario = payload.scenario
    monitor.url = f"https://sim.watchdog.local/scenarios/{payload.scenario}"
    if payload.run_check_now:
        await ProbeService(session, settings).execute_probe(monitor, worker_id="simulation-lab")
    return MonitorService(session, settings).to_response(monitor)


@router.get("/targets/{scenario}")
async def simulation_target(
    scenario: SimulationScenario,
    response: Response,
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Deterministic simulation target endpoint."""
    _require_lab_enabled(settings)
    status_map = {
        "http_200": status.HTTP_200_OK,
        "recovery": status.HTTP_200_OK,
        "slow": status.HTTP_200_OK,
        "http_404": status.HTTP_404_NOT_FOUND,
        "http_500": status.HTTP_500_INTERNAL_SERVER_ERROR,
        "http_503": status.HTTP_503_SERVICE_UNAVAILABLE,
        "outage": status.HTTP_503_SERVICE_UNAVAILABLE,
        "timeout": status.HTTP_504_GATEWAY_TIMEOUT,
    }
    response.status_code = status_map[scenario]
    return {"scenario": scenario, "simulated": "true"}
