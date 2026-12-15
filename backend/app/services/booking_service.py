from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Booking,
    BookingSource,
    BookingStatus,
    Customer,
    PointTransaction,
    Service,
)
from app.schemas import BookingCreate, WalkInBookingCreate
from app.services.line_service import notify_customer_booking_update, notify_owner_new_booking
from app.services.pricing_service import evaluate_pricing
from app.services.slot_service import check_slot_conflict, from_minutes, parse_hhmm, to_minutes


def get_or_create_customer(
    db: Session,
    display_name: str,
    phone: Optional[str],
    line_user_id: Optional[str] = None,
) -> Customer:
    customer: Optional[Customer] = None
    if line_user_id:
        customer = db.execute(
            select(Customer).where(Customer.line_user_id == line_user_id)
        ).scalar_one_or_none()
    if customer is None and phone:
        customer = db.execute(
            select(Customer).where(Customer.phone == phone)
        ).scalar_one_or_none()

    if customer is None:
        customer = Customer(
            line_user_id=line_user_id,
            display_name=display_name.strip(),
            phone=phone.strip() if phone else None,
            points_balance=0,
        )
        db.add(customer)
        db.flush()
    else:
        if display_name.strip():
            customer.display_name = display_name.strip()
        if phone and not customer.phone:
            customer.phone = phone.strip()
        if line_user_id and not customer.line_user_id:
            customer.line_user_id = line_user_id
        db.flush()
    return customer


def create_line_booking(db: Session, payload: BookingCreate) -> Booking:
    service = db.get(Service, payload.service_id)
    if service is None or not service.is_active:
        raise ValueError("ไม่พบบริการที่เลือก หรือบริการนี้ปิดให้บริการชั่วคราว")

    start_t = parse_hhmm(payload.start_time)
    end_minutes = to_minutes(start_t) + service.duration_minutes
    if end_minutes >= 24 * 60:
        raise ValueError("เวลาสิ้นสุดเกินเวลาเปิดทำการ")
    end_t = from_minutes(end_minutes)

    conflict = check_slot_conflict(db, payload.booking_date, start_t, end_t)
    if conflict is not None:
        raise ValueError(conflict)

    customer = get_or_create_customer(
        db,
        display_name=payload.display_name,
        phone=payload.phone,
        line_user_id=payload.line_user_id,
    )

    discount_amount, final_price, points_used, promo, reward, _ = evaluate_pricing(
        db=db,
        service=service,
        target_date=payload.booking_date,
        promotion_id=payload.promotion_id,
        reward_id=payload.reward_id,
        customer=customer,
    )

    booking = Booking(
        customer_id=customer.id,
        service_id=service.id,
        booking_date=payload.booking_date,
        start_time=start_t,
        end_time=end_t,
        source=BookingSource.LINE.value,
        status=BookingStatus.PENDING.value,
        base_price=float(service.price),
        promotion_id=promo.id if promo else None,
        reward_id=reward.id if reward else None,
        discount_amount=discount_amount,
        final_price=final_price,
        points_used=points_used,
        points_awarded=0,
        note=payload.note.strip(),
    )
    db.add(booking)
    db.flush()

    if points_used > 0:
        customer.points_balance -= points_used
        db.add(
            PointTransaction(
                customer_id=customer.id,
                booking_id=booking.id,
                change_amount=-points_used,
                reason=f"ใช้แต้มแลกสิทธิ์: {reward.title}" if reward else "ใช้แต้มลดราคา",
            )
        )

    db.refresh(booking)
    notify_owner_new_booking(db, booking)
    notify_customer_booking_update(
        db=db,
        booking=booking,
        title="ส่งคำขอจองคิวแล้ว",
        subtitle="ระบบส่งแจ้งเตือนไปที่ร้านแล้ว กรุณารอคุณแม่กดยืนยันคิวสักครู่ค่ะ",
        header_color="#D97706",
        message_type="CUSTOMER_BOOKING_PENDING",
    )
    db.commit()
    db.refresh(booking)
    return booking


