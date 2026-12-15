from datetime import datetime
from typing import List, Optional

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models import Booking, BookingStatus, utcnow
from app.services.line_service import notify_upcoming_booking_reminder
from app.services.slot_service import THAI_TZ, get_shop_settings


def process_due_reminders(
    db: Session,
    now_dt: Optional[datetime] = None,
) -> List[int]:
    """
    Find CONFIRMED bookings starting within `shop.reminder_minutes_before` (default 30 min)
    that haven't been reminded yet, send LINE reminders, and mark `reminder_sent_at`.
    """
    shop = get_shop_settings(db)
    lead_minutes = max(1, shop.reminder_minutes_before)
    current_th = now_dt or datetime.now(THAI_TZ)
    if current_th.tzinfo is None:
        current_th = current_th.replace(tzinfo=THAI_TZ)

    candidates = db.execute(
        select(Booking).where(
            and_(
                Booking.booking_date == current_th.date(),
                Booking.status == BookingStatus.CONFIRMED.value,
                Booking.reminder_sent_at.is_(None),
            )
        )
    ).scalars().all()

    reminded_ids: List[int] = []
    for booking in candidates:
        booking_start_th = datetime.combine(
            booking.booking_date, booking.start_time, tzinfo=THAI_TZ
        )
        minutes_until = (booking_start_th - current_th).total_seconds() / 60.0
        if 0 < minutes_until <= lead_minutes:
            minutes_left = max(1, int(round(minutes_until)))
            notify_upcoming_booking_reminder(db, booking, minutes_left)
            booking.reminder_sent_at = utcnow()
            reminded_ids.append(booking.id)

    if reminded_ids:
        db.commit()

    return reminded_ids
