import json
from datetime import date
from typing import Any, Dict, List
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Customer, Promotion, Reward, Service
from app.services.auth_service import require_admin
from app.services.booking_service import confirm_booking, reject_booking
from app.services.line_service import (
    build_loyalty_card_flex,
    build_promotions_flex,
    build_welcome_menu_flex,
    get_liff_url,
    send_line_reply,
    verify_line_signature,
)
from app.services.slot_service import get_available_slots, get_shop_settings

router = APIRouter(prefix="/api/line", tags=["line"])


class MockPostbackRequest(BaseModel):
    data: str


def _build_loyalty_messages(db: Session, user_id: str) -> List[Dict[str, Any]]:
    shop = get_shop_settings(db)
    customer = db.execute(
        select(Customer).where(Customer.line_user_id == user_id)
    ).scalar_one_or_none()
    if customer is None:
        liff_url = get_liff_url()
        hint = f"\nเปิดหน้าจองคิวได้ที่: {liff_url}" if liff_url else ""
        return [
            {
                "type": "text",
                "text": (
                    f"ยินดีต้อนรับสู่ {shop.shop_name} ค่ะ "
                    f"ตอนนี้ยังไม่มีประวัติแต้มสะสม กดปุ่ม 'จองคิว' เพื่อเริ่มสะสมแต้มได้เลยนะคะ{hint}"
                ),
            }
        ]
    rewards = db.execute(
        select(Reward).where(Reward.is_active.is_(True)).order_by(Reward.points_required.asc())
    ).scalars().all()
    return [build_loyalty_card_flex(customer, rewards, shop.shop_name)]


def _build_promotions_messages(db: Session) -> List[Dict[str, Any]]:
    shop = get_shop_settings(db)
    today = date.today()
    promos = db.execute(
        select(Promotion).where(
            Promotion.is_active.is_(True),
            Promotion.start_date <= today,
            Promotion.end_date >= today,
        )
    ).scalars().all()
    return [build_promotions_flex(promos, shop.shop_name)]


def _build_today_slots_messages(db: Session) -> List[Dict[str, Any]]:
    shop = get_shop_settings(db)
    first_service = db.execute(
        select(Service).where(Service.is_active.is_(True)).order_by(Service.id.asc())
    ).scalars().first()
    if first_service is None:
        return [{"type": "text", "text": "กรุณากดเมนู 'จองคิว' เพื่อดูเวลาว่างล่าสุดค่ะ"}]
    availability = get_available_slots(db, date.today(), first_service)
    free_times = [s.start_time for s in availability.slots if s.available][:8]
    if availability.is_shop_closed or not free_times:
        return [{"type": "text", "text": f"วันนี้ ({date.today().isoformat()}) คิวเต็มแล้วหรือร้านปิดค่ะ"}]
    liff_url = get_liff_url()
    booking_hint = f"\nจองคิวเลย: {liff_url}" if liff_url else "\nกดเมนู 'จองคิว' เพื่อเลือกบริการและจองได้เลยค่ะ"
    return [
        {
            "type": "text",
            "text": (
                f"เวลาว่างวันนี้สำหรับ '{first_service.name}' ({shop.shop_name}):\n"
                + ", ".join(free_times)
                + booking_hint
            ),
        }
    ]


def _build_welcome_messages(db: Session) -> List[Dict[str, Any]]:
    shop = get_shop_settings(db)
    return [build_welcome_menu_flex(shop.shop_name, shop.open_time, shop.close_time)]


