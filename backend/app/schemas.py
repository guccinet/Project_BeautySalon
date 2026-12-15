from datetime import date, datetime, time
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class PublicShopSettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    shop_name: str
    open_time: str
    close_time: str
    slot_interval_minutes: int
    closed_weekdays: str
    reminder_minutes_before: int = 30
    line_mock_mode: bool = True


class ShopSettingsOut(PublicShopSettingsOut):
    owner_line_user_id: Optional[str] = None


class ShopSettingsUpdate(BaseModel):
    shop_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    open_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    close_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    slot_interval_minutes: Optional[int] = Field(default=None, ge=15, le=120)
    closed_weekdays: Optional[str] = None
    owner_line_user_id: Optional[str] = None
    reminder_minutes_before: Optional[int] = Field(default=None, ge=5, le=180)


class AdminLoginRequest(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class AdminLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str


class AdminPasswordUpdate(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=6, max_length=128)


class ReminderRunOut(BaseModel):
    sent_count: int
    booking_ids: List[int] = Field(default_factory=list)


class ServiceBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    category: str = Field(default="ทั่วไป", max_length=80)
    price: float = Field(..., gt=0)
    duration_minutes: int = Field(..., ge=15, le=480)
    points_earned: int = Field(default=1, ge=0, le=20)
    description: str = ""
    is_active: bool = True


class ServiceCreate(ServiceBase):
    pass


class ServiceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    category: Optional[str] = None
    price: Optional[float] = Field(default=None, gt=0)
    duration_minutes: Optional[int] = Field(default=None, ge=15, le=480)
    points_earned: Optional[int] = Field(default=None, ge=0, le=20)
    description: Optional[str] = None
    is_active: Optional[bool] = None


class ServiceOut(ServiceBase):
    model_config = ConfigDict(from_attributes=True)

    id: int


class PromotionCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=160)
    description: str = ""
    discount_type: str = Field(default="PERCENT", pattern="^(PERCENT|FIXED)$")
    discount_value: float = Field(..., gt=0)
    start_date: date
    end_date: date
    is_active: bool = True
    service_ids: List[int] = Field(default_factory=list)


class PromotionUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    discount_type: Optional[str] = Field(default=None, pattern="^(PERCENT|FIXED)$")
    discount_value: Optional[float] = Field(default=None, gt=0)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    is_active: Optional[bool] = None
    service_ids: Optional[List[int]] = None


class PromotionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    discount_type: str
    discount_value: float
    start_date: date
    end_date: date
    is_active: bool
    services: List[ServiceOut] = Field(default_factory=list)


class RewardCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=160)
    description: str = ""
    points_required: int = Field(..., ge=1, le=100)
    discount_type: str = Field(default="PERCENT", pattern="^(PERCENT|FIXED|FREE)$")
    discount_value: float = Field(default=0.0, ge=0)
    is_active: bool = True
    service_ids: List[int] = Field(default_factory=list)


class RewardUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    points_required: Optional[int] = Field(default=None, ge=1, le=100)
    discount_type: Optional[str] = Field(default=None, pattern="^(PERCENT|FIXED|FREE)$")
    discount_value: Optional[float] = Field(default=None, ge=0)
    is_active: Optional[bool] = None
    service_ids: Optional[List[int]] = None


class RewardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    points_required: int
    discount_type: str
    discount_value: float
    is_active: bool
    services: List[ServiceOut] = Field(default_factory=list)


class PointTransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    booking_id: Optional[int] = None
    change_amount: int
    reason: str
    created_at: datetime


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    line_user_id: Optional[str] = None
    display_name: str
    phone: Optional[str] = None
    points_balance: int
    created_at: datetime


class CustomerProfileOut(CustomerOut):
    point_transactions: List[PointTransactionOut] = Field(default_factory=list)


class SlotOption(BaseModel):
    start_time: str
    end_time: str
    available: bool
    reason: Optional[str] = None


class AvailabilityResponse(BaseModel):
    date: date
    service_id: int
    service_name: str
    duration_minutes: int
    is_shop_closed: bool
    slots: List[SlotOption]


class PricePreviewResponse(BaseModel):
    service_id: int
    base_price: float
    promotion_id: Optional[int] = None
    promotion_title: Optional[str] = None
    reward_id: Optional[int] = None
    reward_title: Optional[str] = None
    discount_amount: float
    final_price: float
    points_used: int
    points_earned_on_complete: int
    available_promotions: List[PromotionOut] = Field(default_factory=list)


class BookingCreate(BaseModel):
    line_user_id: Optional[str] = None
    display_name: str = Field(..., min_length=1, max_length=120)
    phone: str = Field(..., min_length=8, max_length=32)
    service_id: int
    booking_date: date
    start_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    promotion_id: Optional[int] = None
    reward_id: Optional[int] = None
    note: str = ""


class WalkInBookingCreate(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=120)
    phone: Optional[str] = None
    service_id: int
    booking_date: date
    start_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    promotion_id: Optional[int] = None
    note: str = ""


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int
    service_id: int
    booking_date: date
    start_time: time
    end_time: time
    source: str
    status: str
    base_price: float
    promotion_id: Optional[int] = None
    reward_id: Optional[int] = None
    discount_amount: float
    final_price: float
    points_used: int
    points_awarded: int
    note: str
    reminder_sent_at: Optional[datetime] = None
    created_at: datetime
    customer: CustomerOut
    service: ServiceOut
    promotion: Optional[PromotionOut] = None
    reward: Optional[RewardOut] = None


class BlockedSlotCreate(BaseModel):
    slot_date: date
    start_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    reason: str = "ร้านไม่ว่าง / ปิดรับคิวชั่วคราว"


class BlockedSlotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slot_date: date
    start_time: time
    end_time: time
    reason: str
    created_at: datetime


class NotificationLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    recipient_role: str
    recipient_line_id: Optional[str] = None
    booking_id: Optional[int] = None
    message_type: str
    summary: str
    payload_json: str
    sent_via_line: bool
    created_at: datetime


class DashboardSummaryOut(BaseModel):
    date: date
    pending_count: int
    confirmed_count: int
    completed_count: int
    today_revenue: float
    month_revenue: float
    total_customers: int
    bookings: List[BookingOut]
    blocked_slots: List[BlockedSlotOut]
