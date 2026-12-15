"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  CalendarHeart,
  Clock,
  Gift,
  LayoutDashboard,
  Sparkles,
  Tag,
} from "lucide-react";
import {
  apiFetch,
  formatBaht,
  PromotionItem,
  ServiceItem,
  ShopSettings,
} from "@/lib/api";

export default function HomePage() {
  const [shop, setShop] = useState<ShopSettings | null>(null);
  const [services, setServices] = useState<ServiceItem[]>([]);
  const [promotions, setPromotions] = useState<PromotionItem[]>([]);
  const [error, setError] = useState<string>("");

  useEffect(() => {
    Promise.all([
      apiFetch<ShopSettings>("/api/shop"),
      apiFetch<ServiceItem[]>("/api/services"),
      apiFetch<PromotionItem[]>("/api/promotions"),
    ])
      .then(([shopData, serviceData, promoData]) => {
        setShop(shopData);
        setServices(serviceData);
        setPromotions(promoData);
      })
      .catch((err: Error) => {
        setError(err.message);
      });
  }, []);

  return (
    <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <header className="rounded-3xl bg-gradient-to-br from-rose-600 via-pink-600 to-fuchsia-700 p-6 text-white shadow-lg sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/20 px-3 py-1 text-xs font-medium backdrop-blur">
              <Sparkles className="h-3.5 w-3.5" />
              LINE OA + Web Dashboard Prototype
            </span>
            <h1 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl">
              {shop?.shop_name || "beautysalon."}
            </h1>
            <p className="mt-2 flex items-center gap-2 text-sm text-pink-100">
              <Clock className="h-4 w-4" />
              เปิดให้บริการทุกวัน {shop?.open_time || "08:00"} - {shop?.close_time || "20:00"} น.
              {shop?.line_mock_mode && (
                <span className="rounded-full bg-amber-300/25 px-2.5 py-0.5 text-xs text-amber-100">
                  โหมดจำลอง LINE (Dev Mode)
                </span>
              )}
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link
              href="/liff/booking"
              className="inline-flex items-center gap-2 rounded-2xl bg-white px-5 py-3 text-sm font-semibold text-rose-600 shadow transition hover:bg-rose-50"
            >
              <CalendarHeart className="h-4 w-4" />
              จองคิวทำผม (มุมมองลูกค้า)
            </Link>
            <Link
              href="/admin"
              className="inline-flex items-center gap-2 rounded-2xl bg-rose-900/40 px-5 py-3 text-sm font-semibold text-white ring-1 ring-white/30 transition hover:bg-rose-900/60"
            >
              <LayoutDashboard className="h-4 w-4" />
              หลังบ้านคุณแม่ (Admin)
            </Link>
          </div>
        </div>
      </header>

      {error && (
        <div className="mt-6 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          ไม่สามารถเชื่อมต่อ Backend API ({error}) — กรุณาตรวจสอบว่า FastAPI กำลังรันอยู่ที่พอร์ต 8000
        </div>
      )}

      <section className="mt-8 grid gap-4 sm:grid-cols-3">
        <Link
          href="/liff/booking"
          className="group rounded-2xl border border-pink-100 bg-white p-5 shadow-sm transition hover:border-pink-300 hover:shadow-md"
        >
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-rose-100 text-rose-600">
            <CalendarHeart className="h-6 w-6" />
          </div>
          <h2 className="mt-4 text-lg font-bold text-gray-900 group-hover:text-rose-600">
            1. หน้าจองคิว (LINE LIFF)
          </h2>
          <p className="mt-1 text-sm text-gray-600">
            ลูกค้าเลือกบริการ ดูเวลาว่างที่ไม่ซ้อน เลือกใช้โปรโมชั่นหรือแต้มสะสม แล้วส่งคำขอจองถึงคุณแม่ทันที
          </p>
        </Link>

        <Link
          href="/liff/my-bookings"
          className="group rounded-2xl border border-pink-100 bg-white p-5 shadow-sm transition hover:border-pink-300 hover:shadow-md"
        >
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-amber-100 text-amber-600">
            <Gift className="h-6 w-6" />
          </div>
          <h2 className="mt-4 text-lg font-bold text-gray-900 group-hover:text-rose-600">
            2. แต้มสะสม & คิวของฉัน
          </h2>
          <p className="mt-1 text-sm text-gray-600">
            เช็กสถานะคิว (รอยืนยัน / รับคิวแล้ว) ดูบัตรสะสมแต้ม ประวัติแต้ม และสิทธิ์แลกส่วนลด
          </p>
        </Link>

        <Link
          href="/admin"
          className="group rounded-2xl border border-pink-100 bg-white p-5 shadow-sm transition hover:border-pink-300 hover:shadow-md"
        >
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-100 text-emerald-600">
            <LayoutDashboard className="h-6 w-6" />
          </div>
          <h2 className="mt-4 text-lg font-bold text-gray-900 group-hover:text-rose-600">
            3. หลังบ้านร้าน & LINE จำลอง
          </h2>
          <p className="mt-1 text-sm text-gray-600">
            รับคิว/ปฏิเสธคิว เพิ่มคิว Walk-in ปิดเวลาว่าง จัดการโปรโมชั่นเทศกาล และเปลี่ยนชื่อร้านได้ตลอด
          </p>
        </Link>
      </section>

      {promotions.length > 0 && (
        <section className="mt-8">
          <h2 className="flex items-center gap-2 text-lg font-bold text-gray-900">
            <Tag className="h-5 w-5 text-rose-600" />
            โปรโมชั่นพิเศษช่วงนี้
          </h2>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            {promotions.map((promo) => (
              <div
                key={promo.id}
                className="rounded-2xl border border-rose-200 bg-gradient-to-r from-rose-50 to-pink-50 p-4"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-rose-700">{promo.title}</span>
                  <span className="rounded-full bg-rose-600 px-2.5 py-0.5 text-xs font-semibold text-white">
                    {promo.discount_type === "PERCENT"
                      ? `ลด ${promo.discount_value}%`
                      : `ลด ${formatBaht(promo.discount_value)} บาท`}
                  </span>
                </div>
                {promo.description && (
                  <p className="mt-1 text-xs text-gray-600">{promo.description}</p>
                )}
                <p className="mt-2 text-xs text-gray-500">
                  ใช้ได้ถึง {promo.end_date} •{" "}
                  {promo.services.length > 0
                    ? promo.services.map((s) => s.name).join(", ")
                    : "ทุกบริการ"}
                </p>
              </div>
            ))}
          </div>
        </section>
      )}

      {services.length > 0 && (
        <section className="mt-8">
          <h2 className="text-lg font-bold text-gray-900">รายการบริการของร้าน</h2>
          <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {services.map((service) => (
              <div
                key={service.id}
                className="rounded-2xl border border-gray-100 bg-white p-4 shadow-sm"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-xs font-medium text-rose-600">{service.category}</span>
                    <h3 className="font-bold text-gray-900">{service.name}</h3>
                  </div>
                  <span className="text-base font-bold text-rose-600">
                    {formatBaht(service.price)} ฿
                  </span>
                </div>
                <p className="mt-1 text-xs text-gray-500">{service.description}</p>
                <div className="mt-3 flex items-center justify-between text-xs text-gray-500">
                  <span>ใช้เวลา ~{service.duration_minutes} นาที</span>
                  <span className="rounded-full bg-amber-50 px-2 py-0.5 font-medium text-amber-700">
                    +{service.points_earned} แต้ม
                  </span>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </main>
  );
}