def _handle_postback(db: Session, raw_data: str, user_id: str) -> List[Dict[str, Any]]:
    params = parse_qs(raw_data)
    action = params.get("action", [""])[0]
    booking_id_str = params.get("booking_id", [""])[0]

    if action == "show_promotions":
        return _build_promotions_messages(db)
    if action == "show_loyalty":
        return _build_loyalty_messages(db, user_id)
    if action == "check_today_slots":
        return _build_today_slots_messages(db)

    if action in {"confirm_booking", "reject_booking"}:
        if not booking_id_str.isdigit():
            return [{"type": "text", "text": "ข้อมูลคิวไม่ถูกต้อง"}]
        booking_id = int(booking_id_str)
        try:
            if action == "confirm_booking":
                booking = confirm_booking(db, booking_id)
                return [
                    {
                        "type": "text",
                        "text": f"รับคิว #{booking.id} ({booking.customer.display_name}) เรียบร้อยแล้วค่ะ",
                    }
                ]
            booking = reject_booking(db, booking_id)
            return [
                {
                    "type": "text",
                    "text": f"ปฏิเสธคิว #{booking.id} แล้ว ระบบได้แจ้งลูกค้าให้เลือกเวลาใหม่ค่ะ",
                }
            ]
        except ValueError as exc:
            return [{"type": "text", "text": str(exc)}]

    return [{"type": "text", "text": "ไม่พบคำสั่งที่รองรับ"}]


def _handle_keyword_command(db: Session, text: str, user_id: str) -> List[Dict[str, Any]]:
    cleaned = text.strip()
    lowered = cleaned.lower()

    if cleaned in {"ดูไอดี", "เช็กไอดี", "เช็คไอดี"} or lowered == "myid":
        return [{"type": "text", "text": f"LINE User ID ของบัญชีนี้คือ:\n{user_id}"}]

    if "แต้ม" in cleaned or "คะแนน" in cleaned:
        return _build_loyalty_messages(db, user_id)

    if "โปร" in cleaned:
        return _build_promotions_messages(db)

    if "ว่างไหม" in cleaned or "คิวว่าง" in cleaned or "คิววันนี้" in cleaned:
        return _build_today_slots_messages(db)

    if cleaned in {"เมนู", "จอง", "สวัสดี", "เริ่มต้น"} or any(
        kw in cleaned for kw in ("จองคิว", "จองทำผม", "ขอลิงก์", "เมนู")
    ):
        return _build_welcome_messages(db)

    # Free-text conversation is intentionally ignored so the shop owner can chat normally.
    return []


@router.post("/webhook")
async def line_webhook(
    request: Request,
    x_line_signature: str = Header(default=""),
    db: Session = Depends(get_db),
):
    body = await request.body()
    if not verify_line_signature(body, x_line_signature):
        raise HTTPException(status_code=403, detail="Invalid LINE signature")

    payload = json.loads(body.decode("utf-8") or "{}")
    events = payload.get("events", [])
    responses = []

    for event in events:
        event_type = event.get("type")
        reply_token = event.get("replyToken", "")
        source = event.get("source", {})
        user_id = source.get("userId", "")

        if event_type == "follow":
            welcome_msgs = _build_welcome_messages(db)
            if reply_token:
                send_line_reply(reply_token, welcome_msgs)
            responses.append({"type": "follow", "handled": True})

        elif event_type == "postback":
            raw_data = event.get("postback", {}).get("data", "")
            reply_msgs = _handle_postback(db, raw_data, user_id)
            if reply_token and reply_msgs:
                send_line_reply(reply_token, reply_msgs)
            first_text = reply_msgs[0].get("text", "") if reply_msgs else ""
            responses.append({"type": "postback", "reply": first_text})

        elif event_type == "message" and event.get("message", {}).get("type") == "text":
            text = event["message"].get("text", "")
            reply_messages = _handle_keyword_command(db, text, user_id)
            if reply_messages and reply_token:
                send_line_reply(reply_token, reply_messages)
            responses.append({"type": "message", "handled": bool(reply_messages)})

    return {"status": "ok", "events_processed": len(events), "results": responses}


@router.post("/mock-postback")
def simulate_line_postback(
    payload: MockPostbackRequest,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Simulate the shop owner tapping Confirm/Reject directly inside LINE Flex Message."""
    if not settings.line_mock_mode:
        raise HTTPException(status_code=403, detail="Mock postback disabled outside mock mode")
    reply_msgs = _handle_postback(db, payload.data, "MOCK_OWNER_MOM")
    reply_text = reply_msgs[0].get("text", "") if reply_msgs else ""
    return {"status": "ok", "reply": reply_text}
