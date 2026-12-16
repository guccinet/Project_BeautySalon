from datetime import date, datetime, time, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import Base, get_db, normalize_database_url
from app.main import app
from app.models import Booking, BookingStatus
from app.services.reminder_service import process_due_reminders
from app.services.seed import seed_initial_data
from app.services.slot_service import THAI_TZ


@pytest.fixture()
def db_session_factory(tmp_path):
    db_path = tmp_path / "test_salon.db"
    engine = create_engine(
        f"sqlite:///{db_path}", connect_args={"check_same_thread": False}, future=True
    )
    TestingSessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    Base.metadata.create_all(bind=engine)
    with TestingSessionLocal() as db:
        seed_initial_data(db)
    return TestingSessionLocal


@pytest.fixture()
def client(db_session_factory, monkeypatch):
    monkeypatch.setattr(settings, "line_mock_mode", True)
    monkeypatch.setattr(settings, "line_channel_secret", "")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def get_admin_headers(client: TestClient, password: str = settings.admin_password) -> dict:
    res = client.post(
        "/api/admin/login",
        json={"username": settings.admin_username, "password": password},
    )
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_admin_auth_protection_and_password_change(client: TestClient):
    # Unauthenticated access to admin & sensitive routes must be blocked
    assert client.get("/api/admin/dashboard").status_code == 401
    assert client.patch("/api/admin/shop-settings", json={"shop_name": "hacked"}).status_code == 401
    assert client.get("/api/admin/notifications/mock").status_code == 401
    assert (
        client.post(
            "/api/line/mock-postback",
            json={"data": "action=confirm_booking&booking_id=1"},
        ).status_code
        == 401
    )

    # Public shop endpoint must not expose owner_line_user_id
    pub_shop = client.get("/api/shop")
    assert pub_shop.status_code == 200
    assert "owner_line_user_id" not in pub_shop.json()

    # Wrong password rejected
    bad_login = client.post(
        "/api/admin/login",
        json={"username": settings.admin_username, "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    # Valid login + change password
    headers = get_admin_headers(client)
    chg = client.post(
        "/api/admin/change-password",
        headers=headers,
        json={"current_password": settings.admin_password, "new_password": "newpass2026"},
    )
    assert chg.status_code == 200

    # Old password no longer works; new password works
    old_login = client.post(
        "/api/admin/login",
        json={"username": settings.admin_username, "password": settings.admin_password},
    )
    assert old_login.status_code == 401
    new_headers = get_admin_headers(client, password="newpass2026")
    assert client.get("/api/admin/shop-settings", headers=new_headers).status_code == 200


def test_shop_defaults_and_editable_name(client: TestClient):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["database"] == "connected"
    assert normalize_database_url("postgres://user:pass@host/db") == "postgresql://user:pass@host/db"

    res = client.get("/api/shop")
    assert res.status_code == 200
    data = res.json()
    assert data["shop_name"] == "beautysalon."
    assert data["open_time"] == "08:00"
    assert data["close_time"] == "20:00"
    assert data["reminder_minutes_before"] == 30

    headers = get_admin_headers(client)
    upd = client.patch(
        "/api/admin/shop-settings",
        headers=headers,
        json={"shop_name": "ร้านแม่สวย"},
    )
    assert upd.status_code == 200
    assert upd.json()["shop_name"] == "ร้านแม่สวย"


def test_booking_overlap_and_line_postback_confirm_complete(client: TestClient):
    headers = get_admin_headers(client)
    services = client.get("/api/services").json()
    wash = next(s for s in services if "สระ-ไดร์" in s["name"])
    color = next(s for s in services if "ทำสี" in s["name"])
    target_date = (date.today() + timedelta(days=2)).isoformat()

    # Book wash & blow (45 min) at 10:00
    b1 = client.post(
        "/api/bookings",
        json={
            "line_user_id": "U_TEST_01",
            "display_name": "คุณเมย์",
            "phone": "0891112222",
            "service_id": wash["id"],
            "booking_date": target_date,
            "start_time": "10:00",
        },
    )
    assert b1.status_code == 201
    booking_id = b1.json()["id"]
    assert b1.json()["status"] == "PENDING"

    # Attempt overlapping booking (color 120 min at 09:30 -> 11:30 overlaps 10:00-10:45)
    b_overlap = client.post(
        "/api/bookings",
        json={
            "line_user_id": "U_TEST_02",
            "display_name": "คุณฟ้า",
            "phone": "0893334444",
            "service_id": color["id"],
            "booking_date": target_date,
            "start_time": "09:30",
        },
    )
    assert b_overlap.status_code == 400
    assert "ซ้อน" in b_overlap.json()["detail"]

    # Check simulated owner notification exists (requires admin auth)
    logs = client.get("/api/admin/notifications/mock", headers=headers).json()
    assert any(
        log["message_type"] == "OWNER_NEW_BOOKING" and log["booking_id"] == booking_id
        for log in logs
    )

    # Mom confirms via LINE Postback simulation
    pb = client.post(
        "/api/line/mock-postback",
        headers=headers,
        json={"data": f"action=confirm_booking&booking_id={booking_id}"},
    )
    assert pb.status_code == 200
    assert "รับคิว" in pb.json()["reply"]

    # Complete booking -> awards points
    comp = client.post(f"/api/admin/bookings/{booking_id}/complete", headers=headers)
    assert comp.status_code == 200
    assert comp.json()["status"] == "COMPLETED"
    assert comp.json()["points_awarded"] == wash["points_earned"]

    profile = client.get("/api/customers/me?line_user_id=U_TEST_01").json()
    assert profile["points_balance"] == wash["points_earned"]


def test_pricing_non_stacking_and_reward_eligibility_and_refund(client: TestClient):
    headers = get_admin_headers(client)
    services = client.get("/api/services").json()
    steam = next(s for s in services if "อบไอน้ำ" in s["name"])
    straighten = next(s for s in services if "ยืดผม" in s["name"])
    promos = client.get("/api/promotions").json()
    rewards = client.get("/api/rewards").json()

    steam_promo = next(p for p in promos if any(s["id"] == steam["id"] for s in p["services"]))
    steam_reward = next(r for r in rewards if r["points_required"] == 5)
    wash_free_reward = next(r for r in rewards if r["points_required"] == 8)

    target_date = (date.today() + timedelta(days=3)).isoformat()

    # Demo customer U_DEMO_CUSTOMER_01 starts with 6 points
    # 1. Cannot stack promotion + reward
    stacked = client.get(
        "/api/pricing/preview",
        params={
            "service_id": steam["id"],
            "booking_date": target_date,
            "promotion_id": steam_promo["id"],
            "reward_id": steam_reward["id"],
            "line_user_id": "U_DEMO_CUSTOMER_01",
        },
    )
    assert stacked.status_code == 400

    # 2. Cannot use free wash reward on hair straightening
    wrong_service = client.get(
        "/api/pricing/preview",
        params={
            "service_id": straighten["id"],
            "booking_date": target_date,
            "reward_id": wash_free_reward["id"],
            "line_user_id": "U_DEMO_CUSTOMER_01",
        },
    )
    assert wrong_service.status_code == 400

    # 3. Valid reward booking (5 points -> 20% off steam 350 = 280)
    booking = client.post(
        "/api/bookings",
        json={
            "line_user_id": "U_DEMO_CUSTOMER_01",
            "display_name": "คุณนุ่น",
            "phone": "0812345678",
            "service_id": steam["id"],
            "booking_date": target_date,
            "start_time": "14:00",
            "reward_id": steam_reward["id"],
        },
    )
    assert booking.status_code == 201
    b_data = booking.json()
    assert b_data["final_price"] == 280.0
    assert b_data["points_used"] == 5

    # Points deducted from 6 -> 1
    prof_after_book = client.get("/api/customers/me?line_user_id=U_DEMO_CUSTOMER_01").json()
    assert prof_after_book["points_balance"] == 1

    # Mom rejects -> points refunded back to 6
    rej = client.post(f"/api/admin/bookings/{b_data['id']}/reject", headers=headers)
    assert rej.status_code == 200
    assert rej.json()["status"] == "REJECTED"

    prof_after_reject = client.get("/api/customers/me?line_user_id=U_DEMO_CUSTOMER_01").json()
    assert prof_after_reject["points_balance"] == 6


def test_30_minute_reminder_sends_once_for_confirmed_booking(client: TestClient, db_session_factory):
    headers = get_admin_headers(client)
    services = client.get("/api/services").json()
    wash = next(s for s in services if "สระ-ไดร์" in s["name"])
    target_date = date.today() + timedelta(days=1)

    # Create and confirm a booking for 10:00 tomorrow
    b_res = client.post(
        "/api/bookings",
        json={
            "line_user_id": "U_DEMO_CUSTOMER_01",
            "display_name": "คุณนุ่น",
            "phone": "0812345678",
            "service_id": wash["id"],
            "booking_date": target_date.isoformat(),
            "start_time": "10:00",
        },
    )
    assert b_res.status_code == 201
    booking_id = b_res.json()["id"]

    # Confirm booking
    assert client.post(f"/api/admin/bookings/{booking_id}/confirm", headers=headers).status_code == 200

    # At 09:00 (60 mins before): should NOT send reminder
    with db_session_factory() as db:
        early = process_due_reminders(
            db, now_dt=datetime.combine(target_date, time(9, 0), tzinfo=THAI_TZ)
        )
        assert early == []

        # At 09:32 (28 mins before): SHOULD send reminder
        due = process_due_reminders(
            db, now_dt=datetime.combine(target_date, time(9, 32), tzinfo=THAI_TZ)
        )
        assert due == [booking_id]

        # Running again at 09:35: should NOT send duplicate
        repeat = process_due_reminders(
            db, now_dt=datetime.combine(target_date, time(9, 35), tzinfo=THAI_TZ)
        )
        assert repeat == []

        refreshed = db.get(Booking, booking_id)
        assert refreshed.status == BookingStatus.CONFIRMED.value
        assert refreshed.reminder_sent_at is not None

    logs = client.get("/api/admin/notifications/mock", headers=headers).json()
    assert any(
        log["message_type"] == "CUSTOMER_REMINDER_30M" and log["booking_id"] == booking_id
        for log in logs
    )
    assert any(
        log["message_type"] == "OWNER_REMINDER_30M" and log["booking_id"] == booking_id
        for log in logs
    )


def test_line_webhook_ignores_casual_chat_and_handles_commands(client: TestClient):
    follow = client.post(
        "/api/line/webhook",
        json={
            "events": [
                {
                    "type": "follow",
                    "replyToken": "dummy",
                    "source": {"userId": "U_DEMO_CUSTOMER_01"},
                }
            ]
        },
    )
    assert follow.status_code == 200
    assert follow.json()["results"][0]["handled"] is True

    casual = client.post(
        "/api/line/webhook",
        json={
            "events": [
                {
                    "type": "message",
                    "replyToken": "dummy",
                    "source": {"userId": "U_DEMO_CUSTOMER_01"},
                    "message": {"type": "text", "text": "แม่คะ ทำสีผมน้ำตาลราคาเท่าไหร่"},
                }
            ]
        },
    )
    assert casual.status_code == 200
    assert casual.json()["results"][0]["handled"] is False

    for phrase in ["เช็กแต้ม", "เช็คแต้ม", "รับโปรโมชัน", "จองคิว", "ดูไอดี"]:
        cmd = client.post(
            "/api/line/webhook",
            json={
                "events": [
                    {
                        "type": "message",
                        "replyToken": "dummy",
                        "source": {"userId": "U_DEMO_CUSTOMER_01"},
                        "message": {"type": "text", "text": phrase},
                    }
                ]
            },
        )
        assert cmd.status_code == 200
        assert cmd.json()["results"][0]["handled"] is True

    promo_pb = client.post(
        "/api/line/webhook",
        json={
            "events": [
                {
                    "type": "postback",
                    "replyToken": "dummy",
                    "source": {"userId": "U_DEMO_CUSTOMER_01"},
                    "postback": {"data": "action=show_promotions"},
                }
            ]
        },
    )
    assert promo_pb.status_code == 200
    assert promo_pb.json()["events_processed"] == 1
