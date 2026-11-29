import { getAuthToken, getAuthUser } from "./auth";

export type FitnessGoal = "lose" | "maintain" | "gain";
export type ActivityLevel =
  | "sedentari"
  | "ringan"
  | "sedang"
  | "aktif"
  | "sangat_aktif";

export interface HealthProfile {
  id_user: string;
  tanggal_lahir: string | null;
  jenis_kelamin: "laki-laki" | "perempuan" | null;
  tinggi_badan_cm: number | null;
  berat_badan_awal_kg: number | null;
  target_berat_badan_kg: number | null;
  tujuan_kebugaran: FitnessGoal | null;
  tingkat_aktivitas: ActivityLevel | null;
  persetujuan_personalisasi: boolean;
  usia: number | null;
  bmi: number | null;
  bmi_category: string | null;
  profile_complete: boolean;
}

export interface HealthProfilePayload {
  tanggal_lahir: string;
  jenis_kelamin: "laki-laki" | "perempuan";
  tinggi_badan_cm: number;
  berat_badan_awal_kg: number;
  target_berat_badan_kg: number;
  tujuan_kebugaran: FitnessGoal;
  tingkat_aktivitas: ActivityLevel;
  persetujuan_personalisasi: boolean;
}

const API_BASE_URL = "http://localhost:8000";
const PROFILE_CACHE_PREFIX = "fitbite_health_profile_";
const WEIGHT_CACHE_PREFIX = "fitbite_berat_badan_kg_";
const WATER_CACHE_PREFIX = "fitbite_target_cairan_ml_";
const BODY_CHECK_DATE_PREFIX = "fitbite_bodycheck_date_";

const getUserId = () => getAuthUser()?.id_user;
const getProfileCacheKey = (userId: string) =>
  `${PROFILE_CACHE_PREFIX}${userId}`;
const getWeightCacheKey = (userId: string) =>
  `${WEIGHT_CACHE_PREFIX}${userId}`;
const getWaterCacheKey = (userId: string) =>
  `${WATER_CACHE_PREFIX}${userId}`;
const getBodyCheckDateCacheKey = (userId: string) =>
  `${BODY_CHECK_DATE_PREFIX}${userId}`;

const extractApiError = async (response: Response) => {
  try {
    const body = await response.json();
    const detail = body?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((item) => item?.msg)
        .filter(Boolean)
        .join(" ");
    }
    if (typeof detail?.message === "string") return detail.message;
  } catch {
    // Keep the HTTP status as the actionable fallback.
  }
  return `Permintaan profil gagal (${response.status}).`;
};

const requestProfile = async (
  method: "GET" | "PUT",
  payload?: HealthProfilePayload,
) => {
  const token = getAuthToken();
  if (!token) throw new Error("Sesi login tidak ditemukan. Silakan masuk kembali.");

  const response = await fetch(`${API_BASE_URL}/api/health-profile/me`, {
    method,
    headers: {
      Authorization: `Bearer ${token}`,
      ...(payload ? { "Content-Type": "application/json" } : {}),
    },
    body: payload ? JSON.stringify(payload) : undefined,
  });
  if (!response.ok) throw new Error(await extractApiError(response));

  const result = await response.json();
  const profile = result?.data as HealthProfile | undefined;
  if (!profile || typeof profile.id_user !== "string") {
    throw new Error("Backend mengembalikan data profil dengan format yang tidak valid.");
  }
  cacheHealthProfile(profile);
  return profile;
};

export const loadHealthProfile = () => requestProfile("GET");

export const saveHealthProfile = (payload: HealthProfilePayload) =>
  requestProfile("PUT", payload);

export const getCachedHealthProfile = (): HealthProfile | null => {
  const userId = getUserId();
  if (!userId) return null;
  try {
    const cached = localStorage.getItem(getProfileCacheKey(userId));
    return cached ? (JSON.parse(cached) as HealthProfile) : null;
  } catch {
    return null;
  }
};

export const cacheHealthProfile = (profile: HealthProfile) => {
  localStorage.setItem(getProfileCacheKey(profile.id_user), JSON.stringify(profile));

  const userId = getUserId();
  if (!userId || userId !== profile.id_user) return;

  const savedWeight = localStorage.getItem(getWeightCacheKey(userId));
  const profileWeight = profile.berat_badan_awal_kg;
  const currentWeight =
    Number(savedWeight) > 0 ? Number(savedWeight) : profileWeight;
  if (currentWeight && currentWeight > 0) {
    localStorage.setItem(getWeightCacheKey(userId), String(currentWeight));
    localStorage.setItem("fitbite_berat_badan_kg", String(currentWeight));
    if (!localStorage.getItem(getWaterCacheKey(userId))) {
      const baseWater = Math.round(currentWeight * 35);
      localStorage.setItem(getWaterCacheKey(userId), String(baseWater));
      localStorage.setItem("fitbite_target_cairan_ml", String(baseWater));
    }
  }
};

export const getCurrentBodyWeight = (
  profile = getCachedHealthProfile(),
): number | null => {
  const userId = getUserId();
  const savedWeight = userId
    ? Number(localStorage.getItem(getWeightCacheKey(userId)))
    : Number.NaN;
  if (Number.isFinite(savedWeight) && savedWeight > 0) return savedWeight;

  const profileWeight = Number(profile?.berat_badan_awal_kg);
  return Number.isFinite(profileWeight) && profileWeight > 0
    ? profileWeight
    : null;
};

export const setCurrentBodyWeight = (weight: number) => {
  const userId = getUserId();
  localStorage.setItem("fitbite_berat_badan_kg", String(weight));
  if (userId) localStorage.setItem(getWeightCacheKey(userId), String(weight));
};

export const getCurrentWaterTarget = (): number | null => {
  const userId = getUserId();
  const value = userId
    ? Number(localStorage.getItem(getWaterCacheKey(userId)))
    : Number.NaN;
  if (Number.isFinite(value) && value > 0) return value;
  const legacyValue = Number(localStorage.getItem("fitbite_target_cairan_ml"));
  return Number.isFinite(legacyValue) && legacyValue > 0
    ? legacyValue
    : null;
};

export const setCurrentWaterTarget = (target: number) => {
  const userId = getUserId();
  localStorage.setItem("fitbite_target_cairan_ml", String(target));
  if (userId) localStorage.setItem(getWaterCacheKey(userId), String(target));
};

export const getCurrentBodyCheckDate = (): string | null => {
  const userId = getUserId();
  return userId
    ? localStorage.getItem(getBodyCheckDateCacheKey(userId))
    : null;
};

export const setCurrentBodyCheckDate = (date: string) => {
  const userId = getUserId();
  localStorage.setItem("fitbite_bodycheck_date", date);
  if (userId) {
    localStorage.setItem(getBodyCheckDateCacheKey(userId), date);
  }
};
