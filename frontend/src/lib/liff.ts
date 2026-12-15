export interface LiffUser {
  lineUserId: string;
  displayName: string;
  pictureUrl?: string;
  isMock: boolean;
  isInClient: boolean;
}

// Keep MockLineUser alias for compatibility
export type MockLineUser = LiffUser;

export const DEMO_LINE_PROFILES: LiffUser[] = [
  {
    lineUserId: "U_DEMO_CUSTOMER_01",
    displayName: "คุณนุ่น (ลูกค้าทดสอบ)",
    isMock: true,
    isInClient: false,
  },
  {
    lineUserId: "U_DEMO_CUSTOMER_02",
    displayName: "คุณพลอย (ลูกค้าใหม่)",
    isMock: true,
    isInClient: false,
  },
];

const STORAGE_KEY = "beautysalon_mock_line_user";

export function isLiffConfigured(): boolean {
  return Boolean((process.env.NEXT_PUBLIC_LIFF_ID || "").trim());
}

export function getStoredMockUser(): LiffUser {
  if (typeof window === "undefined") {
    return DEMO_LINE_PROFILES[0];
  }
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (raw) {
      return { ...(JSON.parse(raw) as LiffUser), isMock: true, isInClient: false };
    }
  } catch {
    // ignore storage errors
  }
  return DEMO_LINE_PROFILES[0];
}

export function setStoredMockUser(user: LiffUser): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(user));
  } catch {
    // ignore storage errors
  }
}

export async function initLiffUser(): Promise<LiffUser | null> {
  const liffId = (process.env.NEXT_PUBLIC_LIFF_ID || "").trim();
  if (!liffId) {
    return getStoredMockUser();
  }

  const liffModule = await import("@line/liff");
  const liff = liffModule.default;

  await liff.init({ liffId });

  if (!liff.isLoggedIn()) {
    liff.login({ redirectUri: window.location.href });
    return null;
  }

  const profile = await liff.getProfile();
  return {
    lineUserId: profile.userId,
    displayName: profile.displayName,
    pictureUrl: profile.pictureUrl,
    isMock: false,
    isInClient: liff.isInClient(),
  };
}

export async function closeLiffWindowIfInClient(): Promise<void> {
  if (!isLiffConfigured()) return;
  try {
    const liffModule = await import("@line/liff");
    const liff = liffModule.default;
    if (liff.isInClient()) {
      liff.closeWindow();
    }
  } catch {
    // ignore close errors outside LINE app
  }
}
