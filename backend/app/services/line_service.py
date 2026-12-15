import base64
import hashlib
import hmac
import json
import logging
from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Booking, Customer, NotificationLog, Promotion, Reward
from app.services.slot_service import format_hhmm, get_shop_settings

logger = logging.getLogger("beautysalon.line")


def verify_line_signature(body: bytes, signature: str) -> bool:
    if settings.line_mock_mode or not settings.line_channel_secret:
        return True
    mac = hmac.new(
        settings.line_channel_secret.encode("utf-8"),
        body,
        hashlib.sha256,
    ).digest()
    expected = base64.b64encode(mac).decode("utf-8")
    return hmac.compare_digest(expected, signature or "")


def _format_price(value: float) -> str:
    return f"{int(value):,}" if value == int(value) else f"{value:,.2f}"


def build_owner_booking_flex(booking: Booking, shop_name: str) -> Dict[str, Any]:
    time_range = f"{format_hhmm(booking.start_time)} - {format_hhmm(booking.end_time)} น."
    discount_text = (
        f"-{_format_price(booking.discount_amount)} บาท"
        if booking.discount_amount > 0
        else "ไม่มี"
    )
    return {
        "type": "flex",
        "altText": f"มีคิวใหม่จากคุณ {booking.customer.display_name} ({booking.service.name})",
        "contents": {
            "type": "bubble",
            "header": {
                "type": "box",
                "layout": "vertical",
                "backgroundColor": "#BE185D",
                "contents": [
                    {
                        "type": "text",
                        "text": f"คิวใหม่รอยืนยัน • {shop_name}",
                        "color": "#FFFFFF",
                        "weight": "bold",
                        "size": "md",
                    }
                ],
            },
            "body": {
                "type": "box",
                "layout": "vertical",
                "spacing": "sm",
                "contents": [
                    {"type": "text", "text": booking.service.name, "weight": "bold", "size": "lg"},
                    {"type": "text", "text": f"ลูกค้า: {booking.customer.display_name}", "size": "sm"},
                    {"type": "text", "text": f"โทร: {booking.customer.phone or '-'}", "size": "sm"},
                    {"type": "text", "text": f"วันที่: {booking.booking_date.isoformat()}", "size": "sm"},
                    {"type": "text", "text": f"เวลา: {time_range}", "size": "sm", "weight": "bold"},
                    {"type": "text", "text": f"ส่วนลด: {discount_text}", "size": "sm"},
                    {
                        "type": "text",
                        "text": f"ยอดสุทธิ: {_format_price(booking.final_price)} บาท",
                        "size": "md",
                        "weight": "bold",
                        "color": "#BE185D",
                    },
                ],
            },
            "footer": {
                "type": "box",
                "layout": "horizontal",
                "spacing": "sm",
                "contents": [
                    {
                        "type": "button",
                        "style": "primary",
                        "color": "#059669",
                        "action": {
                            "type": "postback",
                            "label": "รับคิว",
                            "data": f"action=confirm_booking&booking_id={booking.id}",
                            "displayText": f"ยืนยันรับคิว #{booking.id}",
                        },
                    },
                    {
                        "type": "button",
                        "style": "secondary",
                        "action": {
                            "type": "postback",
                            "label": "ปฏิเสธ",
                            "data": f"action=reject_booking&booking_id={booking.id}",
                            "displayText": f"ปฏิเสธคิว #{booking.id}",
                        },
                    },
                ],
            },
        },
    }


def build_customer_status_flex(
    booking: Booking,
    shop_name: str,
    title: str,
    subtitle: str,
    header_color: str,
) -> Dict[str, Any]:
    time_range = f"{format_hhmm(booking.start_time)} - {format_hhmm(booking.end_time)} น."
    return {
        "type": "flex",
        "altText": f"{title}: {booking.service.name} ({booking.booking_date.isoformat()} {time_range})",
        "contents": {
            "type": "bubble",
            "header": {
                "type": "box",
                "layout": "vertical",
                "backgroundColor": header_color,
                "contents": [
                    {"type": "text", "text": f"{title} • {shop_name}", "color": "#FFFFFF", "weight": "bold"}
                ],
            },
            "body": {
                "type": "box",
                "layout": "vertical",
                "spacing": "sm",
                "contents": [
                    {"type": "text", "text": subtitle, "wrap": True, "size": "sm"},
                    {"type": "separator", "margin": "md"},
                    {"type": "text", "text": f"บริการ: {booking.service.name}", "weight": "bold", "size": "sm"},
                    {"type": "text", "text": f"วันที่: {booking.booking_date.isoformat()}", "size": "sm"},
                    {"type": "text", "text": f"เวลา: {time_range}", "size": "sm"},
                    {
                        "type": "text",
                        "text": f"ยอดชำระหน้าร้าน: {_format_price(booking.final_price)} บาท",
                        "size": "sm",
                        "color": "#BE185D",
                        "weight": "bold",
                    },
                ],
            },
        },
    }


