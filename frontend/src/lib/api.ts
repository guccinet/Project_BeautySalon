const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

export interface ShopSettings {
  id: number;
  shop_name: string;
  open_time: string;
  close_time: string;
  slot_interval_minutes: number;
  closed_weekdays: string;
  reminder_minutes_before: number;
  owner_line_user_id?: string | null;
  line_mock_mode: boolean;
}

export interface ServiceItem {
  id: number;
  name: string;
  category: string;
  price: number;
  duration_minutes: number;
  points_earned: number;
  description: string;
  is_active: boolean;
}

export interface PromotionItem {
  id: number;
  title: string;
  description: string;
  discount_type: "PERCENT" | "FIXED";
  discount_value: number;
  start_date: string;
  end_date: string;
  is_active: boolean;
  services: ServiceItem[];
}

export interface RewardItem {
  id: number;
  title: string;
  description: string;
  points_required: number;
  discount_type: "PERCENT" | "FIXED" | "FREE";
  discount_value: number;
  is_active: boolean;
  services: ServiceItem[];
}

export interface SlotOption {
  start_time: string;
  end_time: string;
  available: boolean;
  reason: string | null;
}

export interface AvailabilityResponse {
  date: string;
  service_id: number;
  service_name: string;
  duration_minutes: number;
  is_shop_closed: boolean;
  slots: SlotOption[];
}

export interface PricePreview {
  service_id: number;
  base_price: number;
  promotion_id: number | null;
  promotion_title: string | null;
  reward_id: number | null;
  reward_title: string | null;
  discount_amount: number;
  final_price: number;
  points_used: number;
  points_earned_on_complete: number;
  available_promotions: PromotionItem[];
}

export interface PointTransaction {
  id: number;
  booking_id: number | null;
  change_amount: number;
  reason: string;
  created_at: string;
}

export interface CustomerProfile {
  id: number;
  line_user_id: string | null;
  display_name: string;
  phone: string | null;
  points_balance: number;
  created_at: string;
  point_transactions: PointTransaction[];
}

export interface BookingItem {
  id: number;
  customer_id: number;
  service_id: number;
  booking_date: string;
  start_time: string;
  end_time: string;
  source: "LINE" | "WALK_IN";
  status: "PENDING" | "CONFIRMED" | "COMPLETED" | "REJECTED" | "CANCELLED";
  base_price: number;
  promotion_id: number | null;
  reward_id: number | null;
  discount_amount: number;
  final_price: number;
  points_used: number;
  points_awarded: number;
  note: string;
  reminder_sent_at: string | null;
  created_at: string;
  customer: {
    id: number;
    line_user_id: string | null;
    display_name: string;
    phone: string | null;
    points_balance: number;
    created_at: string;
  };
  service: ServiceItem;
  promotion: PromotionItem | null;
  reward: RewardItem | null;
}

export interface BlockedSlotItem {
  id: number;
  slot_date: string;
  start_time: string;
  end_time: string;
  reason: string;
  created_at: string;
}

export interface DashboardSummary {
  date: string;
  pending_count: number;
  confirmed_count: number;
  completed_count: number;
  today_revenue: number;
  month_revenue: number;
  total_customers: number;
  bookings: BookingItem[];
  blocked_slots: BlockedSlotItem[];
}

export interface NotificationLogItem {
  id: number;
  recipient_role: string;
  recipient_line_id: string | null;
  booking_id: number | null;
  message_type: string;
  summary: string;
  payload_json: string;
  sent_via_line: boolean;
  created_at: string;
}

const ADMIN_TOKEN_KEY = "beautysalon_admin_token";

export class UnauthorizedError extends Error {
  constructor(message = "กรุณาเข้าสู่ระบบสำหรับเจ้าของร้าน") {
    super(message);
    this.name = "UnauthorizedError";
  }
}

export function getAdminToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(ADMIN_TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setAdminToken(token: string): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(ADMIN_TOKEN_KEY, token);
  } catch {
    // ignore storage errors
  }
}

export function clearAdminToken(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(ADMIN_TOKEN_KEY);
  } catch {
    // ignore storage errors
  }
}

export async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options?.headers || {}),
    },
    cache: "no-store",
  });

  if (!response.ok) {
    let message = `เกิดข้อผิดพลาด (${response.status})`;
    try {
      const errBody = await response.json();
      if (errBody?.detail) {
        message = typeof errBody.detail === "string" ? errBody.detail : JSON.stringify(errBody.detail);
      }
    } catch {
      // ignore non-JSON errors
    }
    if (response.status === 401) {
      throw new UnauthorizedError(message);
    }
    throw new Error(message);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export async function adminFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const token = getAdminToken();
  if (!token) {
    throw new UnauthorizedError();
  }
  try {
    return await apiFetch<T>(path, {
      ...options,
      headers: {
        ...(options?.headers || {}),
        Authorization: `Bearer ${token}`,
      },
    });
  } catch (err) {
    if (err instanceof UnauthorizedError) {
      clearAdminToken();
    }
    throw err;
  }
}

export function formatBaht(value: number): string {
  return new Intl.NumberFormat("th-TH", {
    minimumFractionDigits: value % 1 === 0 ? 0 : 2,
    maximumFractionDigits: 2,
  }).format(value);
}

export function formatHHMM(timeStr: string): string {
  return timeStr.slice(0, 5);
}
