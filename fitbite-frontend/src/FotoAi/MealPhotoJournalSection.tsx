import { useEffect, useRef, useState, type ChangeEvent, type ReactElement } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import axios from "axios";
import {
  getAuthUser,
  getAuthUserInitials,
  getNumericUserId,
} from "../utils/auth";
import type { SyncStatus } from "../utils/syncStatus";
import {
  ChevronRight,
  Bell,
  ArrowLeft,
  Info,
  Camera,
  RotateCcw,
  Upload,
  RefreshCw,
  Plus,
  Check,
  Trash2,
  Loader2,
  Sparkles,
  AlertCircle,
  X,
} from "lucide-react";

type Meal = {
  id: string;
  name: string;
  detail: string;
  portion: string;
  calories: string;
  nutrients: [string, string, string]; // [Protein, Karbo, Lemak]
  // Nilai acuan (hasil AI / input terakhir) untuk hitung proporsional saat porsi diubah
  basePortion?: string;
  baseCalories?: string;
  baseNutrients?: [string, string, string];
};

const MAX_FILE_SIZE_MB = 5;
const ALLOWED_IMAGE_TYPES = ["image/png", "image/jpeg", "image/webp"];

function parseAngka(nilai: string | number): number {
  const cocok = String(nilai).replace(",", ".").match(/-?\d+(?:\.\d+)?/);
  return cocok ? Number.parseFloat(cocok[0]) : 0;
}

function formatAngka(nilai: number): string {
  if (!Number.isFinite(nilai)) return "0";
  const dibulatkan = Math.round(nilai * 10) / 10;
  return Number.isInteger(dibulatkan) ? String(dibulatkan) : dibulatkan.toFixed(1);
}

/** Rasio perubahan porsi, mis. "10 tusuk" -> "5 tusuk" = 0.5 */
function hitungRasioPorsi(porsiLama: string, porsiBaru: string): number | null {
  const lama = parseAngka(porsiLama);
  const baru = parseAngka(porsiBaru);
  if (lama <= 0 || baru <= 0) return null;
  return baru / lama;
}

const initialMeals: Meal[] = [
  {
    id: "1",
    name: "Nasi merah",
    detail: "Matang",
    portion: "150 g",
    calories: "165",
    nutrients: ["4", "35", "1"],
  },
  {
    id: "2",
    name: "Ayam panggang",
    detail: "Dengan bumbu",
    portion: "120 g",
    calories: "220",
    nutrients: ["26", "0", "12"],
  },
  {
    id: "3",
    name: "Tempe panggang",
    detail: "2 potong kecil",
    portion: "75 g",
    calories: "145",
    nutrients: ["10", "12", "5"],
  },
  {
    id: "4",
    name: "Sayur bening",
    detail: "1 mangkuk",
    portion: "150 g",
    calories: "70",
    nutrients: ["2", "18", "1"],
  },
];

const mealTypes = ["Sarapan", "Makan siang", "Makan malam", "Camilan"];

