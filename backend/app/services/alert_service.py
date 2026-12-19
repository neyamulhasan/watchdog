"""Alert rule evaluation, cooldown enforcement, and in-app/SMTP notification delivery."""

import asyncio
import smtplib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from uuid import UUID

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.models.alert_rule import AlertRule
from app.models.incident import Incident
from app.models.monitor import Monitor
from app.models.monitor_check import MonitorCheck
from app.models.notification import Notification
from app.models.user import User
from app.repositories.alert_repo import AlertRepository
from app.repositories.monitor_repo import MonitorRepository
from app.repositories.user_repo import UserRepository
from app.schemas.alert import AlertRuleCreate, AlertRuleUpdate


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt


def send_smtp_email(settings: Settings, *, to_email: str, subject: str, body: str) -> None:
    """Send plain-text alert email via SMTP."""
    msg = EmailMessage()
    msg["From"] = settings.smtp_from_email
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as client:
        if settings.smtp_use_tls:
            client.starttls()
        if settings.smtp_user:
            client.login(settings.smtp_user, settings.smtp_password)
        client.send_message(msg)


class AlertService:
    """Evaluates alert rules on check outcomes and manages notification history."""

    def __init__(
        self,
        session: AsyncSession,
        settings: Settings | None = None,
        *,
        email_sender: Callable[..., None] | None = None,
    ) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._alerts = AlertRepository(session)
        self._monitors = MonitorRepository(session)
        self._users = UserRepository(session)
        self._email_sender = email_sender or send_smtp_email

    async def list_rules(self, user: User) -> list[AlertRule]:
        return await self._alerts.list_rules_for_user(user.id)

    async def create_rule(self, user: User, payload: AlertRuleCreate) -> AlertRule:
        if payload.monitor_id is not None:
            monitor = await self._monitors.get_for_user(payload.monitor_id, user.id)
            if monitor is None:
                raise AppError(
                    code="RESOURCE_NOT_FOUND",
                    message="Monitor not found.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
        rule = AlertRule(
            user_id=user.id,
            monitor_id=payload.monitor_id,
            rule_type=payload.rule_type,
            channel=payload.channel,
            target_config=payload.target_config,
            threshold_value=payload.threshold_value,
            cooldown_minutes=payload.cooldown_minutes,
            is_enabled=payload.is_enabled,
        )
        return await self._alerts.create_rule(rule)

    async def update_rule(self, user: User, rule_id: UUID, payload: AlertRuleUpdate) -> AlertRule:
        rule = await self._alerts.get_rule_for_user(rule_id, user.id)
        if rule is None:
            raise AppError(
                code="RESOURCE_NOT_FOUND",
                message="Alert rule not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(rule, field, value)
        return rule

    async def delete_rule(self, user: User, rule_id: UUID) -> None:
        rule = await self._alerts.get_rule_for_user(rule_id, user.id)
        if rule is None:
            raise AppError(
                code="RESOURCE_NOT_FOUND",
                message="Alert rule not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        await self._alerts.delete_rule(rule)

    async def list_notifications(
        self,
        user: User,
        *,
        acknowledged: bool | None = None,
        channel: str | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[Notification], str | None, bool]:
        return await self._alerts.list_notifications_for_user(
            user.id,
            acknowledged=acknowledged,
            channel=channel,
            cursor=cursor,
            limit=limit,
        )

    async def acknowledge_notification(self, user: User, notification_id: UUID) -> Notification:
        notif = await self._alerts.get_notification_for_user(notification_id, user.id)
        if notif is None:
            raise AppError(
                code="RESOURCE_NOT_FOUND",
                message="Notification not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if notif.acknowledged_at is None:
            notif.acknowledged_at = datetime.now(UTC)
        return notif

    async def _dispatch_rule(
        self,
        *,
        rule: AlertRule,
        monitor: Monitor,
        incident: Incident | None,
        event_type: str,
        title: str,
        message: str,
    ) -> Notification | None:
        if rule.cooldown_minutes > 0:
            since = datetime.now(UTC) - timedelta(minutes=rule.cooldown_minutes)
            recent = await self._alerts.has_recent_notification(
                alert_rule_id=rule.id,
                monitor_id=monitor.id,
                event_type=event_type,
                since=since,
            )
            if recent:
                return None

        now = datetime.now(UTC)
        delivery_status = "sent"
        error_detail: str | None = None
        sent_at: datetime | None = now

        if rule.channel == "email":
            recipient = str(rule.target_config.get("email", "")).strip()
            if not recipient:
                owner = await self._users.get_by_id(monitor.user_id)
                recipient = owner.email if owner else ""

            if not self._settings.smtp_host or not recipient:
                delivery_status = "skipped"
                error_detail = "SMTP host or recipient email not configured."
                sent_at = None
            else:
                try:
                    await asyncio.to_thread(
                        self._email_sender,
                        self._settings,
                        to_email=recipient,
                        subject=f"[WatchDog] {title}",
                        body=message,
                    )
                except Exception as exc:
                    delivery_status = "failed"
                    error_detail = str(exc)
                    sent_at = None

        notif = Notification(
            user_id=monitor.user_id,
            alert_rule_id=rule.id,
            monitor_id=monitor.id,
            incident_id=incident.id if incident else None,
            channel=rule.channel,
            event_type=event_type,
            title=title,
            message=message,
            delivery_status=delivery_status,
            error_detail=error_detail,
            sent_at=sent_at,
        )
        return await self._alerts.create_notification(notif)

    async def evaluate_check_alerts(
        self,
        *,
        monitor: Monitor,
        check: MonitorCheck,
        incident: Incident | None,
        previous_status: str,
    ) -> list[Notification]:
        """Evaluate matching alert rules after a probe and incident transition."""
        dispatched: list[Notification] = []
        now = datetime.now(UTC)

        # 1. Monitor down (when incident opens)
        if (
            incident is not None
            and incident.status == "open"
            and previous_status != "down"
            and monitor.current_status == "down"
        ):
            for rule in await self._alerts.get_matching_rules(
                monitor.user_id, monitor.id, "monitor_down"
            ):
                notif = await self._dispatch_rule(
                    rule=rule,
                    monitor=monitor,
                    incident=incident,
                    event_type="monitor_down",
                    title=f"{monitor.name} is DOWN",
                    message=incident.failure_summary,
                )
                if notif is not None:
                    dispatched.append(notif)

        # 2. Monitor recovered (when incident resolves)
        if (
            incident is not None
            and incident.status == "resolved"
            and previous_status == "down"
            and monitor.current_status != "down"
        ):
            for rule in await self._alerts.get_matching_rules(
                monitor.user_id, monitor.id, "monitor_recovered"
            ):
                notif = await self._dispatch_rule(
                    rule=rule,
                    monitor=monitor,
                    incident=incident,
                    event_type="monitor_recovered",
                    title=f"{monitor.name} RECOVERED",
                    message=f"Recovered after {incident.downtime_seconds or 0}s of downtime.",
                )
                if notif is not None:
                    dispatched.append(notif)

        # 3. Latency threshold
        if check.status in {"up", "degraded"}:
            for rule in await self._alerts.get_matching_rules(
                monitor.user_id, monitor.id, "latency_threshold"
            ):
                threshold = rule.threshold_value or 1000
                if float(check.total_time_ms) > threshold:
                    notif = await self._dispatch_rule(
                        rule=rule,
                        monitor=monitor,
                        incident=None,
                        event_type="latency_threshold",
                        title=f"{monitor.name} high latency ({check.total_time_ms} ms)",
                        message=(
                            f"Response time {check.total_time_ms} ms exceeded "
                            f"{threshold} ms threshold."
                        ),
                    )
                    if notif is not None:
                        dispatched.append(notif)

        # 4. TLS expiration warning
        if check.tls_expires_at is not None:
            days_left = (_as_utc(check.tls_expires_at) - now).total_seconds() / 86400.0
            for rule in await self._alerts.get_matching_rules(
                monitor.user_id, monitor.id, "tls_expiring"
            ):
                warn_days = rule.threshold_value or 14
                if days_left <= warn_days:
                    notif = await self._dispatch_rule(
                        rule=rule,
                        monitor=monitor,
                        incident=None,
                        event_type="tls_expiring",
                        title=f"{monitor.name} TLS certificate expiring soon",
                        message=f"TLS certificate expires in {max(0, int(days_left))} day(s).",
                    )
                    if notif is not None:
                        dispatched.append(notif)

        return dispatched
