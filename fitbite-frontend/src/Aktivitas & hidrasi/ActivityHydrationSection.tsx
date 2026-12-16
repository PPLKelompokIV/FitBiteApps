import React, { useEffect, useMemo, useState, type ReactElement } from "react";
import { useLocation } from "react-router-dom";
import { getAuthUser, getNumericUserId } from "../utils/auth";
import { formatCalories } from "../utils/formatCalories";
import {
  getCurrentBodyWeight,
  getCurrentWaterTarget,
} from "../utils/healthProfile";
import { DateNavigator } from "../components/DateNavigator";
import { MemberHeaderActions } from "../components/MemberHeaderActions";
import { formatWibDate, getWibTodayKey } from "../utils/date";
import {
  ChevronRight,
  Clock,
  Flame,
  Droplets,
  Footprints,
  Bike,
  Waves,
  Smile,
  Dumbbell,
  Info,
  Trash2,
  Pencil,
  X,
} from "lucide-react";

type Activity = {
  name: string;
  met: string;
  icon: React.ElementType;
};

type Drink = {
  id?: number;
  time: string;
  amount: number;
  note?: string;
};

type SavedActivity = {
  id_activity_log: number;
  tanggal: string;
  nama_aktivitas: string;
  durasi_menit: number;
  waktu_mulai: string;
  met: number;
  kalori_terbakar: number;
};

const BONUS_AIR_PER_30_MENIT_ML = 400;
const MET_INTENS_MINIMAL = 6;
const DURASI_INTENS_MINIMAL_MENIT = 30;
const ACTIVITY_UPDATE_STORAGE_KEY = "fitbite:last-activity-update";

const publishActivityUpdate = (
  idUser: number,
  tanggal: string,
  action: "created" | "updated" | "deleted",
  previousCaloriesBurned: number,
  quota: Record<string, number> | undefined
) => {
  const totalCaloriesBurned = Number(quota?.kalori_terbakar ?? 0);
  const detail = {
    id_user: idUser,
    tanggal,
    action,
    delta_kalori_terbakar: totalCaloriesBurned - previousCaloriesBurned,
    kuota_kalori: quota ?? null,
    updated_at: new Date().toISOString(),
  };

  try {
    sessionStorage.setItem(ACTIVITY_UPDATE_STORAGE_KEY, JSON.stringify(detail));
  } catch (error) {
    console.error("Gagal menyimpan ringkasan perubahan kuota kalori.", error);
  }
  window.dispatchEvent(
    new CustomEvent("fitbite:activity-updated", { detail })
  );
};

const hitungBonusAirAktivitas = (met: number, durasiMenit: number): number => {
  if (
    !Number.isFinite(met) ||
    met < MET_INTENS_MINIMAL ||
    !Number.isFinite(durasiMenit) ||
    durasiMenit < DURASI_INTENS_MINIMAL_MENIT
  ) {
    return 0;
  }

  return (
    Math.floor(durasiMenit / DURASI_INTENS_MINIMAL_MENIT) *
    BONUS_AIR_PER_30_MENIT_ML
  );
};

const sortActivityHistory = (activities: SavedActivity[]) =>
  [...activities].sort(
    (first, second) =>
      first.waktu_mulai.localeCompare(second.waktu_mulai) ||
      first.id_activity_log - second.id_activity_log
  );

const isSavedActivity = (value: unknown): value is SavedActivity => {
  if (typeof value !== "object" || value === null) return false;

  return (
    "id_activity_log" in value &&
    typeof value.id_activity_log === "number" &&
    "tanggal" in value &&
    typeof value.tanggal === "string" &&
    "nama_aktivitas" in value &&
    typeof value.nama_aktivitas === "string" &&
    "durasi_menit" in value &&
    typeof value.durasi_menit === "number" &&
    "waktu_mulai" in value &&
    typeof value.waktu_mulai === "string" &&
    "met" in value &&
    typeof value.met === "number" &&
    "kalori_terbakar" in value &&
    typeof value.kalori_terbakar === "number"
  );
};

const syncHydrationTargetStorage = (
  targetHidrasi: unknown,
  fallbackBonusMl: number,
  fallbackTargetDinamis: number
) => {
  try {
    let bonusMl = fallbackBonusMl;
    let targetDinamis = fallbackTargetDinamis;

    if (typeof targetHidrasi === "object" && targetHidrasi !== null) {
      if (
        "penambahan_cairan_ml" in targetHidrasi &&
        typeof targetHidrasi.penambahan_cairan_ml === "number"
      ) {
        bonusMl = targetHidrasi.penambahan_cairan_ml;
      }
      if (
        "target_dinamis" in targetHidrasi &&
        typeof targetHidrasi.target_dinamis === "number"
      ) {
        targetDinamis = targetHidrasi.target_dinamis;
      }
    }

    localStorage.setItem("fitbite_water_bonus", String(bonusMl));
    if (targetDinamis > 0) {
      localStorage.setItem(
        "fitbite_dynamic_water_target",
        String(targetDinamis)
      );
    }
  } catch {
    // ignore storage errors
  }
};

const getApiErrorMessage = (body: unknown, fallback: string) => {
  if (typeof body !== "object" || body === null || !("detail" in body)) {
    return fallback;
  }

  const { detail } = body;
  if (typeof detail === "string") return detail;
  if (!Array.isArray(detail)) return fallback;

  const messages = detail
    .map((item) => {
      if (typeof item !== "object" || item === null) {
        return typeof item === "string" ? item : "";
      }

      const message =
        "msg" in item && typeof item.msg === "string" ? item.msg : "";
      const location =
        "loc" in item && Array.isArray(item.loc)
          ? item.loc
              .filter(
                (part): part is string | number =>
                  typeof part === "string" || typeof part === "number"
              )
              .join(".")
          : "";

      return message ? (location ? `${location}: ${message}` : message) : "";
    })
    .filter(Boolean);

  return messages.length > 0 ? messages.join("; ") : fallback;
};

const activityOptions: Activity[] = [
  { name: "Jalan kaki", met: "3,5 MET", icon: Footprints },
  { name: "Lari", met: "7,0 MET", icon: Footprints },
  { name: "Bersepeda", met: "6,0 MET", icon: Bike },
  { name: "Berenang", met: "6,0 MET", icon: Waves },
  { name: "Yoga", met: "2,5 MET", icon: Smile },
  { name: "Latihan beban", met: "3,5 MET", icon: Dumbbell },
];

const suggestions = [
  {
    name: "Jalan santai",
    detail: "20 menit • ±78 kkal",
    description: "Pilihan ringan untuk menutup hari.",
    icon: Footprints,
  },
  {
    name: "Yoga pemulihan",
    detail: "15 menit • ±42 kkal",
    description: "Peregangan lembut, tanpa mengejar intensitas.",
    icon: Smile,
  },
];

