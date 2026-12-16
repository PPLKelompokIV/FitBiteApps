// @ts-nocheck
import { useMemo, useState, useEffect, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  Bell,
  Bike,
  ChevronRight,
  Clock,
  CircleUserRound,
  Flame,
  Footprints,
  Play,
  Plus,
  Sparkles,
  Utensils,
  Moon,
  Salad,
  Sun,
  CheckCircle2,
} from "lucide-react";

import { HealthAppSidebarSection } from "../FotoAi/HealthAppSidebarSection";
import { MemberHeaderActions } from "../components/MemberHeaderActions";
import { MealLogModal } from "./MealLogModal";
import { loadCalorieTarget } from "../calorieTargets";
import {
  getAuthUser,
  getAuthUserFirstName,
  getNumericUserId,
} from "../utils/auth";
import {
  getCurrentBodyWeight,
  getCurrentWaterTarget,
} from "../utils/healthProfile";
import { getWibTodayKey } from "../utils/date";

const hasBodyCheckForToday = () => {
  const score = Number(localStorage.getItem("fitbite_energy_level"));
  return (
    localStorage.getItem("fitbite_bodycheck_date") === getWibTodayKey() &&
    Boolean(localStorage.getItem("fitbite_bodycheck_time")) &&
    Number.isInteger(score) &&
    score >= 1 &&
    score <= 5
  );
};

const recommendations = [
  {
    title: "Gado-gado, saus terpisah",
    detail: "1 porsi 250 g • 330 kkal • protein 18 g",
    image:
      "https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=500&auto=format&fit=crop&q=80",
  },
  {
    title: "Pepes ikan & nasi merah",
    detail: "1 porsi 280 g • 420 kkal • protein 32 g",
    image:
      "https://images.unsplash.com/photo-1519708227418-c8fd9a32b7a2?w=500&auto=format&fit=crop&q=80",
  },
];

const defaultNutrients = [
  { name: "Protein", actual: 0, target: 100, color: "#167653" },
  { name: "Karbohidrat", actual: 0, target: 190, color: "#8eab58" },
  { name: "Lemak", actual: 0, target: 60, color: "#cbab6d" },
];
const ACTIVITY_UPDATE_STORAGE_KEY = "fitbite:last-activity-update";

const getActivityUpdateNotice = (detail, userId) => {
  if (
    !detail ||
    Number(detail.id_user) !== Number(userId) ||
    detail.tanggal !== new Date().toLocaleDateString("en-CA")
  ) {
    return null;
  }

  const delta = Number(detail.delta_kalori_terbakar);
  const remaining = Number(detail.kuota_kalori?.sisa_kalori);
  if (!Number.isFinite(delta) || !Number.isFinite(remaining)) return null;

  const formattedDelta = Math.abs(delta).toLocaleString("id-ID", {
    maximumFractionDigits: 1,
  });
  const signedDelta = delta < 0 ? `−${formattedDelta}` : `+${formattedDelta}`;
  return `Kuota kalori harian diperbarui (${signedDelta} kkal dari aktivitas fisik). Sisa kuota sekarang ${remaining.toLocaleString("id-ID", { maximumFractionDigits: 1 })} kkal.`;
};

const hitungPersen = (actual, target) => {
  const numTarget = Number(target || 0);
  if (numTarget <= 0) return 0;
  return Math.max(0, (Number(actual || 0) / numTarget) * 100);
};

const hitungSisaAir = (target, actual) =>
  Math.max(0, Number(target || 0) - Number(actual || 0));

const formatGram = (value) =>
  Number(Number(value || 0).toFixed(1)).toLocaleString("id-ID", {
    maximumFractionDigits: 1,
  });

const Card = ({ children, className = "" }) => (
  <section
    className={`min-w-0 rounded-[18px] border border-[#e1e7df] bg-white p-5 shadow-[0_1px_3px_rgba(31,54,42,0.04)] sm:p-6 ${className}`}
  >
    {children}
  </section>
);

const SectionTitle = ({ title, subtitle, action }) => (
  <div className="flex items-start justify-between gap-3">
    <div className="min-w-0">
      <h2 className="text-[17px] font-bold leading-6 text-[#203d32]">
        {title}
      </h2>
      {subtitle && (
        <p className="mt-0.5 text-xs leading-[18px] text-[#728078]">
          {subtitle}
        </p>
      )}
    </div>
    {action}
  </div>
);

const SmallAction = ({ children, onClick }) => (
  <button
    type="button"
    onClick={onClick}
    className="shrink-0 text-xs font-semibold text-[#167653] transition hover:text-[#105b40]"
  >
    {children}
  </button>
);

const FoodIcon = ({ kind }) => {
  const Icon =
    kind === "breakfast"
      ? Sun
      : kind === "lunch"
        ? Utensils
        : kind === "snack"
          ? Salad
          : Moon;

  return (
    <div className="flex h-[38px] w-[38px] shrink-0 items-center justify-center rounded-xl bg-[#eaf3e9] text-[#167653]">
      <Icon size={19} strokeWidth={1.8} />
    </div>
  );
};

