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
  getCurrentBodyCheckDate,
  getCurrentWaterTarget,
  setCurrentBodyCheckDate,
  setCurrentBodyWeight,
  setCurrentWaterTarget,
} from "../utils/healthProfile";
import {
  loadCalorieTarget,
  type BackendCalorieTarget,
} from "../calorieTargets";
import { getNumericUserId } from "../utils/auth";

export const BodyCheckPagi = (): ReactElement => {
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

  // Ambil data tersimpan jika ada di localStorage
  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    const savedTarget = getCurrentWaterTarget();
    const savedWeight = getCurrentBodyWeight();
    const savedCheckDate = getCurrentBodyCheckDate();
    if (savedTarget && savedWeight && savedCheckDate) {
      const wNum = savedWeight;
      const targetNum = savedTarget;
      setOverview({
        calories: 1700,
        protein: 100,
        carbs: 190,
        fat: 60,
        bmr: 1319,
        tdee: 2000,
        water_ml: targetNum,
        water_formula: `35 ml × ${wNum} kg`,
      });
      setIsSaved(true);

      void fetch("http://localhost:8000/api/body-check", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          id_user: getNumericUserId(),
          tanggal: savedCheckDate,
          weight: savedWeight,
        }),
      })
        .then((response) => {
          if (!response.ok) {
            throw new Error(`Backend mengembalikan ${response.status}`);
          }
          return response.json();
        })
        .then((result) => {
          if (!result?.success) {
            throw new Error("Backend tidak mengonfirmasi penyimpanan berat.");
          }
        })
        .catch((error: unknown) => {
          if (active && !controller.signal.aborted) {
            setToastMessage(
              error instanceof Error
                ? `Berat Body Check belum tersinkron: ${error.message}`
                : "Berat Body Check belum tersinkron ke backend.",
            );
          }
        });
    }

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
          water_ml:
            current?.water_ml ??
            Math.round(35 * (getCurrentBodyWeight() ?? target.berat_kg)),
          water_formula:
            current?.water_formula ??
            `35 ml × ${getCurrentBodyWeight() ?? target.berat_kg} kg`,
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
      controller.abort();
    };
  }, []);

  const handleSave = async () => {
    const parsedWeight = parseFloat(weight.replace(",", "."));
    if (!Number.isFinite(parsedWeight) || parsedWeight <= 0) {
      setToastMessage("Masukkan berat badan yang valid sebelum menyimpan.");
      return;
    }
    setCurrentBodyWeight(parsedWeight);
    const parsedSleep = parseFloat(sleepDuration.replace(",", ".")) || 7.5;
    const now = new Date();
    const timeFormatted = `${String(now.getHours()).padStart(2, "0")}.${String(now.getMinutes()).padStart(2, "0")}`;
    const dateFormatted = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;

    try {
      const response = await fetch("http://localhost:8000/api/body-check", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id_user: getNumericUserId(),
          tanggal: dateFormatted,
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

      if (resData.success && resData.overview) {
        setCurrentWaterTarget(resData.overview.water_ml);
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
        localStorage.setItem("fitbite_sleep_duration", sleepDuration);
        localStorage.setItem("fitbite_sleep_quality", sleepQuality);
        localStorage.setItem("fitbite_energy_level", energyLevel.toString());
        localStorage.setItem("fitbite_bodycheck_time", timeFormatted);
        setCurrentBodyCheckDate(dateFormatted);
        setIsSaved(true);
        setToastMessage(
          updatedCalorieTarget
            ? `Body Check tersimpan! Target kalori ${updatedCalorieTarget.sasaran_kalori_kcal_per_hari.toLocaleString("id-ID")} kkal dan cairan dasar ${updatedOverview.water_ml.toLocaleString("id-ID")} ml.`
            : `Body Check tersimpan! Target cairan dasar ${updatedOverview.water_ml.toLocaleString("id-ID")} ml. Target kalori belum dapat diperbarui.`,
        );
      }
    } catch (err) {
      console.warn("Body Check tersimpan lokal tetapi belum tersinkron ke backend:", err);
      const calculatedWater = Math.round(35 * parsedWeight);
      const calculatedFormula = `35 ml × ${parsedWeight} kg`;
      setOverview({
        calories: calorieTarget?.sasaran_kalori_kcal_per_hari ?? 0,
        protein: 100,
        carbs: 190,
        fat: 60,
        bmr: calorieTarget?.bmr_kcal_per_hari ?? 0,
        tdee: calorieTarget?.tdee_kcal_per_hari ?? 0,
        water_ml: calculatedWater,
        water_formula: calculatedFormula,
      });
      setCurrentWaterTarget(calculatedWater);
      setCurrentBodyWeight(parsedWeight);
      localStorage.setItem("fitbite_sleep_duration", sleepDuration);
      localStorage.setItem("fitbite_sleep_quality", sleepQuality);
      localStorage.setItem("fitbite_energy_level", energyLevel.toString());
      localStorage.setItem("fitbite_bodycheck_time", timeFormatted);
      setCurrentBodyCheckDate(dateFormatted);
      setIsSaved(true);
      setToastMessage(
        `Body Check tersimpan di perangkat ini saja. Data belum tersinkron; target cairan dasar ${calculatedWater.toLocaleString("id-ID")} ml (${calculatedFormula}).`,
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
          <BodyCheckHeader />

          <main className="flex w-full flex-col items-start gap-6 px-9 pb-7 pt-[28px]">
            <div className="w-full">
              <BodyCheckBanner isSaved={isSaved} />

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