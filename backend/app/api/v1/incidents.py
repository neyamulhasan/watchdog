"""Incident management endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_scope
from app.core.database import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.incident import (
    IncidentActionRequest,
    IncidentDetailResponse,
    IncidentEventResponse,
    IncidentNoteRequest,
    IncidentResponse,
)
from app.services.incident_service import IncidentService

router = APIRouter(prefix="/incidents", tags=["incidents"])


@router.get("", response_model=PaginatedResponse[IncidentResponse])
async def list_incidents(
    status_filter: str | None = Query(default=None, alias="status"),
    severity: str | None = Query(default=None),
    monitor_id: UUID | None = Query(default=None),
    is_simulated: bool | None = Query(default=None),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(require_scope("monitors:read")),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[IncidentResponse]:
    items, next_cursor, has_more = await IncidentService(session).list_incidents(
        current_user,
        status_filter=status_filter,
        severity=severity,
        monitor_id=monitor_id,
        is_simulated=is_simulated,
        cursor=cursor,
        limit=limit,
    )
    return PaginatedResponse(items=items, next_cursor=next_cursor, has_more=has_more)


@router.get("/{incident_id}", response_model=IncidentDetailResponse)
async def get_incident(
    incident_id: UUID,
    current_user: User = Depends(require_scope("monitors:read")),
    session: AsyncSession = Depends(get_db),
) -> IncidentDetailResponse:
    return await IncidentService(session).get_incident_detail(current_user, incident_id)


@router.post("/{incident_id}/acknowledge", response_model=IncidentDetailResponse)
async def acknowledge_incident(
    incident_id: UUID,
    payload: IncidentActionRequest | None = None,
    current_user: User = Depends(require_scope("incidents:write")),
    session: AsyncSession = Depends(get_db),
) -> IncidentDetailResponse:
    return await IncidentService(session).acknowledge_incident(
        current_user, incident_id, note=payload.note if payload else None
    )


@router.post(
    "/{incident_id}/notes",
    response_model=IncidentEventResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_incident_note(
    incident_id: UUID,
    payload: IncidentNoteRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> IncidentEventResponse:
    return await IncidentService(session).add_note(current_user, incident_id, payload.message)


@router.post("/{incident_id}/resolve", response_model=IncidentDetailResponse)
async def resolve_incident(
    incident_id: UUID,
    payload: IncidentActionRequest | None = None,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> IncidentDetailResponse:
    return await IncidentService(session).resolve_incident(
        current_user, incident_id, note=payload.note if payload else None
    )
