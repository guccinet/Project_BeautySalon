"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  CheckCircle2,
  Clock,
  Gift,
  Sparkles,
  Tag,
  UserCheck,
} from "lucide-react";
import {
  apiFetch,
  AvailabilityResponse,
  BookingItem,
  CustomerProfile,
  formatBaht,
  formatHHMM,
  PricePreview,
  PromotionItem,
  RewardItem,
  ServiceItem,
  ShopSettings,
} from "@/lib/api";
import {
  closeLiffWindowIfInClient,
  DEMO_LINE_PROFILES,
  initLiffUser,
  LiffUser,
  setStoredMockUser,
} from "@/lib/liff";

function todayIso(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export default function LiffBookingPage() {
  const [liffReady, setLiffReady] = useState(false);
  const [mockUser, setMockUser] = useState<LiffUser>(DEMO_LINE_PROFILES[0]);
  const [shop, setShop] = useState<ShopSettings | null>(null);
  const [customer, setCustomer] = useState<CustomerProfile | null>(null);
  const [services, setServices] = useState<ServiceItem[]>([]);
  const [promotions, setPromotions] = useState<PromotionItem[]>([]);
  const [rewards, setRewards] = useState<RewardItem[]>([]);

  const [selectedServiceId, setSelectedServiceId] = useState<number | null>(null);
  const [bookingDate, setBookingDate] = useState<string>(todayIso());
  const [availability, setAvailability] = useState<AvailabilityResponse | null>(null);
  const [selectedTime, setSelectedTime] = useState<string>("");

  const [discountChoice, setDiscountChoice] = useState<string>("NONE"); // "NONE" | "PROMO:<id>" | "REWARD:<id>"
  const [pricePreview, setPricePreview] = useState<PricePreview | null>(null);

  const [displayName, setDisplayName] = useState<string>("");
  const [phone, setPhone] = useState<string>("");
  const [note, setNote] = useState<string>("");

  const [loadingSlots, setLoadingSlots] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string>("");
  const [createdBooking, setCreatedBooking] = useState<BookingItem | null>(null);

  useEffect(() => {
    let active = true;
    initLiffUser()
      .then((user) => {
        if (!active || !user) return;
        setMockUser(user);
        setDisplayName(
          user.displayName.replace(" (ลูกค้าทดสอบ)", "").replace(" (ลูกค้าใหม่)", "")
        );
        setLiffReady(true);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setErrorMsg(
          err instanceof Error
            ? `เชื่อมต่อ LINE LIFF ไม่สำเร็จ: ${err.message}`
            : "เชื่อมต่อ LINE LIFF ไม่สำเร็จ"
        );
        setLiffReady(true);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    Promise.all([
      apiFetch<ShopSettings>("/api/shop"),
      apiFetch<ServiceItem[]>("/api/services"),
      apiFetch<PromotionItem[]>("/api/promotions"),
      apiFetch<RewardItem[]>("/api/rewards"),
    ])
      .then(([shopData, svcData, promoData, rewardData]) => {
        setShop(shopData);
        setServices(svcData);
        setPromotions(promoData);
        setRewards(rewardData);
        if (svcData.length > 0) {
          setSelectedServiceId(svcData[0].id);
        }
      })
      .catch((err: Error) => setErrorMsg(err.message));
  }, []);

  useEffect(() => {
    if (!liffReady || !mockUser.lineUserId) return;
    apiFetch<CustomerProfile>(
      `/api/customers/me?line_user_id=${encodeURIComponent(mockUser.lineUserId)}&display_name=${encodeURIComponent(mockUser.displayName)}`
    )
      .then((prof) => {
        setCustomer(prof);
        if (prof.phone) setPhone(prof.phone);
      })
      .catch(() => {});
  }, [liffReady, mockUser]);

  useEffect(() => {
    if (!selectedServiceId || !bookingDate) return;
    setLoadingSlots(true);
    setSelectedTime("");
    apiFetch<AvailabilityResponse>(`/api/slots?service_id=${selectedServiceId}&date=${bookingDate}`)
      .then((data) => setAvailability(data))
      .catch((err: Error) => setErrorMsg(err.message))
      .finally(() => setLoadingSlots(false));
  }, [selectedServiceId, bookingDate]);

  useEffect(() => {
    if (!selectedServiceId || !bookingDate) return;
    const params = new URLSearchParams({
      service_id: String(selectedServiceId),
      booking_date: bookingDate,
      line_user_id: mockUser.lineUserId,
    });
    if (discountChoice.startsWith("PROMO:")) {
      params.set("promotion_id", discountChoice.split(":")[1]);
    } else if (discountChoice.startsWith("REWARD:")) {
      params.set("reward_id", discountChoice.split(":")[1]);
    }

    apiFetch<PricePreview>(`/api/pricing/preview?${params.toString()}`)
      .then((preview) => {
        setPricePreview(preview);
        setErrorMsg("");
      })
      .catch((err: Error) => {
        setErrorMsg(err.message);
      });
  }, [selectedServiceId, bookingDate, discountChoice, mockUser.lineUserId]);

  const selectedService = useMemo(
    () => services.find((s) => s.id === selectedServiceId) || null,
    [services, selectedServiceId]
  );

  const eligiblePromotions = useMemo(() => {
    if (!selectedServiceId) return [];
    return promotions.filter(
      (p) => p.services.length === 0 || p.services.some((s) => s.id === selectedServiceId)
    );
  }, [promotions, selectedServiceId]);

  const eligibleRewards = useMemo(() => {
    if (!selectedServiceId) return [];
    return rewards.filter(
      (r) => r.services.length === 0 || r.services.some((s) => s.id === selectedServiceId)
    );
  }, [rewards, selectedServiceId]);

  function handleSelectService(id: number) {
    setSelectedServiceId(id);
    setDiscountChoice("NONE");
    setErrorMsg("");
  }

  function handleSwitchMockUser(lineUserId: string) {
    const found = DEMO_LINE_PROFILES.find((u) => u.lineUserId === lineUserId) || DEMO_LINE_PROFILES[0];
    setMockUser(found);
    setStoredMockUser(found);
    setDisplayName(found.displayName.replace(" (ลูกค้าทดสอบ)", "").replace(" (ลูกค้าใหม่)", ""));
    setDiscountChoice("NONE");
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedServiceId || !selectedTime) {
      setErrorMsg("กรุณาเลือกบริการและเวลาที่ต้องการจอง");
      return;
    }
    setSubmitting(true);
    setErrorMsg("");

    const body: Record<string, unknown> = {
      line_user_id: mockUser.lineUserId,
      display_name: displayName.trim() || mockUser.displayName,
      phone: phone.trim(),
      service_id: selectedServiceId,
      booking_date: bookingDate,
      start_time: selectedTime,
      note: note.trim(),
    };
    if (discountChoice.startsWith("PROMO:")) {
      body.promotion_id = Number(discountChoice.split(":")[1]);
    } else if (discountChoice.startsWith("REWARD:")) {
      body.reward_id = Number(discountChoice.split(":")[1]);
    }

    try {
      const booking = await apiFetch<BookingItem>("/api/bookings", {
        method: "POST",
        body: JSON.stringify(body),
      });
      setCreatedBooking(booking);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "จองคิวไม่สำเร็จ");
    } finally {
      setSubmitting(false);
    }
  }

  if (createdBooking) {
    return (
      <main className="mx-auto max-w-md px-4 py-8">
        <div className="rounded-3xl border border-emerald-200 bg-white p-6 shadow-md">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-amber-100 text-amber-600">
            <CheckCircle2 className="h-8 w-8" />
          </div>
          <h1 className="mt-4 text-center text-xl font-bold text-gray-900">
            ส่งคำขอจองคิวเรียบร้อย!
          </h1>
          <p className="mt-1 text-center text-sm text-gray-600">
            ระบบส่งแจ้งเตือนเข้า LINE คุณแม่แล้ว สถานะปัจจุบัน: <strong className="text-amber-600">รอยืนยันคิว</strong>
          </p>

          <div className="mt-5 space-y-2 rounded-2xl bg-rose-50/70 p-4 text-sm">
            <div className="flex justify-between">
              <span className="text-gray-500">รหัสคิว</span>
              <span className="font-semibold">#{createdBooking.id}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-500">บริการ</span>
              <span className="font-semibold">{createdBooking.service.name}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-500">วันที่</span>
              <span className="font-semibold">{createdBooking.booking_date}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-500">เวลา</span>
              <span className="font-semibold text-rose-700">
                {formatHHMM(createdBooking.start_time)} - {formatHHMM(createdBooking.end_time)} น.
              </span>
            </div>
            {createdBooking.discount_amount > 0 && (
              <div className="flex justify-between text-emerald-700">
                <span>ส่วนลด</span>
                <span>-{formatBaht(createdBooking.discount_amount)} บาท</span>
              </div>
            )}
            <div className="flex justify-between border-t border-rose-200 pt-2 text-base font-bold text-rose-700">
              <span>ยอดชำระหน้าร้าน</span>
              <span>{formatBaht(createdBooking.final_price)} บาท</span>
            </div>
          </div>

          <div className="mt-6 flex flex-col gap-2.5">
            <Link
              href="/liff/my-bookings"
              className="rounded-xl bg-rose-600 py-3 text-center text-sm font-semibold text-white hover:bg-rose-700"
            >
              ดูคิวของฉัน & แต้มสะสม
            </Link>
            {mockUser.isInClient && (
              <button
                type="button"
                onClick={() => closeLiffWindowIfInClient()}
                className="rounded-xl bg-emerald-600 py-3 text-center text-sm font-semibold text-white hover:bg-emerald-700"
              >
                ปิดหน้าต่างกลับเข้าแชท LINE
              </button>
            )}
            {mockUser.isMock && (
              <Link
                href="/admin"
                className="rounded-xl border border-gray-200 bg-white py-3 text-center text-sm font-semibold text-gray-700 hover:bg-gray-50"
              >
                ไปหน้าหลังบ้านคุณแม่ (จำลองกดรับคิวใน LINE)
              </Link>
            )}
            <button
              type="button"
              onClick={() => {
                setCreatedBooking(null);
                setSelectedTime("");
              }}
              className="py-2 text-xs text-gray-500 underline"
            >
              จองคิวเพิ่มอีกครั้ง
            </button>
          </div>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-md px-4 py-6 pb-20">
      <div className="flex items-center justify-between">
        <Link href="/" className="inline-flex items-center gap-1 text-sm text-gray-600 hover:text-rose-600">
          <ArrowLeft className="h-4 w-4" />
          หน้าแรก
        </Link>
        <Link href="/liff/my-bookings" className="text-sm font-semibold text-rose-600 hover:underline">
          คิว & แต้มของฉัน ({customer?.points_balance ?? 0} แต้ม)
        </Link>
      </div>

      <div className="mt-4 rounded-2xl bg-gradient-to-r from-rose-600 to-pink-600 p-4 text-white shadow">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-xs text-pink-100">LINE LIFF • {shop?.shop_name || "beautysalon."}</p>
            <h1 className="text-xl font-bold">จองคิวทำผมง่ายๆ ใน 3 ขั้นตอน</h1>
          </div>
          <Sparkles className="h-7 w-7 text-pink-200" />
        </div>

        {mockUser.isMock ? (
          <div className="mt-3 flex items-center justify-between rounded-xl bg-white/15 px-3 py-2 text-xs">
            <span className="flex items-center gap-1.5">
              <UserCheck className="h-4 w-4" />
              จำลองบัญชี LINE:
            </span>
            <select
              value={mockUser.lineUserId}
              onChange={(e) => handleSwitchMockUser(e.target.value)}
              className="rounded-lg bg-white px-2 py-1 text-xs font-medium text-gray-900"
            >
              {DEMO_LINE_PROFILES.map((u) => (
                <option key={u.lineUserId} value={u.lineUserId}>
                  {u.displayName}
                </option>
              ))}
            </select>
          </div>
        ) : (
          <div className="mt-3 flex items-center gap-2 rounded-xl bg-white/15 px-3 py-2 text-xs">
            <UserCheck className="h-4 w-4" />
            <span>สวัสดีคุณ {mockUser.displayName}</span>
          </div>
        )}
      </div>

      {errorMsg && (
        <div className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          {errorMsg}
        </div>
      )}

      <form onSubmit={handleSubmit} className="mt-5 space-y-6">
        {/* Step 1: Select Service */}
        <section>
          <h2 className="text-sm font-bold text-gray-900">1. เลือกบริการ</h2>
          <div className="mt-2 space-y-2.5">
            {services.map((service) => {
              const hasPromo = promotions.some(
                (p) => p.services.length === 0 || p.services.some((s) => s.id === service.id)
              );
              const active = selectedServiceId === service.id;
              return (
                <button
                  key={service.id}
                  type="button"
                  onClick={() => handleSelectService(service.id)}
                  className={`w-full rounded-2xl border p-3.5 text-left transition ${
                    active
                      ? "border-rose-500 bg-rose-50/70 ring-2 ring-rose-200"
                      : "border-gray-200 bg-white hover:border-pink-300"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-gray-900">{service.name}</span>
                        {hasPromo && (
                          <span className="rounded-full bg-rose-600 px-2 py-0.5 text-[10px] font-bold text-white">
                            PROMO
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 text-xs text-gray-500">
                        ~{service.duration_minutes} นาที • รับ +{service.points_earned} แต้ม
                      </p>
                    </div>
                    <span className="font-bold text-rose-600">{formatBaht(service.price)} ฿</span>
                  </div>
                </button>
              );
            })}
          </div>
        </section>

        {/* Step 2: Select Date & Time */}
        <section>
          <h2 className="text-sm font-bold text-gray-900">2. เลือกวันและเวลาว่าง</h2>
          <div className="mt-2 rounded-2xl border border-gray-200 bg-white p-4">
            <label className="block text-xs font-medium text-gray-600">วันที่ต้องการจอง</label>
            <input
              type="date"
              min={todayIso()}
              value={bookingDate}
              onChange={(e) => setBookingDate(e.target.value)}
              className="mt-1 w-full rounded-xl border border-gray-300 px-3 py-2 text-sm focus:border-rose-500 focus:outline-none"
              required
            />

            <div className="mt-4">
              <div className="flex items-center justify-between text-xs text-gray-600">
                <span className="flex items-center gap-1 font-medium">
                  <Clock className="h-3.5 w-3.5" />
                  ช่วงเวลาที่ว่าง ({selectedService?.duration_minutes || 0} นาที)
                </span>
                <span>เปิด {shop?.open_time || "08:00"} - {shop?.close_time || "20:00"}</span>
              </div>

              {loadingSlots ? (
                <p className="mt-3 text-center text-xs text-gray-500">กำลังคำนวณเวลาว่าง...</p>
              ) : availability?.is_shop_closed ? (
                <p className="mt-3 rounded-xl bg-gray-100 p-3 text-center text-xs text-gray-600">
                  ร้านปิดให้บริการในวันดังกล่าว
                </p>
              ) : (
                <div className="mt-2.5 grid grid-cols-3 gap-2">
                  {availability?.slots.map((slot) => {
                    const isSelected = selectedTime === slot.start_time;
                    return (
                      <button
                        key={slot.start_time}
                        type="button"
                        disabled={!slot.available}
                        title={slot.reason || "ว่าง"}
                        onClick={() => setSelectedTime(slot.start_time)}
                        className={`rounded-xl border py-2 text-xs font-semibold transition ${
                          !slot.available
                            ? "cursor-not-allowed border-gray-100 bg-gray-100 text-gray-400 line-through"
                            : isSelected
                            ? "border-rose-600 bg-rose-600 text-white shadow-sm"
                            : "border-gray-200 bg-white text-gray-800 hover:border-rose-400"
                        }`}
                      >
                        {slot.start_time}
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        </section>

        {/* Step 3: Promotion OR Point Reward */}
        <section>
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-gray-900">3. ส่วนลด (เลือกได้ 1 อย่าง)</h2>
            <span className="text-xs font-semibold text-amber-700">
              แต้มของคุณ: {customer?.points_balance ?? 0} แต้ม
            </span>
          </div>

          <div className="mt-2 space-y-2 rounded-2xl border border-gray-200 bg-white p-3.5 text-sm">
            <label className="flex cursor-pointer items-center gap-2.5 rounded-xl p-2 hover:bg-gray-50">
              <input
                type="radio"
                name="discount"
                checked={discountChoice === "NONE"}
                onChange={() => setDiscountChoice("NONE")}
                className="accent-rose-600"
              />
              <span className="text-gray-700">ไม่ใช้ส่วนลด (รับเต็ม +{selectedService?.points_earned ?? 1} แต้ม)</span>
            </label>

            {eligiblePromotions.map((promo) => (
              <label
                key={promo.id}
                className="flex cursor-pointer items-start gap-2.5 rounded-xl bg-rose-50/50 p-2 hover:bg-rose-50"
              >
                <input
                  type="radio"
                  name="discount"
                  checked={discountChoice === `PROMO:${promo.id}`}
                  onChange={() => setDiscountChoice(`PROMO:${promo.id}`)}
                  className="mt-1 accent-rose-600"
                />
                <div>
                  <span className="inline-flex items-center gap-1 font-semibold text-rose-700">
                    <Tag className="h-3.5 w-3.5" />
                    {promo.title}
                  </span>
                  <p className="text-xs text-gray-500">โปรโมชั่นร้าน (ไม่ต้องใช้แต้ม)</p>
                </div>
              </label>
            ))}

            {eligibleRewards.map((reward) => {
              const enoughPoints = (customer?.points_balance ?? 0) >= reward.points_required;
              return (
                <label
                  key={reward.id}
                  className={`flex items-start gap-2.5 rounded-xl p-2 ${
                    enoughPoints ? "cursor-pointer bg-amber-50/60 hover:bg-amber-50" : "cursor-not-allowed opacity-50"
                  }`}
                >
                  <input
                    type="radio"
                    name="discount"
                    disabled={!enoughPoints}
                    checked={discountChoice === `REWARD:${reward.id}`}
                    onChange={() => setDiscountChoice(`REWARD:${reward.id}`)}
                    className="mt-1 accent-amber-600"
                  />
                  <div>
                    <span className="inline-flex items-center gap-1 font-semibold text-amber-800">
                      <Gift className="h-3.5 w-3.5" />
                      {reward.title}
                    </span>
                    <p className="text-xs text-gray-500">
                      ใช้ {reward.points_required} แต้ม{" "}
                      {!enoughPoints && `(ขาดอีก ${reward.points_required - (customer?.points_balance ?? 0)} แต้ม)`}
                    </p>
                  </div>
                </label>
              );
            })}
          </div>
        </section>

        {/* Step 4: Customer Info & Summary */}
        <section className="rounded-2xl border border-gray-200 bg-white p-4 space-y-3">
          <h2 className="text-sm font-bold text-gray-900">4. ข้อมูลติดต่อ</h2>
          <div>
            <label className="block text-xs font-medium text-gray-600">ชื่อเล่น / ชื่อที่ใช้เรียก</label>
            <input
              type="text"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="เช่น นุ่น"
              required
              className="mt-1 w-full rounded-xl border border-gray-300 px-3 py-2 text-sm focus:border-rose-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600">เบอร์โทรศัพท์ (เผื่อคุณแม่โทรติดต่อ)</label>
            <input
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="08xxxxxxxx"
              required
              minLength={8}
              className="mt-1 w-full rounded-xl border border-gray-300 px-3 py-2 text-sm focus:border-rose-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600">หมายเหตุเพิ่มเติม (ไม่บังคับ)</label>
            <input
              type="text"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="เช่น ผมยาวประบ่า / ขอสีน้ำตาลหม่น"
              className="mt-1 w-full rounded-xl border border-gray-300 px-3 py-2 text-sm focus:border-rose-500 focus:outline-none"
            />
          </div>

          {pricePreview && (
            <div className="rounded-xl bg-rose-50 p-3 text-sm">
              <div className="flex justify-between text-gray-600">
                <span>ราคาบริการ</span>
                <span>{formatBaht(pricePreview.base_price)} บาท</span>
              </div>
              {pricePreview.discount_amount > 0 && (
                <div className="flex justify-between text-emerald-700">
                  <span>ส่วนลด</span>
                  <span>-{formatBaht(pricePreview.discount_amount)} บาท</span>
                </div>
              )}
              <div className="mt-1 flex justify-between border-t border-rose-200 pt-1.5 font-bold text-rose-700">
                <span>ยอดสุทธิชำระหน้าร้าน</span>
                <span>{formatBaht(pricePreview.final_price)} บาท</span>
              </div>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting || !selectedTime}
            className="w-full rounded-2xl bg-rose-600 py-3.5 text-sm font-bold text-white shadow-md transition hover:bg-rose-700 disabled:cursor-not-allowed disabled:bg-gray-300"
          >
            {submitting
              ? "กำลังส่งคำขอจอง..."
              : selectedTime
              ? `ยืนยันจองคิวเวลา ${selectedTime} น.`
              : "กรุณาเลือกเวลาว่างก่อนจอง"}
          </button>
        </section>
      </form>
    </main>
  );
}
