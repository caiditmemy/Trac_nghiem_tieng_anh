"""The signed-in user's notifications. Through the gateway: /api/notifications."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from notification_service import clock
from notification_service.db import get_db
from notification_service.errors import ApiError
from notification_service.models import Notification
from notification_service.schemas import InboxOut, NotificationOut
from notification_service.security import SignedIn

router = APIRouter(prefix="/notifications", tags=["Thông báo"])
Db = Annotated[Session, Depends(get_db)]


def out(notification: Notification) -> NotificationOut:
    return NotificationOut(
        id=notification.id,
        kind=notification.kind,
        title=notification.title,
        body=notification.body,
        link=notification.link,
        created_at=clock.as_utc(notification.created_at),
        read=notification.read_at is not None,
    )


@router.get("", summary="Thông báo của tôi, mới nhất trước, kèm số chưa đọc (mọi vai trò)", response_model=InboxOut)
def inbox(user: SignedIn, db: Db, limit: Annotated[int, Query(ge=1, le=100)] = 20) -> InboxOut:
    mine = Notification.user_id == user.id
    unread = db.scalar(select(func.count()).select_from(Notification).where(mine, Notification.read_at.is_(None))) or 0
    items = db.scalars(select(Notification).where(mine).order_by(Notification.created_at.desc(), Notification.id.desc()).limit(limit)).all()
    return InboxOut(unread=unread, items=[out(item) for item in items])


@router.post("/{notification_id}/read", summary="Đánh dấu một thông báo đã đọc", status_code=204, response_class=Response)
def read_one(notification_id: int, user: SignedIn, db: Db) -> None:
    notification = db.get(Notification, notification_id)
    if notification is None or notification.user_id != user.id:
        raise ApiError(404, f"Notification {notification_id} not found")
    if notification.read_at is None:
        notification.read_at = clock.now()
        db.commit()


@router.post("/read-all", summary="Đánh dấu mọi thông báo đã đọc", status_code=204, response_class=Response)
def read_all(user: SignedIn, db: Db) -> None:
    db.execute(update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None)).values(read_at=clock.now()))
    db.commit()
