# beautysalon. — ระบบจองคิวร้านเสริมสวย & สะสมแต้ม (LINE OA + Web Dashboard)

ระบบจัดการคิวร้านทำผมและเสริมสวยสำหรับร้านที่มีช่างคนเดียว (Single-Operator) เชื่อมต่อ **LINE Official Account (Messaging API + LINE LIFF)** ควบคู่กับ **Web Admin Dashboard** สำหรับเจ้าของร้าน พร้อมระบบสะสมแต้มแบบ Upsell, โปรโมชั่นตามเทศกาล และแจ้งเตือนล่วงหน้า 30 นาทีก่อนถึงคิว

---

## ฟีเจอร์หลัก

### ฝั่งลูกค้า (LINE OA + LINE LIFF)
- **จองคิวผ่าน LINE LIFF (`/liff/booking`):** เลือกบริการ, ดูช่วงเวลาว่างแบบ Real-time ที่คำนวณจากระยะเวลาบริการและป้องกันคิวซ้อน, เลือกใช้โปรโมชั่นเทศกาลหรือตัดแต้มสะสมเป็นส่วนลด (ไม่ลดซ้ำซ้อน)
- **บัตรสะสมแต้ม & คิวของฉัน (`/liff/my-bookings`):** ดูแต้มสะสม, ประวัติแต้มเข้า-ออก, สิทธิ์แลกส่วนลดที่กำหนดเฉพาะบริการ, และสถานะ/ยกเลิกคิว (คืนแต้มอัตโนมัติหากยกเลิกหรือถูกปฏิเสธ)
- **แชทบอท LINE OA แบบอยู่ร่วมกับเจ้าของร้าน:**
  - ส่ง **Welcome Menu Card** เมื่อแอดเพื่อน (`follow` event)
  - ตอบคำสั่งสำคัญอัตโนมัติ (เช่น `เมนู`, `จองคิว`, `โปรโมชั่น` / `รับโปรโมชัน`, `เช็กแต้ม`, `ว่างไหม`, `ดูไอดี`)
  - **ไม่ตอบแทรกแชทคุยทั่วไป** เพื่อให้เจ้าของร้านพิมพ์คุยตอบคำถามลูกค้าเองได้ตามปกติ

### ฝั่งเจ้าของร้าน / คุณแม่ (LINE Notification + Admin Dashboard)
- **รับแจ้งเตือน & กดรับคิวจากแชท LINE:** เมื่อมีคิวใหม่ ระบบส่ง Flex Message พร้อมปุ่ม `[รับคิว]` / `[ปฏิเสธ]` เข้า LINE เจ้าของร้าน และแจ้งผลกลับไปยังลูกค้าอัตโนมัติ
- **แจ้งเตือนก่อนถึงคิวล่วงหน้า 30 นาที:** Background Scheduler ตรวจสอบคิวสถานะ `CONFIRMED` ทุก 60 วินาที เพื่อส่งเตือนทั้งลูกค้าและเจ้าของร้าน (ครั้งเดียวต่อคิว)
- **ระบบความปลอดภัยหลังบ้าน (`/admin`):** ป้องกันทุก `/api/admin/*` ด้วย Signed Bearer Token (`HMAC-SHA256`), รหัสผ่านแบบแฮช (`PBKDF2-SHA256`), และเปลี่ยนรหัสผ่านได้ในหน้าตั้งค่าร้าน
- **จัดการตารางคิว & ร้าน:** เพิ่มคิว Walk-in, ปิดช่วงเวลารับคิว, ปิดงานเพื่อแจกแต้มอัตโนมัติ, สร้างโปรโมชั่นเทศกาล, ตั้งกติกาแลกแต้มเฉพาะบริการ, และแก้ไขชื่อร้าน/เวลาทำการได้ตลอดเวลา (ค่าเริ่มต้น: `beautysalon.` เปิด `08:00 - 20:00`)
- **LINE Mock Mode:** พัฒนาและทดสอบครบวงจรในเครื่องได้แม้ยังไม่ได้เชื่อมต่อ LINE Developers จริง

---

## เทคโนโลยีที่ใช้ (Tech Stack)

- **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS, `@line/liff`, Lucide Icons
- **Backend:** Python FastAPI, SQLAlchemy 2, Pydantic v2, httpx
- **Database:** SQLite (Development) / รองรับ PostgreSQL (Production ผ่าน `DATABASE_URL`)
- **Integration:** LINE Messaging API (Webhook, Flex Message, Push/Reply) & LINE LIFF

---

## โครงสร้างโปรเจ็ค

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, lifespan, 30-min reminder loop
│   │   ├── config.py            # Environment settings
│   │   ├── database.py          # SQLAlchemy engine & SQLite schema helper
│   │   ├── models.py            # ORM models (9 tables)
│   │   ├── schemas.py           # Pydantic request/response schemas
│   │   ├── routers/             # public.py, admin.py, line_webhook.py
│   │   └── services/            # slot, pricing, booking, auth, reminder, line, seed
│   ├── tests/
│   │   └── test_booking_flow.py # Pytest suite (6 test cases)
│   ├── .env.example
│   └── requirements.txt
└── frontend/
    ├── src/
    │   ├── app/
    │   │   ├── page.tsx         # หน้าหลักร้าน & ทางเข้าทดสอบ
    │   │   ├── admin/           # หลังบ้านเจ้าของร้าน (ต้องล็อกอิน)
    │   │   └── liff/            # /liff/booking & /liff/my-bookings
    │   └── lib/                 # api.ts (fetch + admin token) & liff.ts
    ├── next.config.mjs          # Proxy /api/* -> BACKEND_INTERNAL_URL
    ├── .env.local.example
    └── package.json