export const ActivityAndHydrationSection = (): ReactElement => {
  const location = useLocation();
  const authUser = getAuthUser();
  const numericUserId = getNumericUserId(authUser);
  const API_BASE = "http://127.0.0.1:8000/api/water-logs";
  const ACTIVITY_API_BASE = "http://127.0.0.1:8000/api/activity-logs";
  const ACTIVITY_CREATE_API_URL = "http://127.0.0.1:8000/api/activities/log";
  // Batas wajar satu kali minum (BVA TC-PBI08-005) untuk mencegah salah ketik.
  const MAX_SEKALI_MINUM_ML = 2000;

  const [selectedActivity, setSelectedActivity] = useState("Jalan kaki");
  const [recommendedActivity, setRecommendedActivity] = useState<Activity | null>(null);
  const [duration, setDuration] = useState("20");
  const [startTime, setStartTime] = useState("19:00");
  const [customAmount, setCustomAmount] = useState("200");
  const [saved, setSaved] = useState(false);
  const [activityHistory, setActivityHistory] = useState<SavedActivity[]>([]);
  const [activityError, setActivityError] = useState("");
  const [isSavingActivity, setIsSavingActivity] = useState(false);
  const [waterError, setWaterError] = useState("");
  const today = getWibTodayKey();
  const [selectedDate, setSelectedDate] = useState(today);
  const [serverBaseWaterTarget, setServerBaseWaterTarget] = useState<number | null>(null);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const requestedActivity = params.get("aktivitas");
    const requestedDuration = Number(params.get("durasi"));
    const requestedMet = Number(params.get("met"));
    const matchingActivity = activityOptions.find(
      (activity) => activity.name === requestedActivity
    );

    if (matchingActivity) {
      setSelectedActivity(matchingActivity.name);
      setRecommendedActivity(null);
      setSaved(false);
      setActivityError("");
    } else if (
      requestedActivity &&
      Number.isFinite(requestedMet) &&
      requestedMet > 0 &&
      requestedMet <= 30
    ) {
      setSelectedActivity(requestedActivity);
      setRecommendedActivity({
        name: requestedActivity,
        met: `${requestedMet.toLocaleString("id-ID")} MET`,
        icon: Footprints,
      });
      setSaved(false);
      setActivityError("");
    }
    if (
      Number.isInteger(requestedDuration) &&
      requestedDuration > 0 &&
      requestedDuration <= 360
    ) {
      setDuration(String(requestedDuration));
      setSaved(false);
      setActivityError("");
    }

    const targetId = location.hash.slice(1);
    if (targetId === "saran-latihan" || targetId === "catat-aktivitas") {
      document.getElementById(targetId)?.scrollIntoView({
        behavior: "smooth",
        block: "center",
      });
    }
  }, [location.hash, location.search]);

  const [history, setHistory] = useState<Drink[]>([]);

  // State Modal Edit
  const [editingDrink, setEditingDrink] = useState<{ index: number; drink: Drink } | null>(null);
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [editForm, setEditForm] = useState({ time: "", amount: 250 });
  const [editingActivity, setEditingActivity] = useState<SavedActivity | null>(null);
  const [activityEditDuration, setActivityEditDuration] = useState("");

  // Sinkronisasi total hidrasi selalu akurat dari akumulasi riwayat minum
  const hydration = useMemo(
    () => history.reduce((sum, drink) => sum + Number(drink.amount || 0), 0),
    [history]
  );

  const updateHistoryAndStorage = (newHistory: Drink[]) => {
    setHistory(newHistory);
    try {
      localStorage.setItem(
        `fitbite_water_drinks_${selectedDate}`,
        JSON.stringify(newHistory),
      );
      if (selectedDate === today) {
        localStorage.setItem("fitbite_water_drinks", JSON.stringify(newHistory));
      }
    } catch {
      // ignore
    }
  };

  // Catatan server adalah sumber kebenaran untuk perhitungan evaluasi.
  useEffect(() => {
    let isMounted = true;
    fetch(`${API_BASE}/${numericUserId}?tanggal=${selectedDate}`)
      .then(async (response) => {
        const body = await response.json();
        if (!response.ok) {
          throw new Error(body?.detail || "Gagal memuat catatan hidrasi.");
        }
        return body;
      })
      .then((json) => {
        if (isMounted && json && Array.isArray(json.data)) {
          const mapped: Drink[] = json.data.map((item: any) => ({
            id: item.id_water_log,
            time: item.waktu,
            amount: item.jumlah_ml,
            note: item.catatan,
          }));
          updateHistoryAndStorage(mapped);
          setServerBaseWaterTarget(
            Number.isFinite(Number(json.target_dasar_ml))
              ? Number(json.target_dasar_ml)
              : null,
          );
          setWaterError("");
          if (selectedDate === today) {
            syncHydrationTargetStorage(
              {
                penambahan_cairan_ml: json.penambahan_cairan_ml,
                target_dinamis: json.target_dinamis,
              },
              Number(json.penambahan_cairan_ml || 0),
              Number(json.target_dinamis || 0)
            );
          }
        }
      })
      .catch((error: unknown) => {
        if (isMounted) {
          setWaterError(
            error instanceof Error ? error.message : "Gagal memuat catatan hidrasi."
          );
        }
      });

    return () => {
      isMounted = false;
    };
  }, [numericUserId, selectedDate]);

  useEffect(() => {
    let isMounted = true;
    fetch(`${ACTIVITY_API_BASE}/${numericUserId}?tanggal=${selectedDate}`)
      .then(async (response) => {
        const body = await response.json();
        if (!response.ok) {
          throw new Error(body?.detail || "Gagal memuat catatan aktivitas.");
        }
        return body;
      })
      .then((body) => {
        if (isMounted && Array.isArray(body.data)) {
          setActivityHistory(sortActivityHistory(body.data));
          setActivityError("");
        }
      })
      .catch((error: unknown) => {
        if (isMounted) {
          setActivityError(
            error instanceof Error ? error.message : "Gagal memuat catatan aktivitas."
          );
        }
      });

    return () => {
      isMounted = false;
    };
  }, [numericUserId, selectedDate]);

  const handleAddDrink = async (amount: number, timeStr?: string) => {
    const now = new Date();
    const defaultTime = `${String(now.getHours()).padStart(2, "0")}.${String(now.getMinutes()).padStart(2, "0")} WIB`;
    const time = timeStr || defaultTime;
    const tempId = Date.now();
    const newDrink: Drink = { id: tempId, time, amount };
    const updated = [...history, newDrink];
    updateHistoryAndStorage(updated);
    setWaterError("");
    setSaved(false);

    try {
      const res = await fetch(API_BASE, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id_user: numericUserId,
          tanggal: selectedDate,
          waktu: time,
          jumlah_ml: amount,
          catatan: "Air Putih",
        }),
      });
      const json = await res.json();
      if (!res.ok) {
        throw new Error(json?.detail || "Gagal menyimpan catatan hidrasi.");
      }
      const savedDrink = { ...newDrink, id: json?.data?.id_water_log };
      updateHistoryAndStorage(
        updated.map((item) => (item.id === tempId ? savedDrink : item))
      );
      if (selectedDate === today) {
        syncHydrationTargetStorage(json?.target_hidrasi, bonusWaterMl, totalWaterTarget);
      }
      window.dispatchEvent(new Event("fitbite-dashboard-refresh"));
    } catch (error: unknown) {
      updateHistoryAndStorage(history);
      setWaterError(
        error instanceof Error ? error.message : "Gagal menyimpan catatan hidrasi."
      );
    }
  };

  const addCustomHydration = () => {
    const amount = Number(customAmount);
    if (!Number.isFinite(amount) || amount <= 0) {
      setWaterError("Jumlah cairan harus lebih dari 0 ml.");
      return;
    }
    if (amount > MAX_SEKALI_MINUM_ML) {
      setWaterError(
        `Jumlah cairan maksimal ${MAX_SEKALI_MINUM_ML} ml sekali minum untuk menghindari salah ketik.`
      );
      return;
    }
    setWaterError("");
    handleAddDrink(amount);
  };

  const openEditModal = (drink: Drink, index: number) => {
    setEditingDrink({ index, drink });
    setEditForm({ time: drink.time, amount: drink.amount });
    setIsEditModalOpen(true);
  };

  const handleSaveEdit = async () => {
    if (!editingDrink) return;
    const { index, drink } = editingDrink;
    const updatedDrink: Drink = {
      ...drink,
      time: editForm.time,
      amount: Number(editForm.amount),
    };

    const updatedHistory = history.map((item, i) =>
      i === index ? updatedDrink : item
    );
    updateHistoryAndStorage(updatedHistory);
    setIsEditModalOpen(false);
    setEditingDrink(null);

    if (drink.id) {
      try {
        const response = await fetch(`${API_BASE}/${drink.id}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            waktu: editForm.time,
            jumlah_ml: Number(editForm.amount),
          }),
        });
        const body = await response.json();
        if (!response.ok) {
          throw new Error(body?.detail || "Gagal memperbarui catatan hidrasi.");
        }
        setWaterError("");
        window.dispatchEvent(new Event("fitbite-dashboard-refresh"));
      } catch (error: unknown) {
        setWaterError(
          error instanceof Error ? error.message : "Gagal memperbarui catatan hidrasi."
        );
      }
    }
  };

  const handleDeleteDrink = async (index: number) => {
    const target = history[index];
    if (!target) return;
    const updated = history.filter((_, i) => i !== index);
    updateHistoryAndStorage(updated);

    if (target.id) {
      try {
        const response = await fetch(`${API_BASE}/${target.id}`, {
          method: "DELETE",
        });
        const body = await response.json();
        if (!response.ok) {
          throw new Error(body?.detail || "Gagal menghapus catatan hidrasi.");
        }
        setWaterError("");
        window.dispatchEvent(new Event("fitbite-dashboard-refresh"));
      } catch (error: unknown) {
        setWaterError(
          error instanceof Error ? error.message : "Gagal menghapus catatan hidrasi."
        );
      }
    }
  };

  const undoLastDrink = () => {
    if (history.length === 0) return;
    handleDeleteDrink(history.length - 1);
  };

  const selectableActivities = recommendedActivity
    ? [
        recommendedActivity,
        ...activityOptions.filter(
          (activity) => activity.name !== recommendedActivity.name
        ),
      ]
    : activityOptions;

  const selected = useMemo(
    () =>
      (recommendedActivity?.name === selectedActivity
        ? recommendedActivity
        : activityOptions.find((activity) => activity.name === selectedActivity)) ??
      activityOptions[0],
    [recommendedActivity, selectedActivity]
  );

  const selectedMet = Number.parseFloat(selected.met.replace(",", "."));
  const numericDuration = Number(duration);
  const weightKg = getCurrentBodyWeight() || 0;
  const isDurationValid =
    Number.isInteger(numericDuration) && numericDuration > 0 && numericDuration <= 360;
  const estimatedCalories = isDurationValid
    ? Math.round((selectedMet * 3.5 * weightKg * numericDuration) / 200)
    : null;
  const previewBonusWaterMl = isDurationValid
    ? hitungBonusAirAktivitas(selectedMet, numericDuration)
    : 0;

  const baseWaterTarget =
    serverBaseWaterTarget ??
    getCurrentWaterTarget() ??
    (weightKg > 0 ? Math.round(35 * weightKg) : 0);
  const userWeight = getCurrentBodyWeight()?.toString() || "";
  const intenseActivityCount = activityHistory.filter(
    (activity) =>
      hitungBonusAirAktivitas(activity.met, activity.durasi_menit) > 0
  ).length;
  const bonusWaterMl = activityHistory.reduce(
    (total, activity) =>
      total + hitungBonusAirAktivitas(activity.met, activity.durasi_menit),
    0
  );
  const totalWaterTarget = baseWaterTarget + bonusWaterMl;

  useEffect(() => {
    if (selectedDate === today) {
      syncHydrationTargetStorage(null, bonusWaterMl, totalWaterTarget);
    }
  }, [bonusWaterMl, selectedDate, today, totalWaterTarget]);

  const progress =
    totalWaterTarget > 0 ? Math.round((hydration / totalWaterTarget) * 100) : 0;
  const remainingHydration = Math.max(0, totalWaterTarget - hydration);
  const totalActivityDuration = activityHistory.reduce(
    (total, activity) => total + activity.durasi_menit,
    0
  );
  const totalActivityCalories = activityHistory.reduce(
    (total, activity) => total + activity.kalori_terbakar,
    0
  );
  const activitySummary = [
    {
      label: "Durasi bergerak",
      value: `${totalActivityDuration} menit`,
      detail: `${activityHistory.length} aktivitas tercatat pada tanggal ini`,
      Icon: Clock,
    },
    {
      label: "Energi terbakar",
      value: `${Math.round(totalActivityCalories)} kkal`,
      detail: "Dihitung dari aktivitas tersimpan",
      Icon: Flame,
    },
    {
      label: "Bonus air olahraga",
      value: `${bonusWaterMl.toLocaleString("id-ID")} ml`,
      detail:
        intenseActivityCount > 0
          ? `${intenseActivityCount} aktivitas intens tercatat`
          : "Belum ada aktivitas intens 30 menit",
      Icon: Droplets,
    },
  ];

  const handleSaveActivity = async () => {
    if (!selectedActivity || !duration.trim()) {
      setActivityError("Pilih jenis aktivitas dan isi durasi olahraga");
      return;
    }
    if (!Number.isInteger(numericDuration) || numericDuration <= 0) {
      setActivityError("Durasi aktivitas harus berupa angka positif lebih dari 0");
      return;
    }

    let durationToSave = numericDuration;
    if (numericDuration > 360) {
      const confirmed = window.confirm(
        "Durasi melebihi batas wajar. Maksimal durasi satu sesi adalah 360 menit. Simpan dengan batas 360 menit?"
      );
      if (!confirmed) return;
      durationToSave = 360;
      setDuration("360");
    }

    setActivityError("");
    setIsSavingActivity(true);
    try {
      const response = await fetch(ACTIVITY_CREATE_API_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id_user: numericUserId,
          tanggal: selectedDate,
          nama_aktivitas: selectedActivity,
          durasi_menit: durationToSave,
          waktu_mulai: startTime,
          met: selectedMet,
          berat_kg: weightKg,
        }),
      });
      const body = await response.json();
      if (!response.ok) {
        throw new Error(
          getApiErrorMessage(body, "Gagal menyimpan aktivitas.")
        );
      }
      const activity: unknown = body?.data;
      if (!isSavedActivity(activity)) {
        throw new Error("Respons server saat menyimpan aktivitas tidak valid.");
      }

      const nextActivities = sortActivityHistory([...activityHistory, activity]);
      const previousCaloriesBurned = activityHistory.reduce(
        (total, item) => total + item.kalori_terbakar,
        0
      );
      const nextBonus = nextActivities.reduce(
        (total, item) =>
          total + hitungBonusAirAktivitas(item.met, item.durasi_menit),
        0
      );
      setActivityHistory(nextActivities);
      setSaved(true);
      publishActivityUpdate(
        numericUserId,
        activity.tanggal,
        "created",
        previousCaloriesBurned,
        body?.kuota_kalori
      );
      if (selectedDate === today) {
        syncHydrationTargetStorage(
          body?.target_hidrasi,
          nextBonus,
          baseWaterTarget + nextBonus
        );
      }
      window.dispatchEvent(new Event("fitbite-dashboard-refresh"));

      try {
        const storageKey = `fitbite_activity_logs_${activity.tanggal}`;
        const storedLogs = localStorage.getItem(storageKey);
        const parsedLogs: unknown = storedLogs ? JSON.parse(storedLogs) : [];
        if (!Array.isArray(parsedLogs)) {
          throw new Error("Format riwayat aktivitas tidak valid.");
        }

        localStorage.setItem(
          storageKey,
          JSON.stringify([
            ...parsedLogs,
            {
              id: activity.id_activity_log,
              name: activity.nama_aktivitas,
              met: `${activity.met.toLocaleString("id-ID")} MET`,
              durationMinutes: activity.durasi_menit,
              calories: activity.kalori_terbakar,
              startTime: activity.waktu_mulai,
            },
          ])
        );
      } catch (error) {
        console.error("Aktivitas tersimpan, tetapi gagal disinkronkan ke jurnal.", error);
        setActivityError(
          "Aktivitas tersimpan, tetapi belum dapat ditampilkan di Jurnal & evaluasi."
        );
      }
    } catch (error: unknown) {
      setActivityError(
        error instanceof Error ? error.message : "Gagal menyimpan aktivitas."
      );
      setSaved(false);
    } finally {
      setIsSavingActivity(false);
    }
  };

  const handleDeleteActivity = async (id: number) => {
    if (!window.confirm("Hapus catatan aktivitas ini?")) return;
    setActivityError("");
    const activity = activityHistory.find((item) => item.id_activity_log === id);
    try {
      const response = await fetch(`${ACTIVITY_API_BASE}/${id}`, {
        method: "DELETE",
      });
      const body = await response.json();
      if (!response.ok) {
        throw new Error(body?.detail || "Gagal menghapus aktivitas.");
      }
      const nextActivities = activityHistory.filter(
        (item) => item.id_activity_log !== id
      );
      const previousCaloriesBurned = activityHistory.reduce(
        (total, item) => total + item.kalori_terbakar,
        0
      );
      const nextBonus = nextActivities.reduce(
        (total, item) =>
          total + hitungBonusAirAktivitas(item.met, item.durasi_menit),
        0
      );
      setActivityHistory(nextActivities);
      publishActivityUpdate(
        numericUserId,
        activity?.tanggal ?? selectedDate,
        "deleted",
        previousCaloriesBurned,
        body?.kuota_kalori
      );
      if (selectedDate === today) {
        syncHydrationTargetStorage(
          body?.target_hidrasi,
          nextBonus,
          baseWaterTarget + nextBonus
        );
      }
      if (activity) {
        try {
          const storageKey = `fitbite_activity_logs_${activity.tanggal}`;
          const storedLogs = localStorage.getItem(storageKey);
          const parsedLogs: unknown = storedLogs ? JSON.parse(storedLogs) : [];
          if (!Array.isArray(parsedLogs)) {
            throw new Error("Format riwayat aktivitas tidak valid.");
          }

          localStorage.setItem(
            storageKey,
            JSON.stringify(
              parsedLogs.filter(
                (log) =>
                  typeof log !== "object" ||
                  log === null ||
                  !("id" in log) ||
                  log.id !== id
              )
            )
          );
        } catch (error) {
          console.error("Aktivitas dihapus, tetapi gagal disinkronkan ke jurnal.", error);
          setActivityError(
            "Aktivitas dihapus, tetapi riwayat Jurnal & evaluasi belum tersinkron."
          );
        }
      }
      window.dispatchEvent(new Event("fitbite-dashboard-refresh"));
    } catch (error: unknown) {
      setActivityError(
        error instanceof Error ? error.message : "Gagal menghapus aktivitas."
      );
    }
  };

  const openEditActivity = (activity: SavedActivity) => {
    setEditingActivity(activity);
    setActivityEditDuration(String(activity.durasi_menit));
    setActivityError("");
  };

  const handleSaveActivityEdit = async () => {
    if (!editingActivity) return;
    const updatedDuration = Number(activityEditDuration);
    if (
      !Number.isInteger(updatedDuration) ||
      updatedDuration <= 0 ||
      updatedDuration > 360
    ) {
      setActivityError("Durasi aktivitas harus berupa angka positif lebih dari 0");
      return;
    }

    setActivityError("");
    try {
      const response = await fetch(
        `${ACTIVITY_API_BASE}/${editingActivity.id_activity_log}`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            durasi_menit: updatedDuration,
            berat_kg: weightKg,
          }),
        }
      );
      const body = await response.json();
      if (!response.ok) {
        throw new Error(body?.detail || "Gagal memperbarui aktivitas.");
      }

      const updatedItem: SavedActivity = body.data;
      const previousCaloriesBurned = activityHistory.reduce(
        (total, item) => total + item.kalori_terbakar,
        0
      );
      const nextActivities = sortActivityHistory(
        activityHistory.map((activity) =>
          activity.id_activity_log === updatedItem.id_activity_log
            ? updatedItem
            : activity
        )
      );
      const nextBonus = nextActivities.reduce(
        (total, item) =>
          total + hitungBonusAirAktivitas(item.met, item.durasi_menit),
        0
      );
      setActivityHistory(nextActivities);
      publishActivityUpdate(
        numericUserId,
        updatedItem.tanggal,
        "updated",
        previousCaloriesBurned,
        body?.kuota_kalori
      );
      if (selectedDate === today) {
        syncHydrationTargetStorage(
          body?.target_hidrasi,
          nextBonus,
          baseWaterTarget + nextBonus
        );
      }

      try {
        const storageKey = `fitbite_activity_logs_${updatedItem.tanggal}`;
        const storedLogs = localStorage.getItem(storageKey);
        const parsedLogs: unknown = storedLogs ? JSON.parse(storedLogs) : [];
        if (Array.isArray(parsedLogs)) {
          localStorage.setItem(
            storageKey,
            JSON.stringify(
              parsedLogs.map((log) =>
                typeof log === "object" &&
                log !== null &&
                "id" in log &&
                log.id === updatedItem.id_activity_log
                  ? {
                      ...log,
                      durationMinutes: updatedItem.durasi_menit,
                      calories: updatedItem.kalori_terbakar,
                    }
                  : log
              )
            )
          );
        }
      } catch {
        // ignore localStorage sync error on edit
      }

      setEditingActivity(null);
      window.dispatchEvent(new Event("fitbite-dashboard-refresh"));
    } catch (error: unknown) {
      setActivityError(
        error instanceof Error ? error.message : "Gagal memperbarui aktivitas."
      );
    }
  };

  return (
    <main className="relative flex h-screen min-h-0 min-w-0 flex-1 flex-col items-start overflow-y-auto bg-[#f7f9f5] text-[#203d32]">
      {/* Header Atas */}
      <header className="sticky top-0 z-20 flex h-[78px] w-full shrink-0 items-center justify-between border-b border-[#e1e7df] bg-white px-9">
        <nav aria-label="Breadcrumb" className="inline-flex items-center gap-2 text-xs">
          <span className="text-[#728078]">Ruang sehat</span>
          <ChevronRight className="h-3.5 w-3.5 text-[#728078]" />
          <strong className="font-semibold text-[#203d32]">Aktivitas &amp; hidrasi</strong>
        </nav>
        <div className="inline-flex items-center gap-[18px]">
          <span className="rounded-full bg-[#f0f3ec] px-2.5 py-1 text-[11px] font-semibold text-[#728078]">
            Data tersimpan
          </span>
          <MemberHeaderActions />
        </div>
      </header>

      {/* Konten Utama */}
      <section className="flex w-full flex-col gap-6 px-9 pb-7 pt-[30px]">
        {/* Title Bar */}
        <div className="flex items-center justify-between gap-6">
          <div>
            <h1 className="text-[32px] font-normal leading-[40px] tracking-[-0.3px] text-[#203d32]">
              Bergerak cukup. Minum teratur.
            </h1>
            <p className="mt-1 text-[13px] text-[#728078]">
              {formatWibDate(selectedDate, {
                weekday: "long",
                day: "numeric",
                month: "long",
                year: "numeric",
              })} • Catatan aktivitas dan hidrasi
            </p>
          </div>
          <DateNavigator
            date={selectedDate}
            today={today}
            onChange={(date) => {
              setSelectedDate(date);
              setHistory([]);
              setActivityHistory([]);
              setServerBaseWaterTarget(null);
              setSaved(false);
              setActivityError("");
              setWaterError("");
            }}
          />
        </div>

        {/* Ringkasan 3 Kartu */}
        <div className="grid grid-cols-3 gap-[18px]">
          {activitySummary.map(({ label, value, detail, Icon }, index) => (
            <article
              key={label}
              className={`rounded-[18px] border border-[#e1e7df] p-5 shadow-sm ${
                index === 2 ? "bg-[#eaf3e9]" : "bg-white"
              }`}
            >
              <div className="flex items-center justify-between text-xs text-[#728078]">
                <span>{label}</span>
                <Icon className="h-[18px] w-[18px] text-[#167653]" />
              </div>
              <strong className="mt-2 block text-[28px] leading-[42px] font-bold text-[#124b39]">
                {value}
              </strong>
              <p className="text-[11px] text-[#728078]">{detail}</p>
            </article>
          ))}
        </div>

        {/* Layout Kolom Utama */}
        <div className="grid grid-cols-1 lg:grid-cols-[728px_minmax(0,1fr)] items-start gap-6">
          <div className="flex flex-col gap-5">
            {/* Gerak Hari Ini */}
            <section className="rounded-[18px] border border-[#e1e7df] bg-white p-6 shadow-sm">
              <div className="mb-[18px] flex items-center justify-between">
                <h2 className="text-lg font-bold text-[#124b39]">Gerak hari ini</h2>
                <span className="text-xs text-[#728078]">
                  {activityHistory.length} catatan tersimpan
                </span>
              </div>
              <div className="space-y-4">
                {activityHistory.map((activity, idx) => {
                  const ActivityIcon =
                    activityOptions.find(
                      (option) => option.name === activity.nama_aktivitas
                    )?.icon ?? Footprints;
                  const itemBonusMl = hitungBonusAirAktivitas(
                    activity.met,
                    activity.durasi_menit
                  );
                  return (
                    <div key={activity.id_activity_log}>
                      <div className="flex items-center gap-3">
                        <div className="flex h-[38px] w-[38px] items-center justify-center rounded-xl bg-[#eaf3e9] text-[#167653]">
                          <ActivityIcon className="h-[19px] w-[19px]" />
                        </div>
                        <div className="flex-1">
                          <strong className="block text-[13px] text-[#203d32]">{activity.nama_aktivitas}</strong>
                          <span className="text-[11px] text-[#728078]">
                            {activity.waktu_mulai} • {activity.durasi_menit} menit • {activity.met.toLocaleString("id-ID")} MET
                          </span>
                        </div>
                        <strong className="text-sm text-[#124b39]">{formatCalories(activity.kalori_terbakar)} kkal</strong>
                      </div>
                      {itemBonusMl > 0 && (
                        <span className="ml-[50px] mt-2 inline-block rounded-full bg-[#ecf5f7] px-2.5 py-1 text-[11px] font-semibold text-[#4b8dab]">
                          Bonus air +{itemBonusMl.toLocaleString("id-ID")} ml
                        </span>
                      )}
                      <div className="mt-4 flex justify-end text-[11px] text-[#728078] gap-2">
                        <button
                          type="button"
                          aria-label={`Edit aktivitas ${activity.nama_aktivitas}`}
                          onClick={() => openEditActivity(activity)}
                          className="hover:text-[#167653]"
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteActivity(activity.id_activity_log)}
                          className="hover:text-red-600"
                        >
                          Hapus
                        </button>
                      </div>
                      {idx < activityHistory.length - 1 && <hr className="mt-4 border-[#e1e7df]" />}
                    </div>
                  );
                })}
                {activityHistory.length === 0 && (
                  <p className="text-xs text-[#728078]">
                    Belum ada aktivitas tersimpan untuk tanggal ini.
                  </p>
                )}
              </div>
            </section>

            {/* Catat Aktivitas Baru */}
            <section id="catat-aktivitas" className="rounded-[18px] border border-[#e1e7df] bg-white p-6 shadow-sm">
              <h2 className="text-lg font-bold text-[#124b39]">Catat aktivitas baru</h2>
              <p className="mt-1 text-xs text-[#728078]">
                Pilih aktivitas dan durasi; kalori diperkirakan otomatis.
              </p>
              <div className="mt-[18px] grid grid-cols-3 gap-2.5">
                {selectableActivities.map((activity) => {
                  const ActivityIcon = activity.icon;
                  const isSelected = selectedActivity === activity.name;
                  return (
                    <button
                      type="button"
                      key={activity.name}
                      onClick={() => {
                        setSelectedActivity(activity.name);
                        setRecommendedActivity(null);
                        setSaved(false);
                        setActivityError("");
                      }}
                      aria-pressed={isSelected}
                      className={`flex items-center gap-2 rounded-[10px] border p-[13px] text-left transition-all ${
                        isSelected ? "border-[#167653] bg-[#eaf3e9]" : "border-[#e1e7df] bg-white hover:border-[#cbd5e1]"
                      }`}
                    >
                      <ActivityIcon className={`h-[21px] w-[21px] ${isSelected ? "text-[#167653]" : "text-[#728078]"}`} />
                      <span>
                        <span className="block text-xs font-semibold text-[#203d32]">{activity.name}</span>
                        <span className="block text-[10px] text-[#728078]">{activity.met}</span>
                      </span>
                    </button>
                  );
                })}
              </div>
              <div className="mt-5 grid grid-cols-2 gap-[15px]">
                <label className="text-[13px] font-semibold text-[#203d32]">
                  Durasi
                  <span className="mt-2 flex items-center rounded-[10px] border border-[#e1e7df] px-3.5 py-[11px] bg-white">
                    <input
                      type="number"
                      min="1"
                      max="360"
                      value={duration}
                      onChange={(event) => {
                        setDuration(event.target.value);
                        setSaved(false);
                        setActivityError("");
                      }}
                      className="w-full bg-transparent text-sm font-normal outline-none text-[#203d32]"
                    />
                    <span className="text-xs font-normal text-[#728078]">menit</span>
                  </span>
                </label>
                <label className="text-[13px] font-semibold text-[#203d32]">
                  Waktu mulai
                  <span className="mt-2 flex items-center rounded-[10px] border border-[#e1e7df] px-3.5 py-[11px] bg-white">
                    <input
                      type="time"
                      value={startTime}
                      onChange={(event) => {
                        setStartTime(event.target.value);
                        setSaved(false);
                        setActivityError("");
                      }}
                      className="w-full bg-transparent text-sm font-normal outline-none text-[#203d32]"
                    />
                    <span className="text-xs font-normal text-[#728078]">WIB</span>
                  </span>
                </label>
              </div>
              <div
                role="status"
                aria-live="polite"
                className="mt-5 flex items-center gap-4 rounded-xl bg-[#f0f3ec] p-[17px]"
              >
                <Flame className="h-[25px] w-[25px] text-[#167653]" />
                <div className="flex-1">
                  <strong className="block text-[13px] text-[#124b39]">
                    Estimasi energi: {estimatedCalories ?? "—"} kkal
                  </strong>
                  <span className="text-[10px] text-[#728078]">
                    {selected.met} × 3,5 × {weightKg.toLocaleString("id-ID")} kg ÷ 200 × {duration || 0} menit
                  </span>
                  {previewBonusWaterMl > 0 && (
                    <span className="mt-1.5 inline-flex items-center gap-1 rounded-full bg-[#ecf5f7] px-2.5 py-0.5 text-[11px] font-semibold text-[#4b8dab]">
                      <Droplets className="h-3 w-3" />
                      Target minum otomatis bertambah +{previewBonusWaterMl.toLocaleString("id-ID")} ml (Bonus Olahraga)
                    </span>
                  )}
                </div>
                <span className="rounded-full bg-[#e4e9e0] px-2.5 py-1 text-[11px] text-[#728078]">
                  {saved ? "Tersimpan" : "Belum dicatat"}
                </span>
              </div>
              <p className="mt-4 text-[11px] leading-[16.5px] text-[#728078]">
                MET adalah perkiraan intensitas dari katalog. Hasil dapat berbeda menurut kecepatan dan kondisi tiap orang; bukan pengukuran perangkat.
              </p>
              {activityError && (
                <p role="alert" className="mt-3 text-xs text-red-700">
                  {activityError}
                </p>
              )}
              <button
                type="button"
                onClick={handleSaveActivity}
                disabled={isSavingActivity}
                className="mt-4 flex min-h-11 w-full items-center justify-center gap-2 rounded-[10px] bg-[#167653] px-[18px] py-[11px] text-sm font-semibold text-white hover:bg-[#125c41] transition-colors shadow-sm disabled:cursor-not-allowed disabled:opacity-50"
              >
                {isSavingActivity ? "Menyimpan..." : saved ? "Tambah aktivitas lagi" : "Simpan aktivitas"}
              </button>
            </section>

            {/* Rekomendasi Sesuai Energi */}
            <section id="saran-latihan">
              <h2 className="mb-3.5 text-lg font-bold text-[#124b39]">Sesuai energi 4/5 hari ini</h2>
              <div className="grid grid-cols-2 gap-4">
                {suggestions.map((suggestion) => {
                  const SuggIcon = suggestion.icon;
                  return (
                    <button
                      type="button"
                      key={suggestion.name}
                      onClick={() => {
                        setRecommendedActivity(null);
                        setSelectedActivity(
                          suggestion.name.replace(" santai", "").replace(" pemulihan", "")
                        );
                      }}
                      className="rounded-2xl bg-[#eaf3e9] p-5 text-left border border-transparent hover:border-[#167653]/30 transition-all"
                    >
                      <SuggIcon className="h-[26px] w-[26px] text-[#167653]" />
                      <strong className="mt-2.5 block text-[15px] text-[#124b39]">{suggestion.name}</strong>
                      <span className="mt-1 block text-xs font-semibold text-[#167653]">
                        {suggestion.detail}
                      </span>
                      <p className="mt-2 text-[11px] text-[#728078]">{suggestion.description}</p>
                      <span className="mt-2 block text-[11px] text-[#167653] font-medium">
                        Pilih aktivitas →
                      </span>
                    </button>
                  );
                })}
              </div>
              <p className="mt-3.5 text-[11px] text-[#728078]">
                Opsional, bukan tambahan wajib. Berhenti dan istirahat bila merasa tidak nyaman.
              </p>
            </section>
          </div>

          {/* Kolom Kanan (Hidrasi & Riwayat Minum) */}
          <div className="flex flex-col gap-5">
            {/* Widget Hidrasi */}
            <section className="rounded-[18px] border border-[#e1e7df] bg-white p-[22px] shadow-sm">
              <h2 className="text-lg font-bold text-[#124b39]">Isi ulang energimu</h2>
              <p className="mt-1 text-xs text-[#728078]">Hidrasi hari ini</p>
              {waterError && (
                <p role="alert" className="mt-2 text-xs text-red-700">
                  {waterError}
                </p>
              )}
              <div className="mt-[18px] flex items-center gap-[23px]">
                <div className="relative h-40 w-[82px] overflow-hidden rounded-[22px] border-2 border-[#c5dde3] bg-[#ecf5f7]">
                  <div
                    className="absolute bottom-0 left-0 w-full bg-[#a8ccd7] transition-all duration-300"
                    style={{ height: `${Math.max(0, Math.min(100, progress))}%` }}
                  />
                  <div className="relative p-2 text-[#4b8dab]">
                    <Droplets className="h-[25px] w-[25px]" />
                  </div>
                </div>
                <div>
                  <p className="text-[29px] font-bold text-[#124b39]">
                    {hydration.toLocaleString("id-ID")}{" "}
                    <span className="text-xs font-normal text-[#728078]">ml</span>
                  </p>
                  <p className="text-xs text-[#728078]">dari {totalWaterTarget.toLocaleString("id-ID")} ml</p>
                  <span className="mt-2 inline-block rounded-full bg-[#ecf5f7] px-2.5 py-1 text-[11px] font-semibold text-[#4b8dab]">
                    {progress}% tercapai
                  </span>
                  <p className="mt-1 text-[11px] text-[#728078]">Tersisa {remainingHydration.toLocaleString("id-ID")} ml</p>
                </div>
              </div>
              <div className="mt-5">
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs text-[#728078]">
                  <div className="flex flex-wrap items-center gap-2">
                    <span>Target hari ini</span>
                    {bonusWaterMl > 0 && (
                      <span
                        data-testid="hydration-bonus-badge"
                        className="inline-flex items-center gap-1 rounded-full bg-[#ecf5f7] px-2.5 py-0.5 text-[11px] font-semibold text-[#4b8dab]"
                      >
                        +{bonusWaterMl.toLocaleString("id-ID")} ml (Bonus Olahraga)
                      </span>
                    )}
                  </div>
                  <span className="font-semibold text-[#203d32]">{progress}%</span>
                </div>
                <div className="h-[7px] overflow-hidden rounded-full bg-[#f0f3ec]">
                  <div
                    className="h-full rounded-full bg-[#4b8dab] transition-all duration-300"
                    style={{ width: `${Math.max(0, Math.min(100, progress))}%` }}
                  />
                </div>
              </div>
              <div className="mt-4 grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={() => handleAddDrink(250)}
                  className="min-h-11 rounded-[10px] border border-[#e1e7df] text-sm font-semibold text-[#167653] hover:bg-[#f6f7f2] transition-colors"
                >
                  +250 ml
                </button>
                <button
                  type="button"
                  onClick={() => handleAddDrink(500)}
                  className="min-h-11 rounded-[10px] bg-[#167653] text-sm font-semibold text-white hover:bg-[#125c41] transition-colors"
                >
                  +500 ml
                </button>
              </div>
              <div className="mt-4 flex items-end gap-2.5">
                <label className="flex-1 text-[13px] font-semibold text-[#203d32]">
                  Jumlah lainnya
                  <span className="mt-2 flex rounded-[10px] border border-[#e1e7df] px-3.5 py-[11px] bg-white">
                    <input
                      type="number"
                      min="1"
                      value={customAmount}
                      onChange={(event) => setCustomAmount(event.target.value)}
                      className="w-full outline-none text-[#203d32]"
                    />
                    <span className="text-xs font-normal text-[#728078]">ml</span>
                  </span>
                </label>
                <button
                  type="button"
                  onClick={addCustomHydration}
                  className="min-h-11 rounded-[10px] border border-[#e1e7df] px-[18px] text-sm font-semibold text-[#167653] hover:bg-[#f6f7f2] transition-colors"
                >
                  Tambah
                </button>
              </div>
              <hr className="my-5 border-[#e1e7df]" />
              <div className="space-y-4 text-[13px] text-[#203d32]">
                <div className="flex justify-between">
                  <span>
                    <strong className="block font-semibold">Target dasar</strong>
                    <small className="text-[11px] text-[#728078]">35 ml × {userWeight} kg</small>
                  </span>
                  <strong className="font-bold">{baseWaterTarget.toLocaleString("id-ID")} ml</strong>
                </div>
                <div className="flex justify-between">
                  <span>
                    <strong className="block font-semibold">Bonus olahraga</strong>
                    <small className="text-[11px] text-[#728078]">
                      {bonusWaterMl > 0
                        ? "Kelipatan 400 ml per 30 menit aktivitas intens"
                        : "Aktivitas intens ≥30 menit belum dicatat"}
                    </small>
                  </span>
                  <strong className="font-bold text-[#167653]">
                    +{bonusWaterMl.toLocaleString("id-ID")} ml
                  </strong>
                </div>
              </div>
              <p className="mt-4 text-[10px] leading-[15px] text-[#728078]">
                Bonus 400 ml diberikan per kelipatan 30 menit untuk setiap aktivitas intens (MET ≥ 6,0).
              </p>
            </section>

            {/* Riwayat Minum */}
            <section className="rounded-[18px] border border-[#e1e7df] bg-white p-[22px] shadow-sm">
              <h2 className="text-lg font-bold text-[#124b39]">Riwayat minum</h2>
              <p className="mt-1 text-xs text-[#728078]">
                {history.length} catatan • total {hydration.toLocaleString("id-ID")} ml
              </p>
              <div className="mt-[18px] space-y-3">
                {history.map((drink, index) => (
                  <div
                    key={`${drink.time}-${index}`}
                    className="group flex items-center gap-3 rounded-xl p-2 text-xs text-[#203d32] transition-colors hover:bg-[#f8faf6]"
                  >
                    <Droplets className="h-[18px] w-[18px] text-[#4b8dab]" />
                    <span className="flex-1 font-medium">{drink.time}</span>
                    <span className="text-[13px] font-semibold">{drink.amount} ml</span>
                    <div className="flex items-center gap-1.5 opacity-80 transition-opacity group-hover:opacity-100">
                      <button
                        type="button"
                        aria-label={`Edit catatan ${drink.time}`}
                        onClick={() => openEditModal(drink, index)}
                        className="rounded-lg p-1 text-[#728078] transition-colors hover:bg-[#eaf3e9] hover:text-[#167653]"
                      >
                        <Pencil className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        aria-label={`Hapus catatan ${drink.time}`}
                        onClick={() => handleDeleteDrink(index)}
                        className="rounded-lg p-1 text-[#728078] transition-colors hover:bg-[#fee2e2] hover:text-red-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
              <hr className="my-4 border-[#e1e7df]" />
              <button
                type="button"
                onClick={undoLastDrink}
                className="text-[11px] font-semibold text-[#167653] hover:underline"
              >
                ↶ Batalkan catatan terakhir
              </button>
            </section>
          </div>
        </div>

        {/* Informasi Footer Bawah */}
        <aside className="flex items-start gap-[11px] rounded-[10px] bg-[#eaf3e9] p-3.5 text-xs text-[#124b39]">
          <Info className="h-[18px] w-[18px] shrink-0 text-[#167653]" />
          <p>
            Aktivitas tersimpan menambah sisa kalori. Hanya olahraga intens yang menambah target air (+400 ml per kelipatan 30 menit). Menghapus aktivitas juga menyesuaikan kedua target secara otomatis.
          </p>
        </aside>
      </section>

      {editingActivity && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="edit-activity-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-xs"
        >
          <div className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl">
            <h2
              id="edit-activity-title"
              className="text-base font-bold text-[#124b39]"
            >
              Edit aktivitas
            </h2>
            <p className="mt-1 text-xs text-[#728078]">
              {editingActivity.nama_aktivitas} • {editingActivity.met} MET
            </p>
            <label className="mt-4 block text-xs font-semibold text-[#203d32]">
              Durasi (menit)
              <input
                type="number"
                aria-label="Durasi aktivitas"
                min="1"
                max="360"
                value={activityEditDuration}
                onChange={(event) =>
                  setActivityEditDuration(event.target.value)
                }
                className="mt-2 w-full rounded-xl border border-[#d8e0d5] bg-[#f9faf7] px-3.5 py-2 text-sm text-[#203d32]"
              />
            </label>
            {activityError && (
              <p role="alert" className="mt-3 text-xs text-red-700">
                {activityError}
              </p>
            )}
            <div className="mt-5 flex justify-end gap-2 border-t border-[#e1e7df] pt-4">
              <button
                type="button"
                onClick={() => setEditingActivity(null)}
                className="rounded-xl border border-[#d8e0d5] px-4 py-2 text-xs font-semibold text-[#527063]"
              >
                Batal
              </button>
              <button
                type="button"
                onClick={handleSaveActivityEdit}
                className="rounded-xl bg-[#167653] px-5 py-2 text-xs font-semibold text-white"
              >
                Simpan perubahan
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal Edit Jadwal / Catatan Minum */}
      {isEditModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-xs">
          <div className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl animate-in fade-in zoom-in-95 duration-150">
            <div className="flex items-center justify-between border-b border-[#e1e7df] pb-3">
              <h3 className="text-base font-bold text-[#124b39]">Edit Catatan Minum</h3>
              <button
                type="button"
                onClick={() => setIsEditModalOpen(false)}
                className="rounded-lg p-1.5 text-[#728078] hover:bg-[#f2f5ee] hover:text-[#203d32] transition-colors"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSaveEdit();
              }}
              className="mt-4 space-y-4"
            >
              <div>
                <label className="block text-xs font-semibold text-[#203d32]">
                  Waktu Minum
                </label>
                <input
                  type="text"
                  required
                  value={editForm.time}
                  onChange={(e) =>
                    setEditForm({ ...editForm, time: e.target.value })
                  }
                  placeholder="Contoh: 08.00 WIB"
                  className="mt-1 w-full rounded-xl border border-[#d8e0d5] bg-[#f9faf7] px-3.5 py-2 text-sm text-[#203d32] focus:border-[#167653] focus:bg-white focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#203d32]">
                  Jumlah Air (ml)
                </label>
                <input
                  type="number"
                  min="10"
                  max="3000"
                  step="10"
                  required
                  value={editForm.amount}
                  onChange={(e) =>
                    setEditForm({
                      ...editForm,
                      amount: Number(e.target.value),
                    })
                  }
                  className="mt-1 w-full rounded-xl border border-[#d8e0d5] bg-[#f9faf7] px-3.5 py-2 text-sm text-[#203d32] focus:border-[#167653] focus:bg-white focus:outline-none"
                />
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {[150, 200, 250, 350, 500].map((preset) => (
                    <button
                      key={preset}
                      type="button"
                      onClick={() =>
                        setEditForm({ ...editForm, amount: preset })
                      }
                      className={`rounded-lg px-2.5 py-1 text-xs font-medium transition-colors ${
                        editForm.amount === preset
                          ? "bg-[#167653] text-white"
                          : "border border-[#d8e0d5] bg-white text-[#527063] hover:bg-[#f0f6ee]"
                      }`}
                    >
                      {preset} ml
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex items-center justify-end gap-2.5 border-t border-[#e1e7df] pt-4">
                <button
                  type="button"
                  onClick={() => setIsEditModalOpen(false)}
                  className="rounded-xl border border-[#d8e0d5] bg-white px-4 py-2 text-xs font-semibold text-[#527063] transition hover:bg-[#f6f8f4]"
                >
                  Batal
                </button>
                <button
                  type="submit"
                  className="rounded-xl bg-[#167653] px-5 py-2 text-xs font-semibold text-white transition hover:bg-[#125c41]"
                >
                  Simpan Perubahan
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Footer Hak Cipta */}
      <footer className="flex w-full items-start justify-between px-9 pb-6 pt-2 text-[10px] text-[#728078]">
        <p>FitBite mendukung kebiasaan sehat, bukan pengganti dokter atau ahli gizi.</p>
        <span>FitBite © 2026</span>
      </footer>
    </main>
  );
};

export default ActivityAndHydrationSection;
