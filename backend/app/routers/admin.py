from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import (
    BlockedSlot,
    Booking,
    BookingStatus,
    Customer,
    NotificationLog,
    Promotion,
    Reward,
    Service,
)
from app.schemas import (
    AdminLoginRequest,
    AdminLoginResponse,
    AdminPasswordUpdate,
    BlockedSlotCreate,
    BlockedSlotOut,
    BookingOut,
    DashboardSummaryOut,
    NotificationLogOut,
    PromotionCreate,
    PromotionOut,
    PromotionUpdate,
    ReminderRunOut,
    RewardCreate,
    RewardOut,
    RewardUpdate,
    ServiceCreate,
    ServiceOut,
    ServiceUpdate,
    ShopSettingsOut,
    ShopSettingsUpdate,
    WalkInBookingCreate,
)
from app.services.auth_service import (
    create_admin_token,
    hash_password,
    require_admin,
    verify_admin_credentials,
)
from app.services.booking_service import (
    cancel_booking,
    complete_booking,
    confirm_booking,
    create_walk_in_booking,
    reject_booking,
)
from app.services.reminder_service import process_due_reminders
from app.services.slot_service import get_shop_settings, parse_hhmm

auth_router = APIRouter(prefix="/api/admin", tags=["admin-auth"])
router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)


@auth_router.post("/login", response_model=AdminLoginResponse)
def admin_login(payload: AdminLoginRequest, db: Session = Depends(get_db)):
    if not verify_admin_credentials(db, payload.username, payload.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง",
        )
    token = create_admin_token(payload.username.strip())
    return AdminLoginResponse(access_token=token, username=payload.username.strip())


@router.get("/dashboard", response_model=DashboardSummaryOut)
def get_dashboard_summary(
    target_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
):
    day = target_date or date.today()
    month_start = day.replace(day=1)

    bookings_for_day = db.execute(
        select(Booking)
        .where(Booking.booking_date == day)
        .order_by(Booking.start_time.asc())
    ).scalars().all()

    blocked_for_day = db.execute(
        select(BlockedSlot)
        .where(BlockedSlot.slot_date == day)
        .order_by(BlockedSlot.start_time.asc())
    ).scalars().all()

    pending_count = db.execute(
        select(func.count(Booking.id)).where(Booking.status == BookingStatus.PENDING.value)
    ).scalar_one()

    confirmed_count = sum(
        1 for b in bookings_for_day if b.status == BookingStatus.CONFIRMED.value
    )
    completed_count = sum(
        1 for b in bookings_for_day if b.status == BookingStatus.COMPLETED.value
    )

    today_revenue = sum(
        b.final_price for b in bookings_for_day if b.status == BookingStatus.COMPLETED.value
    )

    month_revenue = db.execute(
        select(func.coalesce(func.sum(Booking.final_price), 0.0)).where(
            Booking.status == BookingStatus.COMPLETED.value,
            Booking.booking_date >= month_start,
            Booking.booking_date <= day,
        )
    ).scalar_one()

    total_customers = db.execute(select(func.count(Customer.id))).scalar_one()

    return DashboardSummaryOut(
        date=day,
        pending_count=int(pending_count),
        confirmed_count=confirmed_count,
        completed_count=completed_count,
        today_revenue=float(today_revenue),
        month_revenue=float(month_revenue or 0.0),
        total_customers=int(total_customers),
        bookings=bookings_for_day,
        blocked_slots=blocked_for_day,
    )


