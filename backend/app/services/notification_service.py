from typing import Optional

from sqlalchemy.orm import Session

from app.models.entities import Notification


def notify_user(
    db: Session,
    *,
    company_id: int,
    user_id: Optional[int],
    title: str,
    message: str,
    notification_type: str = "info",
    work_order_id: Optional[int] = None,
) -> Optional[Notification]:
    if not user_id:
        return None
    notif = Notification(
        company_id=company_id,
        user_id=user_id,
        work_order_id=work_order_id,
        title=title,
        message=message,
        notification_type=notification_type,
    )
    db.add(notif)
    return notif
