from datetime import date, timedelta
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Customer, DiscountType, Promotion, Reward, Service, ShopSettings


def seed_initial_data(db: Session) -> None:
    """Seed default shop settings, salon services, seasonal promo, rewards, and a demo LINE customer."""
    shop = db.get(ShopSettings, 1)
    if shop is None:
        shop = ShopSettings(
            id=1,
            shop_name=settings.default_shop_name,
            open_time=settings.default_open_time,
            close_time=settings.default_close_time,
            slot_interval_minutes=30,
            closed_weekdays="",
            owner_line_user_id=settings.line_owner_user_id or "MOCK_OWNER_MOM",
        )
        db.add(shop)
        db.flush()

    existing_services = db.execute(select(Service)).scalars().all()
    if not existing_services:
        wash_blow = Service(
            name="สระ-ไดร์",
            category="สระ-ไดร์ / ตัดแต่ง",
            price=150,
            duration_minutes=45,
            points_earned=1,
            description="สระผมผ่อนคลาย พร้อมไดร์จัดทรงสวยงาม",
        )
        haircut = Service(
            name="ตัดผมหญิง / ซอยจัดทรง",
            category="สระ-ไดร์ / ตัดแต่ง",
            price=200,
            duration_minutes=45,
            points_earned=1,
            description="ตัดแต่งทรงผมตามสไตล์ที่ต้องการ",
        )
        nails = Service(
            name="ทำเล็บเจล",
            category="ทำเล็บ",
            price=250,
            duration_minutes=60,
            points_earned=1,
            description="ทาสีเจลเรียบหรูหรือเพ้นท์ลายมินิมอล",
        )
        steam = Service(
            name="อบไอน้ำบำรุงผม",
            category="บำรุงผม",
            price=350,
            duration_minutes=60,
            points_earned=1,
            description="ฟื้นฟูผมแห้งเสียให้นุ่มลื่นเงางาม",
        )
        color = Service(
            name="ทำสีผมแฟชั่น / ปิดผมขาว",
            category="ทำสี / ยืด",
            price=1200,
            duration_minutes=120,
            points_earned=2,
            description="ทำสีผมสวยสม่ำเสมอ พร้อมบำรุงก่อน-หลังทำสี",
        )
        straighten = Service(
            name="ยืดผมถาวร",
            category="ทำสี / ยืด",
            price=1500,
            duration_minutes=150,
            points_earned=2,
            description="ยืดผมตรงนุ่มสลวย เป็นธรรมชาติ ไม่ลีบแบน",
        )
        db.add_all([wash_blow, haircut, nails, steam, color, straighten])
        db.flush()

        today = date.today()
        winter_promo = Promotion(
            title="โปรรับหน้าหนาว สระ-ไดร์ ลด 20%",
            description="หน้าหนาวไม่อยากสระผมเอง มาสระ-ไดร์อุ่นๆ ที่ร้านลดทันที 20%",
            discount_type=DiscountType.PERCENT.value,
            discount_value=20,
            start_date=today - timedelta(days=7),
            end_date=today + timedelta(days=45),
            is_active=True,
            services=[wash_blow],
        )
        steam_promo = Promotion(
            title="โปรบำรุงผมนุ่ม อบไอน้ำลด 50 บาท",
            description="ดูแลเส้นผมให้นุ่มชุ่มชื้น ลดพิเศษ 50 บาท",
            discount_type=DiscountType.FIXED.value,
            discount_value=50,
            start_date=today - timedelta(days=3),
            end_date=today + timedelta(days=30),
            is_active=True,
            services=[steam],
        )
        db.add_all([winter_promo, steam_promo])

        reward_steam = Reward(
            title="ใช้ 5 แต้ม ลดอบไอน้ำ 20%",
            description="สะสมแต้มจากการสระ-ไดร์หรือทำเล็บ มาลดค่าอบไอน้ำได้ทันที",
            points_required=5,
            discount_type=DiscountType.PERCENT.value,
            discount_value=20,
            is_active=True,
            services=[steam],
        )
        reward_wash_free = Reward(
            title="ใช้ 8 แต้ม ฟรี สระ-ไดร์ 1 ครั้ง",
            description="แลกฟรีบริการสระ-ไดร์ 1 ครั้ง (เฉพาะบริการสระ-ไดร์)",
            points_required=8,
            discount_type=DiscountType.FREE.value,
            discount_value=0,
            is_active=True,
            services=[wash_blow],
        )
        reward_color_discount = Reward(
            title="ใช้ 10 แต้ม ลดทำสีผม / ยืดผม 15%",
            description="ตัดแต้มสะสมมาเป็นส่วนลด 15% สำหรับทำสีผมหรือยืดผม",
            points_required=10,
            discount_type=DiscountType.PERCENT.value,
            discount_value=15,
            is_active=True,
            services=[color, straighten],
        )
        db.add_all([reward_steam, reward_wash_free, reward_color_discount])

    demo_customer = db.execute(
        select(Customer).where(Customer.line_user_id == "U_DEMO_CUSTOMER_01")
    ).scalar_one_or_none()
    if demo_customer is None:
        db.add(
            Customer(
                line_user_id="U_DEMO_CUSTOMER_01",
                display_name="คุณนุ่น (ลูกค้าทดสอบ)",
                phone="0812345678",
                points_balance=6,
            )
        )

    db.commit()
