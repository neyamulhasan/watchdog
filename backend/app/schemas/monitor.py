"""Monitor CRUD and configuration schemas."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

HTTPMethod = Literal["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
KeywordMatchType = Literal["contains", "not_contains"]


class MonitorBase(BaseModel):
    """Shared validated monitor configuration fields."""

    name: str = Field(min_length=1, max_length=120)
    url: str = Field(min_length=8, max_length=2048)
    http_method: HTTPMethod = "GET"
    interval_seconds: int = Field(default=60, ge=30, le=86400)
    timeout_ms: int = Field(default=10000, ge=1000, le=30000)
    expected_status_codes: list[int] = Field(
        default_factory=lambda: [200], min_length=1, max_length=20
    )
    headers: dict[str, str] = Field(default_factory=dict, max_length=25)
    request_body: str | None = Field(default=None, max_length=16384)
    keyword_match: str | None = Field(default=None, max_length=255)
    keyword_match_type: KeywordMatchType | None = None
    json_assertions: list[dict[str, Any]] | None = None
    follow_redirects: bool = True
    max_redirects: int = Field(default=5, ge=0, le=10)
    verify_tls: bool = True
    failure_threshold: int = Field(default=3, ge=1, le=20)
    recovery_threshold: int = Field(default=2, ge=1, le=20)
    degraded_latency_ms: int | None = Field(default=None, ge=100, le=30000)

    @field_validator("expected_status_codes")
    @classmethod
    def validate_status_codes(cls, codes: list[int]) -> list[int]:
        for code in codes:
            if code < 100 or code > 599:
                raise ValueError("HTTP status codes must be between 100 and 599.")
        return codes


class MonitorCreate(MonitorBase):
    """Request payload for creating a monitor."""

    model_config = ConfigDict(extra="forbid")


class MonitorUpdate(BaseModel):
    """Partial update payload for an existing monitor."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    url: str | None = Field(default=None, min_length=8, max_length=2048)
    http_method: HTTPMethod | None = None
    interval_seconds: int | None = Field(default=None, ge=30, le=86400)
    timeout_ms: int | None = Field(default=None, ge=1000, le=30000)
    expected_status_codes: list[int] | None = Field(default=None, min_length=1, max_length=20)
    headers: dict[str, str] | None = Field(default=None, max_length=25)
    request_body: str | None = Field(default=None, max_length=16384)
    keyword_match: str | None = Field(default=None, max_length=255)
    keyword_match_type: KeywordMatchType | None = None
    json_assertions: list[dict[str, Any]] | None = None
    follow_redirects: bool | None = None
    max_redirects: int | None = Field(default=None, ge=0, le=10)
    verify_tls: bool | None = None
    failure_threshold: int | None = Field(default=None, ge=1, le=20)
    recovery_threshold: int | None = Field(default=None, ge=1, le=20)
    degraded_latency_ms: int | None = Field(default=None, ge=100, le=30000)


class MonitorResponse(BaseModel):
    """Serialized monitor returned by the REST API with masked sensitive headers."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    name: str
    url: str
    http_method: str
    interval_seconds: int
    timeout_ms: int
    expected_status_codes: list[int]
    headers: dict[str, str] = Field(default_factory=dict)
    request_body: str | None
    keyword_match: str | None
    keyword_match_type: str | None
    json_assertions: list[dict[str, Any]] | None
    follow_redirects: bool
    max_redirects: int
    verify_tls: bool
    failure_threshold: int
    recovery_threshold: int
    degraded_latency_ms: int | None
    is_active: bool
    is_simulated: bool
    simulation_scenario: str | None
    current_status: str
    consecutive_failures: int
    consecutive_successes: int
    next_check_at: datetime
    last_checked_at: datetime | None
    created_at: datetime
    updated_at: datetime
