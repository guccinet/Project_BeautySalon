from datetime import date
from typing import List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Customer, DiscountType, Promotion, Reward, Service
from app.schemas import PricePreviewResponse, PromotionOut


def calculate_discount_amount(base_price: float, discount_type: str, discount_value: float) -> float:
    if discount_type == DiscountType.FREE.value:
        return round(base_price, 2)
    if discount_type == DiscountType.PERCENT.value:
        discount = base_price * (discount_value / 100.0)
        return round(min(base_price, max(0.0, discount)), 2)
    if discount_type == DiscountType.FIXED.value:
        return round(min(base_price, max(0.0, discount_value)), 2)
    return 0.0


def get_active_promotions_for_service(
    db: Session, service_id: int, target_date: date
) -> List[Promotion]:
    promos = db.execute(
        select(Promotion).where(
            Promotion.is_active.is_(True),
            Promotion.start_date <= target_date,
            Promotion.end_date >= target_date,
        )
    ).scalars().all()

    matched: List[Promotion] = []
    for promo in promos:
        if not promo.services or any(s.id == service_id for s in promo.services):
            matched.append(promo)
    return matched


def evaluate_pricing(
    db: Session,
    service: Service,
    target_date: date,
    promotion_id: Optional[int] = None,
    reward_id: Optional[int] = None,
    customer: Optional[Customer] = None,
) -> Tuple[float, float, int, Optional[Promotion], Optional[Reward], List[Promotion]]:
    """
    Validate and compute discount for a service booking.
    Rule: A booking can use EITHER a seasonal promotion OR a point reward, never both.
    """
    if promotion_id is not None and reward_id is not None:
        raise ValueError("ไม่สามารถใช้โปรโมชั่นร่วมกับแต้มสะสมในคิวเดียวกันได้ กรุณาเลือกอย่างใดอย่างหนึ่ง")

    active_promos = get_active_promotions_for_service(db, service.id, target_date)
    base_price = float(service.price)
    discount_amount = 0.0
    points_used = 0
    chosen_promo: Optional[Promotion] = None
    chosen_reward: Optional[Reward] = None

    if promotion_id is not None:
        chosen_promo = next((p for p in active_promos if p.id == promotion_id), None)
        if chosen_promo is None:
            raise ValueError("โปรโมชั่นที่เลือกไม่ร่วมรายการหรือหมดอายุแล้ว")
        discount_amount = calculate_discount_amount(
            base_price, chosen_promo.discount_type, chosen_promo.discount_value
        )

    elif reward_id is not None:
        if customer is None:
            raise ValueError("ไม่พบข้อมูลลูกค้าสำหรับแลกแต้มสะสม")
        chosen_reward = db.get(Reward, reward_id)
        if chosen_reward is None or not chosen_reward.is_active:
            raise ValueError("ไม่พบรายการแลกแต้มหรือปิดใช้งานแล้ว")
        if chosen_reward.services and not any(s.id == service.id for s in chosen_reward.services):
            raise ValueError("รายการแลกแต้มนี้ไม่สามารถใช้กับบริการที่เลือกได้")
        if customer.points_balance < chosen_reward.points_required:
            raise ValueError(
                f"แต้มสะสมไม่เพียงพอ (ต้องใช้ {chosen_reward.points_required} แต้ม แต่คุณมี {customer.points_balance} แต้ม)"
            )
        points_used = chosen_reward.points_required
        discount_amount = calculate_discount_amount(
            base_price, chosen_reward.discount_type, chosen_reward.discount_value
        )

    final_price = round(max(0.0, base_price - discount_amount), 2)
    return discount_amount, final_price, points_used, chosen_promo, chosen_reward, active_promos


def build_price_preview(
    db: Session,
    service: Service,
    target_date: date,
    promotion_id: Optional[int] = None,
    reward_id: Optional[int] = None,
    customer: Optional[Customer] = None,
) -> PricePreviewResponse:
    discount_amount, final_price, points_used, chosen_promo, chosen_reward, active_promos = (
        evaluate_pricing(
            db=db,
            service=service,
            target_date=target_date,
            promotion_id=promotion_id,
            reward_id=reward_id,
            customer=customer,
        )
    )
    points_earned = service.points_earned if final_price > 0 else 0
    return PricePreviewResponse(
        service_id=service.id,
        base_price=float(service.price),
        promotion_id=chosen_promo.id if chosen_promo else None,
        promotion_title=chosen_promo.title if chosen_promo else None,
        reward_id=chosen_reward.id if chosen_reward else None,
        reward_title=chosen_reward.title if chosen_reward else None,
        discount_amount=discount_amount,
        final_price=final_price,
        points_used=points_used,
        points_earned_on_complete=points_earned,
        available_promotions=[PromotionOut.model_validate(p) for p in active_promos],
    )
