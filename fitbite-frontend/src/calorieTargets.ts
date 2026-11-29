import { getAuthUser } from "./utils/auth";
import {
  getCurrentBodyWeight,
  loadHealthProfile,
} from "./utils/healthProfile";

export type CalorieProfile = {
  age: number;
  sex: "female" | "male";
  heightCm: number;
  weightKg: number;
  activityFactor: number;
  goal: "lose" | "maintain" | "gain";
};

export type BackendCalorieTarget = {
  id_user: string;
  usia: number;
  jenis_kelamin: "laki-laki" | "perempuan";
  tinggi_cm: number;
  berat_kg: number;
  tingkat_aktivitas: string;
  tujuan_kebugaran: "lose" | "maintain" | "gain";
  bmr_kcal_per_hari: number;
  tdee_kcal_per_hari: number;
  sasaran_kalori_kcal_per_hari: number;
};

const API_BASE_URL = "http://localhost:8000";
const pendingCalorieTargetRequests = new Map<
  string,
  Promise<BackendCalorieTarget>
>();

const saveCalorieTarget = async (
  profile: Omit<
    BackendCalorieTarget,
    | "bmr_kcal_per_hari"
    | "tdee_kcal_per_hari"
    | "sasaran_kalori_kcal_per_hari"
  >,
) => {
  const response = await fetch(`${API_BASE_URL}/api/calorie-targets`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(profile),
  });

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(
      body?.detail?.message ||
        body?.detail ||
        `Backend gagal menghitung sasaran kalori (${response.status}).`,
    );
  }

  const result = await response.json();
  return result.data as BackendCalorieTarget;
};

export const loadCalorieTarget = () => {
  const userId = getAuthUser()?.id_user;
  if (!userId) {
    return Promise.reject(
      new Error("Sesi pengguna tidak ditemukan untuk menghitung target kalori."),
    );
  }
  const pendingRequest = pendingCalorieTargetRequests.get(userId);
  if (pendingRequest) return pendingRequest;

  const request = (async () => {
    const healthProfile = await loadHealthProfile();
    const weight = getCurrentBodyWeight(healthProfile);
    if (
      !healthProfile.profile_complete ||
      healthProfile.usia === null ||
      !healthProfile.jenis_kelamin ||
      !healthProfile.tinggi_badan_cm ||
      !weight ||
      !healthProfile.tingkat_aktivitas ||
      !healthProfile.tujuan_kebugaran
    ) {
      throw new Error("Lengkapi profil kesehatan untuk menghitung target kalori.");
    }

    const profile = {
      id_user: userId,
      usia: healthProfile.usia,
      jenis_kelamin: healthProfile.jenis_kelamin,
      tinggi_cm: healthProfile.tinggi_badan_cm,
      berat_kg: weight,
      tingkat_aktivitas: healthProfile.tingkat_aktivitas,
      tujuan_kebugaran: healthProfile.tujuan_kebugaran,
    } as const;

    const response = await fetch(
      `${API_BASE_URL}/api/calorie-targets/${encodeURIComponent(userId)}`,
    );
    if (response.status === 404) return saveCalorieTarget(profile);
    if (!response.ok) {
      throw new Error(`Backend gagal memuat sasaran kalori (${response.status}).`);
    }

    const result = await response.json();
    const target = result.data as BackendCalorieTarget | undefined;
    if (
      !target ||
      target.id_user !== profile.id_user ||
      !Number.isFinite(target.bmr_kcal_per_hari) ||
      target.bmr_kcal_per_hari <= 0 ||
      !Number.isFinite(target.tdee_kcal_per_hari) ||
      target.tdee_kcal_per_hari <= 0 ||
      !Number.isFinite(target.sasaran_kalori_kcal_per_hari) ||
      target.sasaran_kalori_kcal_per_hari <= 0
    ) {
      throw new Error("Backend mengembalikan sasaran kalori yang tidak valid.");
    }

    const isCurrent =
      target.usia === profile.usia &&
      target.jenis_kelamin === profile.jenis_kelamin &&
      target.tinggi_cm === profile.tinggi_cm &&
      target.berat_kg === profile.berat_kg &&
      target.tingkat_aktivitas === profile.tingkat_aktivitas &&
      target.tujuan_kebugaran === profile.tujuan_kebugaran;
    return isCurrent ? target : saveCalorieTarget(profile);
  })().finally(() => {
    pendingCalorieTargetRequests.delete(userId);
  });

  pendingCalorieTargetRequests.set(userId, request);
  return request;
};

export const calculateCalorieTargets = (profile: CalorieProfile) => {
  const bmr =
    10 * profile.weightKg +
    6.25 * profile.heightCm -
    5 * profile.age +
    (profile.sex === "male" ? 5 : -161);
  const tdee = bmr * profile.activityFactor;
  const goalMultiplier =
    profile.goal === "lose" ? 0.85 : profile.goal === "gain" ? 1.1 : 1;
  const calculatedTarget =
    Math.round((tdee * goalMultiplier) / 10) * 10;
  const minimumTarget =
    profile.goal === "lose" ? (profile.sex === "female" ? 1200 : 1500) : 0;

  return {
    bmr: Math.round(bmr),
    tdee: Math.round(tdee),
    calorieTarget: Math.max(calculatedTarget, minimumTarget),
  };
};