@router.get("/bookings", response_model=List[BookingOut])
def list_all_bookings(
    status_filter: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = select(Booking).order_by(Booking.booking_date.desc(), Booking.start_time.asc())
    if status_filter:
        stmt = stmt.where(Booking.status == status_filter)
    return db.execute(stmt).scalars().all()


@router.post("/bookings/walk-in", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def add_walk_in_booking(payload: WalkInBookingCreate, db: Session = Depends(get_db)):
    try:
        return create_walk_in_booking(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/bookings/{booking_id}/confirm", response_model=BookingOut)
def admin_confirm_booking(booking_id: int, db: Session = Depends(get_db)):
    try:
        return confirm_booking(db, booking_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/bookings/{booking_id}/reject", response_model=BookingOut)
def admin_reject_booking(booking_id: int, db: Session = Depends(get_db)):
    try:
        return reject_booking(db, booking_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/bookings/{booking_id}/complete", response_model=BookingOut)
def admin_complete_booking(booking_id: int, db: Session = Depends(get_db)):
    try:
        return complete_booking(db, booking_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/bookings/{booking_id}/cancel", response_model=BookingOut)
def admin_cancel_booking(booking_id: int, db: Session = Depends(get_db)):
    try:
        return cancel_booking(db, booking_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/blocked-slots", response_model=List[BlockedSlotOut])
def list_blocked_slots(
    slot_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = select(BlockedSlot).order_by(BlockedSlot.slot_date.asc(), BlockedSlot.start_time.asc())
    if slot_date:
        stmt = stmt.where(BlockedSlot.slot_date == slot_date)
    return db.execute(stmt).scalars().all()


@router.post("/blocked-slots", response_model=BlockedSlotOut, status_code=status.HTTP_201_CREATED)
def create_blocked_slot(payload: BlockedSlotCreate, db: Session = Depends(get_db)):
    start_t = parse_hhmm(payload.start_time)
    end_t = parse_hhmm(payload.end_time)
    if start_t >= end_t:
        raise HTTPException(status_code=400, detail="เวลาสิ้นสุดต้องมากกว่าเวลาเริ่มต้น")
    block = BlockedSlot(
        slot_date=payload.slot_date,
        start_time=start_t,
        end_time=end_t,
        reason=payload.reason.strip() or "ร้านปิดรับคิวชั่วคราว",
    )
    db.add(block)
    db.commit()
    db.refresh(block)
    return block


@router.delete("/blocked-slots/{slot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_blocked_slot(slot_id: int, db: Session = Depends(get_db)):
    block = db.get(BlockedSlot, slot_id)
    if block is None:
        raise HTTPException(status_code=404, detail="ไม่พบช่วงเวลาที่ปิดรับคิว")
    db.delete(block)
    db.commit()


@router.get("/services", response_model=List[ServiceOut])
def admin_list_services(db: Session = Depends(get_db)):
    return db.execute(select(Service).order_by(Service.id.asc())).scalars().all()


@router.post("/services", response_model=ServiceOut, status_code=status.HTTP_201_CREATED)
def admin_create_service(payload: ServiceCreate, db: Session = Depends(get_db)):
    service = Service(**payload.model_dump())
    db.add(service)
    db.commit()
    db.refresh(service)
    return service


@router.patch("/services/{service_id}", response_model=ServiceOut)
def admin_update_service(service_id: int, payload: ServiceUpdate, db: Session = Depends(get_db)):
    service = db.get(Service, service_id)
    if service is None:
        raise HTTPException(status_code=404, detail="ไม่พบบริการ")
    for key, val in payload.model_dump(exclude_unset=True).items():
        setattr(service, key, val)
    db.commit()
    db.refresh(service)
    return service


@router.get("/promotions", response_model=List[PromotionOut])
def admin_list_promotions(db: Session = Depends(get_db)):
    return db.execute(select(Promotion).order_by(Promotion.id.desc())).scalars().all()


@router.post("/promotions", response_model=PromotionOut, status_code=status.HTTP_201_CREATED)
def admin_create_promotion(payload: PromotionCreate, db: Session = Depends(get_db)):
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="วันสิ้นสุดโปรโมชั่นต้องไม่ก่อนวันเริ่มต้น")
    services = []
    if payload.service_ids:
        services = db.execute(
            select(Service).where(Service.id.in_(payload.service_ids))
        ).scalars().all()

    promo = Promotion(
        title=payload.title,
        description=payload.description,
        discount_type=payload.discount_type,
        discount_value=payload.discount_value,
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_active=payload.is_active,
        services=services,
    )
    db.add(promo)
    db.commit()
    db.refresh(promo)
    return promo


@router.patch("/promotions/{promo_id}", response_model=PromotionOut)
def admin_update_promotion(promo_id: int, payload: PromotionUpdate, db: Session = Depends(get_db)):
    promo = db.get(Promotion, promo_id)
    if promo is None:
        raise HTTPException(status_code=404, detail="ไม่พบโปรโมชั่น")
    data = payload.model_dump(exclude_unset=True)
    service_ids = data.pop("service_ids", None)
    for key, val in data.items():
        setattr(promo, key, val)
    if service_ids is not None:
        promo.services = (
            db.execute(select(Service).where(Service.id.in_(service_ids))).scalars().all()
            if service_ids
            else []
        )
    db.commit()
    db.refresh(promo)
    return promo


@router.delete("/promotions/{promo_id}", status_code=status.HTTP_204_NO_CONTENT)
def admin_delete_promotion(promo_id: int, db: Session = Depends(get_db)):
    promo = db.get(Promotion, promo_id)
    if promo is None:
        raise HTTPException(status_code=404, detail="ไม่พบโปรโมชั่น")
    db.delete(promo)
    db.commit()


@router.get("/rewards", response_model=List[RewardOut])
def admin_list_rewards(db: Session = Depends(get_db)):
    return db.execute(select(Reward).order_by(Reward.points_required.asc())).scalars().all()


@router.post("/rewards", response_model=RewardOut, status_code=status.HTTP_201_CREATED)
def admin_create_reward(payload: RewardCreate, db: Session = Depends(get_db)):
    services = []
    if payload.service_ids:
        services = db.execute(
            select(Service).where(Service.id.in_(payload.service_ids))
        ).scalars().all()

    reward = Reward(
        title=payload.title,
        description=payload.description,
        points_required=payload.points_required,
        discount_type=payload.discount_type,
        discount_value=payload.discount_value,
        is_active=payload.is_active,
        services=services,
    )
    db.add(reward)
    db.commit()
    db.refresh(reward)
    return reward


@router.patch("/rewards/{reward_id}", response_model=RewardOut)
def admin_update_reward(reward_id: int, payload: RewardUpdate, db: Session = Depends(get_db)):
    reward = db.get(Reward, reward_id)
    if reward is None:
        raise HTTPException(status_code=404, detail="ไม่พบรายการแลกแต้ม")
    data = payload.model_dump(exclude_unset=True)
    service_ids = data.pop("service_ids", None)
    for key, val in data.items():
        setattr(reward, key, val)
    if service_ids is not None:
        reward.services = (
            db.execute(select(Service).where(Service.id.in_(service_ids))).scalars().all()
            if service_ids
            else []
        )
    db.commit()
    db.refresh(reward)
    return reward


@router.delete("/rewards/{reward_id}", status_code=status.HTTP_204_NO_CONTENT)
def admin_delete_reward(reward_id: int, db: Session = Depends(get_db)):
    reward = db.get(Reward, reward_id)
    if reward is None:
        raise HTTPException(status_code=404, detail="ไม่พบรายการแลกแต้ม")
    db.delete(reward)
    db.commit()


@router.get("/shop-settings", response_model=ShopSettingsOut)
def admin_get_shop_settings(db: Session = Depends(get_db)):
    shop = get_shop_settings(db)
    return ShopSettingsOut(
        id=shop.id,
        shop_name=shop.shop_name,
        open_time=shop.open_time,
        close_time=shop.close_time,
        slot_interval_minutes=shop.slot_interval_minutes,
        closed_weekdays=shop.closed_weekdays,
        reminder_minutes_before=shop.reminder_minutes_before,
        owner_line_user_id=shop.owner_line_user_id,
        line_mock_mode=settings.line_mock_mode,
    )


@router.patch("/shop-settings", response_model=ShopSettingsOut)
def admin_update_shop_settings(payload: ShopSettingsUpdate, db: Session = Depends(get_db)):
    shop = get_shop_settings(db)
    data = payload.model_dump(exclude_unset=True)
    new_open = data.get("open_time", shop.open_time)
    new_close = data.get("close_time", shop.close_time)
    if parse_hhmm(new_open) >= parse_hhmm(new_close):
        raise HTTPException(status_code=400, detail="เวลาปิดร้านต้องมากกว่าเวลาเปิดร้าน")
    for key, val in data.items():
        setattr(shop, key, val)
    db.commit()
    db.refresh(shop)
    return ShopSettingsOut(
        id=shop.id,
        shop_name=shop.shop_name,
        open_time=shop.open_time,
        close_time=shop.close_time,
        slot_interval_minutes=shop.slot_interval_minutes,
        closed_weekdays=shop.closed_weekdays,
        reminder_minutes_before=shop.reminder_minutes_before,
        owner_line_user_id=shop.owner_line_user_id,
        line_mock_mode=settings.line_mock_mode,
    )


@router.post("/change-password", status_code=status.HTTP_200_OK)
def admin_change_password(
    payload: AdminPasswordUpdate,
    admin_user: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if not verify_admin_credentials(db, admin_user, payload.current_password):
        raise HTTPException(status_code=400, detail="รหัสผ่านปัจจุบันไม่ถูกต้อง")
    shop = get_shop_settings(db)
    shop.admin_password_hash = hash_password(payload.new_password)
    db.commit()
    return {"status": "ok", "message": "เปลี่ยนรหัสผ่านเรียบร้อยแล้ว"}


@router.get("/notifications/mock", response_model=List[NotificationLogOut])
def admin_list_mock_notifications(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return db.execute(
        select(NotificationLog).order_by(desc(NotificationLog.id)).limit(limit)
    ).scalars().all()


@router.post("/reminders/run", response_model=ReminderRunOut)
def admin_run_reminders_now(db: Session = Depends(get_db)):
    sent_ids = process_due_reminders(db)
    return ReminderRunOut(sent_count=len(sent_ids), booking_ids=sent_ids)