def get_liff_url() -> Optional[str]:
    liff_id = settings.line_liff_id.strip()
    return f"https://liff.line.me/{liff_id}" if liff_id else None


def _build_booking_footer(label: str = "จองคิวทำผมเลย") -> Optional[Dict[str, Any]]:
    liff_url = get_liff_url()
    if not liff_url:
        return None
    return {
        "type": "box",
        "layout": "vertical",
        "contents": [
            {
                "type": "button",
                "style": "primary",
                "color": "#BE185D",
                "action": {
                    "type": "uri",
                    "label": label,
                    "uri": liff_url,
                },
            }
        ],
    }


def build_welcome_menu_flex(shop_name: str, open_time: str, close_time: str) -> Dict[str, Any]:
    liff_url = get_liff_url()
    booking_button: Dict[str, Any] = (
        {
            "type": "button",
            "style": "primary",
            "color": "#BE185D",
            "action": {"type": "uri", "label": "จองคิวทำผม (เลือกเวลาว่าง)", "uri": liff_url},
        }
        if liff_url
        else {
            "type": "button",
            "style": "primary",
            "color": "#BE185D",
            "action": {
                "type": "postback",
                "label": "ดูเวลาว่างวันนี้",
                "data": "action=check_today_slots",
                "displayText": "วันนี้ว่างไหม",
            },
        }
    )

    return {
        "type": "flex",
        "altText": f"ยินดีต้อนรับสู่ {shop_name} กดเลือกเมนูได้เลยค่ะ",
        "contents": {
            "type": "bubble",
            "header": {
                "type": "box",
                "layout": "vertical",
                "backgroundColor": "#BE185D",
                "contents": [
                    {
                        "type": "text",
                        "text": f"ยินดีต้อนรับ • {shop_name}",
                        "color": "#FFFFFF",
                        "weight": "bold",
                        "size": "md",
                    },
                    {
                        "type": "text",
                        "text": f"เปิดบริการทุกวัน {open_time} - {close_time} น.",
                        "color": "#FCE7F3",
                        "size": "xs",
                    },
                ],
            },
            "body": {
                "type": "box",
                "layout": "vertical",
                "spacing": "sm",
                "contents": [
                    {
                        "type": "text",
                        "text": "เลือกทำรายการได้จากปุ่มด้านล่าง หรือพิมพ์สอบถามกับช่างได้เลยค่ะ",
                        "wrap": True,
                        "size": "sm",
                    }
                ],
            },
            "footer": {
                "type": "box",
                "layout": "vertical",
                "spacing": "sm",
                "contents": [
                    booking_button,
                    {
                        "type": "box",
                        "layout": "horizontal",
                        "spacing": "sm",
                        "contents": [
                            {
                                "type": "button",
                                "style": "secondary",
                                "action": {
                                    "type": "postback",
                                    "label": "โปรโมชั่น",
                                    "data": "action=show_promotions",
                                    "displayText": "ดูโปรโมชั่น",
                                },
                            },
                            {
                                "type": "button",
                                "style": "secondary",
                                "action": {
                                    "type": "postback",
                                    "label": "เช็กแต้ม",
                                    "data": "action=show_loyalty",
                                    "displayText": "เช็กแต้มสะสม",
                                },
                            },
                        ],
                    },
                    {
                        "type": "button",
                        "style": "link",
                        "height": "sm",
                        "action": {
                            "type": "postback",
                            "label": "เช็กเวลาว่างวันนี้",
                            "data": "action=check_today_slots",
                            "displayText": "วันนี้ว่างไหม",
                        },
                    },
                ],
            },
        },
    }