def create_walk_in_booking(db: Session, payload: WalkInBookingCreate) -> Booking:
    service = db.get(Service, payload.service_id)
    if service is None or not service.is_active:
        raise ValueError("ไม่พบบริการที่เลือก")

    start_t = parse_hhmm(payload.start_time)
    end_minutes = to_minutes(start_t) + service.duration_minutes
    if end_minutes >= 24 * 60:
        raise ValueError("เวลาสิ้นสุดเกินเวลาเปิดทำการ")
    end_t = from_minutes(end_minutes)

    conflict = check_slot_conflict(db, payload.booking_date, start_t, end_t)
    if conflict is not None:
        raise ValueError(conflict)

    customer = get_or_create_customer(
        db,
        display_name=payload.display_name,
        phone=payload.phone,
        line_user_id=None,
    )

    discount_amount, final_price, _, promo, _, _ = evaluate_pricing(
        db=db,
        service=service,
        target_date=payload.booking_date,
        promotion_id=payload.promotion_id,
        reward_id=None,
        customer=customer,
    )

    booking = Booking(
        customer_id=customer.id,
        service_id=service.id,
        booking_date=payload.booking_date,
        start_time=start_t,
        end_time=end_t,
        source=BookingSource.WALK_IN.value,
        status=BookingStatus.CONFIRMED.value,
        base_price=float(service.price),
        promotion_id=promo.id if promo else None,
        reward_id=None,
        discount_amount=discount_amount,
        final_price=final_price,
        points_used=0,
        points_awarded=0,
        note=payload.note.strip(),
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return booking


def _refund_points_if_needed(db: Session, booking: Booking, reason_prefix: str) -> None:
    if booking.points_used > 0:
        refund_exists = db.execute(
            select(PointTransaction).where(
                PointTransaction.booking_id == booking.id,
                PointTransaction.change_amount > 0,
            )
        ).scalar_one_or_none()
        if refund_exists is None:
            booking.customer.points_balance += booking.points_used
            db.add(
                PointTransaction(
                    customer_id=booking.customer_id,
                    booking_id=booking.id,
                    change_amount=booking.points_used,
                    reason=f"{reason_prefix} (คืน {booking.points_used} แต้ม)",
                )
            )


def confirm_booking(db: Session, booking_id: int) -> Booking:
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise ValueError("ไม่พบรายการจองนี้")
    if booking.status != BookingStatus.PENDING.value:
        raise ValueError(f"ไม่สามารถยืนยันคิวที่มีสถานะ {booking.status} ได้")

    booking.status = BookingStatus.CONFIRMED.value
    notify_customer_booking_update(
        db=db,
        booking=booking,
        title="จองคิวเรียบร้อยแล้ว",
        subtitle="คุณแม่กดรับคิวของคุณเรียบร้อยแล้ว แล้วพบกันที่ร้านนะคะ",
        header_color="#059669",
        message_type="CUSTOMER_BOOKING_CONFIRMED",
    )
    db.commit()
    db.refresh(booking)
    return booking


def reject_booking(db: Session, booking_id: int) -> Booking:
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise ValueError("ไม่พบรายการจองนี้")
    if booking.status != BookingStatus.PENDING.value:
        raise ValueError(f"ไม่สามารถปฏิเสธคิวที่มีสถานะ {booking.status} ได้")

    booking.status = BookingStatus.REJECTED.value
    _refund_points_if_needed(db, booking, "ร้านไม่สะดวกรับคิว")
    notify_customer_booking_update(
        db=db,
        booking=booking,
        title="ขออภัย ช่วงเวลานี้ไม่สะดวก",
        subtitle="คุณแม่ไม่สะดวกรับคิวในช่วงเวลานี้ กรุณากดจองเลือกเวลาใหม่อีกครั้งนะคะ",
        header_color="#DC2626",
        message_type="CUSTOMER_BOOKING_REJECTED",
    )
    db.commit()
    db.refresh(booking)
    return booking


def cancel_booking(db: Session, booking_id: int, line_user_id: Optional[str] = None) -> Booking:
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise ValueError("ไม่พบรายการจองนี้")
    if line_user_id and booking.customer.line_user_id and booking.customer.line_user_id != line_user_id:
        raise ValueError("ไม่มีสิทธิ์ยกเลิกคิวของผู้อื่น")
    if booking.status not in [BookingStatus.PENDING.value, BookingStatus.CONFIRMED.value]:
        raise ValueError(f"ไม่สามารถยกเลิกคิวที่มีสถานะ {booking.status} ได้")

    booking.status = BookingStatus.CANCELLED.value
    _refund_points_if_needed(db, booking, "ยกเลิกคิว")
    notify_customer_booking_update(
        db=db,
        booking=booking,
        title="ยกเลิกคิวเรียบร้อย",
        subtitle="ระบบยกเลิกคิวของคุณแล้ว (หากใช้แต้มระบบคืนแต้มให้เรียบร้อยค่ะ)",
        header_color="#6B7280",
        message_type="CUSTOMER_BOOKING_CANCELLED",
    )
    db.commit()
    db.refresh(booking)
    return booking


def complete_booking(db: Session, booking_id: int) -> Booking:
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise ValueError("ไม่พบรายการจองนี้")
    if booking.status not in [BookingStatus.PENDING.value, BookingStatus.CONFIRMED.value]:
        raise ValueError(f"ไม่สามารถปิดงานคิวที่มีสถานะ {booking.status} ได้")

    booking.status = BookingStatus.COMPLETED.value

    earned = booking.service.points_earned if booking.final_price > 0 else 0
    if earned > 0 and booking.points_awarded == 0:
        booking.points_awarded = earned
        booking.customer.points_balance += earned
        db.add(
            PointTransaction(
                customer_id=booking.customer_id,
                booking_id=booking.id,
                change_amount=earned,
                reason=f"ใช้บริการ {booking.service.name} เสร็จสิ้น (+{earned} แต้ม)",
            )
        )

    notify_customer_booking_update(
        db=db,
        booking=booking,
        title="ขอบคุณที่ใช้บริการค่ะ",
        subtitle=(
            f"คุณได้รับ +{earned} แต้มสะสม! ตอนนี้คุณมีทั้งหมด {booking.customer.points_balance} แต้ม"
            if earned > 0
            else f"ขอบคุณที่ใช้บริการค่ะ ตอนนี้คุณมีทั้งหมด {booking.customer.points_balance} แต้ม"
        ),
        header_color="#BE185D",
        message_type="CUSTOMER_BOOKING_COMPLETED",
    )
    db.commit()
    db.refresh(booking)
    return booking
