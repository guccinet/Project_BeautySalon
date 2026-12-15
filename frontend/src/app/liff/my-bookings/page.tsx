"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, CalendarHeart, Gift, History, XCircle } from "lucide-react";
import {
  apiFetch,
  BookingItem,
  CustomerProfile,
  formatBaht,
  formatHHMM,
  RewardItem,
} from "@/lib/api";
import {
  DEMO_LINE_PROFILES,
  initLiffUser,
  LiffUser,
  setStoredMockUser,
} from "@/lib/liff";

const STATUS_BADGE: Record<string, { label: string; className: string }> = {
  PENDING: { label: "รอยืนยัน", className: "bg-amber-100 text-amber-800" },
  CONFIRMED: { label: "รับคิวแล้ว", className: "bg-emerald-100 text-emerald-800" },
  COMPLETED: { label: "เสร็จสิ้น", className: "bg-rose-100 text-rose-800" },
  REJECTED: { label: "ร้านไม่สะดวก", className: "bg-red-100 text-red-700" },
  CANCELLED: { label: "ยกเลิกแล้ว", className: "bg-gray-100 text-gray-600" },
};

export default function MyBookingsPage() {
  const [liffReady, setLiffReady] = useState(false);
  const [mockUser, setMockUser] = useState<LiffUser>(DEMO_LINE_PROFILES[0]);
  const [profile, setProfile] = useState<CustomerProfile | null>(null);
  const [bookings, setBookings] = useState<BookingItem[]>([]);
  const [rewards, setRewards] = useState<RewardItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    let active = true;
    initLiffUser()
      .then((user) => {
        if (!active || !user) return;
        setMockUser(user);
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

  const loadData = useCallback(async (user: LiffUser) => {
    setLoading(true);
    setErrorMsg("");
    try {
      const [prof, myBookings, rewardList] = await Promise.all([
        apiFetch<CustomerProfile>(
          `/api/customers/me?line_user_id=${encodeURIComponent(user.lineUserId)}&display_name=${encodeURIComponent(user.displayName)}`
        ),
        apiFetch<BookingItem[]>(
          `/api/bookings/me?line_user_id=${encodeURIComponent(user.lineUserId)}`
        ),
        apiFetch<RewardItem[]>("/api/rewards"),
      ]);
      setProfile(prof);
      setBookings(myBookings);
      setRewards(rewardList);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "โหลดข้อมูลไม่สำเร็จ");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!liffReady) return;
    loadData(mockUser);
  }, [liffReady, mockUser, loadData]);

  function handleSwitchUser(lineUserId: string) {
    const found = DEMO_LINE_PROFILES.find((u) => u.lineUserId === lineUserId) || DEMO_LINE_PROFILES[0];
    setMockUser(found);
    setStoredMockUser(found);
  }

  async function handleCancel(bookingId: number) {
    try {
      await apiFetch(`/api/bookings/${bookingId}/cancel?line_user_id=${encodeURIComponent(mockUser.lineUserId)}`, {
        method: "POST",
      });
      await loadData(mockUser);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "ยกเลิกไม่สำเร็จ");
    }
  }

  const points = profile?.points_balance ?? 0;

  return (
    <main className="mx-auto max-w-md px-4 py-6 pb-20">
      <div className="flex items-center justify-between">
        <Link href="/" className="inline-flex items-center gap-1 text-sm text-gray-600 hover:text-rose-600">
          <ArrowLeft className="h-4 w-4" />
          หน้าแรก
        </Link>
        <Link
          href="/liff/booking"
          className="inline-flex items-center gap-1 rounded-full bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white"
        >
          <CalendarHeart className="h-3.5 w-3.5" />
          จองคิวใหม่
        </Link>
      </div>

      {mockUser.isMock ? (
        <div className="mt-4 flex items-center justify-between rounded-xl border border-pink-100 bg-white px-3 py-2 text-xs">
          <span className="text-gray-600">บัญชีจำลอง:</span>
          <select
            value={mockUser.lineUserId}
            onChange={(e) => handleSwitchUser(e.target.value)}
            className="rounded-lg border border-gray-200 px-2 py-1 font-medium"
          >
            {DEMO_LINE_PROFILES.map((u) => (
              <option key={u.lineUserId} value={u.lineUserId}>
                {u.displayName}
              </option>
            ))}
          </select>
        </div>
      ) : null}

      {errorMsg && (
        <div className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          {errorMsg}
        </div>
      )}

      {/* Loyalty Card */}
      <section className="mt-4 rounded-3xl bg-gradient-to-br from-rose-700 via-pink-600 to-amber-500 p-5 text-white shadow-lg">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-xs text-pink-100">บัตรสะสมแต้มดิจิทัล</p>
            <h1 className="text-lg font-bold">{profile?.display_name || mockUser.displayName}</h1>
          </div>
          <Gift className="h-7 w-7 text-amber-200" />
        </div>

        <div className="mt-4 flex items-baseline gap-2">
          <span className="text-4xl font-extrabold">{points}</span>
          <span className="text-sm text-pink-100">แต้มสะสมที่ใช้ได้</span>
        </div>

        <div className="mt-4 grid grid-cols-5 gap-1.5">
          {Array.from({ length: 10 }).map((_, idx) => {
            const filled = idx < Math.min(10, points);
            return (
              <div
                key={idx}
                className={`flex h-8 items-center justify-center rounded-lg text-xs font-bold ${
                  filled ? "bg-white text-rose-600 shadow-sm" : "bg-white/20 text-white/70"
                }`}
              >
                {filled ? "★" : idx + 1}
              </div>
            );
          })}
        </div>

        <div className="mt-4 space-y-1 rounded-2xl bg-black/15 p-3 text-xs">
          <p className="font-semibold text-amber-100">สิทธิ์แลกส่วนลดที่เปิดให้ใช้:</p>
          {rewards.map((r) => (
            <div key={r.id} className="flex items-center justify-between">
              <span>• {r.title}</span>
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                  points >= r.points_required ? "bg-emerald-400 text-emerald-950" : "bg-white/20"
                }`}
              >
                {points >= r.points_required ? "แลกได้แล้ว" : `${r.points_required} แต้ม`}
              </span>
            </div>
          ))}
        </div>
      </section>

      {/* My Bookings */}
      <section className="mt-6">
        <h2 className="text-base font-bold text-gray-900">รายการจองคิวของฉัน</h2>
        {loading ? (
          <p className="mt-3 text-sm text-gray-500">กำลังโหลด...</p>
        ) : bookings.length === 0 ? (
          <div className="mt-3 rounded-2xl border border-dashed border-gray-300 bg-white p-6 text-center text-sm text-gray-500">
            ยังไม่มีประวัติการจองคิว
          </div>
        ) : (
          <div className="mt-3 space-y-3">
            {bookings.map((b) => {
              const badge = STATUS_BADGE[b.status] || STATUS_BADGE.PENDING;
              const canCancel = b.status === "PENDING" || b.status === "CONFIRMED";
              return (
                <div key={b.id} className="rounded-2xl border border-gray-200 bg-white p-4 shadow-sm">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="text-xs text-gray-400">คิว #{b.id}</span>
                      <h3 className="font-bold text-gray-900">{b.service.name}</h3>
                    </div>
                    <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${badge.className}`}>
                      {badge.label}
                    </span>
                  </div>
                  <p className="mt-1 text-sm text-gray-600">
                    {b.booking_date} • {formatHHMM(b.start_time)} - {formatHHMM(b.end_time)} น.
                  </p>
                  <div className="mt-2 flex items-center justify-between text-xs text-gray-500">
                    <span>ยอดชำระ: {formatBaht(b.final_price)} บาท</span>
                    {b.points_used > 0 && <span className="text-amber-700">ใช้ {b.points_used} แต้ม</span>}
                    {b.points_awarded > 0 && <span className="text-emerald-700">ได้รับ +{b.points_awarded} แต้ม</span>}
                  </div>
                  {canCancel && (
                    <button
                      type="button"
                      onClick={() => handleCancel(b.id)}
                      className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-red-600 hover:underline"
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      ยกเลิกคิวนี้
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Point History */}
      {profile && profile.point_transactions.length > 0 && (
        <section className="mt-6">
          <h2 className="flex items-center gap-1.5 text-base font-bold text-gray-900">
            <History className="h-4 w-4 text-rose-600" />
            ประวัติแต้มสะสม
          </h2>
          <div className="mt-2 divide-y divide-gray-100 rounded-2xl border border-gray-200 bg-white">
            {profile.point_transactions.map((tx) => (
              <div key={tx.id} className="flex items-center justify-between px-4 py-3 text-xs">
                <span className="text-gray-700">{tx.reason}</span>
                <span
                  className={`font-bold ${
                    tx.change_amount >= 0 ? "text-emerald-600" : "text-amber-600"
                  }`}
                >
                  {tx.change_amount >= 0 ? `+${tx.change_amount}` : tx.change_amount} แต้ม
                </span>
              </div>
            ))}
          </div>
        </section>
      )}
    </main>
  );
}
