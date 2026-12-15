from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Booking, Customer, Promotion, Reward, Service
from app.schemas import (
    AvailabilityResponse,
    BookingCreate,
    BookingOut,
    CustomerProfileOut,
    PricePreviewResponse,
    PromotionOut,
    PublicShopSettingsOut,
    RewardOut,
    ServiceOut,
)
from app.services.booking_service import cancel_booking, create_line_booking
from app.services.pricing_service import build_price_preview
from app.services.slot_service import get_available_slots, get_shop_settings

router = APIRouter(prefix="/api", tags=["public"])


@router.get("/shop", response_model=PublicShopSettingsOut)
def read_shop_settings(db: Session = Depends(get_db)):
    shop = get_shop_settings(db)
    return PublicShopSettingsOut(
        id=shop.id,
        shop_name=shop.shop_name,
        open_time=shop.open_time,
        close_time=shop.close_time,
        slot_interval_minutes=shop.slot_interval_minutes,
        closed_weekdays=shop.closed_weekdays,
        reminder_minutes_before=shop.reminder_minutes_before,
        line_mock_mode=settings.line_mock_mode,
    )


@router.get("/services", response_model=List[ServiceOut])
def list_active_services(db: Session = Depends(get_db)):
    return db.execute(
        select(Service).where(Service.is_active.is_(True)).order_by(Service.id.asc())
    ).scalars().all()


@router.get("/promotions", response_model=List[PromotionOut])
def list_active_promotions(
    target_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
):
    check_date = target_date or date.today()
    return db.execute(
        select(Promotion)
        .where(
            Promotion.is_active.is_(True),
            Promotion.start_date <= check_date,
            Promotion.end_date >= check_date,
        )
        .order_by(Promotion.id.desc())
    ).scalars().all()


@router.get("/rewards", response_model=List[RewardOut])
def list_active_rewards(db: Session = Depends(get_db)):
    return db.execute(
        select(Reward).where(Reward.is_active.is_(True)).order_by(Reward.points_required.asc())
    ).scalars().all()


@router.get("/slots", response_model=AvailabilityResponse)
def read_available_slots(
    service_id: int = Query(...),
    target_date: date = Query(..., alias="date"),
    db: Session = Depends(get_db),
):
    service = db.get(Service, service_id)
    if service is None or not service.is_active:
        raise HTTPException(status_code=404, detail="ไม่พบบริการที่เลือก")
    return get_available_slots(db, target_date, service)


@router.get("/pricing/preview", response_model=PricePreviewResponse)
def preview_pricing(
    service_id: int = Query(...),
    booking_date: date = Query(...),
    promotion_id: Optional[int] = Query(default=None),
    reward_id: Optional[int] = Query(default=None),
    line_user_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    service = db.get(Service, service_id)
    if service is None or not service.is_active:
        raise HTTPException(status_code=404, detail="ไม่พบบริการที่เลือก")

    customer = None
    if line_user_id:
        customer = db.execute(
            select(Customer).where(Customer.line_user_id == line_user_id)
        ).scalar_one_or_none()

    try:
        return build_price_preview(
            db=db,
            service=service,
            target_date=booking_date,
            promotion_id=promotion_id,
            reward_id=reward_id,
            customer=customer,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/bookings", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def submit_booking(payload: BookingCreate, db: Session = Depends(get_db)):
    try:
        return create_line_booking(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/bookings/me", response_model=List[BookingOut])
def list_my_bookings(
    line_user_id: str = Query(...),
    db: Session = Depends(get_db),
):
    customer = db.execute(
        select(Customer).where(Customer.line_user_id == line_user_id)
    ).scalar_one_or_none()
    if customer is None:
        return []
    return db.execute(
        select(Booking)
        .where(Booking.customer_id == customer.id)
        .order_by(desc(Booking.booking_date), desc(Booking.start_time))
    ).scalars().all()


@router.post("/bookings/{booking_id}/cancel", response_model=BookingOut)
def cancel_my_booking(
    booking_id: int,
    line_user_id: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
):
    try:
        return cancel_booking(db, booking_id, line_user_id=line_user_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/customers/me", response_model=CustomerProfileOut)
def read_customer_profile(
    line_user_id: str = Query(...),
    display_name: str = Query(default="ลูกค้า LINE"),
    db: Session = Depends(get_db),
):
    customer = db.execute(
        select(Customer).where(Customer.line_user_id == line_user_id)
    ).scalar_one_or_none()
    if customer is None:
        customer = Customer(
            line_user_id=line_user_id,
            display_name=display_name,
            points_balance=0,
        )
        db.add(customer)
        db.commit()
        db.refresh(customer)
    return customer