def build_loyalty_card_flex(customer: Customer, rewards: List[Reward], shop_name: str) -> Dict[str, Any]:
    reward_lines = [
        {
            "type": "text",
            "text": f"• {r.points_required} แต้ม: {r.title}",
            "size": "xs",
            "wrap": True,
        }
        for r in rewards[:4]
    ]
    if not reward_lines:
        reward_lines = [{"type": "text", "text": "ยังไม่มีรายการแลกแต้มในขณะนี้", "size": "xs"}]

    contents: Dict[str, Any] = {
        "type": "bubble",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#9D174D",
            "contents": [
                {"type": "text", "text": f"บัตรสะสมแต้ม • {shop_name}", "color": "#FFFFFF", "weight": "bold"}
            ],
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "spacing": "sm",
            "contents": [
                {"type": "text", "text": f"สวัสดีคุณ {customer.display_name}", "size": "sm"},
                {
                    "type": "text",
                    "text": f"{customer.points_balance} แต้ม",
                    "size": "xxl",
                    "weight": "bold",
                    "color": "#BE185D",
                },
                {"type": "separator", "margin": "md"},
                {"type": "text", "text": "สิทธิพิเศษแลกแต้ม:", "weight": "bold", "size": "sm"},
                *reward_lines,
            ],
        },
    }
    footer = _build_booking_footer("จองคิว / แลกแต้ม")
    if footer:
        contents["footer"] = footer

    return {
        "type": "flex",
        "altText": f"บัตรสะสมแต้ม {shop_name}: คุณมี {customer.points_balance} แต้ม",
        "contents": contents,
    }


def build_promotions_flex(promotions: List[Promotion], shop_name: str) -> Dict[str, Any]:
    items = []
    for promo in promotions[:5]:
        discount_label = (
            f"ลด {int(promo.discount_value)}%"
            if promo.discount_type == "PERCENT"
            else f"ลด {_format_price(promo.discount_value)} บาท"
        )
        items.append(
            {
                "type": "text",
                "text": f"• {promo.title} ({discount_label})",
                "size": "sm",
                "wrap": True,
            }
        )
    if not items:
        items = [{"type": "text", "text": "ยังไม่มีโปรโมชั่นพิเศษในขณะนี้", "size": "sm"}]

    contents: Dict[str, Any] = {
        "type": "bubble",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#DB2777",
            "contents": [
                {"type": "text", "text": f"โปรโมชั่นพิเศษ • {shop_name}", "color": "#FFFFFF", "weight": "bold"}
            ],
        },
        "body": {"type": "box", "layout": "vertical", "spacing": "sm", "contents": items},
    }
    footer = _build_booking_footer("จองคิวใช้โปรโมชั่น")
    if footer:
        contents["footer"] = footer

    return {
        "type": "flex",
        "altText": f"โปรโมชั่นล่าสุดจาก {shop_name}",
        "contents": contents,
    }


def send_line_push(
    db: Session,
    recipient_role: str,
    recipient_line_id: Optional[str],
    message_payload: Dict[str, Any],
    message_type: str,
    summary: str,
    booking_id: Optional[int] = None,
) -> NotificationLog:
    sent_live = False
    if not settings.line_mock_mode and settings.line_channel_access_token and recipient_line_id:
        try:
            resp = httpx.post(
                "https://api.line.me/v2/bot/message/push",
                headers={
                    "Authorization": f"Bearer {settings.line_channel_access_token}",
                    "Content-Type": "application/json",
                },
                json={"to": recipient_line_id, "messages": [message_payload]},
                timeout=10.0,
            )
            sent_live = resp.status_code == 200
            if not sent_live:
                logger.warning("LINE push failed (%s): %s", resp.status_code, resp.text)
        except Exception as exc:
            logger.warning("LINE push error: %s", exc)
    else:
        logger.info("[LINE MOCK -> %s] %s", recipient_role, summary)

    log_entry = NotificationLog(
        recipient_role=recipient_role,
        recipient_line_id=recipient_line_id,
        booking_id=booking_id,
        message_type=message_type,
        summary=summary,
        payload_json=json.dumps(message_payload, ensure_ascii=False),
        sent_via_line=sent_live,
    )
    db.add(log_entry)
    db.flush()
    return log_entry


