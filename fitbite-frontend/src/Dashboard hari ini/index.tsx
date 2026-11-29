// @ts-nocheck
import { useMemo, useState, useEffect, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  Bell,
  Bike,
  ChevronRight,
  CircleUserRound,
  Flame,
  Footprints,
  Plus,
  Sparkles,
  Utensils,
  Moon,
  Salad,
  Sun,
  CheckCircle2,
} from "lucide-react";

import { HealthAppSidebarSection } from "../FotoAi/HealthAppSidebarSection";
import { MealLogModal } from "./MealLogModal";
import {
  calculateCalorieTargets,
  sampleCalorieProfile,
} from "../calorieTargets";

const defaultActivities = [];
const defaultMeals = [];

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

const calorieTargets = calculateCalorieTargets(sampleCalorieProfile);

// Rumus perhitungan sesuai arahan Faiz
const hitungSisaKalori = (target: number, terbakar: number, masuk: number) =>
  target + terbakar - masuk;

const hitungSisaAir = (targetAir: number, airMasuk: number) =>
  Math.max(0, targetAir - airMasuk);

const hitungPersen = (aktual: number, target: number) =>
  target > 0 ? (aktual / target) * 100 : 0;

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
  const [isMealModalOpen, setIsMealModalOpen] = useState(false);
  const [mealList, setMealList] = useState(defaultMeals);
  const [activityList, setActivityList] = useState(defaultActivities);
  const [isLoadingDashboard, setIsLoadingDashboard] = useState(true);

  const [baseWater, setBaseWater] = useState(
    () => Number(localStorage.getItem("fitbite_target_cairan_ml")) || 2240,
  );
  const [userWeight, setUserWeight] = useState(
    () => localStorage.getItem("fitbite_berat_badan_kg") || "64",
  );
  const [sleepInfo, setSleepInfo] = useState(() => {
    const dur = localStorage.getItem("fitbite_sleep_duration") || "0";
    const qual = localStorage.getItem("fitbite_sleep_quality") || "belum dicatat";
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

  const [apiTargetKalori, setApiTargetKalori] = useState<number | null>(null);
  const [apiKaloriMasuk, setApiKaloriMasuk] = useState<number>(0);
  const [apiKaloriTerbakar, setApiKaloriTerbakar] = useState<number>(0);
  const [apiDurasiMenit, setApiDurasiMenit] = useState<number>(0);
  const [apiTargetAir, setApiTargetAir] = useState<number | null>(null);
  const [apiNutrients, setApiNutrients] = useState(null);

  const waterTarget = apiTargetAir ?? baseWater;
  const waterPercent = Math.min(100, hitungPersen(water, waterTarget));
  const remainingWater = hitungSisaAir(waterTarget, water);

  const loadDashboardData = useCallback(async () => {
    setIsLoadingDashboard(true);
    try {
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
      }

      const res = await fetch("http://localhost:8000/api/dashboard/today?id_user=1");
      if (res.ok) {
        const data = await res.json();
        if (data?.energi) {
          setApiTargetKalori(Number(data.energi.target_kalori ?? calorieTargets.calorieTarget));
          setApiKaloriMasuk(Number(data.energi.kalori_masuk ?? 0));
          setApiKaloriTerbakar(Number(data.energi.kalori_terbakar ?? 0));
          setApiDurasiMenit(Number(data.energi.durasi_menit ?? 0));
        }
        if (data?.hidrasi) {
          setWater(Number(data.hidrasi.air_masuk_ml ?? 0));
          setApiTargetAir(Number(data.hidrasi.target_air_ml ?? baseWater));
        }
        if (data?.makronutrien) {
          setApiNutrients(data.makronutrien);
        }
        if (Array.isArray(data?.meals)) {
          setMealList(data.meals);
        }
        if (Array.isArray(data?.activities)) {
          setActivityList(data.activities);
        }
      }
    } catch {
      // Backend offline atau belum ada data: pertahankan state bernilai 0 / lokal
    } finally {
      setIsLoadingDashboard(false);
    }
  }, [baseWater]);

  useEffect(() => {
    loadDashboardData();
  }, [loadDashboardData]);

  const handleAddWater = async (amount) => {
    const newTotal = Math.min(waterTarget, water + amount);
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
    () =>
      mealList.map((meal) => ({
        name: meal.name,
        detail: meal.detail || `${meal.time || "Hari ini"} • Dicatat hari ini`,
        calories: Number(meal.calories || 0),
        icon: meal.icon || "snack",
      })),
    [mealList],
  );

  const mealCaloriesSum = displayedMeals.reduce(
    (total, meal) => total + meal.calories,
    0,
  );
  const activityCaloriesSum = activityList.reduce(
    (total, activity) => total + Number(activity.calories || 0),
    0,
  );

  const targetKaloriAktif = apiTargetKalori ?? calorieTargets.calorieTarget;
  const kaloriMasukAktif = mealCaloriesSum > 0 ? mealCaloriesSum : apiKaloriMasuk;
  const kaloriTerbakarAktif =
    activityCaloriesSum > 0 ? activityCaloriesSum : apiKaloriTerbakar;
  const totalDurasiAktif =
    activityList.length > 0
      ? activityList.reduce((sum, item) => sum + Number(item.duration || 0), 0)
      : apiDurasiMenit;

  const remainingCalories = hitungSisaKalori(
    targetKaloriAktif,
    kaloriTerbakarAktif,
    kaloriMasukAktif,
  );

  const nutrientRows = useMemo(() => {
    if (!apiNutrients) {
      return defaultNutrients.map((n) => ({
        ...n,
        percent: hitungPersen(n.actual, n.target),
      }));
    }
    return [
      {
        name: "Protein",
        actual: Number(apiNutrients.protein?.aktual_g ?? 0),
        target: Number(apiNutrients.protein?.target_g ?? 100),
        percent:
          apiNutrients.protein?.persentase ??
          hitungPersen(
            Number(apiNutrients.protein?.aktual_g ?? 0),
            Number(apiNutrients.protein?.target_g ?? 100),
          ),
        color: "#167653",
      },
      {
        name: "Karbohidrat",
        actual: Number(apiNutrients.karbohidrat?.aktual_g ?? 0),
        target: Number(apiNutrients.karbohidrat?.target_g ?? 190),
        percent:
          apiNutrients.karbohidrat?.persentase ??
          hitungPersen(
            Number(apiNutrients.karbohidrat?.aktual_g ?? 0),
            Number(apiNutrients.karbohidrat?.target_g ?? 190),
          ),
        color: "#8eab58",
      },
      {
        name: "Lemak",
        actual: Number(apiNutrients.lemak?.aktual_g ?? 0),
        target: Number(apiNutrients.lemak?.target_g ?? 60),
        percent:
          apiNutrients.lemak?.persentase ??
          hitungPersen(
            Number(apiNutrients.lemak?.aktual_g ?? 0),
            Number(apiNutrients.lemak?.target_g ?? 60),
          ),
        color: "#cbab6d",
      },
    ];
  }, [apiNutrients]);

  const handleSaveMeal = (newMeal) => {
    setMealList((previous) => [...previous, newMeal]);
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#f8faf6] text-[#203d32]">
      <HealthAppSidebarSection />

      <main className="flex min-w-0 flex-1 flex-col overflow-y-auto bg-[#f8faf6]">
        <header className="sticky top-0 z-20 flex h-[66px] shrink-0 items-center justify-between border-b border-[#e1e7df] bg-white px-5 sm:px-8">
          <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-xs">
            <span className="text-[#728078]">Ruang sehat</span>
            <ChevronRight size={14} className="text-[#728078]" />
            <strong className="font-semibold text-[#203d32]">Hari ini</strong>
          </nav>
          <div className="flex items-center gap-3 sm:gap-[18px]">
            <span className="rounded-full bg-[#f0f3ec] px-3 py-1.5 text-[11px] font-semibold text-[#728078]">
              {isLoadingDashboard ? "Memuat data..." : "Data hari ini"}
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
              aria-label="Profil Pengguna"
              className="flex h-[34px] w-[34px] items-center justify-center rounded-full bg-[#dcebb2] text-[11px] font-bold text-[#203d32]"
            >
              FB
            </div>
          </div>
        </header>

        <div className="mx-auto flex w-full max-w-[1600px] flex-col gap-5 px-5 py-6 sm:gap-6 sm:px-8 sm:py-7">
          <section className="flex flex-col justify-between gap-4 xl:flex-row xl:items-center">
            <div>
              <h1 className="text-[32px] font-normal leading-[40px] tracking-[-0.3px] text-[#203d32]">
                Hari baik dimulai dari pilihan kecil.
              </h1>
              <p className="mt-1.5 text-xs leading-[19px] text-[#728078] sm:text-[13px]">
                {isLoadingDashboard
                  ? "Sedang memuat ringkasan harianmu..."
                  : "Pantau asupan makanan, gerak tubuh, dan hidrasi harianmu hari ini."}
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
                  {Number(userWeight).toLocaleString("id-ID", {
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
                subtitle="Target harianmu, dengan ruang untuk bergerak."
              />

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
                      strokeDashoffset="150"
                    />
                  </svg>
                  <div className="absolute flex flex-col items-center">
                    <Flame size={20} className="mb-1 text-[#167653]" />
                    <strong className="text-[40px] font-semibold leading-[1.1] text-[#203d32]">
                      {remainingCalories.toLocaleString("id-ID")}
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
                        value: targetKaloriAktif.toLocaleString("id-ID"),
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
                      {targetKaloriAktif.toLocaleString("id-ID")} +{" "}
                      {kaloriTerbakarAktif.toLocaleString("id-ID")} −{" "}
                      {kaloriMasukAktif.toLocaleString("id-ID")} ={" "}
                      {remainingCalories.toLocaleString("id-ID")} kkal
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
                        {nutrient.actual} / {nutrient.target} g (
                        {Math.round(nutrient.percent)}%)
                      </span>
                    </div>
                    <div className="h-[7px] overflow-hidden rounded-full bg-[#f0f3ec]">
                      <div
                        className="h-full rounded-full"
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
              <div className="flex flex-col gap-1">
                <p className="text-[11px] leading-[17px] text-[#728078]">
                  Dasar {baseWater.toLocaleString("id-ID")} ml (35 ml × {userWeight} kg)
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
                      Catat sarapan, makan siang, camilan, atau makan malam untuk mulai memantau asupanmu.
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
                    Tambahkan aktivitas di halaman Aktivitas & Hidrasi jika ingin mencatat gerak tubuh hari ini.
                  </p>
                </div>
              ) : (
                <div className="flex flex-col">
                  {activityList.map((item, index) => {
                    const Icon = item.icon || Activity;
                    return (
                      <div
                        key={`${item.name}-${index}`}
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