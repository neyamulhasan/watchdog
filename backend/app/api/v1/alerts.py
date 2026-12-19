"""Alert rule CRUD and notification history endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.models.user import User
from app.schemas.alert import (
    AlertRuleCreate,
    AlertRuleResponse,
    AlertRuleUpdate,
    NotificationResponse,
)
from app.schemas.common import PaginatedResponse
from app.services.alert_service import AlertService

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("/rules", response_model=list[AlertRuleResponse])
async def list_alert_rules(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[AlertRuleResponse]:
    rules = await AlertService(session).list_rules(current_user)
    return [AlertRuleResponse.model_validate(r) for r in rules]


@router.post("/rules", response_model=AlertRuleResponse, status_code=status.HTTP_201_CREATED)
async def create_alert_rule(
    payload: AlertRuleCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AlertRuleResponse:
    rule = await AlertService(session, settings).create_rule(current_user, payload)
    return AlertRuleResponse.model_validate(rule)


@router.patch("/rules/{rule_id}", response_model=AlertRuleResponse)
async def update_alert_rule(
    rule_id: UUID,
    payload: AlertRuleUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AlertRuleResponse:
    rule = await AlertService(session).update_rule(current_user, rule_id, payload)
    return AlertRuleResponse.model_validate(rule)


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_alert_rule(
    rule_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    await AlertService(session).delete_rule(current_user, rule_id)


@router.get("/notifications", response_model=PaginatedResponse[NotificationResponse])
async def list_notifications(
    acknowledged: bool | None = Query(default=None),
    channel: str | None = Query(default=None),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[NotificationResponse]:
    rows, next_cursor, has_more = await AlertService(session).list_notifications(
        current_user,
        acknowledged=acknowledged,
        channel=channel,
        cursor=cursor,
        limit=limit,
    )
    return PaginatedResponse(
        items=[NotificationResponse.model_validate(n) for n in rows],
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.post("/notifications/{notification_id}/acknowledge", response_model=NotificationResponse)
async def acknowledge_notification(
    notification_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> NotificationResponse:
    notif = await AlertService(session).acknowledge_notification(current_user, notification_id)
    return NotificationResponse.model_validate(notif)