export const MealPhotoJournalSection = (): ReactElement => {
  const navigate = useNavigate();
  const location = useLocation();
  const navState = location.state as {
    selectedDate?: string;
    selectedMealType?: string;
  } | null;
  const authUser = getAuthUser();
  const numericUserId = getNumericUserId(authUser);
  const userInitials = getAuthUserInitials(authUser);
  const initialMealType =
    navState?.selectedMealType && mealTypes.includes(navState.selectedMealType)
      ? navState.selectedMealType
      : "Makan siang";
  const [selectedMealType, setSelectedMealType] = useState(initialMealType);
  const [checked, setChecked] = useState(false);
  const [saved, setSaved] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [syncStatus, setSyncStatus] = useState<SyncStatus>("Belum disinkronkan");
  const [rows, setRows] = useState<Meal[]>(initialMeals);
  
  // Tanggal & waktu default otomatis mengikuti hari dan jam saat ini (zona waktu lokal)
  const now = new Date();
  const todayDateStr = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
  const initialDate =
    navState?.selectedDate && /^\d{4}-\d{2}-\d{2}$/.test(navState.selectedDate)
      ? navState.selectedDate
      : todayDateStr;
  const currentTimeStr = now.toTimeString().slice(0, 5);
  const [entryDate, setEntryDate] = useState(initialDate);
  const [entryTime, setEntryTime] = useState(currentTimeStr);

  const [photoPreview, setPhotoPreview] = useState<string>(
    "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=800&q=80"
  );
  const [photoInfo, setPhotoInfo] = useState({
    name: "makan-siang.jpg",
    size: "2,4 MB",
    isSample: true,
  });

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [analysisSuccess, setAnalysisSuccess] = useState<string | null>(null);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [isCameraActive, setIsCameraActive] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const hentikanKamera = () => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    setIsCameraActive(false);
  };

  useEffect(() => {
    return () => {
      streamRef.current?.getTracks().forEach((track) => track.stop());
    };
  }, []);

  useEffect(() => {
    if (!isCameraActive || !streamRef.current || !videoRef.current) return;
    const videoEl = videoRef.current;
    videoEl.srcObject = streamRef.current;
    void videoEl.play().catch(() => undefined);
  }, [isCameraActive]);

  const bukaKamera = async () => {
    setCameraError(null);
    setAnalysisError(null);
    try {
      const mediaDevices = navigator.mediaDevices;
      if (!mediaDevices?.getUserMedia) {
        throw new Error("Kamera tidak tersedia");
      }
      let stream: MediaStream;
      try {
        stream = await mediaDevices.getUserMedia({
          video: { facingMode: { ideal: "environment" } },
        });
      } catch {
        stream = await mediaDevices.getUserMedia({ video: true });
      }
      streamRef.current = stream;
      setIsCameraActive(true);
    } catch {
      setCameraError(
        "Izin kamera ditolak. Gunakan tombol Unggah foto untuk memilih dari galeri/penyimpanan."
      );
      setIsCameraActive(false);
    }
  };

  const ambilFotoKamera = () => {
    const video = videoRef.current;
    if (!video || video.readyState < 2 || video.videoWidth === 0) {
      setCameraError("Kamera masih menyiapkan gambar. Tunggu sebentar lalu coba klik Ambil Foto lagi.");
      return;
    }

    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d")?.drawImage(video, 0, 0, canvas.width, canvas.height);

    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        const file = new File([blob], "kamera.jpg", { type: "image/jpeg" });
        hentikanKamera();
        setSelectedFile(file);
        setPhotoPreview(URL.createObjectURL(file));
        setPhotoInfo({
          name: file.name,
          size: `${(file.size / (1024 * 1024)).toFixed(1).replace(".", ",")} MB`,
          isSample: false,
        });
        analyzePhoto(file);
      },
      "image/jpeg",
      0.9
    );
  };

  const analyzePhoto = async (file: File) => {
    setIsAnalyzing(true);
    setSyncStatus("Memuat data");
    setAnalysisError(null);
    setAnalysisSuccess(null);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await axios.post("http://localhost:8000/api/ai/food-snap", formData, {
        headers: { "Content-Type": "multipart/form-data" },
        timeout: 45000,
      });

      if (response.data && response.data.items && response.data.items.length > 0) {
        setRows(response.data.items);
        setAnalysisSuccess(`AI Vision berhasil mengenali ${response.data.items.length} komponen makanan dari foto!`);
      } else {
        setAnalysisError("AI tidak mendeteksi komponen makanan yang jelas. Silakan coba foto lain atau input manual.");
      }
      setSyncStatus("Data tersinkron");
    } catch (err: any) {
      setSyncStatus("Gagal sinkron");
      console.error("Error analyzing photo with 9Router AI:", err);
      const detailMsg =
        err?.response?.data?.detail ||
        "Gagal terhubung ke service AI (port 8000). Pastikan server Python FastAPI sudah aktif.";
      setAnalysisError(detailMsg);
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleFileUpload = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setAnalysisError(null);
    setAnalysisSuccess(null);

    // Validasi format berkas (TC-PBI19-002)
    if (!ALLOWED_IMAGE_TYPES.includes(file.type)) {
      setAnalysisError(
        "Format berkas tidak didukung. Harap unggah foto berekstensi .jpg, .jpeg, atau .png"
      );
      e.target.value = "";
      return;
    }

    // Validasi ukuran berkas maksimal 5 MB (TC-PBI19-003)
    if (file.size > MAX_FILE_SIZE_MB * 1024 * 1024) {
      setAnalysisError(
        `Ukuran foto terlalu besar (maksimal ${MAX_FILE_SIZE_MB} MB). Kompres foto terlebih dahulu.`
      );
      e.target.value = "";
      return;
    }

    setSelectedFile(file);
    const url = URL.createObjectURL(file);
    setPhotoPreview(url);
    setPhotoInfo({
      name: file.name,
      size: `${(file.size / (1024 * 1024)).toFixed(1).replace(".", ",")} MB`,
      isSample: false,
    });
    // Trigger AI Vision recognition
    analyzePhoto(file);
  };

  const handleRetry = () => {
    if (selectedFile) {
      analyzePhoto(selectedFile);
    } else {
      fileInputRef.current?.click();
    }
  };

  const extractBasisGram = (portionText: string): number => {
    const text = String(portionText || "").toLowerCase();
    if (/\b\d+(?:[.,]\d+)?\s*(?:g|gr|gram|ml)\b/.test(text)) {
      const gram = parseAngka(text);
      if (gram > 0) return gram;
    }
    return 100;
  };

  const handleSaveToJournal = async () => {
    if (rows.length === 0 || isSaving) return;

    setIsSaving(true);
    setAnalysisError(null);
    const numericUserId = getNumericUserId(getAuthUser());

    try {
      // 1. Simpan ke Backend FastAPI (tabel food_logs per user & tanggal)
      await axios.post("http://127.0.0.1:8000/api/meals/log", {
        id_user: numericUserId,
        date: entryDate,
        meal_slot: selectedMealType,
        time: `${entryTime} WIB`,
        method: "foto_ai",
        items: rows.map((r) => ({
          name: r.name,
          detail: r.detail,
          portion: r.portion,
          calories: r.calories,
          nutrients: r.nutrients,
        })),
      });
      setSyncStatus("Data tersimpan");
      window.dispatchEvent(new Event("fitbite-dashboard-refresh"));
    } catch (err) {
      setSyncStatus("Gagal sinkron");
      console.warn("Gagal simpan ke backend /api/food-logs, fallback ke storage lokal:", err);
      setAnalysisError("Gagal menyimpan ke server. Data disimpan sementara secara lokal.");
    } finally {
      setIsSaving(false);
    }

    setSaved(true);

    const newEntry = {
      name: selectedMealType,
      time: `${entryTime} WIB`,
      calories: `${Math.round(totalCalories)} kkal`,
      items: rows.map((r) => ({
        name: r.name,
        detail: `${r.portion} • ${r.detail}`,
        calories: r.calories,
        nutrients: r.nutrients.map((nilai) => Number(parseAngka(nilai))),
      })),
      macros: `Protein ${Math.round(totalProtein)} g  ·  Karbo ${Math.round(totalCarb)} g  ·  Lemak ${Math.round(totalFat)} g`,
      updatedAt: new Date().toISOString(),
    };

    try {
      // Halaman jurnal membaca key per tanggal: fitbite_journal_slots_<tanggal>
      localStorage.setItem("fitbite_journal_date", entryDate);
      localStorage.setItem("fitbite_journal_active_date", entryDate);
      const storageKey = `fitbite_journal_slots_${entryDate}`;
      const existingStr = localStorage.getItem(storageKey);
      const existing = existingStr ? JSON.parse(existingStr) : {};
      existing[selectedMealType] = newEntry;
      localStorage.setItem(storageKey, JSON.stringify(existing));
    } catch (err) {
      console.error("Gagal menyimpan ke localStorage:", err);
    }

    setTimeout(() => {
      navigate("/jurnal-makanan", { state: { selectedDate: entryDate } });
    }, 600);
  };

  const updateMeal = (
    id: string,
    field: "portion" | "calories" | "name" | "detail",
    value: string
  ) => {
    setRows((current) =>
      current.map((item) => {
        if (item.id !== id) return item;

        const basePortion = item.basePortion ?? item.portion;
        const baseCalories = item.baseCalories ?? item.calories;
        const baseNutrients = item.baseNutrients ?? item.nutrients;

        // Porsi berubah -> kalori & makronutrien dihitung proporsional dari acuan
        if (field === "portion") {
          const rasio = hitungRasioPorsi(basePortion, value);
          if (rasio === null) {
            return {
              ...item,
              portion: value,
              basePortion,
              baseCalories,
              baseNutrients,
            };
          }
          return {
            ...item,
            portion: value,
            basePortion,
            baseCalories,
            baseNutrients,
            calories: formatAngka(parseAngka(baseCalories) * rasio),
            nutrients: baseNutrients.map((nilai) =>
              formatAngka(parseAngka(nilai) * rasio)
            ) as [string, string, string],
          };
        }

        // Nilai kalori dikoreksi manual -> jadikan acuan baru pada porsi saat ini
        if (field === "calories") {
          return {
            ...item,
            calories: value,
            basePortion: item.portion,
            baseCalories: value,
            baseNutrients,
          };
        }

        return { ...item, [field]: value };
      })
    );
  };

  const updateNutrient = (
    id: string,
    nutrientIndex: number,
    value: string
  ) => {
    setRows((current) =>
      current.map((item) => {
        if (item.id !== id) return item;
        const newNutrients = [...item.nutrients] as [string, string, string];
        newNutrients[nutrientIndex] = value;
        return {
          ...item,
          nutrients: newNutrients,
          basePortion: item.portion,
          baseCalories: item.calories,
          baseNutrients: newNutrients,
        };
      })
    );
  };

  const deleteMeal = (id: string) => {
    setRows((current) => current.filter((item) => item.id !== id));
  };

  const addMeal = () => {
    const newId = String(Date.now());
    setRows((current) => [
      ...current,
      {
        id: newId,
        name: "Komponen baru",
        detail: "Belum diatur",
        portion: "100 g",
        calories: "100",
        nutrients: ["5", "15", "2"],
      },
    ]);
  };

  // Hitung total ringkasan
  const totalCalories = rows.reduce((acc, row) => acc + (parseFloat(row.calories) || 0), 0);
  const totalProtein = rows.reduce((acc, row) => acc + (parseFloat(row.nutrients[0]) || 0), 0);
  const totalCarb = rows.reduce((acc, row) => acc + (parseFloat(row.nutrients[1]) || 0), 0);
  const totalFat = rows.reduce((acc, row) => acc + (parseFloat(row.nutrients[2]) || 0), 0);

  return (
    <main className="relative flex h-screen min-h-0 min-w-0 flex-1 flex-col overflow-y-auto bg-[#f8faf6]">
      {/* Top Header Navbar */}
      <header className="sticky top-0 z-10 flex h-16 w-full shrink-0 items-center justify-between border-b border-[#e1e7df] bg-white px-8">
        <nav aria-label="Breadcrumb" className="inline-flex items-center gap-2 text-xs">
          <span className="text-[#728078]">Ruang sehat</span>
          <ChevronRight className="h-3.5 w-3.5 text-[#728078]" />
          <strong className="font-semibold text-[#203d32]">Jurnal makanan</strong>
        </nav>
        <div className="inline-flex items-center gap-4">
          <span className="rounded-full bg-[#f0f3ec] px-3 py-1 font-semibold text-[11px] text-[#728078]">
            {syncStatus}
          </span>
          <button
            type="button"
            aria-label="Notifikasi"
            className="relative inline-flex h-8 w-8 items-center justify-center rounded-lg text-[#728078] hover:bg-[#f0f3ec] hover:text-[#203d32]"
          >
            <Bell className="h-4 w-4" />
            <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-[#167653]" />
          </button>
          <div
            aria-label={`Profil ${userInitials}`}
            className="flex h-8 w-8 items-center justify-center rounded-full bg-[#dcebb2] font-bold text-xs text-[#203d32]"
          >
            {userInitials}
          </div>
        </div>
      </header>

      {/* Main Content Area */}
      <div className="flex w-full flex-col gap-6 p-8">
        {/* Title and Back Button */}
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-col gap-1">
            <span className="font-bold text-[11px] tracking-wider uppercase text-[#167653]">
              JURNAL MAKANAN / FOTO AI
            </span>
            <h1 className="font-bold text-2xl tracking-tight text-[#203d32]">
              Kenali isi piringmu.
            </h1>
            <p className="font-normal text-xs text-[#728078]">
              Senin, 19 Oktober 2026 • 12.25 WIB · Tinjauan makan siang sebelum disimpan
            </p>
          </div>
          <button
            type="button"
            onClick={() => navigate("/jurnal-makanan")}
            className="inline-flex items-center gap-2 rounded-xl border border-[#e1e7df] bg-white px-4 py-2.5 font-semibold text-xs text-[#167653] transition-colors hover:bg-[#f8faf6]"
          >
            <ArrowLeft className="h-4 w-4" />
            <span>Kembali ke jurnal</span>
          </button>
        </div>

        {/* Info Banner Alert */}
        <aside className="flex items-start gap-3 rounded-xl bg-[#eaf3e9] p-4 text-[#124b39]">
          <Info className="h-5 w-5 shrink-0 text-[#167653]" />
          <p className="text-xs leading-relaxed">
            Ini estimasi AI, bukan pengukuran pasti. Periksa jenis makanan, porsi, minyak, dan saus sebelum menyimpan. Kamu bisa mengubah semua nilai.
          </p>
        </aside>

        {analysisError && (
          <div className="flex items-center gap-3 rounded-xl bg-red-50 p-4 text-xs text-red-700 border border-red-200">
            <AlertCircle className="h-5 w-5 shrink-0 text-red-600" />
            <p>{analysisError}</p>
          </div>
        )}

        {analysisSuccess && (
          <div className="flex items-center gap-3 rounded-xl bg-emerald-50 p-4 text-xs text-emerald-800 border border-emerald-200">
            <Sparkles className="h-5 w-5 shrink-0 text-emerald-600" />
            <p className="font-medium">{analysisSuccess}</p>
          </div>
        )}

        {/* 2-Column Layout */}
        <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-12">
          {/* Kolom Kiri: Foto Makanan & Bantuan */}
          <section className="flex flex-col gap-5 lg:col-span-5">
            {/* Kartu Foto Makanan */}
            <article className="flex flex-col gap-4 rounded-2xl border border-[#e1e7df] bg-white p-5">
              <h2 className="font-bold text-base text-[#203d32]">Foto makananmu</h2>
              <div className="flex flex-col gap-2">
                {isCameraActive ? (
                  <div className="relative h-64 w-full overflow-hidden rounded-xl bg-black">
                    <video
                      ref={videoRef}
                      className="h-full w-full object-cover"
                      autoPlay
                      muted
                      playsInline
                      aria-label="Pratinjau kamera"
                    />
                    <div className="absolute inset-x-0 bottom-0 flex items-center justify-center gap-2 bg-black/50 p-3">
                      <button
                        type="button"
                        onClick={ambilFotoKamera}
                        className="inline-flex items-center gap-2 rounded-lg bg-[#167653] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#125f43]"
                      >
                        <Camera className="h-4 w-4" />
                        <span>Ambil Foto</span>
                      </button>
                      <button
                        type="button"
                        onClick={hentikanKamera}
                        className="inline-flex items-center gap-2 rounded-lg bg-white/90 px-3 py-2 text-xs font-semibold text-[#203d32] transition-colors hover:bg-white"
                      >
                        <X className="h-4 w-4" />
                        <span>Batal</span>
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="relative h-64 w-full overflow-hidden rounded-xl bg-[#f0f3ec]">
                    <img
                      className={`h-full w-full object-cover transition-all ${isAnalyzing ? "scale-105 filter blur-[2px]" : ""}`}
                      src={photoPreview}
                      alt="Foto hidangan makan siang"
                    />
                    {isAnalyzing && (
                      <div className="absolute inset-0 flex flex-col items-center justify-center gap-2.5 bg-black/50 backdrop-blur-[2px] text-white p-4 text-center z-10 transition-all">
                        <Loader2 className="h-9 w-9 animate-spin text-[#dcebb2]" />
                        <div className="flex flex-col gap-0.5">
                          <span className="text-sm font-bold">Menganalisis piringmu...</span>
                          <span className="text-[11px] text-[#e1ede0]">
                            Model AI sedang mendeteksi komponen makanan & nutrisi
                          </span>
                        </div>
                      </div>
                    )}
                  </div>
                )}
                {cameraError && (
                  <div
                    role="alert"
                    className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-[11px] text-red-700"
                  >
                    <AlertCircle className="h-4 w-4 shrink-0 text-red-600" />
                    <p>{cameraError}</p>
                  </div>
                )}
                <div className="flex items-center justify-between pt-1 text-xs">
                  <span className="text-[#728078]">
                    {photoInfo.name} • {photoInfo.size}
                  </span>
                  {photoInfo.isSample && (
                    <span className="rounded-full bg-[#f0f3ec] px-2.5 py-0.5 font-semibold text-[10px] text-[#728078]">
                      Foto contoh
                    </span>
                  )}
                </div>
              </div>

              {/* Tombol Aksi Foto */}
              <div className="grid grid-cols-2 gap-3 pt-1">
                <button
                  type="button"
                  disabled={isAnalyzing}
                  onClick={bukaKamera}
                  className="inline-flex items-center justify-center gap-2 rounded-xl border border-[#e1e7df] bg-white px-3 py-2.5 font-semibold text-xs text-[#167653] transition-colors hover:bg-[#f8faf6] disabled:opacity-50"
                >
                  <Camera className="h-3.5 w-3.5" />
                  <span>Gunakan Kamera</span>
                </button>
                <button
                  type="button"
                  disabled={isAnalyzing}
                  onClick={() => fileInputRef.current?.click()}
                  className="inline-flex items-center justify-center gap-2 rounded-xl border border-[#e1e7df] bg-white px-3 py-2.5 font-semibold text-xs text-[#167653] transition-colors hover:bg-[#f8faf6] disabled:opacity-50"
                >
                  {isAnalyzing ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Upload className="h-3.5 w-3.5" />
                  )}
                  <span>Unggah foto</span>
                </button>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  className="hidden"
                  onChange={handleFileUpload}
                  aria-label="Unggah foto makanan"
                />
              </div>
              <p className="text-[11px] leading-relaxed text-[#728078]">
                Kamera tidak tersedia atau izin ditolak? Unggah foto dari perangkat. Format JPG/PNG, maksimal 5 MB.
              </p>
            </article>

            {/* Kartu Bantuan Hasil Belum Sesuai */}
            <article className="flex flex-col gap-3.5 rounded-2xl border border-[#e1e7df] bg-white p-5">
              <h2 className="font-bold text-base text-[#203d32]">Hasil belum sesuai?</h2>
              <p className="text-xs leading-relaxed text-[#728078]">
                Jika makanan tidak terdeteksi, gunakan foto yang lebih terang dan ambil dari atas. Tak perlu menunggu AI untuk tetap mencatat.
              </p>
              <div className="grid grid-cols-2 gap-3 pt-1">
                <button
                  type="button"
                  disabled={isAnalyzing}
                  onClick={handleRetry}
                  className="inline-flex items-center justify-center gap-2 rounded-xl border border-[#e1e7df] bg-white px-3 py-2.5 font-semibold text-xs text-[#167653] transition-colors hover:bg-[#f8faf6] disabled:opacity-50"
                >
                  {isAnalyzing ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <RefreshCw className="h-3.5 w-3.5" />
                  )}
                  <span>Coba lagi</span>
                </button>
                <button
                  type="button"
                  onClick={addMeal}
                  className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#eaf3e9] px-3 py-2.5 font-semibold text-xs text-[#167653] transition-colors hover:bg-[#dcebb2]"
                >
                  <Plus className="h-3.5 w-3.5" />
                  <span>Quick Add</span>
                </button>
              </div>
            </article>

            <p className="text-[11px] leading-relaxed text-[#728078]">
              Integrasi aktif dengan Gemini Vision AI (gemini-2.5-flash). Setiap komponen makanan dideteksi secara langsung dari citra piring.
            </p>
          </section>

          {/* Kolom Kanan: Rincian Nutrisi & Konfirmasi Simpan */}
          <section className="flex flex-col gap-5 lg:col-span-7">
            {/* Tabel Komponen Terdeteksi */}
            <article className="flex flex-col gap-4 rounded-2xl border border-[#e1e7df] bg-white p-6">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="font-bold text-base text-[#203d32]">
                    {rows.length} komponen terdeteksi
                  </h2>
                  <p className="text-xs text-[#728078]">
                    Ubah porsi dan nutrisi jika berbeda dengan isi piringmu.
                  </p>
                </div>
                {isAnalyzing && (
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-[#eaf3e9] px-3 py-1 text-xs font-semibold text-[#167653] animate-pulse">
                    <Sparkles className="h-3.5 w-3.5" />
                    Memindai AI...
                  </span>
                )}
              </div>

              {/* Table Header */}
              <div className="grid grid-cols-12 gap-2 text-[11px] font-semibold text-[#728078] pb-1 border-b border-[#e1e7df]">
                <span className="col-span-5">MAKANAN</span>
                <span className="col-span-2 text-center">PORSI</span>
                <span className="col-span-2 text-center">KKAL</span>
                <span className="col-span-3 text-center">P / K / L (g)</span>
              </div>

              {/* List of Meal Rows */}
              <div className="flex flex-col gap-3">
                {rows.map((meal) => (
                  <div
                    key={meal.id}
                    className="group grid grid-cols-12 items-center gap-2 rounded-lg p-1 hover:bg-[#f8faf6]"
                  >
                    {/* Nama Makanan & Detail */}
                    <div className="col-span-5 flex flex-col min-w-0 pr-1">
                      <input
                        type="text"
                        value={meal.name}
                        onChange={(e) => updateMeal(meal.id, "name", e.target.value)}
                        className="truncate font-semibold text-xs text-[#203d32] bg-transparent outline-none focus:text-[#167653]"
                      />
                      <input
                        type="text"
                        value={meal.detail}
                        onChange={(e) => updateMeal(meal.id, "detail", e.target.value)}
                        className="truncate text-[10px] text-[#728078] bg-transparent outline-none"
                      />
                    </div>

                    {/* Porsi */}
                    <div className="col-span-2">
                      <input
                        type="text"
                        value={meal.portion}
                        onChange={(e) => updateMeal(meal.id, "portion", e.target.value)}
                        aria-label={`${meal.name} porsi`}
                        className="w-full rounded-md border border-[#e1e7df] bg-white px-2 py-1.5 text-center text-xs text-[#203d32] outline-none focus:border-[#167653]"
                      />
                    </div>

                    {/* Kalori */}
                    <div className="col-span-2">
                      <input
                        type="text"
                        value={meal.calories}
                        onChange={(e) => updateMeal(meal.id, "calories", e.target.value)}
                        aria-label={`${meal.name} kalori`}
                        className="w-full rounded-md border border-[#e1e7df] bg-white px-2 py-1.5 text-center text-xs text-[#203d32] outline-none focus:border-[#167653]"
                      />
                    </div>

                    {/* Nutrisi [P / K / L] & Tombol Hapus */}
                    <div className="col-span-3 flex items-center gap-1">
                      {meal.nutrients.map((nutrient, idx) => (
                        <input
                          key={idx}
                          type="text"
                          value={nutrient}
                          onChange={(e) => updateNutrient(meal.id, idx, e.target.value)}
                          aria-label={`${meal.name} ${["protein", "karbohidrat", "lemak"][idx]}`}
                          className="w-full rounded-md border border-[#e1e7df] bg-white px-1 py-1.5 text-center text-xs text-[#203d32] outline-none focus:border-[#167653]"
                        />
                      ))}
                      <button
                        type="button"
                        onClick={() => deleteMeal(meal.id)}
                        title="Hapus baris"
                        className="opacity-0 group-hover:opacity-100 p-1 text-[#728078] hover:text-red-500 transition-opacity"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              <p className="text-[10px] text-[#728078]">
                P = protein · K = karbohidrat · L = lemak. Ketuk nilai untuk mengoreksi.
              </p>

              <div className="h-px w-full bg-[#e1e7df]" />

              <div className="flex items-center justify-between text-xs">
                <button
                  type="button"
                  onClick={addMeal}
                  className="font-semibold text-[#167653] hover:underline"
                >
                  + Tambah komponen yang terlewat
                </button>
                <span className="text-[11px] text-[#728078]">
                  Hapus item: arahkan kursor ke baris → ketuk ikon hapus
                </span>
              </div>
            </article>

            {/* Total Estimasi Ringkasan */}
            <article className="flex flex-col gap-4 rounded-2xl bg-[#eaf3e9] p-5">
              <div className="flex items-center justify-between">
                <h2 className="font-bold text-base text-[#203d32]">Total estimasi</h2>
                <span className="rounded-full bg-[#dcebb2] px-2.5 py-0.5 font-semibold text-[11px] text-[#167653]">
                  Belum masuk jurnal
                </span>
              </div>
              <div className="grid grid-cols-4 gap-4">
                <div className="flex flex-col">
                  <span className="text-xs text-[#728078]">Energi</span>
                  <strong className="font-bold text-lg text-[#203d32]">
                    {Math.round(totalCalories)} kkal
                  </strong>
                </div>
                <div className="flex flex-col">
                  <span className="text-xs text-[#728078]">Protein</span>
                  <strong className="font-bold text-lg text-[#203d32]">
                    {Math.round(totalProtein)} g
                  </strong>
                </div>
                <div className="flex flex-col">
                  <span className="text-xs text-[#728078]">Karbo</span>
                  <strong className="font-bold text-lg text-[#203d32]">
                    {Math.round(totalCarb)} g
                  </strong>
                </div>
                <div className="flex flex-col">
                  <span className="text-xs text-[#728078]">Lemak</span>
                  <strong className="font-bold text-lg text-[#203d32]">
                    {Math.round(totalFat)} g
                  </strong>
                </div>
              </div>
            </article>

            {/* Form Simpan Sebagai */}
            <article className="flex flex-col gap-5 rounded-2xl border border-[#e1e7df] bg-white p-6">
              <h2 className="font-bold text-base text-[#203d32]">Simpan sebagai</h2>

              {/* Meal Types Tabs */}
              <div
                role="tablist"
                aria-label="Jenis waktu makan"
                className="flex items-center gap-1 rounded-xl bg-[#f0f3ec] p-1"
              >
                {mealTypes.map((type) => (
                  <button
                    key={type}
                    type="button"
                    role="tab"
                    aria-selected={selectedMealType === type}
                    onClick={() => setSelectedMealType(type)}
                    className={`flex-1 rounded-lg py-2 text-center text-xs font-medium transition-colors ${
                      selectedMealType === type
                        ? "bg-white font-bold text-[#167653] shadow-xs"
                        : "text-[#728078] hover:text-[#203d32]"
                    }`}
                  >
                    {type}
                  </button>
                ))}
              </div>

              {/* Input Tanggal & Waktu */}
              <div className="grid grid-cols-2 gap-4">
                <label className="flex flex-col gap-1.5 cursor-pointer">
                  <span className="font-semibold text-xs text-[#203d32]">Tanggal</span>
                  <div className="flex items-center gap-2 rounded-xl border border-[#e1e7df] bg-white px-3.5 py-2.5">
                    <input
                      type="date"
                      value={entryDate}
                      onChange={(e) => setEntryDate(e.target.value)}
                      aria-label="Tanggal makan"
                      className="w-full bg-transparent text-xs text-[#203d32] outline-none cursor-pointer"
                    />
                  </div>
                </label>
                <label className="flex flex-col gap-1.5 cursor-pointer">
                  <span className="font-semibold text-xs text-[#203d32]">Waktu makan</span>
                  <div className="flex items-center gap-2 rounded-xl border border-[#e1e7df] bg-white px-3.5 py-2.5">
                    <input
                      type="time"
                      value={entryTime}
                      onChange={(e) => setEntryTime(e.target.value)}
                      aria-label="Waktu makan"
                      className="w-full bg-transparent text-xs text-[#203d32] outline-none cursor-pointer"
                    />
                    <span className="text-xs text-[#728078]">WIB</span>
                  </div>
                </label>
              </div>

              {/* Checkbox Konfirmasi */}
              <label className="flex items-center gap-2 text-xs text-[#728078] cursor-pointer">
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={(e) => setChecked(e.target.checked)}
                  className="h-4 w-4 rounded accent-[#167653]"
                />
                <span>Saya sudah meninjau porsi dan estimasi nutrisi.</span>
              </label>

              {/* Submit Button */}
              <button
                type="button"
                disabled={!checked || isAnalyzing || isSaving || rows.length === 0}
                onClick={handleSaveToJournal}
                className="flex items-center justify-center gap-2 rounded-xl bg-[#167653] px-4 py-3 font-semibold text-xs text-white transition-opacity disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Check className="h-4 w-4" />
                <span>
                  {isSaving
                    ? "Menyimpan ke jurnal..."
                    : saved
                      ? "Tersimpan di jurnal! Mengalihkan..."
                      : "Simpan ke jurnal"}
                </span>
              </button>
            </article>
          </section>
        </div>
      </div>

      {/* Footer Info */}
      <footer className="mt-auto flex w-full items-center justify-between border-t border-[#e1e7df] bg-white px-8 py-4 text-[11px] text-[#728078]">
        <p>FitBite mendukung kebiasaan sehat, bukan pengganti dokter atau ahli gizi.</p>
        <span>FitBite © 2026</span>
      </footer>
    </main>
  );
};
