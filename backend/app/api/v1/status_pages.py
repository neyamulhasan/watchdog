"""Public Status Pages API endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.status_page import (
    PublicStatusPageResponse,
    StatusPageCreate,
    StatusPageResponse,
    StatusPageUpdate,
)
from app.services.status_page_service import StatusPageService

router = APIRouter(prefix="/status-pages", tags=["status-pages"])


@router.get("", response_model=list[StatusPageResponse])
async def list_status_pages(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[StatusPageResponse]:
    return await StatusPageService(session).list_pages(current_user)


@router.post("", response_model=StatusPageResponse, status_code=status.HTTP_201_CREATED)
async def create_status_page(
    payload: StatusPageCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> StatusPageResponse:
    return await StatusPageService(session).create_page(current_user, payload)


@router.patch("/{page_id}", response_model=StatusPageResponse)
async def update_status_page(
    page_id: UUID,
    payload: StatusPageUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> StatusPageResponse:
    return await StatusPageService(session).update_page(current_user, page_id, payload)


@router.delete("/{page_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_status_page(
    page_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    await StatusPageService(session).delete_page(current_user, page_id)


@router.get("/public/{slug}", response_model=PublicStatusPageResponse)
async def get_public_status_page(
    slug: str,
    session: AsyncSession = Depends(get_db),
) -> PublicStatusPageResponse:
    """Public unauthenticated status page endpoint (strips sensitive monitor details)."""
    return await StatusPageService(session).get_public_page(slug)
