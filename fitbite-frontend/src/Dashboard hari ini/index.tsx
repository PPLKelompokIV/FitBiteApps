// @ts-nocheck
import { useMemo, useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  Bell,
  Bike,
  CalendarDays,
  CheckCircle2,
  ChevronRight,
  Clock,
  CircleUserRound,
  Droplets,
  Flame,
  Footprints,
  Play,
  Plus,
  Sparkles,
  Utensils,
  Wallet,
  Waves,
  Moon,
  Leaf,
  Salad,
  Sun,
  Heart,
} from "lucide-react";

import { HealthAppSidebarSection } from "../FotoAi/HealthAppSidebarSection";
import { MealLogModal } from "./MealLogModal";
import { loadCalorieTarget } from "../calorieTargets";
import {
  getAuthUser,
  getAuthUserFirstName,
  getAuthUserInitials,
  getAuthUserName,
} from "../utils/auth";
import {
  getCurrentBodyWeight,
  getCurrentWaterTarget,
} from "../utils/healthProfile";

const initialMeals = [
  {
    name: "Sarapan",
    detail: "07.30 • Oat, pisang, yoghurt",
    calories: 350,
    icon: "breakfast",
  },
  {
    name: "Makan siang",
    detail: "12.30 • Nasi merah, ayam, tempe, sayur",
    calories: 600,
    icon: "lunch",
  },
  {
    name: "Camilan",
    detail: "15.00 • Pepaya & yoghurt",
    calories: 150,
    icon: "snack",
  },
  {
    name: "Makan malam",
    detail: "18.00 • Sup sayur & tahu",
    calories: 250,
    icon: "dinner",
  },
];

const activities = [
  {
    name: "Bersepeda intens",
    detail: "16.00 • 30 menit · 6,0 MET",
    calories: 202,
    icon: Bike,
  },
  {
    name: "Yoga",
    detail: "17.00 • 20 menit · 2,5 MET",
    calories: 56,
    icon: Activity,
  },
];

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

