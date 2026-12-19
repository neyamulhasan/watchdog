"""Shared pagination and status response schemas."""

from pydantic import BaseModel


class PaginatedResponse[T](BaseModel):
    """Paginated list envelope."""

    items: list[T]
    next_cursor: str | None = None
    has_more: bool = False
    total: int | None = None


class HealthResponse(BaseModel):
    """Health or readiness probe payload."""

    status: str
    database: str | None = None
    redis: str | None = None
