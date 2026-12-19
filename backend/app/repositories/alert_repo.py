"""AlertRule and Notification repository."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert_rule import AlertRule
from app.models.notification import Notification


def encode_notif_cursor(created_at: datetime, notif_id: UUID) -> str:
    """Encode `(created_at, id)` cursor."""
    return f"{created_at.isoformat()}|{notif_id}"


def decode_notif_cursor(cursor: str) -> tuple[datetime, UUID]:
    """Decode `(created_at, id)` cursor."""
    ts_str, id_str = cursor.split("|", 1)
    return datetime.fromisoformat(ts_str), UUID(id_str)


class AlertRepository:
    """Data access helpers for alert rules and notifications."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_rules_for_user(self, user_id: UUID) -> list[AlertRule]:
        stmt = (
            select(AlertRule)
            .where(AlertRule.user_id == user_id)
            .order_by(AlertRule.created_at.desc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_matching_rules(
        self, user_id: UUID, monitor_id: UUID, rule_type: str
    ) -> list[AlertRule]:
        stmt = select(AlertRule).where(
            AlertRule.user_id == user_id,
            AlertRule.is_enabled.is_(True),
            AlertRule.rule_type == rule_type,
            or_(AlertRule.monitor_id == monitor_id, AlertRule.monitor_id.is_(None)),
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_rule_for_user(self, rule_id: UUID, user_id: UUID) -> AlertRule | None:
        stmt = select(AlertRule).where(AlertRule.id == rule_id, AlertRule.user_id == user_id)
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def create_rule(self, rule: AlertRule) -> AlertRule:
        self._session.add(rule)
        await self._session.flush()
        return rule

    async def delete_rule(self, rule: AlertRule) -> None:
        await self._session.delete(rule)
        await self._session.flush()

    async def has_recent_notification(
        self,
        *,
        alert_rule_id: UUID,
        monitor_id: UUID,
        event_type: str,
        since: datetime,
    ) -> bool:
        stmt = (
            select(Notification.id)
            .where(
                Notification.alert_rule_id == alert_rule_id,
                Notification.monitor_id == monitor_id,
                Notification.event_type == event_type,
                Notification.delivery_status == "sent",
                Notification.created_at >= since,
            )
            .limit(1)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none() is not None

    async def create_notification(self, notif: Notification) -> Notification:
        self._session.add(notif)
        await self._session.flush()
        return notif

    async def list_notifications_for_user(
        self,
        user_id: UUID,
        *,
        acknowledged: bool | None = None,
        channel: str | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[Notification], str | None, bool]:
        stmt = select(Notification).where(Notification.user_id == user_id)
        if acknowledged is True:
            stmt = stmt.where(Notification.acknowledged_at.is_not(None))
        elif acknowledged is False:
            stmt = stmt.where(Notification.acknowledged_at.is_(None))
        if channel is not None:
            stmt = stmt.where(Notification.channel == channel)
        if cursor:
            c_ts, c_id = decode_notif_cursor(cursor)
            stmt = stmt.where(
                or_(
                    Notification.created_at < c_ts,
                    and_(Notification.created_at == c_ts, Notification.id < c_id),
                )
            )
        stmt = stmt.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(
            limit + 1
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        has_more = len(rows) > limit
        items = rows[:limit]
        next_cursor = (
            encode_notif_cursor(items[-1].created_at, items[-1].id) if has_more and items else None
        )
        return items, next_cursor, has_more

    async def get_notification_for_user(
        self, notification_id: UUID, user_id: UUID
    ) -> Notification | None:
        stmt = select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == user_id,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()