const nutrients = [
  { name: "Protein", value: "90 / 100 g", percent: 90, color: "#167653" },
  { name: "Karbohidrat", value: "150 / 190 g", percent: 79, color: "#8eab58" },
  { name: "Lemak", value: "43 / 60 g", percent: 72, color: "#cbab6d" },
];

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
  const [isMealModalOpen, setIsMealModalOpen] = useState(false);
  const [mealList, setMealList] = useState([]);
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
  const [activityRecommendation, setActivityRecommendation] = useState(null);
  const [activityRecommendationError, setActivityRecommendationError] = useState("");
  const [activityRecommendationLoading, setActivityRecommendationLoading] = useState(true);
  const [activityRecommendationRetry, setActivityRecommendationRetry] = useState(0);

  // Sinkronisasi Target Cairan & Berat Badan Terkini (FIT-48)
  const [baseWater, setBaseWater] = useState(() => getCurrentWaterTarget() || 0);
  const [userWeight, setUserWeight] = useState(
    () => getCurrentBodyWeight()?.toString() || "",
  );
  const [sleepInfo, setSleepInfo] = useState(() => {
    const dur = localStorage.getItem("fitbite_sleep_duration") || "7,5";
    const qual = localStorage.getItem("fitbite_sleep_quality") || "nyenyak";
    return `${dur} jam • ${qual.toLowerCase()}`;
  });
  const [energyInfo, setEnergyInfo] = useState(() => {
    const lvl = localStorage.getItem("fitbite_energy_level") || "4";
    const labels = { "1": "sangat lelah", "2": "lelah", "3": "cukup", "4": "berenergi", "5": "sangat segar" };
    return `${lvl}/5 • ${labels[lvl] || "berenergi"}`;
  });
  const [savedTime, setSavedTime] = useState(() => localStorage.getItem("fitbite_bodycheck_time") || "06.48");

  // Sinkronisasi Asupan Air Minum dari Riwayat Minum Lokal / API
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
      // fallback
    }
    return 1750;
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
    setActivityRecommendationLoading(true);
    setActivityRecommendationError("");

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
  }, [energyScore, activityRecommendationRetry]);

  const waterTarget = baseWater + 400; // Target dasar + 400 ml bonus olahraga
  const waterPercent = Math.min(100, (water / waterTarget) * 100);
  const remainingWater = Math.max(0, waterTarget - water);

  // Ambil data terbaru dari backend atau localStorage saat mount
  useEffect(() => {
    const savedTarget = localStorage.getItem("fitbite_target_cairan_ml");
    const savedWeight = localStorage.getItem("fitbite_berat_badan_kg");
    const savedDur = localStorage.getItem("fitbite_sleep_duration");
    const savedQual = localStorage.getItem("fitbite_sleep_quality");
    const savedLvl = localStorage.getItem("fitbite_energy_level");
    const savedT = localStorage.getItem("fitbite_bodycheck_time");

    if (savedTarget) setBaseWater(Number(savedTarget));
    if (savedWeight) setUserWeight(savedWeight);
    if (savedT) setSavedTime(savedT);
    if (savedDur || savedQual) {
      setSleepInfo(`${savedDur || "7,5"} jam • ${(savedQual || "nyenyak").toLowerCase()}`);
    }
    if (savedLvl) {
      const labels = { "1": "sangat lelah", "2": "lelah", "3": "cukup", "4": "berenergi", "5": "sangat segar" };
      setEnergyInfo(`${savedLvl}/5 • ${labels[savedLvl] || "berenergi"}`);
      const savedScore = Number(savedLvl);
      if (Number.isInteger(savedScore) && savedScore >= 1 && savedScore <= 5) {
        setEnergyScore(savedScore);
      }
    }

    // Sinkronisasi riwayat minum dari backend API
    fetch("http://localhost:8000/api/water-logs/1")
      .then((res) => (res.ok ? res.json() : null))
      .then((json) => {
        if (json && typeof json.total_ml === "number" && json.count > 0) {
          setWater(json.total_ml);
        }
      })
      .catch(() => {
        // Backend offline: tetap gunakan data lokal
      });
  }, []);

  const openSuggestedActivity = (targetId) => {
    if (!activityRecommendation) return;

    const params = new URLSearchParams({
      aktivitas: activityRecommendation.nama_aktivitas,
      durasi: "20",
      met: String(activityRecommendation.nilai_met),
    });
    navigate(`/aktivitas-hidrasi?${params.toString()}#${targetId}`);
  };

  // Menambah asupan air dan menyinkronkannya ke backend & localStorage
  const handleAddWater = async (amount) => {
    const newTotal = Math.min(waterTarget, water + amount);
    setWater(newTotal);

    const now = new Date();
    const timeStr = `${String(now.getHours()).padStart(2, "0")}.${String(now.getMinutes()).padStart(2, "0")} WIB`;

    try {
      const saved = localStorage.getItem("fitbite_water_drinks");
      const list = saved ? JSON.parse(saved) : [];
      list.push({ id: Date.now(), time: timeStr, amount: amount, note: "Air Putih (Dashboard)" });
      localStorage.setItem("fitbite_water_drinks", JSON.stringify(list));
    } catch {
      // ignore
    }

    try {
      await fetch("http://localhost:8000/api/water-logs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id_user: 1,
          waktu: timeStr,
          jumlah_ml: amount,
          catatan: "Air Putih (Dashboard)",
        }),
      });
    } catch {
      // Backend offline fallback
    }
  };

  const displayedMeals = useMemo(
    () => [
      ...initialMeals,
      ...mealList.map((meal) => ({
        name: meal.name,
        detail: `${meal.time} • Dicatat hari ini`,
        calories: Number(meal.calories),
        icon: "snack",
      })),
    ],
    [mealList],
  );

  const caloriesConsumed = displayedMeals.reduce(
    (total, meal) => total + meal.calories,
    0,
  );
  const caloriesBurned = activities.reduce(
    (total, activity) => total + activity.calories,
    0,
  );
  const remainingCalories = calorieTarget
    ? Math.max(
        0,
        calorieTarget.sasaran_kalori_kcal_per_hari +
          caloriesBurned -
          caloriesConsumed,
      )
    : null;
  const handleSaveMeal = (newMeal) => {
    setMealList((previous) => [...previous, newMeal]);
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#f8faf6] text-[#203d32]">
      <HealthAppSidebarSection />

      <main className="flex min-w-0 flex-1 flex-col overflow-y-auto bg-[#f8faf6]">
        {/* Header */}
        <header className="sticky top-0 z-20 flex h-[66px] shrink-0 items-center justify-between border-b border-[#e1e7df] bg-white px-5 sm:px-8">
          <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-xs">
            <span className="text-[#728078]">Ruang sehat</span>
            <ChevronRight size={14} className="text-[#728078]" />
            <strong className="font-semibold text-[#203d32]">Hari ini</strong>
          </nav>
          <div className="flex items-center gap-3 sm:gap-[18px]">
            <span className="rounded-full bg-[#f0f3ec] px-3 py-1.5 text-[11px] font-semibold text-[#728078]">
              Data contoh
            </span>
            <button
              type="button"
              aria-label="Notifikasi"
              className="relative hidden text-[#728078] sm:block"
            >
              <Bell size={19} />
              <span className="absolute -right-0.5 top-0 h-1.5 w-1.5 rounded-full bg-[#167653]" />
            </button>
            <div
              aria-label={`Profil ${getAuthUserName(authUser)}`}
              className="flex h-[34px] w-[34px] items-center justify-center rounded-full bg-[#dcebb2] text-[11px] font-bold text-[#203d32]"
            >
              {getAuthUserInitials(authUser)}
            </div>
          </div>
        </header>

        <div className="mx-auto flex w-full max-w-[1600px] flex-col gap-5 px-5 py-6 sm:gap-6 sm:px-8 sm:py-7">
          {/* Greeting and main actions */}
          <section className="flex flex-col justify-between gap-4 xl:flex-row xl:items-center">
            <div>
              <h1 className="text-[32px] font-normal leading-[40px] tracking-[-0.3px] text-[#203d32]">
                Hari baik dimulai dari pilihan kecil.
              </h1>
              <p className="mt-1.5 text-xs leading-[19px] text-[#728078] sm:text-[13px]">
                Halo, {getAuthUserFirstName(authUser)}. Ini perjalanan sehatmu pada Senin, 19 Oktober 2026 • 18.30 WIB.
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
                clasSsName="inline-flex min-h-10 items-center justify-center gap-2 rounded-[10px] bg-[#167653] px-4 py-2.5 text-xs font-semibold text-white shadow-sm transition hover:bg-[#126244]"
              >
                <Plus size={17} />
                Catat makanan
              </button>
            </div>
          </section>

          {/* Body check summary strip */}
          <section className="flex flex-col gap-4 rounded-[16px] bg-[#eaf3e9] px-5 py-4 lg:flex-row lg:items-center lg:gap-5">
            <div className="flex shrink-0 items-center gap-3">
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-white/70 text-[#167653]">
                <CheckCircle2 size={21} />
              </div>
              <div>
                <p className="text-[13px] font-bold text-[#203d32]">
                  Body Check selesai
                </p>
                <p className="mt-0.5 text-[11px] text-[#728078]">
                  Tersimpan pukul {savedTime}
                </p>
              </div>
            </div>
            <div className="hidden h-8 w-px bg-[#ccdccc] lg:block" />
            <div className="grid flex-1 grid-cols-2 gap-3 sm:grid-cols-3">
              <div>
                <p className="text-[10px] text-[#728078]">Berat</p>
                <p className="mt-1 text-xs font-semibold text-[#203d32]">
                  {Number(userWeight).toLocaleString("id-ID", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} kg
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

          {/* Energy and hydration */}
          <div className="grid grid-cols-1 items-stretch gap-5 2xl:grid-cols-[minmax(0,1.9fr)_minmax(300px,0.95fr)]">
            <Card className="flex flex-col gap-5">
              <SectionTitle
                title="Keseimbangan energi"
                subtitle="BMR, TDEE, dan sasaran kalori dari profil backend."
              />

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
                      onClick={() => setCalorieTargetRetry((attempt) => attempt + 1)}
                      className="font-semibold underline underline-offset-2"
                    >
                      Coba lagi
                    </button>
                  )}
                </div>
              )}

              <div className="grid grid-cols-1 items-center gap-5 md:grid-cols-[190px_minmax(0,1fr)] lg:grid-cols-[210px_minmax(0,1fr)]">
                {/* Circular energy graphic */}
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
                      strokeDashoffset="150"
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
                        value: caloriesConsumed.toLocaleString("id-ID"),
                        icon: Utensils,
                      },
                      {
                        label: "Target",
                        value: calorieTarget
                          ? calorieTarget.sasaran_kalori_kcal_per_hari.toLocaleString("id-ID")
                          : "—",
                        icon: CircleUserRound,
                      },
                      {
                        label: "Terbakar",
                        value: caloriesBurned.toLocaleString("id-ID"),
                        icon: Flame,
                      },
                    ].map((item) => {
                      const Icon = item.icon;
                      return (
                        <div key={item.label} className="min-w-0">
                          <Icon size={17} className="mb-2 text-[#167653]" />
                          <p className="text-[11px] text-[#728078]">{item.label}</p>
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
                      {calorieTarget
                        ? `${calorieTarget.sasaran_kalori_kcal_per_hari.toLocaleString("id-ID")} + ${caloriesBurned.toLocaleString("id-ID")} − ${caloriesConsumed.toLocaleString("id-ID")} = ${remainingCalories?.toLocaleString("id-ID")} kkal`
                        : "Sisa kalori ditampilkan setelah data backend tersedia."}
                    </p>
                  </div>
                </div>
              </div>

              <div className="h-px w-full bg-[#e1e7df]" />
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3 sm:gap-5">
                {nutrients.map((nutrient) => (
                  <div key={nutrient.name} className="min-w-0">
                    <div className="mb-2 flex items-center justify-between gap-2">
                      <strong className="text-xs font-medium text-[#203d32]">
                        {nutrient.name}
                      </strong>
                      <span className="whitespace-nowrap text-[11px] text-[#728078]">
                        {nutrient.value}
                      </span>
                    </div>
                    <div className="h-[7px] overflow-hidden rounded-full bg-[#f0f3ec]">
                      <div
                        className="h-full rounded-full"
                        style={{
                          width: `${nutrient.percent}%`,
                          backgroundColor: nutrient.color,
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </Card>

            {/* Water card */}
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
                    dari {waterTarget.toLocaleString("id-ID")} ml • {Math.round(waterPercent)}%
                  </p>
                  <span className="mt-2 inline-flex rounded-full bg-[#ecf5f7] px-2.5 py-1 text-[10px] font-semibold text-[#4b8dab]">
                    Tersisa {remainingWater.toLocaleString("id-ID")} ml
                  </span>
                </div>
              </div>
              <div className="flex flex-col gap-1">
                <p className="text-[11px] leading-[17px] text-[#728078]">
                  Dasar {baseWater.toLocaleString("id-ID")} ml (35 ml × {userWeight} kg) + bonus 400 ml
                </p>
                <span className="inline-flex w-fit items-center gap-1 rounded-full bg-[#edf7f0] px-2 py-0.5 text-[10px] font-medium text-[#167653]">
                  <Sparkles size={11} /> Target otomatis
                </span>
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
                    19.00 • Minum air, beri jeda sejenak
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

          {/* Meals and activities */}
          <div className="grid grid-cols-1 items-stretch gap-5 2xl:grid-cols-[minmax(0,1.9fr)_minmax(300px,0.95fr)]">
            <Card className="flex flex-col gap-4">
              <SectionTitle
                title="Yang sudah kamu nikmati"
                subtitle={`${displayedMeals.length} waktu makan • semua nilai merupakan estimasi`}
                action={
                  <SmallAction onClick={() => navigate("/jurnal-makanan")}>
                    Buka jurnal →
                  </SmallAction>
                }
              />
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
            </Card>

            <Card className="flex flex-col gap-4">
              <SectionTitle
                title="Gerak yang berarti"
                subtitle="50 menit • 258 kkal terbakar"
                action={
                  <SmallAction onClick={() => navigate("/aktivitas-hidrasi")}>
                    Lihat aktivitas →
                  </SmallAction>
                }
              />
              <div className="flex flex-col">
                {activities.map((item, index) => {
                  const Icon = item.icon;
                  return (
                    <div
                      key={item.name}
                      className={`flex items-center gap-3 py-2.5 ${
                        index === 0 ? "border-b border-[#edf0eb]" : ""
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
                        {item.calories} kkal
                      </strong>
                    </div>
                  );
                })}
              </div>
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
                {activityRecommendation
                  ? `Kategori ${activityRecommendation.kategori_disarankan}`
                  : "Opsional, sesuaikan kondisi tubuh"}
              </span>
            </div>

            {activityRecommendationLoading ? (
              <p role="status" className="rounded-xl bg-white p-4 text-xs text-[#728078]">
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
                    onClick={() => openSuggestedActivity("saran-latihan")}
                    className="inline-flex min-h-10 items-center justify-center gap-2 rounded-[10px] bg-[#167653] px-4 py-2 text-xs font-semibold text-white transition hover:bg-[#126244]"
                  >
                    <Play size={15} />
                    Lakukan
                  </button>
                  <button
                    type="button"
                    onClick={() => openSuggestedActivity("catat-aktivitas")}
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
                  Jalan ringan 15 menit, bila tubuh masih nyaman. Tidak perlu mengejar angka.
                </p>
              </article>
            </div>
          </section>

          {/* Footer */}
          <footer className="flex flex-col justify-between gap-2 border-t border-[#e1e7df] pt-4 text-[10px] text-[#728078] sm:flex-row">
            <p>
              FitBite mendukung kebiasaan sehat, bukan pengganti dokter atau ahli gizi.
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