```

---

## การติดตั้งและรันในเครื่อง (Local Development)

### 1. ตั้งค่าและรัน Backend (FastAPI — พอร์ต 8000)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

- API Docs (Swagger): `http://localhost:8000/docs`
- บัญชีเจ้าของร้านเริ่มต้นตั้งค่าใน `backend/.env` (`ADMIN_USERNAME`, `ADMIN_PASSWORD`)

### 2. ตั้งค่าและรัน Frontend (Next.js — พอร์ต 3000)

```powershell
cd frontend
npm install
Copy-Item .env.local.example .env.local
npm run dev
```

- เปิดใช้งานได้ที่ `http://localhost:3000`

---

## การทดสอบ (Tests & Build)

```powershell
# Backend tests (pytest)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend production build & type check
cd frontend
npm run build
```

---

## การเชื่อมต่อ LINE Developers จริง (ทดสอบผ่าน Tunnel)

1. สร้าง **Provider** เดียวกันใน LINE Developers Console แล้วสร้าง **Messaging API Channel** และ **LINE Login Channel** ไว้ใต้ **Provider เดียวกัน** (เพื่อให้ `userId` ของลูกค้าตรงกันทั้งสองฝั่ง)
2. เปิด Tunnel ชี้ไปที่พอร์ต `3000` (Next.js จะ Proxy `/api/*` ไปพอร์ต `8000` ให้อัตโนมัติ):
   ```powershell
   cloudflared.exe tunnel --url http://localhost:3000
   ```
3. ตั้งค่า URL บน LINE Developers Console:
   - **Messaging API -> Webhook URL:** `https://<tunnel-domain>/api/line/webhook` (เปิด `Use webhook` และปิด Auto-response ใน LINE OA Manager)
   - **LINE Login -> LIFF -> Endpoint URL:** `https://<tunnel-domain>/liff/booking` (Scope: `profile`)
4. อัปเดตไฟล์ตั้งค่าในเครื่อง:
   - `backend/.env`: ตั้ง `LINE_MOCK_MODE=false`, ใส่ `LINE_CHANNEL_SECRET`, `LINE_CHANNEL_ACCESS_TOKEN`, `LINE_OWNER_USER_ID` (รหัส `U...` 33 ตัว — พิมพ์ `ดูไอดี` ในแชท LINE OA เพื่อดูได้), `LINE_LIFF_ID`, และอัปเดต `CORS_ORIGINS`
   - `frontend/.env.local`: ใส่ `NEXT_PUBLIC_LIFF_ID=<LIFF_ID>` (เว้น `NEXT_PUBLIC_API_URL=` ว่างไว้)
5. รีสตาร์ท Backend และ Frontend แล้วกด **Verify** ที่ Webhook URL

---

## การ Deploy ขึ้น Cloud (สายฟรี: Neon + Render + Vercel)

1. **Database (PostgreSQL ฟรี บน Neon):**
   - สร้างโปรเจ็คบน [Neon](https://neon.tech) แล้วคัดลอก Connection String (`postgresql://...`) เก็บไว้สำหรับใส่ใน `DATABASE_URL`
2. **Backend (`FastAPI` ฟรี บน Render):**
   - เชื่อมต่อ Repo บน [Render](https://render.com) โดยเลือกใช้ไฟล์ `render.yaml` (Blueprint) หรือสร้าง Web Service ตั้ง Root Directory เป็น `backend`
   - Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - ตั้งค่า Environment Variables: `DATABASE_URL`, `ADMIN_PASSWORD`, `LINE_CHANNEL_SECRET`, `LINE_CHANNEL_ACCESS_TOKEN`, `LINE_OWNER_USER_ID`, `LINE_LIFF_ID`, `CORS_ORIGINS` (ใส่ URL ของ Vercel)
3. **Frontend (`Next.js` ฟรี บน Vercel):**
   - Import Repo บน [Vercel](https://vercel.com) ตั้ง Root Directory เป็น `frontend`
   - ตั้งค่า Environment Variables:
     - `NEXT_PUBLIC_LIFF_ID=<LIFF_ID>`
     - `BACKEND_INTERNAL_URL=https://<render-service>.onrender.com`
     - `NEXT_PUBLIC_API_URL=` (เว้นว่างไว้เพื่อใช้ Proxy `/api/*`)
4. **อัปเดต LINE Developers Console ด้วย URL ถาวร:**
   - **Webhook URL:** `https://<render-service>.onrender.com/api/line/webhook` (กด Verify)
   - **LIFF Endpoint URL:** `https://<vercel-app>.vercel.app/liff/booking`
5. *(ตัวเลือกเสริมสำหรับ Render Free)* ตั้ง [cron-job.org](https://cron-job.org) (ฟรี) ยิง `GET https://<render-service>.onrender.com/health` ทุกๆ 10 นาที เพื่อช่วยปลุกเซิร์ฟเวอร์ไม่ให้หลับและให้ตัวแจ้งเตือน 30 นาทีทำงานต่อเนื่อง
