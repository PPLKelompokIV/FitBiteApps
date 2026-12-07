// ==============================================================================
// FITBITE AUTHENTICATION & AUTHORIZATION HELPER (auth.ts)
// Berdasarkan Prinsip 4A Keamanan Sistem Informasi:
// 1. Authentication (Pemeriksaan Token & Kredensial)
// 2. Authorization (Role-Based Access Control: 'admin' vs 'user')
// 3. Accountability (Pencatatan Jejak Sesi & User Identity)
// 4. Administration (Pengelolaan Session Lifecycle & Logout)
// ==============================================================================

export interface AuthUser {
  id_user: string;
  nama: string;
  email: string;
  role: "user" | "admin";
  status_akun?: string;
  created_at?: string;
  profile_complete?: boolean;
}

export interface AuthSessionAudit {
  session_id: string;
  login_at: string;
  client_ip?: string;
}

export const AUTH_KEYS = {
  TOKEN: "fitbite_token",
  USER: "fitbite_user",
  ROLE: "fitbite_role",
  AUDIT: "fitbite_session",
} as const;

/**
 * Menyimpan data otentikasi & audit ke LocalStorage (4A: Authentication & Accountability)
 */
export const setAuthSession = (
  token: string,
  user: AuthUser,
  audit?: AuthSessionAudit
): void => {
  localStorage.setItem(AUTH_KEYS.TOKEN, token);
  localStorage.setItem(AUTH_KEYS.USER, JSON.stringify(user));
  localStorage.setItem(AUTH_KEYS.ROLE, user.role);
  if (audit) {
    localStorage.setItem(AUTH_KEYS.AUDIT, JSON.stringify(audit));
  }
};

export const setAuthProfileComplete = (profileComplete: boolean): void => {
  const user = getAuthUser();
  if (!user) return;
  localStorage.setItem(
    AUTH_KEYS.USER,
    JSON.stringify({ ...user, profile_complete: profileComplete }),
  );
};

/**
 * Mendapatkan token JWT yang tersimpan
 */
export const getAuthToken = (): string | null => {
  return localStorage.getItem(AUTH_KEYS.TOKEN);
};

/**
 * Mendapatkan profil pengguna yang sedang login
 */
export const getAuthUser = (): AuthUser | null => {
  const userStr = localStorage.getItem(AUTH_KEYS.USER);
  if (!userStr) return null;
  try {
    return JSON.parse(userStr) as AuthUser;
  } catch {
    return null;
  }
};

export const getAuthUserName = (user: AuthUser | null = getAuthUser()): string => {
  return user?.nama?.trim() || "Pengguna FitBite";
};

export const getAuthUserFirstName = (
  user: AuthUser | null = getAuthUser()
): string => {
  return user?.nama?.trim().split(/\s+/)[0] || "kamu";
};

export const getAuthUserInitials = (
  user: AuthUser | null = getAuthUser()
): string => {
  return getAuthUserName(user)
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part.charAt(0).toUpperCase())
    .join("");
};

export const getNumericUserId = (
  user: AuthUser | null = getAuthUser()
): number => {
  const tokenPayload = getAuthToken()?.split(".")[1];
  let tokenUserId = "";
  if (tokenPayload) {
    try {
      const base64 = tokenPayload.replace(/-/g, "+").replace(/_/g, "/");
      const paddedBase64 = base64.padEnd(
        base64.length + ((4 - (base64.length % 4)) % 4),
        "="
      );
      tokenUserId = String(JSON.parse(atob(paddedBase64))?.sub || "");
    } catch {
      tokenUserId = "";
    }
  }

  const rawId = tokenUserId || String(user?.id_user || "");
  if (/^\d+$/.test(rawId)) {
    const numericId = Number(rawId);
    if (Number.isSafeInteger(numericId) && numericId > 0) return numericId;
  }
  if (!rawId) {
    throw new Error("ID pengguna tidak ditemukan pada sesi yang aktif.");
  }

  let hash = 2166136261;
  for (let i = 0; i < rawId.length; i += 1) {
    hash ^= rawId.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return 1000 + (hash >>> 0) % 800000000;
};

/**
 * Memeriksa apakah pengguna saat ini sedang login secara valid
 */
export const isAuthenticated = (): boolean => {
  return Boolean(getAuthToken());
};

/**
 * Memeriksa apakah pengguna memiliki hak akses Administrator (4A: Authorization)
 */
export const isAdmin = (): boolean => {
  return localStorage.getItem(AUTH_KEYS.ROLE) === "admin";
};

/**
 * Membersihkan seluruh sesi otentikasi (4A: Administration - Logout)
 */
export const clearAuthSession = (): void => {
  localStorage.removeItem(AUTH_KEYS.TOKEN);
  localStorage.removeItem(AUTH_KEYS.USER);
  localStorage.removeItem(AUTH_KEYS.ROLE);
  localStorage.removeItem(AUTH_KEYS.AUDIT);
};

/**
 * Helper Logout lengkap dengan pengalihan halaman ke /login
 */
export const logout = (navigate?: (path: string) => void): void => {
  clearAuthSession();
  if (navigate) {
    navigate("/login");
  } else {
    window.location.href = "/login";
  }
};
