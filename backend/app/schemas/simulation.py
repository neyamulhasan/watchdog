"""Simulation Lab schemas."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SimulationScenario = Literal[
    "http_200",
    "http_404",
    "http_500",
    "http_503",
    "slow",
    "timeout",
    "outage",
    "recovery",
]


class SimulationMonitorCreate(BaseModel):
    """Create a controlled simulated monitor."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    scenario: SimulationScenario = "http_200"
    interval_seconds: int = Field(default=60, ge=30, le=86400)
    failure_threshold: int = Field(default=1, ge=1, le=10)
    recovery_threshold: int = Field(default=1, ge=1, le=10)
    run_initial_check: bool = True


class SimulationScenarioUpdate(BaseModel):
    """Switch scenario on an existing simulated monitor."""

    model_config = ConfigDict(extra="forbid")

    scenario: SimulationScenario
    run_check_now: bool = True
