from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.appointment import (
    NotificationListData,
    NotificationResponse,
    UnreadNotificationCountData,
)
from app.schemas.system import ApiResponse
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["In-App Notifications"])


@router.get(
    "",
    response_model=ApiResponse[NotificationListData],
    summary="List in-app notifications belonging to the authenticated user",
)
def list_my_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[NotificationListData]:
    data = NotificationService(db).list_my_notifications(
        user_id=current_user.id,
        unread_only=unread_only,
        limit=limit,
        offset=offset,
    )
    return ApiResponse(
        success=True,
        message="Notifications retrieved.",
        data=data,
    )


@router.get(
    "/unread-count",
    response_model=ApiResponse[UnreadNotificationCountData],
    summary="Get unread notification count for the authenticated user",
)
def get_unread_notification_count(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[UnreadNotificationCountData]:
    data = NotificationService(db).get_unread_count(user_id=current_user.id)
    return ApiResponse(
        success=True,
        message="Unread notification count retrieved.",
        data=data,
    )


@router.post(
    "/{notification_id}/read",
    response_model=ApiResponse[NotificationResponse],
    summary="Mark one of the authenticated user's notifications as read",
)
def mark_notification_read(
    notification_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[NotificationResponse]:
    data = NotificationService(db).mark_as_read(
        user_id=current_user.id, notification_id=notification_id
    )
    return ApiResponse(
        success=True,
        message="Notification marked as read.",
        data=data,
    )


@router.post(
    "/read-all",
    response_model=ApiResponse[UnreadNotificationCountData],
    summary="Mark all of the authenticated user's notifications as read",
)
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[UnreadNotificationCountData]:
    data = NotificationService(db).mark_all_as_read(user_id=current_user.id)
    return ApiResponse(
        success=True,
        message="All notifications marked as read.",
        data=data,
    )
