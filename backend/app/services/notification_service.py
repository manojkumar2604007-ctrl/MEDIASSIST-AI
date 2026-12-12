from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import status
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.appointment import Notification, NotificationType
from app.repositories.appointment_repository import AppointmentRepository
from app.schemas.appointment import (
    NotificationListData,
    NotificationResponse,
    UnreadNotificationCountData,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _to_notification_response(notif: Notification) -> NotificationResponse:
    return NotificationResponse(
        id=notif.id,
        user_id=notif.user_id,
        notification_type=NotificationType(notif.notification_type),
        title=notif.title,
        message=notif.message,
        related_appointment_id=notif.related_appointment_id,
        is_read=notif.is_read,
        created_at=notif.created_at,
        read_at=notif.read_at,
    )


class NotificationService:
    """Database-backed in-app notification manager scoped to recipient users."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = AppointmentRepository(db)

    def notify(
        self,
        *,
        user_id: UUID,
        notification_type: NotificationType,
        title: str,
        message: str,
        related_appointment_id: Optional[UUID] = None,
    ) -> Notification:
        notif = Notification(
            user_id=user_id,
            notification_type=notification_type.value,
            title=title[:200],
            message=message,
            related_appointment_id=related_appointment_id,
            is_read=False,
        )
        return self.repo.create_notification(notif)

    def list_my_notifications(
        self,
        *,
        user_id: UUID,
        unread_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> NotificationListData:
        items = self.repo.list_notifications_for_user(
            user_id, unread_only=unread_only, limit=limit, offset=offset
        )
        unread = self.repo.count_unread_notifications(user_id)
        return NotificationListData(
            notifications=[_to_notification_response(n) for n in items],
            total=len(items),
            unread_count=unread,
        )

    def get_unread_count(self, *, user_id: UUID) -> UnreadNotificationCountData:
        return UnreadNotificationCountData(
            unread_count=self.repo.count_unread_notifications(user_id)
        )

    def mark_as_read(
        self, *, user_id: UUID, notification_id: UUID
    ) -> NotificationResponse:
        notif = self.repo.get_notification_by_id(notification_id)
        if notif is None:
            raise AppError(
                message="Notification not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="NOTIFICATION_NOT_FOUND",
            )
        if notif.user_id != user_id:
            raise AppError(
                message="You are not authorized to access another user's notification.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="NOTIFICATION_ACCESS_DENIED",
            )
        if not notif.is_read:
            notif.is_read = True
            notif.read_at = _utc_now()
            self.db.commit()
            self.db.refresh(notif)
        return _to_notification_response(notif)

    def mark_all_as_read(self, *, user_id: UUID) -> UnreadNotificationCountData:
        unread_items = self.repo.list_notifications_for_user(
            user_id, unread_only=True, limit=500
        )
        now = _utc_now()
        for item in unread_items:
            item.is_read = True
            item.read_at = now
        self.db.commit()
        return UnreadNotificationCountData(unread_count=0)
