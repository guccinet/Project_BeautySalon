from datetime import date, datetime, time, timedelta, timezone
from typing import List, Optional, Tuple

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models import BlockedSlot, Booking, BookingStatus, Service, ShopSettings
from app.schemas import AvailabilityResponse, SlotOption

THAI_TZ = timezone(timedelta(hours=7))


def parse_hhmm(value: str) -> time:
    parts = value.strip().split(":")
    return time(hour=int(parts[0]), minute=int(parts[1]))


def to_minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def from_minutes(total_minutes: int) -> time:
    return time(hour=total_minutes // 60, minute=total_minutes % 60)


def format_hhmm(t: time) -> str:
    return f"{t.hour:02d}:{t.minute:02d}"


def get_shop_settings(db: Session) -> ShopSettings:
    shop = db.get(ShopSettings, 1)
    if shop is None:
        shop = ShopSettings(id=1)
        db.add(shop)
        db.commit()
        db.refresh(shop)
    return shop


def is_shop_closed_on_date(shop: ShopSettings, target_date: date) -> bool:
    if not shop.closed_weekdays.strip():
        return False
    closed_days = {
        int(day.strip())
        for day in shop.closed_weekdays.split(",")
        if day.strip().isdigit()
    }
    return target_date.weekday() in closed_days


def check_slot_conflict(
    db: Session,
    target_date: date,
    start_t: time,
    end_t: time,
    shop: Optional[ShopSettings] = None,
    exclude_booking_id: Optional[int] = None,
) -> Optional[str]:
    """Return a human-readable Thai conflict reason if the interval cannot be booked, else None."""
    shop = shop or get_shop_settings(db)

    if is_shop_closed_on_date(shop, target_date):
        return "ร้านปิดให้บริการในวันดังกล่าว"

    open_t = parse_hhmm(shop.open_time)
    close_t = parse_hhmm(shop.close_time)
    if start_t < open_t or end_t > close_t or start_t >= end_t:
        return f"อยู่นอกเวลาทำการ ({shop.open_time} - {shop.close_time} น.)"

    booking_conditions = [
        Booking.booking_date == target_date,
        Booking.status.in_([BookingStatus.PENDING.value, BookingStatus.CONFIRMED.value]),
        Booking.start_time < end_t,
        Booking.end_time > start_t,
    ]
    if exclude_booking_id is not None:
        booking_conditions.append(Booking.id != exclude_booking_id)

    overlapping_booking = db.execute(
        select(Booking).where(and_(*booking_conditions)).limit(1)
    ).scalar_one_or_none()

    if overlapping_booking is not None:
        return (
            f"เวลานี้ซ้อนกับคิวอื่น "
            f"({format_hhmm(overlapping_booking.start_time)} - {format_hhmm(overlapping_booking.end_time)})"
        )

    overlapping_block = db.execute(
        select(BlockedSlot)
        .where(
            and_(
                BlockedSlot.slot_date == target_date,
                BlockedSlot.start_time < end_t,
                BlockedSlot.end_time > start_t,
            )
        )
        .limit(1)
    ).scalar_one_or_none()

    if overlapping_block is not None:
        return f"ช่วงเวลานี้ร้านปิดรับคิว ({overlapping_block.reason})"

    return None


def get_available_slots(
    db: Session,
    target_date: date,
    service: Service,
    now_dt: Optional[datetime] = None,
) -> AvailabilityResponse:
    shop = get_shop_settings(db)
    closed = is_shop_closed_on_date(shop, target_date)
    if closed:
        return AvailabilityResponse(
            date=target_date,
            service_id=service.id,
            service_name=service.name,
            duration_minutes=service.duration_minutes,
            is_shop_closed=True,
            slots=[],
        )

    open_min = to_minutes(parse_hhmm(shop.open_time))
    close_min = to_minutes(parse_hhmm(shop.close_time))
    step = max(15, shop.slot_interval_minutes)
    duration = service.duration_minutes

    active_bookings = db.execute(
        select(Booking).where(
            and_(
                Booking.booking_date == target_date,
                Booking.status.in_([BookingStatus.PENDING.value, BookingStatus.CONFIRMED.value]),
            )
        )
    ).scalars().all()

    blocked_slots = db.execute(
        select(BlockedSlot).where(BlockedSlot.slot_date == target_date)
    ).scalars().all()

    occupied_ranges: List[Tuple[int, int, str]] = [
        (to_minutes(b.start_time), to_minutes(b.end_time), "มีคิวจองแล้ว")
        for b in active_bookings
    ] + [
        (to_minutes(bl.start_time), to_minutes(bl.end_time), bl.reason or "ร้านปิดช่วงเวลานี้")
        for bl in blocked_slots
    ]

    current_th = now_dt or datetime.now(THAI_TZ)
    is_today = target_date == current_th.date()
    current_minutes = current_th.hour * 60 + current_th.minute

    slots: List[SlotOption] = []
    cursor = open_min
    while cursor + duration <= close_min:
        end_min = cursor + duration
        start_str = format_hhmm(from_minutes(cursor))
        end_str = format_hhmm(from_minutes(end_min))

        conflict_reason: Optional[str] = None
        if target_date < current_th.date():
            conflict_reason = "วันที่ผ่านมาแล้ว"
        elif is_today and cursor <= current_minutes:
            conflict_reason = "เลยเวลาแล้ว"
        else:
            for occ_start, occ_end, occ_reason in occupied_ranges:
                if cursor < occ_end and end_min > occ_start:
                    conflict_reason = occ_reason
                    break

        slots.append(
            SlotOption(
                start_time=start_str,
                end_time=end_str,
                available=conflict_reason is None,
                reason=conflict_reason,
            )
        )
        cursor += step

    return AvailabilityResponse(
        date=target_date,
        service_id=service.id,
        service_name=service.name,
        duration_minutes=service.duration_minutes,
        is_shop_closed=False,
        slots=slots,
    )
