import { useState, useEffect, type ReactElement } from "react";
import {
  BodyCheckSidebar,
  BodyCheckHeader,
  BodyCheckBanner,
  BodyCheckFormSection,
  BodyCheckOverviewSection,
  BodyCheckFooter,
  type SleepQuality,
  type PlannedIntensity,
  type BodyCheckOverviewData,
} from "./bodycheckmainnavigation";
import {
  getCurrentBodyWeight,
  setCurrentBodyWeight,
  setCurrentWaterTarget,
} from "../utils/healthProfile";
import {
  loadCalorieTarget,
  type BackendCalorieTarget,
} from "../calorieTargets";
import { getNumericUserId } from "../utils/auth";
import { getWibTodayKey } from "../utils/date";

export const BodyCheckPagi = (): ReactElement => {
  const today = getWibTodayKey();
  const [selectedDate, setSelectedDate] = useState(today);
  // Form State
  const [weight, setWeight] = useState(
    () => getCurrentBodyWeight()?.toString().replace(".", ",") || "",
  );
  const [sleepDuration, setSleepDuration] = useState("7,5");
  const [sleepQuality, setSleepQuality] = useState<SleepQuality>("Nyenyak");
  const [energyLevel, setEnergyLevel] = useState<number>(4);
  const [plannedIntensity, setPlannedIntensity] = useState<PlannedIntensity>("Tinggi");
  
  // UI & Overview State
  const [overview, setOverview] = useState<BodyCheckOverviewData | null>(null);
  const [calorieTarget, setCalorieTarget] =
    useState<BackendCalorieTarget | null>(null);
  const [isSaved, setIsSaved] = useState(false);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  // Load the selected day's Body Check directly from the backend.
  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    void fetch(
      `http://localhost:8000/api/body-check/${getNumericUserId()}?tanggal=${selectedDate}`,
      { signal: controller.signal },
    )
      .then(async (response) => {
        const body = await response.json();
        if (!response.ok) {
          throw new Error(body?.detail || `Backend mengembalikan ${response.status}`);
        }
        return body;
      })
      .then((body) => {
        if (!active) return;
        const record = body?.data;
        if (!record) return;
        setWeight(String(record.weight).replace(".", ","));
        setSleepDuration(String(record.sleepDuration).replace(".", ","));
        setSleepQuality(record.sleepQuality || "Cukup");
        setEnergyLevel(record.energyLevel || 3);
        setPlannedIntensity(record.plannedIntensity || "Sedang");
        const waterMl = Math.round(35 * Number(record.weight));
        setOverview((current) => ({
          calories: current?.calories ?? 1700,
          protein: current?.protein ?? 100,
          carbs: current?.carbs ?? 190,
          fat: current?.fat ?? 60,
          bmr: current?.bmr ?? 1319,
          tdee: current?.tdee ?? 2000,
          water_ml: waterMl,
          water_formula: `35 ml × ${record.weight} kg`,
        }));
        setIsSaved(true);
      })
      .catch((error: unknown) => {
        if (active && !controller.signal.aborted) {
          setToastMessage(
            error instanceof Error
              ? `Body Check belum dapat dimuat: ${error.message}`
              : "Body Check belum dapat dimuat.",
          );
        }
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [selectedDate]);

  useEffect(() => {
    let active = true;
    loadCalorieTarget()
      .then((target) => {
        if (!active) return;
        setCalorieTarget(target);
        setOverview((current) => ({
          calories: target.sasaran_kalori_kcal_per_hari,
          protein: current?.protein ?? 100,
          carbs: current?.carbs ?? 190,
          fat: current?.fat ?? 60,
          bmr: target.bmr_kcal_per_hari,
          tdee: target.tdee_kcal_per_hari,
          water_ml: current?.water_ml ?? Math.round(35 * target.berat_kg),
          water_formula: current?.water_formula ?? `35 ml × ${target.berat_kg} kg`,
        }));
      })
      .catch((error: unknown) => {
        if (active) {
          setToastMessage(
            error instanceof Error
              ? `Target kalori belum dapat dimuat: ${error.message}`
              : "Target kalori belum dapat dimuat.",
          );
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSave = async () => {
    const parsedWeight = parseFloat(weight.replace(",", "."));
    if (!Number.isFinite(parsedWeight) || parsedWeight <= 0) {
      setToastMessage("Masukkan berat badan yang valid sebelum menyimpan.");
      return;
    }
    const parsedSleep = parseFloat(sleepDuration.replace(",", ".")) || 7.5;
    if (!Number.isFinite(parsedSleep) || parsedSleep > 24) {
      setToastMessage("Durasi tidur harus antara 0 dan 24 jam.");
      return;
    }
    try {
      const response = await fetch("http://localhost:8000/api/body-check", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id_user: getNumericUserId(),
          tanggal: selectedDate,
          weight: parsedWeight,
          sleepDuration: parsedSleep,
          sleepQuality: sleepQuality,
          energyLevel: energyLevel,
          plannedIntensity: plannedIntensity,
        }),
      });

      if (!response.ok) {
        throw new Error(`Server returned ${response.status}`);
      }

      const resData = await response.json();

      if (!resData?.success || !resData?.overview) {
        throw new Error("Backend tidak mengonfirmasi penyimpanan Body Check.");
      }

      if (selectedDate === today) {
        setCurrentBodyWeight(parsedWeight);
        setCurrentWaterTarget(resData.overview.water_ml);
        const savedAt = new Intl.DateTimeFormat("id-ID", {
          timeZone: "Asia/Jakarta",
          hour: "2-digit",
          minute: "2-digit",
          hourCycle: "h23",
        }).format(new Date());
        localStorage.setItem("fitbite_energy_level", String(energyLevel));
        localStorage.setItem("fitbite_bodycheck_time", savedAt);
        localStorage.setItem("fitbite_bodycheck_date", selectedDate);
        localStorage.setItem("fitbite_sleep_duration", String(parsedSleep));
        localStorage.setItem("fitbite_sleep_quality", sleepQuality);
      }
      let updatedCalorieTarget = calorieTarget;
      try {
        updatedCalorieTarget = await loadCalorieTarget();
        if (updatedCalorieTarget.berat_kg !== parsedWeight) {
          updatedCalorieTarget = await loadCalorieTarget();
        }
        setCalorieTarget(updatedCalorieTarget);
      } catch (error) {
        console.error("Sasaran kalori belum dapat diperbarui:", error);
      }
      const updatedOverview = {
        ...resData.overview,
        calories:
          updatedCalorieTarget?.sasaran_kalori_kcal_per_hari ??
          resData.overview.calories,
        bmr:
          updatedCalorieTarget?.bmr_kcal_per_hari ?? resData.overview.bmr,
        tdee:
          updatedCalorieTarget?.tdee_kcal_per_hari ?? resData.overview.tdee,
      };
      setOverview(updatedOverview);
      setIsSaved(true);
      setToastMessage(
        updatedCalorieTarget
          ? `Body Check tersimpan! Target kalori ${updatedCalorieTarget.sasaran_kalori_kcal_per_hari.toLocaleString("id-ID")} kkal dan cairan dasar ${updatedOverview.water_ml.toLocaleString("id-ID")} ml.`
          : `Body Check tersimpan! Target cairan dasar ${updatedOverview.water_ml.toLocaleString("id-ID")} ml. Target kalori belum dapat diperbarui.`,
      );
    } catch (err) {
      setToastMessage(
        err instanceof Error
          ? `Body Check gagal disimpan: ${err.message}`
          : "Body Check gagal disimpan ke backend.",
      );
    }

    setTimeout(() => {
      setToastMessage(null);
    }, 4000);
  };

  return (
    <div className="flex h-screen items-stretch overflow-hidden bg-[#f6f7f2] font-sans text-[#1f2d2a]">
      <BodyCheckSidebar />

      <div className="relative flex h-screen min-h-0 flex-1 flex-col justify-between overflow-y-auto bg-[#f6f7f2]">
        <div className="w-full">
          <BodyCheckHeader isSaved={isSaved} />

          <main className="flex w-full flex-col items-start gap-6 px-9 pb-7 pt-[28px]">
            <div className="w-full">
              <BodyCheckBanner
                isSaved={isSaved}
                selectedDate={selectedDate}
                today={today}
                onDateChange={(date) => {
                  setSelectedDate(date);
                  setIsSaved(false);
                  setWeight("");
                  setOverview((current) => {
                    const fallbackWeight =
                      getCurrentBodyWeight() ?? calorieTarget?.berat_kg ?? null;
                    if (!current || fallbackWeight === null) return current;
                    const waterMl = Math.round(35 * fallbackWeight);
                    return {
                      ...current,
                      water_ml: waterMl,
                      water_formula: `35 ml × ${fallbackWeight} kg`,
                    };
                  });
                  setSleepDuration("");
                  setSleepQuality("Cukup");
                  setEnergyLevel(3);
                  setPlannedIntensity("Sedang");
                  setToastMessage(null);
                }}
              />

              <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-12 lg:items-start">
                <BodyCheckFormSection
                  weight={weight}
                  setWeight={setWeight}
                  sleepDuration={sleepDuration}
                  setSleepDuration={setSleepDuration}
                  sleepQuality={sleepQuality}
                  setSleepQuality={setSleepQuality}
                  energyLevel={energyLevel}
                  setEnergyLevel={setEnergyLevel}
                  plannedIntensity={plannedIntensity}
                  setPlannedIntensity={setPlannedIntensity}
                  isSaved={isSaved}
                  onSave={handleSave}
                  toastMessage={toastMessage}
                />

                <BodyCheckOverviewSection overview={overview} weight={weight} />
              </div>
            </div>
          </main>
        </div>

        <div className="px-9">
          <BodyCheckFooter />
        </div>
      </div>
    </div>
  );
};

export default BodyCheckPagi;