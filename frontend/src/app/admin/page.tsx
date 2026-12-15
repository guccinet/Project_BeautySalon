"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  ArrowLeft,
  BellRing,
  Check,
  Clock,
  KeyRound,
  Lock,
  LogOut,
  Plus,
  Settings,
  Sparkles,
  Tag,
  Trash2,
  X,
} from "lucide-react";
import {
  adminFetch,
  apiFetch,
  BookingItem,
  clearAdminToken,
  DashboardSummary,
  formatBaht,
  formatHHMM,
  getAdminToken,
  NotificationLogItem,
  PromotionItem,
  RewardItem,
  ServiceItem,
  setAdminToken,
  ShopSettings,
  UnauthorizedError,
} from "@/lib/api";

function todayIso(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

type AdminTab = "queue" | "services" | "promos" | "settings";

const STATUS_LABEL: Record<string, string> = {
  PENDING: "รอยืนยัน",
  CONFIRMED: "รับคิวแล้ว",
  COMPLETED: "เสร็จสิ้น",
  REJECTED: "ปฏิเสธแล้ว",
  CANCELLED: "ยกเลิกแล้ว",
};

export default function AdminDashboardPage() {
  const [authReady, setAuthReady] = useState(false);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [loginUsername, setLoginUsername] = useState("admin");
  const [loginPassword, setLoginPassword] = useState("");
  const [loginLoading, setLoginLoading] = useState(false);
  const [loginError, setLoginError] = useState("");

  const [tab, setTab] = useState<AdminTab>("queue");
  const [targetDate, setTargetDate] = useState<string>(todayIso());

  const [shop, setShop] = useState<ShopSettings | null>(null);
  const [dashboard, setDashboard] = useState<DashboardSummary | null>(null);
  const [services, setServices] = useState<ServiceItem[]>([]);
  const [promotions, setPromotions] = useState<PromotionItem[]>([]);
  const [rewards, setRewards] = useState<RewardItem[]>([]);
  const [notifications, setNotifications] = useState<NotificationLogItem[]>([]);

  const [banner, setBanner] = useState<string>("");
  const [errorMsg, setErrorMsg] = useState<string>("");

  // Walk-in form
  const [walkName, setWalkName] = useState("");
  const [walkPhone, setWalkPhone] = useState("");
  const [walkServiceId, setWalkServiceId] = useState<number>(0);
  const [walkTime, setWalkTime] = useState("10:00");

  // Block slot form
  const [blockStart, setBlockStart] = useState("12:00");
  const [blockEnd, setBlockEnd] = useState("13:00");
  const [blockReason, setBlockReason] = useState("พักกลางวัน");

  // New Service form
  const [svcName, setSvcName] = useState("");
  const [svcCat, setSvcCat] = useState("สระ-ไดร์ / ตัดแต่ง");
  const [svcPrice, setSvcPrice] = useState("200");
  const [svcDuration, setSvcDuration] = useState("45");
  const [svcPoints, setSvcPoints] = useState("1");

  // New Promotion form
  const [promoTitle, setPromoTitle] = useState("");
  const [promoDesc, setPromoDesc] = useState("");
  const [promoType, setPromoType] = useState<"PERCENT" | "FIXED">("PERCENT");
  const [promoValue, setPromoValue] = useState("15");
  const [promoStart, setPromoStart] = useState(todayIso());
  const [promoEnd, setPromoEnd] = useState(todayIso());
  const [promoServiceIds, setPromoServiceIds] = useState<number[]>([]);

  // New Reward form
  const [rewardTitle, setRewardTitle] = useState("");
  const [rewardPoints, setRewardPoints] = useState("5");
  const [rewardType, setRewardType] = useState<"PERCENT" | "FIXED" | "FREE">("PERCENT");
  const [rewardValue, setRewardValue] = useState("15");
  const [rewardServiceIds, setRewardServiceIds] = useState<number[]>([]);

  // Shop settings form
  const [shopName, setShopName] = useState("beautysalon.");
  const [openTime, setOpenTime] = useState("08:00");
  const [closeTime, setCloseTime] = useState("20:00");
  const [reminderMinutes, setReminderMinutes] = useState("30");
  const [ownerLineId, setOwnerLineId] = useState("");

  // Change password form
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

  useEffect(() => {
    setIsAuthenticated(Boolean(getAdminToken()));
    setAuthReady(true);
  }, []);

  const loadAll = useCallback(async () => {
    if (!isAuthenticated) return;
    try {
      const [shopData, dashData, svcData, promoData, rewardData, notifData] =
        await Promise.all([
          adminFetch<ShopSettings>("/api/admin/shop-settings"),
          adminFetch<DashboardSummary>(`/api/admin/dashboard?target_date=${targetDate}`),
          adminFetch<ServiceItem[]>("/api/admin/services"),
          adminFetch<PromotionItem[]>("/api/admin/promotions"),
          adminFetch<RewardItem[]>("/api/admin/rewards"),
          adminFetch<NotificationLogItem[]>("/api/admin/notifications/mock?limit=12"),
        ]);
      setShop(shopData);
      setShopName(shopData.shop_name);
      setOpenTime(shopData.open_time);
      setCloseTime(shopData.close_time);
      setReminderMinutes(String(shopData.reminder_minutes_before ?? 30));
      setOwnerLineId(shopData.owner_line_user_id || "");

      setDashboard(dashData);
      setServices(svcData);
      if (svcData.length > 0 && walkServiceId === 0) {
        setWalkServiceId(svcData[0].id);
      }
      setPromotions(promoData);
      setRewards(rewardData);
      setNotifications(notifData);
    } catch (err) {
      if (err instanceof UnauthorizedError) {
        setIsAuthenticated(false);
        setErrorMsg("");
        return;
      }
      setErrorMsg(err instanceof Error ? err.message : "โหลดข้อมูลไม่สำเร็จ");
    }
  }, [isAuthenticated, targetDate, walkServiceId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setLoginLoading(true);
    setLoginError("");
    try {
      const res = await apiFetch<{ access_token: string }>("/api/admin/login", {
        method: "POST",
        body: JSON.stringify({ username: loginUsername, password: loginPassword }),
      });
      setAdminToken(res.access_token);
      setLoginPassword("");
      setIsAuthenticated(true);
    } catch (err) {
      setLoginError(err instanceof Error ? err.message : "เข้าสู่ระบบไม่สำเร็จ");
    } finally {
      setLoginLoading(false);
    }
  }

  function handleLogout() {
    clearAdminToken();
    setIsAuthenticated(false);
    setBanner("");
    setErrorMsg("");
  }

  function notifySuccess(msg: string) {
    setErrorMsg("");
    setBanner(msg);
    setTimeout(() => setBanner(""), 4000);
  }

  function handleActionError(err: unknown, fallback: string) {
    if (err instanceof UnauthorizedError) {
      setIsAuthenticated(false);
      return;
    }
    setErrorMsg(err instanceof Error ? err.message : fallback);
  }

  async function handleBookingAction(id: number, action: "confirm" | "reject" | "complete" | "cancel") {
    try {
      await adminFetch<BookingItem>(`/api/admin/bookings/${id}/${action}`, { method: "POST" });
      notifySuccess(`อัปเดตสถานะคิว #${id} เรียบร้อยแล้ว`);
      await loadAll();
    } catch (err) {
      handleActionError(err, "อัปเดตสถานะไม่สำเร็จ");
    }
  }

  async function handleSimulateLinePostback(bookingId: number, action: "confirm_booking" | "reject_booking") {
    try {
      const res = await adminFetch<{ reply: string }>("/api/line/mock-postback", {
        method: "POST",
        body: JSON.stringify({ data: `action=${action}&booking_id=${bookingId}` }),
      });
      notifySuccess(`จำลอง LINE Bot ตอบกลับแม่: "${res.reply}"`);
      await loadAll();
    } catch (err) {
      handleActionError(err, "จำลอง LINE ไม่สำเร็จ");
    }
  }

  async function handleRunRemindersNow() {
    try {
      const res = await adminFetch<{ sent_count: number; booking_ids: number[] }>(
        "/api/admin/reminders/run",
        { method: "POST" }
      );
      notifySuccess(
        res.sent_count > 0
          ? `ส่งแจ้งเตือนล่วงหน้า ${reminderMinutes} นาทีแล้ว ${res.sent_count} คิว (#${res.booking_ids.join(", #")})`
          : "ยังไม่มีคิวที่ถึงเวลาแจ้งเตือนในตอนนี้"
      );
      await loadAll();
    } catch (err) {
      handleActionError(err, "ตรวจสอบแจ้งเตือนไม่สำเร็จ");
    }
  }

  async function handleAddWalkIn(e: React.FormEvent) {
    e.preventDefault();
    try {
      await adminFetch("/api/admin/bookings/walk-in", {
        method: "POST",
        body: JSON.stringify({
          display_name: walkName,
          phone: walkPhone || null,
          service_id: walkServiceId,
          booking_date: targetDate,
          start_time: walkTime,
        }),
      });
      setWalkName("");
      setWalkPhone("");
      notifySuccess("เพิ่มคิว Walk-in เข้าระบบเรียบร้อย");
      await loadAll();
    } catch (err) {
      handleActionError(err, "เพิ่มคิว Walk-in ไม่สำเร็จ");
    }
  }

  async function handleBlockSlot(e: React.FormEvent) {
    e.preventDefault();
    try {
      await adminFetch("/api/admin/blocked-slots", {
        method: "POST",
        body: JSON.stringify({
          slot_date: targetDate,
          start_time: blockStart,
          end_time: blockEnd,
          reason: blockReason,
        }),
      });
      notifySuccess("ปิดช่วงเวลารับคิวเรียบร้อย");
      await loadAll();
    } catch (err) {
      handleActionError(err, "ปิดช่วงเวลาไม่สำเร็จ");
    }
  }

  async function handleDeleteBlock(slotId: number) {
    try {
      await adminFetch(`/api/admin/blocked-slots/${slotId}`, { method: "DELETE" });
      await loadAll();
    } catch (err) {
      handleActionError(err, "ลบช่วงเวลาไม่สำเร็จ");
    }
  }

  async function handleCreateService(e: React.FormEvent) {
    e.preventDefault();
    try {
      await adminFetch("/api/admin/services", {
        method: "POST",
        body: JSON.stringify({
          name: svcName,
          category: svcCat,
          price: Number(svcPrice),
          duration_minutes: Number(svcDuration),
          points_earned: Number(svcPoints),
        }),
      });
      setSvcName("");
      notifySuccess("เพิ่มบริการใหม่เรียบร้อย");
      await loadAll();
    } catch (err) {
      handleActionError(err, "เพิ่มบริการไม่สำเร็จ");
    }
  }

  async function handleToggleService(svc: ServiceItem) {
    try {
      await adminFetch(`/api/admin/services/${svc.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !svc.is_active }),
      });
      await loadAll();
    } catch (err) {
      handleActionError(err, "เปลี่ยนสถานะบริการไม่สำเร็จ");
    }
  }

  async function handleCreatePromo(e: React.FormEvent) {
    e.preventDefault();
    try {
      await adminFetch("/api/admin/promotions", {
        method: "POST",
        body: JSON.stringify({
          title: promoTitle,
          description: promoDesc,
          discount_type: promoType,
          discount_value: Number(promoValue),
          start_date: promoStart,
          end_date: promoEnd,
          service_ids: promoServiceIds,
        }),
      });
      setPromoTitle("");
      setPromoDesc("");
      setPromoServiceIds([]);
      notifySuccess("สร้างโปรโมชั่นเรียบร้อย");
      await loadAll();
    } catch (err) {
      handleActionError(err, "สร้างโปรโมชั่นไม่สำเร็จ");
    }
  }

  async function handleCreateReward(e: React.FormEvent) {
    e.preventDefault();
    try {
      await adminFetch("/api/admin/rewards", {
        method: "POST",
        body: JSON.stringify({
          title: rewardTitle,
          points_required: Number(rewardPoints),
          discount_type: rewardType,
          discount_value: rewardType === "FREE" ? 0 : Number(rewardValue),
          service_ids: rewardServiceIds,
        }),
      });
      setRewardTitle("");
      setRewardServiceIds([]);
      notifySuccess("สร้างกติกาแลกแต้มเรียบร้อย");
      await loadAll();
    } catch (err) {
      handleActionError(err, "สร้างกติกาแลกแต้มไม่สำเร็จ");
    }
  }

  async function handleSaveShopSettings(e: React.FormEvent) {
    e.preventDefault();
    try {
      await adminFetch("/api/admin/shop-settings", {
        method: "PATCH",
        body: JSON.stringify({
          shop_name: shopName,
          open_time: openTime,
          close_time: closeTime,
          reminder_minutes_before: Number(reminderMinutes),
          owner_line_user_id: ownerLineId || null,
        }),
      });
      notifySuccess("บันทึกการตั้งค่าร้านเรียบร้อย");
      await loadAll();
    } catch (err) {
      handleActionError(err, "บันทึกการตั้งค่าไม่สำเร็จ");
    }
  }

  async function handleChangePassword(e: React.FormEvent) {
    e.preventDefault();
    try {
      await adminFetch("/api/admin/change-password", {
        method: "POST",
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });
      setCurrentPassword("");
      setNewPassword("");
      notifySuccess("เปลี่ยนรหัสผ่านเจ้าของร้านเรียบร้อยแล้ว");
    } catch (err) {
      handleActionError(err, "เปลี่ยนรหัสผ่านไม่สำเร็จ");
    }
  }

  function toggleId(list: number[], id: number, setter: (v: number[]) => void) {
    setter(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  }

  const pendingBookings = dashboard?.bookings.filter((b) => b.status === "PENDING") || [];

  if (!authReady) {
    return null;
  }

  if (!isAuthenticated) {
    return (
      <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-4 py-10">
        <Link href="/" className="mb-4 inline-flex items-center gap-1 text-sm text-gray-500 hover:text-rose-600">
          <ArrowLeft className="h-4 w-4" />
          กลับหน้าแรก
        </Link>

        <form
          onSubmit={handleLogin}
          className="rounded-3xl border border-pink-100 bg-white p-6 shadow-md space-y-4"
        >
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-rose-100 text-rose-600">
              <Lock className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-gray-900">เข้าสู่ระบบหลังบ้านร้าน</h1>
              <p className="text-xs text-gray-500">เฉพาะเจ้าของร้านเพื่อจัดการคิวและตั้งค่าร้าน</p>
            </div>
          </div>

          {loginError && (
            <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              {loginError}
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-gray-600">ชื่อผู้ใช้ (Username)</label>
            <input
              type="text"
              value={loginUsername}
              onChange={(e) => setLoginUsername(e.target.value)}
              required
              className="mt-1 w-full rounded-xl border border-gray-300 px-3 py-2.5 text-sm focus:border-rose-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-gray-600">รหัสผ่าน (Password)</label>
            <input
              type="password"
              value={loginPassword}
              onChange={(e) => setLoginPassword(e.target.value)}
              placeholder="กรอกรหัสผ่าน"
              required
              className="mt-1 w-full rounded-xl border border-gray-300 px-3 py-2.5 text-sm focus:border-rose-500 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={loginLoading}
            className="w-full rounded-xl bg-rose-600 py-3 text-sm font-bold text-white shadow transition hover:bg-rose-700 disabled:bg-gray-300"
          >
            {loginLoading ? "กำลังตรวจสอบ..." : "เข้าสู่ระบบหลังบ้าน"}
          </button>

          <p className="text-center text-xs text-gray-400">
            ตั้งค่าชื่อผู้ใช้และรหัสผ่านเริ่มต้นได้ในไฟล์ <code>backend/.env</code> (เปลี่ยนรหัสได้หลังล็อกอิน)
          </p>
        </form>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-6xl px-4 py-6 pb-20 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link href="/" className="inline-flex items-center gap-1 text-sm text-gray-500 hover:text-rose-600">
            <ArrowLeft className="h-4 w-4" />
            หน้าแรก
          </Link>
          <h1 className="mt-1 text-2xl font-bold text-gray-900">
            หลังบ้านร้าน {shop?.shop_name || "beautysalon."}
          </h1>
          <p className="text-xs text-gray-500">
            เวลาทำการ {shop?.open_time || "08:00"} - {shop?.close_time || "20:00"} น.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {(
            [
              ["queue", "ตารางคิว & แจ้งเตือน"],
              ["services", "บริการ & ราคา"],
              ["promos", "โปรโมชั่น & แลกแต้ม"],
              ["settings", "ตั้งค่าร้าน"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setTab(key)}
              className={`rounded-xl px-4 py-2 text-sm font-semibold transition ${
                tab === key
                  ? "bg-rose-600 text-white shadow"
                  : "border border-gray-200 bg-white text-gray-700 hover:bg-rose-50"
              }`}
            >
              {label}
            </button>
          ))}
          <button
            type="button"
            onClick={handleLogout}
            className="inline-flex items-center gap-1 rounded-xl border border-gray-200 bg-white px-3 py-2 text-xs font-semibold text-gray-600 hover:bg-gray-100"
          >
            <LogOut className="h-3.5 w-3.5" />
            ออกจากระบบ
          </button>
        </div>
      </div>

      {banner && (
        <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm font-medium text-emerald-800">
          {banner}
        </div>
      )}
      {errorMsg && (
        <div className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          {errorMsg}
        </div>
      )}

      {/* Stats */}
      <section className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4">
          <p className="text-xs text-amber-800">คิวรอยืนยันทั้งหมด</p>
          <p className="mt-1 text-2xl font-bold text-amber-900">{dashboard?.pending_count ?? 0}</p>
        </div>
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4">
          <p className="text-xs text-emerald-800">คิวที่รับแล้ว (วันที่เลือก)</p>
          <p className="mt-1 text-2xl font-bold text-emerald-900">{dashboard?.confirmed_count ?? 0}</p>
        </div>
        <div className="rounded-2xl border border-rose-200 bg-rose-50 p-4">
          <p className="text-xs text-rose-800">รายได้วันที่เลือก</p>
          <p className="mt-1 text-2xl font-bold text-rose-900">
            {formatBaht(dashboard?.today_revenue ?? 0)} ฿
          </p>
        </div>
        <div className="rounded-2xl border border-gray-200 bg-white p-4">
          <p className="text-xs text-gray-500">รายได้เดือนนี้ (ปิดงานแล้ว)</p>
          <p className="mt-1 text-2xl font-bold text-gray-900">
            {formatBaht(dashboard?.month_revenue ?? 0)} ฿
          </p>
        </div>
      </section>

      {tab === "queue" && (
        <div className="mt-6 grid gap-6 lg:grid-cols-3">
          {/* Left 2 cols: Schedule + Walk-in + Block */}
          <div className="space-y-6 lg:col-span-2">
            <div className="rounded-2xl border border-gray-200 bg-white p-5 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-bold text-gray-900">ตารางคิวประจำวัน</h2>
                <input
                  type="date"
                  value={targetDate}
                  onChange={(e) => setTargetDate(e.target.value)}
                  className="rounded-xl border border-gray-300 px-3 py-1.5 text-sm"
                />
              </div>

              {!dashboard || dashboard.bookings.length === 0 ? (
                <p className="mt-4 rounded-xl bg-gray-50 p-6 text-center text-sm text-gray-500">
                  ยังไม่มีคิวในวันที่ {targetDate}
                </p>
              ) : (
                <div className="mt-4 space-y-3">
                  {dashboard.bookings.map((b) => (
                    <div
                      key={b.id}
                      className="rounded-2xl border border-gray-200 p-4 transition hover:border-pink-200"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="rounded-lg bg-rose-100 px-2 py-0.5 text-xs font-bold text-rose-700">
                              {formatHHMM(b.start_time)} - {formatHHMM(b.end_time)}
                            </span>
                            <span className="text-xs font-semibold text-gray-400">
                              #{b.id} • {b.source}
                            </span>
                            {b.reminder_sent_at && (
                              <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-blue-700">
                                เตือน 30 นาทีแล้ว
                              </span>
                            )}
                          </div>
                          <h3 className="mt-1 font-bold text-gray-900">
                            {b.service.name} — คุณ{b.customer.display_name}
                          </h3>
                          <p className="text-xs text-gray-500">
                            โทร: {b.customer.phone || "-"} • ยอดสุทธิ {formatBaht(b.final_price)} ฿
                            {b.note && ` • หมายเหตุ: ${b.note}`}
                          </p>
                        </div>

                        <span className="rounded-full bg-gray-100 px-3 py-1 text-xs font-semibold text-gray-700">
                          {STATUS_LABEL[b.status] || b.status}
                        </span>
                      </div>

                      <div className="mt-3 flex flex-wrap gap-2">
                        {b.status === "PENDING" && (
                          <>
                            <button
                              type="button"
                              onClick={() => handleBookingAction(b.id, "confirm")}
                              className="inline-flex items-center gap-1 rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                            >
                              <Check className="h-3.5 w-3.5" />
                              รับคิว
                            </button>
                            <button
                              type="button"
                              onClick={() => handleBookingAction(b.id, "reject")}
                              className="inline-flex items-center gap-1 rounded-xl bg-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700"
                            >
                              <X className="h-3.5 w-3.5" />
                              ปฏิเสธ
                            </button>
                          </>
                        )}
                        {(b.status === "CONFIRMED" || b.status === "PENDING") && (
                          <button
                            type="button"
                            onClick={() => handleBookingAction(b.id, "complete")}
                            className="inline-flex items-center gap-1 rounded-xl bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700"
                          >
                            <Sparkles className="h-3.5 w-3.5" />
                            เสร็จสิ้นงาน (+{b.final_price > 0 ? b.service.points_earned : 0} แต้ม)
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Walk-in & Block Time */}
            <div className="grid gap-4 sm:grid-cols-2">
              <form
                onSubmit={handleAddWalkIn}
                className="rounded-2xl border border-gray-200 bg-white p-4 space-y-3"
              >
                <h3 className="flex items-center gap-1.5 text-sm font-bold text-gray-900">
                  <Plus className="h-4 w-4 text-rose-600" />
                  เพิ่มคิว Walk-in หน้าร้าน
                </h3>
                <input
                  type="text"
                  placeholder="ชื่อลูกค้า"
                  value={walkName}
                  onChange={(e) => setWalkName(e.target.value)}
                  required
                  className="w-full rounded-xl border border-gray-300 px-3 py-2 text-sm"
                />
                <input
                  type="tel"
                  placeholder="เบอร์โทร (ถ้ามี)"
                  value={walkPhone}
                  onChange={(e) => setWalkPhone(e.target.value)}
                  className="w-full rounded-xl border border-gray-300 px-3 py-2 text-sm"
                />
                <select
                  value={walkServiceId}
                  onChange={(e) => setWalkServiceId(Number(e.target.value))}
                  className="w-full rounded-xl border border-gray-300 px-3 py-2 text-sm"
                >
                  {services
                    .filter((s) => s.is_active)
                    .map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name} ({s.duration_minutes} นาที)
                      </option>
                    ))}
                </select>
                <input
                  type="time"
                  value={walkTime}
                  onChange={(e) => setWalkTime(e.target.value)}
                  required
                  className="w-full rounded-xl border border-gray-300 px-3 py-2 text-sm"
                />
                <button
                  type="submit"
                  className="w-full rounded-xl bg-gray-900 py-2 text-xs font-semibold text-white hover:bg-gray-800"
                >
                  บันทึกคิว Walk-in
                </button>
              </form>

              <div className="rounded-2xl border border-gray-200 bg-white p-4 space-y-3">
                <form onSubmit={handleBlockSlot} className="space-y-2.5">
                  <h3 className="flex items-center gap-1.5 text-sm font-bold text-gray-900">
                    <Clock className="h-4 w-4 text-amber-600" />
                    ปิดเวลาไม่รับคิวชั่วคราว
                  </h3>
                  <div className="grid grid-cols-2 gap-2">
                    <input
                      type="time"
                      value={blockStart}
                      onChange={(e) => setBlockStart(e.target.value)}
                      className="rounded-xl border border-gray-300 px-2 py-1.5 text-sm"
                    />
                    <input
                      type="time"
                      value={blockEnd}
                      onChange={(e) => setBlockEnd(e.target.value)}
                      className="rounded-xl border border-gray-300 px-2 py-1.5 text-sm"
                    />
                  </div>
                  <input
                    type="text"
                    value={blockReason}
                    onChange={(e) => setBlockReason(e.target.value)}
                    placeholder="เหตุผล เช่น พักเที่ยง / ทำธุระ"
                    className="w-full rounded-xl border border-gray-300 px-3 py-1.5 text-sm"
                  />
                  <button
                    type="submit"
                    className="w-full rounded-xl bg-amber-600 py-2 text-xs font-semibold text-white hover:bg-amber-700"
                  >
                    ปิดช่วงเวลานี้
                  </button>
                </form>

                {dashboard && dashboard.blocked_slots.length > 0 && (
                  <div className="border-t pt-2 space-y-1">
                    {dashboard.blocked_slots.map((bl) => (
                      <div key={bl.id} className="flex items-center justify-between text-xs text-gray-600">
                        <span>
                          {formatHHMM(bl.start_time)}-{formatHHMM(bl.end_time)} ({bl.reason})
                        </span>
                        <button
                          type="button"
                          onClick={() => handleDeleteBlock(bl.id)}
                          className="text-red-500 hover:text-red-700"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Right col: LINE Flex Simulator */}
          <aside className="space-y-4">
            <div className="rounded-2xl border border-emerald-200 bg-emerald-50/60 p-4">
              <h2 className="flex items-center gap-2 text-sm font-bold text-emerald-900">
                <BellRing className="h-4 w-4 text-emerald-700" />
                จำลองแชท LINE ของคุณแม่
              </h2>
              <p className="mt-1 text-xs text-emerald-800">
                เวลามีลูกค้าจองคิว ระบบจะส่งการ์ดพร้อมปุ่มกดรับคิว/ปฏิเสธเข้า LINE คุณแม่แบบนี้:
              </p>

              {pendingBookings.length === 0 ? (
                <p className="mt-3 rounded-xl bg-white p-3 text-center text-xs text-gray-500">
                  ไม่มีการ์ดคิวใหม่รอยืนยันในวันที่เลือก
                </p>
              ) : (
                <div className="mt-3 space-y-3">
                  {pendingBookings.map((b) => (
                    <div key={b.id} className="overflow-hidden rounded-2xl border border-emerald-200 bg-white shadow-sm">
                      <div className="bg-rose-700 px-3 py-2 text-xs font-bold text-white">
                        คิวใหม่รอยืนยัน • {shop?.shop_name}
                      </div>
                      <div className="space-y-1 p-3 text-xs text-gray-700">
                        <p className="font-bold text-gray-900">{b.service.name}</p>
                        <p>ลูกค้า: {b.customer.display_name}</p>
                        <p>
                          เวลา: {b.booking_date} ({formatHHMM(b.start_time)}-{formatHHMM(b.end_time)})
                        </p>
                        <p className="font-bold text-rose-700">
                          ยอดสุทธิ: {formatBaht(b.final_price)} บาท
                        </p>
                      </div>
                      <div className="grid grid-cols-2 gap-2 border-t p-2">
                        <button
                          type="button"
                          onClick={() => handleSimulateLinePostback(b.id, "confirm_booking")}
                          className="rounded-lg bg-emerald-600 py-1.5 text-xs font-bold text-white hover:bg-emerald-700"
                        >
                          รับคิว (LINE)
                        </button>
                        <button
                          type="button"
                          onClick={() => handleSimulateLinePostback(b.id, "reject_booking")}
                          className="rounded-lg bg-gray-200 py-1.5 text-xs font-bold text-gray-700 hover:bg-gray-300"
                        >
                          ปฏิเสธ (LINE)
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-gray-200 bg-white p-4">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-xs font-bold uppercase tracking-wide text-gray-500">
                  ประวัติแจ้งเตือน LINE ล่าสุด
                </h3>
                <button
                  type="button"
                  onClick={handleRunRemindersNow}
                  className="rounded-lg bg-blue-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-blue-700"
                >
                  เช็กเตือน {reminderMinutes} นาทีตอนนี้
                </button>
              </div>
              <p className="mt-1 text-[11px] text-gray-400">
                ระบบอัตโนมัติจะเช็กและส่งแจ้งเตือนคิวที่ยืนยันแล้วล่วงหน้า {reminderMinutes} นาทีทุกๆ 1 นาที
              </p>
              <div className="mt-2 max-h-72 space-y-2 overflow-y-auto">
                {notifications.map((n) => (
                  <div key={n.id} className="rounded-xl bg-gray-50 p-2.5 text-xs">
                    <span className="font-semibold text-rose-700">[{n.recipient_role}]</span>{" "}
                    <span className="text-gray-700">{n.summary}</span>
                  </div>
                ))}
              </div>
            </div>
          </aside>
        </div>
      )}

      {tab === "services" && (
        <div className="mt-6 grid gap-6 lg:grid-cols-3">
          <div className="space-y-3 lg:col-span-2">
            {services.map((s) => (
              <div
                key={s.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-gray-200 bg-white p-4"
              >
                <div>
                  <span className="text-xs text-rose-600">{s.category}</span>
                  <h3 className="font-bold text-gray-900">{s.name}</h3>
                  <p className="text-xs text-gray-500">
                    ราคา {formatBaht(s.price)} ฿ • {s.duration_minutes} นาที • +{s.points_earned} แต้ม
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => handleToggleService(s)}
                  className={`rounded-xl px-3 py-1.5 text-xs font-semibold ${
                    s.is_active
                      ? "bg-emerald-100 text-emerald-800"
                      : "bg-gray-200 text-gray-600"
                  }`}
                >
                  {s.is_active ? "เปิดให้บริการ" : "ปิดชั่วคราว"}
                </button>
              </div>
            ))}
          </div>

          <form
            onSubmit={handleCreateService}
            className="h-fit rounded-2xl border border-gray-200 bg-white p-5 space-y-3"
          >
            <h2 className="font-bold text-gray-900">เพิ่มบริการใหม่</h2>
            <input
              type="text"
              placeholder="ชื่อบริการ เช่น ดัดวอลลุ่ม"
              value={svcName}
              onChange={(e) => setSvcName(e.target.value)}
              required
              className="w-full rounded-xl border border-gray-300 px-3 py-2 text-sm"
            />
            <input
              type="text"
              placeholder="หมวดหมู่"
              value={svcCat}
              onChange={(e) => setSvcCat(e.target.value)}
              className="w-full rounded-xl border border-gray-300 px-3 py-2 text-sm"
            />
            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="text-[11px] text-gray-500">ราคา (บาท)</label>
                <input
                  type="number"
                  value={svcPrice}
                  onChange={(e) => setSvcPrice(e.target.value)}
                  className="w-full rounded-xl border border-gray-300 px-2 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="text-[11px] text-gray-500">เวลา (นาที)</label>
                <input
                  type="number"
                  value={svcDuration}
                  onChange={(e) => setSvcDuration(e.target.value)}
                  className="w-full rounded-xl border border-gray-300 px-2 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="text-[11px] text-gray-500">แต้มที่ได้</label>
                <input
                  type="number"
                  value={svcPoints}
                  onChange={(e) => setSvcPoints(e.target.value)}
                  className="w-full rounded-xl border border-gray-300 px-2 py-1.5 text-sm"
                />
              </div>
            </div>
            <button
              type="submit"
              className="w-full rounded-xl bg-rose-600 py-2.5 text-sm font-semibold text-white hover:bg-rose-700"
            >
              เพิ่มบริการ
            </button>
          </form>
        </div>
      )}

      {tab === "promos" && (
        <div className="mt-6 grid gap-6 lg:grid-cols-2">
          {/* Seasonal Promotions */}
          <div className="space-y-4">
            <form
              onSubmit={handleCreatePromo}
              className="rounded-2xl border border-rose-200 bg-white p-5 space-y-3"
            >
              <h2 className="flex items-center gap-1.5 font-bold text-rose-700">
                <Tag className="h-4 w-4" />
                สร้างโปรโมชั่นเทศกาล / ฤดูกาล
              </h2>
              <input
                type="text"
                placeholder="เช่น โปรสงกรานต์ สระ-ไดร์ ลด 20%"
                value={promoTitle}
                onChange={(e) => setPromoTitle(e.target.value)}
                required
                className="w-full rounded-xl border border-gray-300 px-3 py-2 text-sm"
              />
              <div className="grid grid-cols-2 gap-2">
                <select
                  value={promoType}
                  onChange={(e) => setPromoType(e.target.value as "PERCENT" | "FIXED")}
                  className="rounded-xl border border-gray-300 px-3 py-2 text-sm"
                >
                  <option value="PERCENT">ลดเป็น %</option>
                  <option value="FIXED">ลดเป็นบาท</option>
                </select>
                <input
                  type="number"
                  value={promoValue}
                  onChange={(e) => setPromoValue(e.target.value)}
                  className="rounded-xl border border-gray-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="date"
                  value={promoStart}
                  onChange={(e) => setPromoStart(e.target.value)}
                  className="rounded-xl border border-gray-300 px-3 py-2 text-sm"
                />
                <input
                  type="date"
                  value={promoEnd}
                  onChange={(e) => setPromoEnd(e.target.value)}
                  className="rounded-xl border border-gray-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <p className="text-xs font-medium text-gray-600">
                  เลือกบริการที่ร่วมรายการ (ไม่ติ๊ก = ทุกบริการ):
                </p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {services.map((s) => (
                    <button
                      key={s.id}
                      type="button"
                      onClick={() => toggleId(promoServiceIds, s.id, setPromoServiceIds)}
                      className={`rounded-full border px-2.5 py-1 text-xs ${
                        promoServiceIds.includes(s.id)
                          ? "border-rose-600 bg-rose-600 text-white"
                          : "border-gray-200 bg-gray-50 text-gray-700"
                      }`}
                    >
                      {s.name}
                    </button>
                  ))}
                </div>
              </div>
              <button
                type="submit"
                className="w-full rounded-xl bg-rose-600 py-2.5 text-sm font-semibold text-white"
              >
                เพิ่มโปรโมชั่น
              </button>
            </form>

            <div className="space-y-2">
              {promotions.map((p) => (
                <div key={p.id} className="rounded-2xl border border-gray-200 bg-white p-4 text-sm">
                  <div className="flex justify-between font-bold">
                    <span>{p.title}</span>
                    <span className="text-rose-600">
                      {p.discount_type === "PERCENT" ? `${p.discount_value}%` : `${p.discount_value} ฿`}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-gray-500">
                    {p.start_date} ถึง {p.end_date} •{" "}
                    {p.services.length > 0 ? p.services.map((s) => s.name).join(", ") : "ทุกบริการ"}
                  </p>
                </div>
              ))}
            </div>
          </div>

          {/* Rewards */}
          <div className="space-y-4">
            <form
              onSubmit={handleCreateReward}
              className="rounded-2xl border border-amber-200 bg-white p-5 space-y-3"
            >
              <h2 className="font-bold text-amber-800">ตั้งกติกาตัดแต้มแลกส่วนลด</h2>
              <input
                type="text"
                placeholder="เช่น ใช้ 6 แต้ม ลดทำสีผม 15%"
                value={rewardTitle}
                onChange={(e) => setRewardTitle(e.target.value)}
                required
                className="w-full rounded-xl border border-gray-300 px-3 py-2 text-sm"
              />
              <div className="grid grid-cols-3 gap-2">
                <div>
                  <label className="text-[11px] text-gray-500">แต้มที่ใช้</label>
                  <input
                    type="number"
                    value={rewardPoints}
                    onChange={(e) => setRewardPoints(e.target.value)}
                    className="w-full rounded-xl border border-gray-300 px-2 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="text-[11px] text-gray-500">รูปแบบ</label>
                  <select
                    value={rewardType}
                    onChange={(e) => setRewardType(e.target.value as "PERCENT" | "FIXED" | "FREE")}
                    className="w-full rounded-xl border border-gray-300 px-2 py-1.5 text-sm"
                  >
                    <option value="PERCENT">ลด %</option>
                    <option value="FIXED">ลดบาท</option>
                    <option value="FREE">ทำฟรี</option>
                  </select>
                </div>
                <div>
                  <label className="text-[11px] text-gray-500">มูลค่าลด</label>
                  <input
                    type="number"
                    disabled={rewardType === "FREE"}
                    value={rewardValue}
                    onChange={(e) => setRewardValue(e.target.value)}
                    className="w-full rounded-xl border border-gray-300 px-2 py-1.5 text-sm disabled:bg-gray-100"
                  />
                </div>
              </div>
              <div>
                <p className="text-xs font-medium text-gray-600">
                  ล็อกบริการที่ใช้สิทธิ์นี้ได้ (ป้องกันเอาแต้มสระไดร์มาฟรีบริการแพง):
                </p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {services.map((s) => (
                    <button
                      key={s.id}
                      type="button"
                      onClick={() => toggleId(rewardServiceIds, s.id, setRewardServiceIds)}
                      className={`rounded-full border px-2.5 py-1 text-xs ${
                        rewardServiceIds.includes(s.id)
                          ? "border-amber-600 bg-amber-600 text-white"
                          : "border-gray-200 bg-gray-50 text-gray-700"
                      }`}
                    >
                      {s.name}
                    </button>
                  ))}
                </div>
              </div>
              <button
                type="submit"
                className="w-full rounded-xl bg-amber-600 py-2.5 text-sm font-semibold text-white"
              >
                เพิ่มรายการแลกแต้ม
              </button>
            </form>

            <div className="space-y-2">
              {rewards.map((r) => (
                <div key={r.id} className="rounded-2xl border border-gray-200 bg-white p-4 text-sm">
                  <div className="flex justify-between font-bold">
                    <span>{r.title}</span>
                    <span className="text-amber-700">{r.points_required} แต้ม</span>
                  </div>
                  <p className="mt-1 text-xs text-gray-500">
                    ใช้ได้กับ: {r.services.length > 0 ? r.services.map((s) => s.name).join(", ") : "ทุกบริการ"}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {tab === "settings" && (
        <div className="mt-6 grid gap-6 lg:grid-cols-2">
          <form
            onSubmit={handleSaveShopSettings}
            className="rounded-2xl border border-gray-200 bg-white p-6 space-y-4"
          >
            <h2 className="flex items-center gap-2 text-lg font-bold text-gray-900">
              <Settings className="h-5 w-5 text-rose-600" />
              ตั้งค่าข้อมูลร้าน (แก้ไขได้ตลอด)
            </h2>
            <div>
              <label className="block text-xs font-medium text-gray-600">ชื่อร้าน</label>
              <input
                type="text"
                value={shopName}
                onChange={(e) => setShopName(e.target.value)}
                required
                className="mt-1 w-full rounded-xl border border-gray-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-gray-600">เวลาเปิดร้าน</label>
                <input
                  type="time"
                  value={openTime}
                  onChange={(e) => setOpenTime(e.target.value)}
                  required
                  className="mt-1 w-full rounded-xl border border-gray-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-600">เวลาปิดร้าน</label>
                <input
                  type="time"
                  value={closeTime}
                  onChange={(e) => setCloseTime(e.target.value)}
                  required
                  className="mt-1 w-full rounded-xl border border-gray-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-600">
                แจ้งเตือนก่อนถึงคิวล่วงหน้า (นาที)
              </label>
              <input
                type="number"
                min={5}
                max={180}
                value={reminderMinutes}
                onChange={(e) => setReminderMinutes(e.target.value)}
                required
                className="mt-1 w-full rounded-xl border border-gray-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-600">
                LINE User ID ของคุณแม่ (สำหรับรับแจ้งเตือนคิวใหม่)
              </label>
              <input
                type="text"
                value={ownerLineId}
                onChange={(e) => setOwnerLineId(e.target.value)}
                placeholder="ใส่เมื่อสร้าง LINE OA จริงแล้ว"
                className="mt-1 w-full rounded-xl border border-gray-300 px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              className="rounded-xl bg-rose-600 px-6 py-2.5 text-sm font-semibold text-white hover:bg-rose-700"
            >
              บันทึกการตั้งค่า
            </button>
          </form>

          <form
            onSubmit={handleChangePassword}
            className="h-fit rounded-2xl border border-gray-200 bg-white p-6 space-y-4"
          >
            <h2 className="flex items-center gap-2 text-lg font-bold text-gray-900">
              <KeyRound className="h-5 w-5 text-amber-600" />
              เปลี่ยนรหัสผ่านเจ้าของร้าน
            </h2>
            <div>
              <label className="block text-xs font-medium text-gray-600">รหัสผ่านปัจจุบัน</label>
              <input
                type="password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                required
                className="mt-1 w-full rounded-xl border border-gray-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-600">
                รหัสผ่านใหม่ (อย่างน้อย 6 ตัวอักษร)
              </label>
              <input
                type="password"
                minLength={6}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                required
                className="mt-1 w-full rounded-xl border border-gray-300 px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              className="rounded-xl bg-gray-900 px-6 py-2.5 text-sm font-semibold text-white hover:bg-gray-800"
            >
              บันทึกรหัสผ่านใหม่
            </button>
          </form>
        </div>
      )}
    </main>
  );
}