export const DashboardHariIni = () => {
  const navigate = useNavigate();
  const authUser = getAuthUser();
  const numericUserId = getNumericUserId(authUser);
  const [isMealModalOpen, setIsMealModalOpen] = useState(false);
  const [mealList, setMealList] = useState([]);
  const [activityList, setActivityList] = useState([]);
  const [isLoadingDashboard, setIsLoadingDashboard] = useState(true);
  const [isEmptyState, setIsEmptyState] = useState(false);
  const [emptyMessage, setEmptyMessage] = useState("");
  const [activityQuotaNotice, setActivityQuotaNotice] = useState("");

  const [apiTargetKalori, setApiTargetKalori] = useState(null);
  const [apiKaloriMasuk, setApiKaloriMasuk] = useState(0);
  const [apiKaloriTerbakar, setApiKaloriTerbakar] = useState(0);
  const [apiDurasiMenit, setApiDurasiMenit] = useState(0);
  const [apiTargetAir, setApiTargetAir] = useState(() => {
    const cachedTarget = Number(
      localStorage.getItem("fitbite_dynamic_water_target"),
    );
    return Number.isFinite(cachedTarget) && cachedTarget > 0
      ? cachedTarget
      : null;
  });
  const [apiBonusAir, setApiBonusAir] = useState(() => {
    const cachedBonus = Number(localStorage.getItem("fitbite_water_bonus"));
    return Number.isFinite(cachedBonus) && cachedBonus > 0 ? cachedBonus : 0;
  });
  const [apiNutrients, setApiNutrients] = useState(defaultNutrients);

  const [calorieTarget, setCalorieTarget] = useState(null);
  const [calorieTargetError, setCalorieTargetError] = useState("");
  const [calorieTargetLoading, setCalorieTargetLoading] = useState(true);
  const [calorieTargetRetry, setCalorieTargetRetry] = useState(0);
  const [energyScore, setEnergyScore] = useState(() => {
    const savedScore = Number(localStorage.getItem("fitbite_energy_level"));
    return Number.isInteger(savedScore) && savedScore >= 1 && savedScore <= 5
      ? savedScore
      : 4;
  });
  const [hasTodayBodyCheck, setHasTodayBodyCheck] = useState(
    hasBodyCheckForToday,
  );
  const [activityRecommendation, setActivityRecommendation] = useState(null);
  const [activityRecommendationError, setActivityRecommendationError] =
    useState("");
  const [activityRecommendationLoading, setActivityRecommendationLoading] =
    useState(true);
  const [activityRecommendationRetry, setActivityRecommendationRetry] =
    useState(0);

  // Sinkronisasi Target Cairan & Berat Badan Terkini (FIT-48)
  const [baseWater, setBaseWater] = useState(
    () => getCurrentWaterTarget() || 0,
  );
  const [userWeight, setUserWeight] = useState(
    () => getCurrentBodyWeight()?.toString() || "",
  );
  const [sleepInfo, setSleepInfo] = useState(() => {
    const dur = localStorage.getItem("fitbite_sleep_duration") || "0";
    const qual =
      localStorage.getItem("fitbite_sleep_quality") || "belum dicatat";
    return `${dur} jam • ${qual.toLowerCase()}`;
  });
  const [energyInfo, setEnergyInfo] = useState(() => {
    const lvl = localStorage.getItem("fitbite_energy_level") || "0";
    const labels = {
      "0": "belum dicatat",
      "1": "sangat lelah",
      "2": "lelah",
      "3": "cukup",
      "4": "berenergi",
      "5": "sangat segar",
    };
    return `${lvl}/5 • ${labels[lvl] || "belum dicatat"}`;
  });
  const [savedTime, setSavedTime] = useState(
    () => localStorage.getItem("fitbite_bodycheck_time") || "-",
  );

  const [water, setWater] = useState(() => {
    try {
      const savedDrinks = localStorage.getItem("fitbite_water_drinks");
      if (savedDrinks) {
        const parsed = JSON.parse(savedDrinks);
        if (Array.isArray(parsed) && parsed.length > 0) {
          return parsed.reduce((sum, d) => sum + Number(d.amount || 0), 0);
        }
      }
    } catch {
      // fallback ke 0
    }
    return 0;
  });

  useEffect(() => {
    let active = true;
    setCalorieTargetLoading(true);
    setCalorieTargetError("");

    loadCalorieTarget()
      .then((target) => {
        if (active) setCalorieTarget(target);
      })
      .catch((error) => {
        if (active) {
          setCalorieTargetError(
            error instanceof Error
              ? error.message
              : "Tidak dapat memuat sasaran kalori dari backend.",
          );
        }
      })
      .finally(() => {
        if (active) setCalorieTargetLoading(false);
      });

    return () => {
      active = false;
    };
  }, [calorieTargetRetry]);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    setActivityRecommendationError("");
    if (!hasTodayBodyCheck) {
      setActivityRecommendation(null);
      setActivityRecommendationLoading(false);
      return () => {
        active = false;
        controller.abort();
      };
    }

    setActivityRecommendationLoading(true);

    const loadActivityRecommendation = async () => {
      try {
        const response = await fetch(
          `http://localhost:8000/api/activities/recommendations?skor_energi=${energyScore}`,
          { signal: controller.signal },
        );
        const body = await response.json();
        if (!response.ok) {
          throw new Error(
            typeof body?.detail === "string"
              ? body.detail
              : "Tidak dapat memuat saran latihan hari ini.",
          );
        }

        const activity = body?.data?.aktivitas?.[0];
        if (
          body?.status !== "success" ||
          !activity ||
          typeof activity.nama_aktivitas !== "string" ||
          !Number.isFinite(Number(activity.nilai_met))
        ) {
          throw new Error("Respons saran latihan dari backend tidak valid.");
        }

        if (active) {
          setActivityRecommendation({
            ...activity,
            kategori_disarankan: body.data.kategori_disarankan,
          });
        }
      } catch (error) {
        if (active && error.name !== "AbortError") {
          setActivityRecommendationError(
            error instanceof Error
              ? error.message
              : "Tidak dapat memuat saran latihan hari ini.",
          );
        }
      } finally {
        if (active) setActivityRecommendationLoading(false);
      }
    };

    loadActivityRecommendation();
    return () => {
      active = false;
      controller.abort();
    };
  }, [energyScore, hasTodayBodyCheck, activityRecommendationRetry]);

  const loadDashboardData = useCallback(async () => {
    setIsLoadingDashboard(true);
    try {
      const savedTarget = localStorage.getItem("fitbite_water_target");
      const savedWeight = localStorage.getItem("fitbite_body_weight");
      const savedT = localStorage.getItem("fitbite_bodycheck_time");
      const savedDur = localStorage.getItem("fitbite_sleep_duration");
      const savedQual = localStorage.getItem("fitbite_sleep_quality");
      const savedLvl = localStorage.getItem("fitbite_energy_level");

      const resolvedBaseWater = Number(
        savedTarget || getCurrentWaterTarget() || 0,
      );
      if (resolvedBaseWater > 0) setBaseWater(resolvedBaseWater);
      if (savedWeight) setUserWeight(savedWeight);
      if (savedT) setSavedTime(savedT);
      if (savedDur || savedQual) {
        setSleepInfo(
          `${savedDur || "0"} jam • ${(savedQual || "belum dicatat").toLowerCase()}`,
        );
      }
      if (savedLvl) {
        const labels = {
          "0": "belum dicatat",
          "1": "sangat lelah",
          "2": "lelah",
          "3": "cukup",
          "4": "berenergi",
          "5": "sangat segar",
        };
        setEnergyInfo(`${savedLvl}/5 • ${labels[savedLvl] || "belum dicatat"}`);
        const savedScore = Number(savedLvl);
        if (
          Number.isInteger(savedScore) &&
          savedScore >= 1 &&
          savedScore <= 5
        ) {
          setEnergyScore(savedScore);
        }
      }

      const todayIso = new Date().toLocaleDateString("en-CA");
      const params = new URLSearchParams({
        id_user: String(numericUserId),
        tanggal: todayIso,
      });
      if (resolvedBaseWater > 0) {
        params.set("target_air_dasar", String(Math.round(resolvedBaseWater)));
      }

      const [res, waterRes] = await Promise.all([
        fetch(
          `http://localhost:8000/api/dashboard/today?${params.toString()}`,
        ),
        fetch(
          `http://localhost:8000/api/water-logs/${numericUserId}?tanggal=${todayIso}`,
        ).catch(() => null),
      ]);

      let dynamicWaterJson = null;
      if (waterRes && waterRes.ok) {
        dynamicWaterJson = await waterRes.json();
      }

      if (res.ok) {
        const data = await res.json();
        setIsEmptyState(Boolean(data?.empty_state));
        setEmptyMessage(data?.empty_message || "");

        if (data?.energi) {
          if (data.energi.target_kalori !== undefined) {
            setApiTargetKalori(Number(data.energi.target_kalori));
          }
          setApiKaloriMasuk(Number(data.energi.kalori_masuk ?? 0));
          setApiKaloriTerbakar(Number(data.energi.kalori_terbakar ?? 0));
          setApiDurasiMenit(Number(data.energi.durasi_menit ?? 0));
        }

        const effectiveBaseWater =
          resolvedBaseWater > 0
            ? resolvedBaseWater
            : Number(
                dynamicWaterJson?.target_dasar_ml ??
                  data?.hidrasi?.target_dasar_ml ??
                  0,
              );
        if (effectiveBaseWater > 0) {
          setBaseWater(effectiveBaseWater);
        }

        const nextBonusAir = Number(
          dynamicWaterJson?.penambahan_cairan_ml ??
            data?.hidrasi?.bonus_olahraga_ml ??
            0,
        );
        const nextTotalAir = Number(
          dynamicWaterJson?.total_ml ?? data?.hidrasi?.air_masuk_ml ?? 0,
        );
        const nextDynamicTarget =
          effectiveBaseWater > 0
            ? effectiveBaseWater + nextBonusAir
            : Number(
                dynamicWaterJson?.target_dinamis ??
                  data?.hidrasi?.target_air_ml ??
                  0,
              );

        setWater(nextTotalAir);
        setApiBonusAir(nextBonusAir);
        if (nextDynamicTarget > 0) {
          setApiTargetAir(nextDynamicTarget);
        }

        try {
          localStorage.setItem("fitbite_water_bonus", String(nextBonusAir));
          if (nextDynamicTarget > 0) {
            localStorage.setItem(
              "fitbite_dynamic_water_target",
              String(nextDynamicTarget),
            );
          }
        } catch {
          // ignore
        }

        if (Array.isArray(data?.makronutrien)) {
          setApiNutrients(data.makronutrien);
        } else if (
          data?.makronutrien &&
          typeof data.makronutrien === "object"
        ) {
          const m = data.makronutrien;
          setApiNutrients([
            {
              name: "Protein",
              actual: Number(
                m.protein?.aktual_g ??
                  m.protein?.actual_g ??
                  m.protein?.actual ??
                  m.protein_g ??
                  0,
              ),
              target: Number(m.protein?.target_g ?? m.protein?.target ?? 100),
              color: "#167653",
            },
            {
              name: "Karbohidrat",
              actual: Number(
                m.karbohidrat?.aktual_g ??
                  m.karbohidrat?.actual_g ??
                  m.karbohidrat?.actual ??
                  m.karbo?.aktual_g ??
                  m.karbo?.actual ??
                  m.karbo_g ??
                  0,
              ),
              target: Number(
                m.karbohidrat?.target_g ??
                  m.karbohidrat?.target ??
                  m.karbo?.target_g ??
                  m.karbo?.target ??
                  190,
              ),
              color: "#8eab58",
            },
            {
              name: "Lemak",
              actual: Number(
                m.lemak?.aktual_g ??
                  m.lemak?.actual_g ??
                  m.lemak?.actual ??
                  m.lemak_g ??
                  0,
              ),
              target: Number(m.lemak?.target_g ?? m.lemak?.target ?? 60),
              color: "#cbab6d",
            },
          ]);
        }
        if (Array.isArray(data?.meals)) {
          setMealList(data.meals);
        }
        if (Array.isArray(data?.activities)) {
          setActivityList(data.activities);
        }
      }
    } catch {
      // Backend offline: sinkronkan dengan nilai target dinamis terakhir di localStorage
      const cachedBonus = Number(localStorage.getItem("fitbite_water_bonus"));
      const cachedDynamic = Number(
        localStorage.getItem("fitbite_dynamic_water_target"),
      );
      if (Number.isFinite(cachedBonus)) setApiBonusAir(cachedBonus);
      if (Number.isFinite(cachedDynamic) && cachedDynamic > 0) {
        setApiTargetAir(cachedDynamic);
      }
    } finally {
      setIsLoadingDashboard(false);
    }
  }, [numericUserId]);

  useEffect(() => {
    loadDashboardData();
    const handleDashboardRefresh = () => loadDashboardData();
    const handleActivityUpdate = (event) => {
      setActivityQuotaNotice(
        getActivityUpdateNotice(event.detail, numericUserId) || "",
      );
      loadDashboardData();
    };
    const refreshNoticeFromStorage = () => {
      try {
        const storedSummary = sessionStorage.getItem(
          ACTIVITY_UPDATE_STORAGE_KEY,
        );
        const detail = storedSummary ? JSON.parse(storedSummary) : null;
        const notice = getActivityUpdateNotice(detail, numericUserId);
        if (notice) setActivityQuotaNotice(notice);
      } catch (error) {
        console.error("Gagal membaca ringkasan perubahan kuota kalori.", error);
      }
    };
    const handleStorageRefresh = (event) => {
      if (event.key === ACTIVITY_UPDATE_STORAGE_KEY && event.newValue) {
        try {
          const detail = JSON.parse(event.newValue);
          setActivityQuotaNotice(
            getActivityUpdateNotice(detail, numericUserId) || "",
          );
        } catch (error) {
          console.error("Ringkasan perubahan kuota kalori tidak valid.", error);
        }
      }
      loadDashboardData();
    };
    const handleFocusRefresh = () => {
      refreshNoticeFromStorage();
      loadDashboardData();
    };
    const handleVisibilityRefresh = () => {
      if (document.visibilityState === "visible") loadDashboardData();
    };
    refreshNoticeFromStorage();
    window.addEventListener("fitbite-dashboard-refresh", handleDashboardRefresh);
    window.addEventListener("fitbite:activity-updated", handleActivityUpdate);
    window.addEventListener("storage", handleStorageRefresh);
    window.addEventListener("focus", handleFocusRefresh);
    document.addEventListener("visibilitychange", handleVisibilityRefresh);
    return () => {
      window.removeEventListener(
        "fitbite-dashboard-refresh",
        handleDashboardRefresh,
      );
      window.removeEventListener("fitbite:activity-updated", handleActivityUpdate);
      window.removeEventListener("storage", handleStorageRefresh);
      window.removeEventListener("focus", handleFocusRefresh);
      document.removeEventListener("visibilitychange", handleVisibilityRefresh);
    };
  }, [loadDashboardData, numericUserId]);

  const waterTarget = apiTargetAir ?? baseWater + apiBonusAir;
  const waterPercent = Math.min(100, hitungPersen(water, waterTarget));
  const remainingWater = hitungSisaAir(waterTarget, water);

  const openSuggestedActivity = () => {
    if (!activityRecommendation) return;

    const params = new URLSearchParams({
      aktivitas: activityRecommendation.nama_aktivitas,
      durasi: "20",
      met: String(activityRecommendation.nilai_met),
    });
    navigate(`/aktivitas-hidrasi?${params.toString()}#catat-aktivitas`);
  };

  // Menambah asupan air dan menyinkronkannya ke backend & localStorage
  const handleAddWater = async (amount) => {
    const newTotal = water + amount;
    setWater(newTotal);

    const now = new Date();
    const timeStr = `${String(now.getHours()).padStart(2, "0")}.${String(
      now.getMinutes(),
    ).padStart(2, "0")} WIB`;

    try {
      const saved = localStorage.getItem("fitbite_water_drinks");
      const list = saved ? JSON.parse(saved) : [];
      list.push({
        id: Date.now(),
        time: timeStr,
        amount: amount,
        note: "Air Putih (Dashboard)",
      });
      localStorage.setItem("fitbite_water_drinks", JSON.stringify(list));
    } catch {
      // ignore
    }

    try {
      await fetch("http://localhost:8000/api/water-logs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id_user: numericUserId,
          tanggal: new Date().toLocaleDateString("en-CA"),
          waktu: timeStr,
          jumlah_ml: amount,
          catatan: "Air Putih (Dashboard)",
        }),
      });
      window.dispatchEvent(new Event("fitbite-dashboard-refresh"));
      await loadDashboardData();
    } catch {
      // Backend offline fallback
    }
  };

  const displayedMeals = useMemo(
    () =>
      mealList.map((meal) => ({
        name: meal.name,
        detail: meal.detail || `${meal.time || "Hari ini"} • Dicatat hari ini`,
        calories: Number(meal.calories || 0),
        icon: meal.icon || "snack",
      })),
    [mealList],
  );

  const mealCaloriesSum = useMemo(
    () => displayedMeals.reduce((total, meal) => total + meal.calories, 0),
    [displayedMeals],
  );
  const activityCaloriesSum = useMemo(
    () =>
      activityList.reduce(
        (total, activity) => total + Number(activity.calories || 0),
        0,
      ),
    [activityList],
  );

  const kaloriMasukAktif = useMemo(
    () => (displayedMeals.length > 0 ? mealCaloriesSum : apiKaloriMasuk),
    [displayedMeals.length, mealCaloriesSum, apiKaloriMasuk],
  );
  const kaloriTerbakarAktif = useMemo(
    () => (activityList.length > 0 ? activityCaloriesSum : apiKaloriTerbakar),
    [activityList.length, activityCaloriesSum, apiKaloriTerbakar],
  );
  const totalDurasiAktif = apiDurasiMenit;

  const targetKaloriAktif = useMemo(
    () =>
      calorieTarget?.sasaran_kalori_kcal_per_hari ??
      apiTargetKalori,
    [calorieTarget, apiTargetKalori],
  );
  const remainingCalories = useMemo(
    () =>
      targetKaloriAktif !== null && targetKaloriAktif !== undefined
        ? Number(targetKaloriAktif) +
          kaloriTerbakarAktif -
          kaloriMasukAktif
        : null,
    [targetKaloriAktif, kaloriTerbakarAktif, kaloriMasukAktif],
  );

  const totalBudgetKalori = useMemo(
    () => Number(targetKaloriAktif || 0) + kaloriTerbakarAktif,
    [targetKaloriAktif, kaloriTerbakarAktif],
  );
  const calorieProgressRatio = useMemo(
    () =>
      totalBudgetKalori > 0
        ? Math.min(1, kaloriMasukAktif / totalBudgetKalori)
        : 0,
    [totalBudgetKalori, kaloriMasukAktif],
  );
  const gaugeDashOffset = useMemo(
    () => 528 * (1 - calorieProgressRatio),
    [calorieProgressRatio],
  );

  const nutrientRows = useMemo(() => {
    const source =
      Array.isArray(apiNutrients) && apiNutrients.length > 0
        ? apiNutrients
        : defaultNutrients;

    return source.map((item, idx) => {
      const fallback = defaultNutrients[idx] || {
        name: "Nutrisi",
        actual: 0,
        target: 100,
        color: "#167653",
      };
      const actual = Number(
        item.actual ?? item.aktual_g ?? item.aktual ?? 0,
      );
      const target = Number(
        item.target ?? item.target_g ?? fallback.target ?? 100,
      );
      return {
        name: item.name ?? item.nama ?? fallback.name,
        actual,
        target,
        color: item.color ?? fallback.color,
        percent: hitungPersen(actual, target),
      };
    });
  }, [apiNutrients]);

  const handleSaveMeal = async (newMeal) => {
    const slotMap = {
      Pagi: "Sarapan",
      Siang: "Makan siang",
      Malam: "Makan malam",
      Camilan: "Camilan",
    };
    try {
      await fetch("http://localhost:8000/api/food-logs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id_user: numericUserId,
          id_catalog: null,
          tanggal: new Date().toLocaleDateString("en-CA"),
          slot_makan: slotMap[newMeal.time] || "Camilan",
          metode_input: "quick_add",
          nama_makanan: newMeal.name,
          jumlah_porsi: 1,
          basis_gram: 100,
          kalori_per_100g: Number(newMeal.calories),
          protein_per_100g: 0,
          karbo_per_100g: 0,
          lemak_per_100g: 0,
        }),
      });
      window.dispatchEvent(new Event("fitbite-dashboard-refresh"));
      await loadDashboardData();
    } catch {
      setMealList((previous) => [...previous, newMeal]);
    }
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#f8faf6] text-[#203d32]">
      <HealthAppSidebarSection />

      <main className="flex min-w-0 flex-1 flex-col overflow-y-auto bg-[#f8faf6]">
        <header className="sticky top-0 z-20 flex h-[66px] shrink-0 items-center justify-between border-b border-[#e1e7df] bg-white px-5 sm:px-8">
          <nav
            aria-label="Breadcrumb"
            className="flex items-center gap-2 text-xs"
          >
            <span className="text-[#728078]">Ruang sehat</span>
            <ChevronRight size={14} className="text-[#728078]" />
            <strong className="font-semibold text-[#203d32]">Hari ini</strong>
          </nav>
          <div className="flex items-center gap-3 sm:gap-[18px]">
            <span className="rounded-full bg-[#f0f3ec] px-3 py-1.5 text-[11px] font-semibold text-[#728078]">
              {isLoadingDashboard ? "Memuat data..." : "Data hari ini"}
            </span>
            <MemberHeaderActions />
          </div>
        </header>

        <div className="mx-auto flex w-full max-w-[1600px] flex-col gap-5 px-5 py-6 sm:gap-6 sm:px-8 sm:py-7">
          <section className="flex flex-col justify-between gap-4 xl:flex-row xl:items-center">
            <div>
              <h1 className="text-[32px] font-normal leading-[40px] tracking-[-0.3px] text-[#203d32]">
                Hari baik dimulai dari pilihan kecil.
              </h1>
              <p className="mt-1.5 text-xs leading-[19px] text-[#728078] sm:text-[13px]">
                Halo, {getAuthUserFirstName(authUser)}. Ini perjalanan sehatmu
                hari ini.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => navigate("/foto-ai")}
                className="inline-flex min-h-10 items-center justify-center gap-2 rounded-[10px] border border-[#e1e7df] bg-white px-4 py-2.5 text-xs font-semibold text-[#167653] transition hover:bg-[#f5f8f3]"
              >
                <Sparkles size={16} />
                Foto AI
              </button>
              <button
                type="button"
                onClick={() => setIsMealModalOpen(true)}
                className="inline-flex min-h-10 items-center justify-center gap-2 rounded-[10px] bg-[#167653] px-4 py-2.5 text-xs font-semibold text-white shadow-sm transition hover:bg-[#126244]"
              >
                <Plus size={17} />
                Catat makanan
              </button>
            </div>
          </section>

          {!isLoadingDashboard && isEmptyState && (
            <section
              role="status"
              className="flex flex-col items-start justify-between gap-3 rounded-[16px] border border-[#ebd8b7] bg-[#faefd9] px-5 py-4 text-[#945d1b] sm:flex-row sm:items-center"
            >
              <div>
                <p className="text-[13px] font-bold text-[#203d32]">
                  {emptyMessage || "Belum ada catatan hari ini. Start logging!"}
                </p>
                <p className="mt-0.5 text-xs text-[#7a5520]">
                  Mulai catat makanan, aktivitas fisik, atau minum air agar
                  ringkasan nutrisi harianmu terpantau.
                </p>
              </div>
              <button
                type="button"
                onClick={() => navigate("/jurnal-makanan")}
                className="shrink-0 rounded-[10px] bg-[#167653] px-4 py-2 text-xs font-semibold text-white transition hover:bg-[#126244]"
              >
                Start logging!
              </button>
            </section>
          )}

          <section className="flex flex-col gap-4 rounded-[16px] bg-[#eaf3e9] px-5 py-4 lg:flex-row lg:items-center lg:gap-5">
            <div className="flex shrink-0 items-center gap-3">
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-white/70 text-[#167653]">
                <CheckCircle2 size={21} />
              </div>
              <div>
                <p className="text-[13px] font-bold text-[#203d32]">
                  Body Check
                </p>
                <p className="mt-0.5 text-[11px] text-[#728078]">
                  Waktu catat: {savedTime}
                </p>
              </div>
            </div>
            <div className="hidden h-8 w-px bg-[#ccdccc] lg:block" />
            <div className="grid flex-1 grid-cols-2 gap-3 sm:grid-cols-3">
              <div>
                <p className="text-[10px] text-[#728078]">Berat</p>
                <p className="mt-1 text-xs font-semibold text-[#203d32]">
                  {Number(userWeight || 0).toLocaleString("id-ID", {
                    minimumFractionDigits: 1,
                    maximumFractionDigits: 1,
                  })}{" "}
                  kg
                </p>
              </div>
              <div>
                <p className="text-[10px] text-[#728078]">Tidur</p>
                <p className="mt-1 text-xs text-[#203d32]">{sleepInfo}</p>
              </div>
              <div>
                <p className="text-[10px] text-[#728078]">Energi</p>
                <p className="mt-1 text-xs text-[#203d32]">{energyInfo}</p>
              </div>
            </div>
            <span className="w-fit rounded-full bg-white/70 px-3 py-1.5 text-[10px] font-semibold text-[#167653]">
              Target dipersonalisasi
            </span>
          </section>

          <div className="grid grid-cols-1 items-stretch gap-5 2xl:grid-cols-[minmax(0,1.9fr)_minmax(300px,0.95fr)]">
            <Card className="flex flex-col gap-5">
              <SectionTitle
                title="Keseimbangan energi"
                subtitle="BMR, TDEE, dan sasaran kalori dari profil backend."
              />

              {activityQuotaNotice && (
                <div
                  role="status"
                  aria-live="polite"
                  className="flex items-start justify-between gap-3 rounded-[10px] bg-[#eaf3e9] px-3 py-2.5 text-xs text-[#167653]"
                >
                  <p>{activityQuotaNotice}</p>
                  <button
                    type="button"
                    aria-label="Tutup notifikasi perubahan kuota kalori"
                    onClick={() => {
                      setActivityQuotaNotice("");
                      try {
                        sessionStorage.removeItem(ACTIVITY_UPDATE_STORAGE_KEY);
                      } catch (error) {
                        console.error(
                          "Gagal menghapus ringkasan perubahan kuota kalori.",
                          error,
                        );
                      }
                    }}
                    className="shrink-0 rounded px-1 text-[#167653]/70 transition hover:bg-white/70 hover:text-[#167653]"
                  >
                    ×
                  </button>
                </div>
              )}

              {calorieTarget ? (
                <div
                  aria-label="Ringkasan kebutuhan kalori dari backend"
                  className="grid grid-cols-1 gap-2 sm:grid-cols-3"
                >
                  {[
                    ["BMR", calorieTarget.bmr_kcal_per_hari],
                    ["TDEE", calorieTarget.tdee_kcal_per_hari],
                    [
                      "Sasaran kalori",
                      calorieTarget.sasaran_kalori_kcal_per_hari,
                    ],
                  ].map(([label, value]) => (
                    <div
                      key={label}
                      className="rounded-[10px] bg-[#f0f3ec] px-3 py-2.5"
                    >
                      <p className="text-[10px] text-[#728078]">{label}</p>
                      <p className="mt-1 text-sm font-bold text-[#203d32]">
                        {Number(value).toLocaleString("id-ID")} kkal/hari
                      </p>
                    </div>
                  ))}
                </div>
              ) : (
                <div
                  role={calorieTargetError ? "alert" : "status"}
                  className={`flex flex-wrap items-center justify-between gap-3 rounded-[10px] px-3 py-2.5 text-xs ${
                    calorieTargetError
                      ? "bg-[#fcf0ed] text-[#9b493f]"
                      : "bg-[#f0f3ec] text-[#728078]"
                  }`}
                >
                  <span>
                    {calorieTargetLoading
                      ? "Memuat sasaran kalori dari backend..."
                      : calorieTargetError}
                  </span>
                  {calorieTargetError && (
                    <button
                      type="button"
                      onClick={() =>
                        setCalorieTargetRetry((attempt) => attempt + 1)
                      }
                      className="font-semibold underline underline-offset-2"
                    >
                      Coba lagi
                    </button>
                  )}
                </div>
              )}

              <div className="grid grid-cols-1 items-center gap-5 md:grid-cols-[190px_minmax(0,1fr)] lg:grid-cols-[210px_minmax(0,1fr)]">
                <div className="relative mx-auto flex h-[190px] w-[190px] items-center justify-center">
                  <svg viewBox="0 0 200 200" className="h-full w-full -rotate-90">
                    <circle
                      cx="100"
                      cy="100"
                      r="84"
                      fill="none"
                      stroke="#eaf3e9"
                      strokeWidth="12"
                    />
                    <circle
                      cx="100"
                      cy="100"
                      r="84"
                      fill="none"
                      stroke="#167653"
                      strokeWidth="12"
                      strokeLinecap="round"
                      strokeDasharray="528"
                      strokeDashoffset={gaugeDashOffset}
                      className="transition-all duration-300"
                    />
                  </svg>
                  <div className="absolute flex flex-col items-center">
                    <Flame size={20} className="mb-1 text-[#167653]" />
                    <strong className="text-[40px] font-semibold leading-[1.1] text-[#203d32]">
                      {remainingCalories?.toLocaleString("id-ID") ?? "—"}
                    </strong>
                    <span className="mt-1 text-xs text-[#728078]">
                      kkal tersisa
                    </span>
                  </div>
                </div>

                <div className="flex min-w-0 flex-col gap-4">
                  <div className="grid grid-cols-3 gap-3">
                    {[
                      {
                        label: "Masuk",
                        value: kaloriMasukAktif.toLocaleString("id-ID"),
                        icon: Utensils,
                      },
                      {
                        label: "Target",
                        value:
                          targetKaloriAktif !== null &&
                          targetKaloriAktif !== undefined
                            ? Number(targetKaloriAktif).toLocaleString("id-ID")
                            : "—",
                        icon: CircleUserRound,
                      },
                      {
                        label: "Terbakar",
                        value: kaloriTerbakarAktif.toLocaleString("id-ID"),
                        icon: Flame,
                      },
                    ].map((item) => {
                      const Icon = item.icon;
                      return (
                        <div key={item.label} className="min-w-0">
                          <Icon size={17} className="mb-2 text-[#167653]" />
                          <p className="text-[11px] text-[#728078]">
                            {item.label}
                          </p>
                          <p className="mt-1 text-xl font-bold leading-7 text-[#203d32] sm:text-[23px]">
                            {item.value}
                          </p>
                          <p className="text-[10px] text-[#728078]">kkal</p>
                        </div>
                      );
                    })}
                  </div>
                  <div className="rounded-[10px] bg-[#f0f3ec] p-3">
                    <p className="text-[11px] font-semibold text-[#203d32]">
                      Sisa = Target + Terbakar − Masuk
                    </p>
                    <p className="mt-1 text-[11px] text-[#728078]">
                      {remainingCalories !== null
                        ? `${Number(targetKaloriAktif).toLocaleString("id-ID")} + ${kaloriTerbakarAktif.toLocaleString("id-ID")} − ${kaloriMasukAktif.toLocaleString("id-ID")} = ${remainingCalories.toLocaleString("id-ID")} kkal`
                        : "Sisa kalori ditampilkan setelah data backend tersedia."}
                    </p>
                  </div>
                </div>
              </div>

              <div className="h-px w-full bg-[#e1e7df]" />
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3 sm:gap-5">
                {nutrientRows.map((nutrient) => (
                  <div key={nutrient.name} className="min-w-0">
                    <div className="mb-2 flex items-center justify-between gap-2">
                      <strong className="text-xs font-medium text-[#203d32]">
                        {nutrient.name}
                      </strong>
                      <span className="whitespace-nowrap text-[11px] text-[#728078]">
                        {formatGram(nutrient.actual)} /{" "}
                        {formatGram(nutrient.target)} g (
                        {Math.round(nutrient.percent)}%)
                      </span>
                    </div>
                    <div className="h-[7px] overflow-hidden rounded-full bg-[#f0f3ec]">
                      <div
                        className="h-full rounded-full transition-all duration-300"
                        style={{
                          width: `${Math.min(100, nutrient.percent)}%`,
                          backgroundColor: nutrient.color,
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </Card>

            <Card className="flex flex-col gap-4">
              <SectionTitle
                title="Seteguk lagi, yuk."
                subtitle="Air minum hari ini"
              />
              <div className="flex items-center gap-5">
                <div className="relative h-[125px] w-[78px] shrink-0 overflow-hidden rounded-b-[18px] rounded-t-[8px] border-2 border-[#c5dde3] bg-[#ecf5f7]">
                  <div
                    className="absolute bottom-0 left-0 w-full bg-[#a8ccd7] transition-all duration-300"
                    style={{ height: `${waterPercent}%` }}
                  />
                  <div
                    className="absolute left-0 w-full border-t border-white/50"
                    style={{ bottom: `${waterPercent}%` }}
                  />
                </div>
                <div className="min-w-0">
                  <p className="whitespace-nowrap text-[27px] font-bold leading-9 text-[#203d32]">
                    {water.toLocaleString("id-ID")}
                    <span className="ml-1 text-[12px] font-normal text-[#728078]">
                      ml
                    </span>
                  </p>
                  <p className="mt-1 text-[11px] text-[#728078]">
                    dari {waterTarget.toLocaleString("id-ID")} ml •{" "}
                    {Math.round(waterPercent)}%
                  </p>
                  <span className="mt-2 inline-flex rounded-full bg-[#ecf5f7] px-2.5 py-1 text-[10px] font-semibold text-[#4b8dab]">
                    Tersisa {remainingWater.toLocaleString("id-ID")} ml
                  </span>
                </div>
              </div>
              <div className="flex flex-col gap-1.5">
                <p className="text-[11px] leading-[17px] text-[#728078]">
                  Dasar {baseWater.toLocaleString("id-ID")} ml (35 ml ×{" "}
                  {userWeight || 0} kg)
                  {apiBonusAir > 0
                    ? ` + bonus ${apiBonusAir.toLocaleString("id-ID")} ml`
                    : ""}
                </p>
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="inline-flex w-fit items-center gap-1 rounded-full bg-[#edf7f0] px-2 py-0.5 text-[10px] font-medium text-[#167653]">
                    <Sparkles size={11} /> Target otomatis
                  </span>
                  {apiBonusAir > 0 && (
                    <span
                      data-testid="dashboard-hydration-bonus-badge"
                      className="inline-flex w-fit items-center gap-1 rounded-full bg-[#ecf5f7] px-2.5 py-0.5 text-[10px] font-semibold text-[#4b8dab]"
                    >
                      +{apiBonusAir.toLocaleString("id-ID")} ml (Bonus Olahraga)
                    </span>
                  )}
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => handleAddWater(250)}
                  className="min-h-10 rounded-[9px] border border-[#e1e7df] bg-white px-3 text-xs font-semibold text-[#167653] transition hover:bg-[#f5f8f3]"
                >
                  +250 ml
                </button>
                <button
                  type="button"
                  onClick={() => handleAddWater(500)}
                  className="min-h-10 rounded-[9px] bg-[#167653] px-3 text-xs font-semibold text-white transition hover:bg-[#126244]"
                >
                  +500 ml
                </button>
              </div>
              <div className="h-px w-full bg-[#e1e7df]" />
              <div className="flex items-center gap-3">
                <div className="flex h-[38px] w-[38px] shrink-0 items-center justify-center rounded-xl bg-[#eaf3e9] text-[#167653]">
                  <Bell size={18} />
                </div>
                <div>
                  <p className="text-[13px] font-semibold text-[#203d32]">
                    Pengingat berikutnya
                  </p>
                  <p className="mt-0.5 text-[11px] text-[#728078]">
                    {water === 0
                      ? "0 ml tercatat • Mulai catat asupan airmu"
                      : "Minum air, beri jeda sejenak"}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => navigate("/aktivitas-hidrasi")}
                className="text-left text-[11px] font-medium text-[#167653] hover:underline"
              >
                Atur jumlah & lihat riwayat →
              </button>
            </Card>
          </div>

          <div className="grid grid-cols-1 items-stretch gap-5 2xl:grid-cols-[minmax(0,1.9fr)_minmax(300px,0.95fr)]">
            <Card className="flex flex-col gap-4">
              <SectionTitle
                title="Yang sudah kamu nikmati"
                subtitle={`${displayedMeals.length} waktu makan • ${kaloriMasukAktif.toLocaleString("id-ID")} kkal`}
                action={
                  <SmallAction onClick={() => navigate("/jurnal-makanan")}>
                    Buka jurnal →
                  </SmallAction>
                }
              />
              {displayedMeals.length === 0 ? (
                <div className="flex flex-col items-start justify-between gap-3 rounded-2xl border border-dashed border-[#d7e0d5] bg-[#fafcf9] p-5 sm:flex-row sm:items-center">
                  <div>
                    <p className="text-[13px] font-semibold text-[#203d32]">
                      Belum ada makanan tercatat hari ini (0 kkal)
                    </p>
                    <p className="mt-0.5 text-[11px] text-[#728078]">
                      Catat sarapan, makan siang, camilan, atau makan malam
                      untuk mulai memantau asupanmu.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setIsMealModalOpen(true)}
                    className="shrink-0 rounded-[9px] bg-[#167653] px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-[#126244]"
                  >
                    + Catat makanan
                  </button>
                </div>
              ) : (
                <div className="flex flex-col">
                  {displayedMeals.map((meal, index) => (
                    <div
                      key={`${meal.name}-${index}`}
                      className={`flex items-center gap-3 py-2.5 ${
                        index !== displayedMeals.length - 1
                          ? "border-b border-[#edf0eb]"
                          : ""
                      }`}
                    >
                      <FoodIcon kind={meal.icon} />
                      <div className="min-w-0 flex-1">
                        <p className="text-[13px] font-semibold text-[#203d32]">
                          {meal.name}
                        </p>
                        <p className="mt-0.5 truncate text-[11px] text-[#728078]">
                          {meal.detail}
                        </p>
                      </div>
                      <strong className="whitespace-nowrap text-xs font-bold text-[#203d32]">
                        {Number(meal.calories).toLocaleString("id-ID")} kkal
                      </strong>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card className="flex flex-col gap-4">
              <SectionTitle
                title="Gerak yang berarti"
                subtitle={`${totalDurasiAktif} menit • ${kaloriTerbakarAktif.toLocaleString("id-ID")} kkal terbakar`}
                action={
                  <SmallAction onClick={() => navigate("/aktivitas-hidrasi")}>
                    Lihat aktivitas →
                  </SmallAction>
                }
              />
              {activityList.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-[#d7e0d5] bg-[#fafcf9] p-4">
                  <p className="text-[13px] font-semibold text-[#203d32]">
                    Belum ada aktivitas fisik (0 menit • 0 kkal)
                  </p>
                  <p className="mt-0.5 text-[11px] text-[#728078]">
                    Tambahkan aktivitas di halaman Aktivitas & Hidrasi jika
                    ingin mencatat gerak tubuh hari ini.
                  </p>
                </div>
              ) : (
                <div className="flex flex-col">
                  {activityList.map((item, index) => {
                    const Icon =
                      typeof item.icon === "function"
                        ? item.icon
                        : item.icon === "bike"
                          ? Bike
                          : Activity;
                    return (
                      <div
                        key={`${item.name}-${index}`}
                        className={`flex items-center gap-3 py-2.5 ${
                          index !== activityList.length - 1
                            ? "border-b border-[#edf0eb]"
                            : ""
                        }`}
                      >
                        <div className="flex h-[38px] w-[38px] shrink-0 items-center justify-center rounded-xl bg-[#eaf3e9] text-[#167653]">
                          <Icon size={19} />
                        </div>
                        <div className="min-w-0 flex-1">
                          <p className="text-[13px] font-semibold text-[#203d32]">
                            {item.name}
                          </p>
                          <p className="mt-0.5 text-[11px] text-[#728078]">
                            {item.detail}
                          </p>
                        </div>
                        <strong className="whitespace-nowrap text-xs font-bold text-[#203d32]">
                          {Number(item.calories || 0)} kkal
                        </strong>
                      </div>
                    );
                  })}
                </div>
              )}
              <div className="rounded-[10px] bg-[#fbf2e2] p-3.5 text-[#a86c24]">
                <p className="text-xs font-semibold">Evaluasi malam • 20.00</p>
                <p className="mt-1 text-[11px] leading-[17px]">
                  Lengkapi catatanmu sebelum melihat rangkuman hari ini.
                </p>
              </div>
            </Card>
          </div>

          {/* Today's suggested workout */}
          <Card className="flex flex-col gap-4 bg-[#eaf3e9]">
            <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
              <div className="flex items-start gap-3">
                <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-white text-[#167653]">
                  <Footprints size={22} />
                </div>
                <div>
                  <h2 className="text-[17px] font-bold leading-6 text-[#203d32]">
                    Saran Latihan Hari Ini
                  </h2>
                  <p className="mt-0.5 text-xs leading-[18px] text-[#728078]">
                    Disesuaikan dengan skor energi {energyScore}/5 hari ini.
                  </p>
                </div>
              </div>
              <span className="w-fit rounded-full bg-white/80 px-3 py-1 text-[10px] font-semibold text-[#167653]">
                {!hasTodayBodyCheck
                  ? "Menunggu Morning Check-in"
                  : activityRecommendation
                  ? `Kategori ${activityRecommendation.kategori_disarankan}`
                  : "Opsional, sesuaikan kondisi tubuh"}
              </span>
            </div>

            {!hasTodayBodyCheck ? (
              <div
                role="status"
                className="flex flex-col justify-between gap-3 rounded-xl bg-white p-4 text-xs text-[#728078] sm:flex-row sm:items-center"
              >
                <span>
                  Isi Morning Check-in terlebih dahulu untuk mendapatkan saran
                  latihan yang sesuai kondisi tubuh.
                </span>
                <button
                  type="button"
                  onClick={() => navigate("/bodycheckpagi")}
                  className="shrink-0 font-semibold text-[#167653] underline underline-offset-2"
                >
                  Isi Morning Check-in
                </button>
              </div>
            ) : activityRecommendationLoading ? (
              <p
                role="status"
                className="rounded-xl bg-white p-4 text-xs text-[#728078]"
              >
                Memuat saran latihan dari katalog aktivitas...
              </p>
            ) : activityRecommendationError ? (
              <div
                role="alert"
                className="flex flex-col justify-between gap-3 rounded-xl border border-[#f1d0c8] bg-white p-4 text-xs text-[#9b493f] sm:flex-row sm:items-center"
              >
                <span>{activityRecommendationError}</span>
                <button
                  type="button"
                  onClick={() =>
                    setActivityRecommendationRetry((attempt) => attempt + 1)
                  }
                  className="font-semibold underline underline-offset-2"
                >
                  Coba lagi
                </button>
              </div>
            ) : activityRecommendation ? (
              <div className="flex flex-col justify-between gap-4 rounded-xl border border-[#d8e5d7] bg-white p-4 sm:flex-row sm:items-center">
                <div className="min-w-0">
                  <h3 className="text-sm font-bold text-[#203d32]">
                    {activityRecommendation.nama_aktivitas}
                  </h3>
                  <p className="mt-1 text-[11px] leading-[17px] text-[#728078]">
                    {activityRecommendation.deskripsi}
                  </p>
                  <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-[#728078]">
                    <span className="inline-flex items-center gap-1.5">
                      <Clock size={14} className="text-[#167653]" />
                      20 menit
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <Flame size={14} className="text-[#167653]" />
                      ±
                      {Math.round(
                        (activityRecommendation.nilai_met *
                          3.5 *
                          (Number(userWeight) || 64) *
                          20) /
                          200,
                      )}{" "}
                      kkal
                    </span>
                    <span>{activityRecommendation.nilai_met} MET</span>
                  </div>
                </div>
                <div className="flex shrink-0 flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={openSuggestedActivity}
                    className="inline-flex min-h-10 items-center justify-center gap-2 rounded-[10px] bg-[#167653] px-4 py-2 text-xs font-semibold text-white transition hover:bg-[#126244]"
                  >
                    <Play size={15} />
                    Lakukan
                  </button>
                  <button
                    type="button"
                    onClick={openSuggestedActivity}
                    className="inline-flex min-h-10 items-center justify-center gap-2 rounded-[10px] border border-[#e1e7df] bg-white px-4 py-2 text-xs font-semibold text-[#167653] transition hover:bg-[#f5f8f3]"
                  >
                    <Plus size={15} />
                    Catat
                  </button>
                </div>
              </div>
            ) : null}
          </Card>

          {/* Recommendations */}
          <section className="flex flex-col gap-4">
            <div className="flex items-start justify-between gap-3">
              <h2 className="text-[17px] font-bold leading-6 text-[#203d32]">
                Pilihan baik berikutnya
              </h2>
              <p className="text-right text-[10px] text-[#728078]">
                Porsi & nutrisi adalah estimasi
              </p>
            </div>
            <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_270px]">
              {recommendations.map((dish) => (
                <article
                  key={dish.title}
                  className="flex min-w-0 items-center gap-3 overflow-hidden rounded-2xl border border-[#e1e7df] bg-white p-3"
                >
                  <img
                    src={dish.image}
                    alt={dish.title}
                    className="h-[100px] w-[105px] shrink-0 rounded-xl object-cover"
                  />
                  <div className="min-w-0">
                    <h3 className="text-[13px] font-semibold leading-5 text-[#203d32]">
                      {dish.title}
                    </h3>
                    <p className="mt-1 text-[10px] leading-4 text-[#728078]">
                      {dish.detail}
                    </p>
                    <button
                      type="button"
                      onClick={() => setIsMealModalOpen(true)}
                      className="mt-2 text-left text-[11px] font-semibold text-[#167653] hover:underline"
                    >
                      Lihat & catat →
                    </button>
                  </div>
                </article>
              ))}
              <article className="flex min-h-[125px] flex-col items-start justify-center gap-2 rounded-2xl bg-[#dcebb2] p-5">
                <Footprints size={23} className="text-[#167653]" />
                <h3 className="text-[13px] font-bold text-[#203d32]">
                  Tutup hari dengan santai
                </h3>
                <p className="text-[11px] leading-[17px] text-[#405b4b]">
                  Jalan ringan 15 menit, bila tubuh masih nyaman. Tidak perlu
                  mengejar angka.
                </p>
              </article>
            </div>
          </section>

          <footer className="flex flex-col justify-between gap-2 border-t border-[#e1e7df] pt-4 text-[10px] text-[#728078] sm:flex-row">
            <p>
              FitBite mendukung kebiasaan sehat, bukan pengganti dokter atau
              ahli gizi.
            </p>
            <span>FitBite © 2026</span>
          </footer>
        </div>
      </main>

      <MealLogModal
        isOpen={isMealModalOpen}
        onClose={() => setIsMealModalOpen(false)}
        onSave={handleSaveMeal}
      />
    </div>
  );
};

export default DashboardHariIni;