def send_line_reply(reply_token: str, messages: List[Dict[str, Any]]) -> bool:
    if settings.line_mock_mode or not settings.line_channel_access_token or not reply_token:
        return False
    try:
        resp = httpx.post(
            "https://api.line.me/v2/bot/message/reply",
            headers={
                "Authorization": f"Bearer {settings.line_channel_access_token}",
                "Content-Type": "application/json",
            },
            json={"replyToken": reply_token, "messages": messages},
            timeout=10.0,
        )
        return resp.status_code == 200
    except Exception as exc:
        logger.warning("LINE reply error: %s", exc)
        return False


def get_owner_line_id(db: Session) -> Optional[str]:
    shop = get_shop_settings(db)
    db_owner = (shop.owner_line_user_id or "").strip()
    env_owner = settings.line_owner_user_id.strip()
    if db_owner and db_owner != "MOCK_OWNER_MOM":
        return db_owner
    if env_owner:
        return env_owner
    return db_owner or "MOCK_OWNER_MOM"


def notify_owner_new_booking(db: Session, booking: Booking) -> None:
    shop = get_shop_settings(db)
    owner_id = get_owner_line_id(db)
    flex = build_owner_booking_flex(booking, shop.shop_name)
    summary = (
        f"แจ้งเตือนคุณแม่: คิวใหม่ #{booking.id} {booking.customer.display_name} "
        f"({booking.service.name} {booking.booking_date.isoformat()} {format_hhmm(booking.start_time)})"
    )
    send_line_push(
        db=db,
        recipient_role="OWNER",
        recipient_line_id=owner_id,
        message_payload=flex,
        message_type="OWNER_NEW_BOOKING",
        summary=summary,
        booking_id=booking.id,
    )


def notify_customer_booking_update(
    db: Session,
    booking: Booking,
    title: str,
    subtitle: str,
    header_color: str,
    message_type: str,
) -> None:
    if not booking.customer.line_user_id:
        return
    shop = get_shop_settings(db)
    flex = build_customer_status_flex(booking, shop.shop_name, title, subtitle, header_color)
    summary = f"แจ้งลูกค้า {booking.customer.display_name}: {title} (คิว #{booking.id})"
    send_line_push(
        db=db,
        recipient_role="CUSTOMER",
        recipient_line_id=booking.customer.line_user_id,
        message_payload=flex,
        message_type=message_type,
        summary=summary,
        booking_id=booking.id,
    )


def notify_upcoming_booking_reminder(db: Session, booking: Booking, minutes_left: int) -> None:
    """Notify both the customer (if LINE-linked) and the shop owner before appointment time."""
    shop = get_shop_settings(db)
    time_range = f"{format_hhmm(booking.start_time)} - {format_hhmm(booking.end_time)} น."

    if booking.customer.line_user_id:
        customer_flex = build_customer_status_flex(
            booking=booking,
            shop_name=shop.shop_name,
            title=f"แจ้งเตือนคิวในอีก {minutes_left} นาที",
            subtitle=(
                f"ใกล้ถึงเวลานัดแล้วค่ะ! อีกประมาณ {minutes_left} นาที ({time_range}) "
                f"สำหรับบริการ {booking.service.name} ที่ร้าน {shop.shop_name}"
            ),
            header_color="#2563EB",
        )
        send_line_push(
            db=db,
            recipient_role="CUSTOMER",
            recipient_line_id=booking.customer.line_user_id,
            message_payload=customer_flex,
            message_type="CUSTOMER_REMINDER_30M",
            summary=(
                f"เตือนนัดลูกค้า {booking.customer.display_name}: คิว #{booking.id} "
                f"อีก {minutes_left} นาที ({time_range})"
            ),
            booking_id=booking.id,
        )

    owner_id = get_owner_line_id(db)
    owner_msg = {
        "type": "text",
        "text": (
            f"[เตือนคิวล่วงหน้า {minutes_left} นาที]\n"
            f"คิว #{booking.id}: คุณ{booking.customer.display_name}\n"
            f"บริการ: {booking.service.name}\n"
            f"เวลา: {time_range}"
        ),
    }
    send_line_push(
        db=db,
        recipient_role="OWNER",
        recipient_line_id=owner_id,
        message_payload=owner_msg,
        message_type="OWNER_REMINDER_30M",
        summary=(
            f"เตือนคุณแม่: คิว #{booking.id} {booking.customer.display_name} "
            f"({booking.service.name}) จะเริ่มในอีก {minutes_left} นาที"
        ),
        booking_id=booking.id,
    )
