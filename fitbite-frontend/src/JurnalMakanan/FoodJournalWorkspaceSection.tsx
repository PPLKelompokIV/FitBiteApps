import { useState, useEffect, type ReactElement } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import axios from "axios";
import {
  getAuthUser,
  getNumericUserId,
} from "../utils/auth";
import type { SyncStatus } from "../utils/syncStatus";
import { BarcodeScannerPanel } from "./BarcodeScannerPanel";
import { MemberHeaderActions } from "../components/MemberHeaderActions";
import { QuickAddFoodForm } from "./QuickAddFoodForm";
import { resolveMenuImage } from "./menuImages";
import fotoHidangan from "../assets/foto-hidangan.png";
import fotoHidangan2 from "../assets/foto-hidangan-2.png";
import fotoHidangan3 from "../assets/foto-hidangan-3.png";
import {
  ChevronRight,
  ChevronDown,
  Calendar,
  Pencil,
  Search,
  CheckCircle2,
  Plus,
  Camera,
  Sparkles,
  Trash2,
  Check,
  X,
  AlertTriangle,
  Loader2,
} from "lucide-react";

type MealItem = {
  id_food_log?: number;
  name: string;
  detail: string;
  calories: string;
  nutrients?: [number, number, number]; // [Protein (g), Karbo (g), Lemak (g)]
};

type Meal = {
  name: string;
  time: string;
  calories: string;
  items: MealItem[];
  macros: string;
};

type CatalogFoodItem = {
  id_catalog: string | number;
  name: string;
  category: string;
  servingLabel?: string;
  baseGram: number;
  calPer100g: number;
  protPer100g: number;
  carbPer100g: number;
  fatPer100g: number;
  source?: string;
  verified: boolean;
};

const catalogCategories = [
  "Semua",
  "Pokok",
  "Lauk",
  "Sayur",
  "Buah",
  "Camilan",
];

const catalogSourceFilters = [
  { key: "semua", label: "Semua makanan" },
  { key: "terverifikasi", label: "Terverifikasi" },
  { key: "sering_dicatat", label: "Sering dicatat" },
] as const;

const calorieFilterOptions = [
  { value: "all", label: "Semua kalori" },
  { value: "low", label: "< 100 kkal / 100 g" },
  { value: "medium", label: "100 - 200 kkal / 100 g" },
  { value: "high", label: "> 200 kkal / 100 g" },
] as const;

const fallbackCatalogFoods: CatalogFoodItem[] = [
  {
    id_catalog: "a0000001-0000-0000-0000-000000000002",
    name: "Nasi Merah",
    category: "Pokok",
    servingLabel: "1 piring sedang (100g)",
    baseGram: 100,
    calPer100g: 111,
    protPer100g: 2.6,
    carbPer100g: 23.0,
    fatPer100g: 0.9,
    source: "Katalog Lokal",
    verified: true,
  },
  {
    id_catalog: "a0000001-0000-0000-0000-000000000001",
    name: "Nasi Putih",
    category: "Pokok",
    servingLabel: "1 piring sedang (100g)",
    baseGram: 100,
    calPer100g: 130,
    protPer100g: 2.7,
    carbPer100g: 28.2,
    fatPer100g: 0.3,
    source: "Katalog Lokal",
    verified: true,
  },
];

const SLOT_NORMALIZATION_MAP: Record<string, string> = {
  sarapan: "Sarapan",
  pagi: "Sarapan",
  "makan siang": "Makan siang",
  siang: "Makan siang",
  "makan malam": "Makan malam",
  malam: "Makan malam",
  camilan: "Camilan",
  snack: "Camilan",
  "snack (camilan)": "Camilan",
  "camilan / snack": "Camilan",
};

function normalizeSlotName(rawSlot: string): string {
  const key = (rawSlot || "").trim().toLowerCase();
  return SLOT_NORMALIZATION_MAP[key] || "Makan siang";
}

function recalculateMealSlot(meal: Meal, items: MealItem[]): Meal {
  let totalCal = 0;
  let totalP = 0;
  let totalK = 0;
  let totalL = 0;

  items.forEach((it) => {
    totalCal += Math.max(0, parseFloat(it.calories) || 0);
    if (it.nutrients && it.nutrients.length === 3) {
      totalP += Math.max(0, Number(it.nutrients[0]) || 0);
      totalK += Math.max(0, Number(it.nutrients[1]) || 0);
      totalL += Math.max(0, Number(it.nutrients[2]) || 0);
    }
  });

  return {
    ...meal,
    items,
    calories: `${Math.round(totalCal)} kkal`,
    macros: `Protein ${Math.round(totalP)} g  ·  Karbo ${Math.round(totalK)} g  ·  Lemak ${Math.round(totalL)} g`,
  };
}

// Data Default Hari Ini (Total 1.350 kkal)
const defaultTodayMeals: Meal[] = [
  {
    name: "Sarapan",
    time: "07.30 WIB",
    calories: "350 kkal",
    items: [
      {
        name: "Oat matang",
        detail: "1 mangkuk • 200 g",
        calories: "200",
        nutrients: [10, 27, 5],
      },
      {
        name: "Pisang",
        detail: "1 buah kecil • 100 g",
        calories: "90",
        nutrients: [1, 23, 0],
      },
      {
        name: "Yoghurt tawar",
        detail: "100 g",
        calories: "60",
        nutrients: [9, 0, 3],
      },
    ],
    macros: "Protein 20 g  ·  Karbo 50 g  ·  Lemak 8 g",
  },
  {
    name: "Makan siang",
    time: "12.30 WIB",
    calories: "600 kkal",
    items: [
      {
        name: "Nasi merah",
        detail: "150 g",
        calories: "165",
        nutrients: [4, 35, 1],
      },
      {
        name: "Ayam panggang",
        detail: "120 g",
        calories: "220",
        nutrients: [26, 0, 12],
      },
      {
        name: "Tempe panggang",
        detail: "75 g",
        calories: "145",
        nutrients: [10, 12, 5],
      },
      {
        name: "Sayur bening",
        detail: "1 mangkuk • 150 g",
        calories: "70",
        nutrients: [2, 18, 1],
      },
    ],
    macros: "Protein 42 g  ·  Karbo 65 g  ·  Lemak 19 g",
  },
  {
    name: "Makan malam",
    time: "18.00 WIB",
    calories: "250 kkal",
    items: [
      {
        name: "Sup sayur",
        detail: "1 mangkuk • 250 g",
        calories: "170",
        nutrients: [10, 13, 9],
      },
      {
        name: "Tahu kukus",
        detail: "100 g",
        calories: "80",
        nutrients: [8, 2, 4],
      },
    ],
    macros: "Protein 18 g  ·  Karbo 15 g  ·  Lemak 13 g",
  },
  {
    name: "Camilan",
    time: "15.00 WIB",
    calories: "150 kkal",
    items: [
      {
        name: "Pepaya",
        detail: "150 g",
        calories: "60",
        nutrients: [1, 15, 0],
      },
      {
        name: "Yoghurt tawar",
        detail: "150 g",
        calories: "90",
        nutrients: [9, 5, 3],
      },
    ],
    macros: "Protein 10 g  ·  Karbo 20 g  ·  Lemak 3 g",
  },
];

// Data Default Hari Kemarin (Total 1.200 kkal sesuai TC-PBI06-006 baris 49)
const defaultYesterdayMeals: Meal[] = [
  {
    name: "Sarapan",
    time: "07.30 WIB",
    calories: "350 kkal",
    items: [
      {
        name: "Roti gandum & telur rebus",
        detail: "2 lembar • 150 g",
        calories: "260",
        nutrients: [14, 30, 8],
      },
      {
        name: "Pisang",
        detail: "1 buah • 100 g",
        calories: "90",
        nutrients: [1, 23, 0],
      },
    ],
    macros: "Protein 15 g  ·  Karbo 53 g  ·  Lemak 8 g",
  },
  {
    name: "Makan siang",
    time: "12.30 WIB",
    calories: "450 kkal",
    items: [
      {
        name: "Nasi putih",
        detail: "150 g",
        calories: "200",
        nutrients: [4, 42, 1],
      },
      {
        name: "Ikan bakar & lalapan",
        detail: "1 porsi • 180 g",
        calories: "250",
        nutrients: [28, 8, 10],
      },
    ],
    macros: "Protein 32 g  ·  Karbo 50 g  ·  Lemak 11 g",
  },
  {
    name: "Makan malam",
    time: "18.00 WIB",
    calories: "250 kkal",
    items: [
      {
        name: "Capcay kuah sayur",
        detail: "1 mangkuk • 250 g",
        calories: "170",
        nutrients: [9, 18, 6],
      },
      {
        name: "Tahu kukus",
        detail: "100 g",
        calories: "80",
        nutrients: [8, 2, 4],
      },
    ],
    macros: "Protein 17 g  ·  Karbo 20 g  ·  Lemak 10 g",
  },
  {
    name: "Camilan",
    time: "15.00 WIB",
    calories: "150 kkal",
    items: [
      {
        name: "Apel & kacang almond",
        detail: "1 porsi • 120 g",
        calories: "150",
        nutrients: [4, 19, 6],
      },
    ],
    macros: "Protein 4 g  ·  Karbo 19 g  ·  Lemak 6 g",
  },
];

function getDefaultMealsForDate(dateStr: string, todayStr: string): Meal[] {
  const todayDate = new Date(`${todayStr}T00:00:00`);
  const yesterdayDate = new Date(todayDate);
  yesterdayDate.setDate(todayDate.getDate() - 1);
  const yYear = yesterdayDate.getFullYear();
  const yMonth = String(yesterdayDate.getMonth() + 1).padStart(2, "0");
  const yDay = String(yesterdayDate.getDate()).padStart(2, "0");
  const yesterdayStr = `${yYear}-${yMonth}-${yDay}`;
  const templates =
    dateStr === yesterdayStr ? defaultYesterdayMeals : defaultTodayMeals;

  return templates.map((meal) => ({
    ...meal,
    calories: "0 kkal",
    items: [],
    macros: "Protein 0 g  ·  Karbo 0 g  ·  Lemak 0 g",
  }));
}

type MenuRecommendationItem = {
  id_catalog?: number;
  catalogUuid?: string;
  title: string;
  category: string;
  servingLabel: string;
  gram: number;
  cal: number;
  prot: number;
  carb: number;
  fat: number;
  tag: string;
  image: string;
};

type MealSlotMeta = {
  slotKey: string;
  displayLabel: string;
  shortLabel: string;
  share: number;
  timeRange: string;
};

const MEAL_SLOTS_META: MealSlotMeta[] = [
  {
    slotKey: "Sarapan",
    displayLabel: "Sarapan",
    shortLabel: "Sarapan",
    share: 0.25,
    timeRange: "06.00 – 10.00 WIB",
  },
  {
    slotKey: "Makan siang",
    displayLabel: "Makan Siang",
    shortLabel: "Makan Siang",
    share: 0.35,
    timeRange: "11.30 – 14.30 WIB",
  },
  {
    slotKey: "Makan malam",
    displayLabel: "Makan Malam",
    shortLabel: "Makan Malam",
    share: 0.25,
    timeRange: "17.30 – 20.00 WIB",
  },
  {
    slotKey: "Camilan",
    displayLabel: "Snack (Camilan)",
    shortLabel: "Snack",
    share: 0.15,
    timeRange: "15.00 – 17.00 WIB",
  },
];

// Daftar saran menu sehat per waktu makan berbasis food_catalog (FIT-137 / FIT-138)
const MENU_RECOMMENDATIONS_BY_SLOT: Record<string, MenuRecommendationItem[]> = {
  Sarapan: [
    {
      id_catalog: 3,
      title: "Oatmeal Matang & Pisang Cavendish",
      category: "Pokok & Buah",
      servingLabel: "1 mangkuk + 1 buah",
      gram: 218,
      cal: 176,
      prot: 3.8,
      carb: 39.0,
      fat: 1.8,
      tag: "Tinggi serat",
      image: resolveMenuImage("Oatmeal Matang", "Pokok"),
    },
    {
      id_catalog: 24,
      title: "Greek Yogurt Plain & Apel Fuji Segar",
      category: "Protein & Buah",
      servingLabel: "1 cup + 1 buah",
      gram: 300,
      cal: 195,
      prot: 15.5,
      carb: 31.0,
      fat: 1.8,
      tag: "Tinggi protein",
      image: resolveMenuImage("Greek Yogurt Plain", "Camilan"),
    },
    {
      id_catalog: 5,
      title: "Roti Gandum Utuh & Telur Ayam Rebus",
      category: "Pokok & Lauk",
      servingLabel: "2 lembar + 1 butir",
      gram: 130,
      cal: 268,
      prot: 14.3,
      carb: 34.6,
      fat: 7.7,
      tag: "Energi pagi stabil",
      image: resolveMenuImage("Roti Gandum Utuh", "Pokok"),
    },
    {
      id_catalog: 9,
      title: "Telur Ayam Rebus & Alpukat Mentega",
      category: "Lauk & Lemak Sehat",
      servingLabel: "2 butir + 1/2 buah",
      gram: 200,
      cal: 316,
      prot: 14.6,
      carb: 9.7,
      fat: 25.3,
      tag: "Kenyang lebih lama",
      image: resolveMenuImage("Telur Ayam Rebus", "Lauk"),
    },
  ],
  "Makan siang": [
    {
      id_catalog: 14,
      title: "Ikan Nila Bakar, Nasi Merah & Sayur Asem",
      category: "Nusantara Sehat",
      servingLabel: "1 porsi lengkap",
      gram: 350,
      cal: 299,
      prot: 30.6,
      carb: 34.0,
      fat: 4.2,
      tag: "Rendah lemak",
      image: resolveMenuImage("Ikan Nila Bakar", "Lauk"),
    },
    {
      id_catalog: 13,
      title: "Gado-gado Tahu Kukus, Saus Terpisah",
      category: "Nabati & Sayur",
      servingLabel: "1 porsi sedang",
      gram: 250,
      cal: 330,
      prot: 18.0,
      carb: 32.0,
      fat: 14.0,
      tag: "Kaya serat",
      image: resolveMenuImage("Gado-gado Tahu Kukus", "Sayur"),
    },
    {
      id_catalog: 8,
      title: "Dada Ayam Panggang, Nasi Merah & Brokoli",
      category: "Tinggi Protein",
      servingLabel: "1 porsi lengkap",
      gram: 300,
      cal: 341,
      prot: 34.5,
      carb: 31.4,
      fat: 9.1,
      tag: "Makro seimbang",
      image: resolveMenuImage("Dada Ayam Panggang", "Lauk"),
    },
    {
      id_catalog: 15,
      title: "Pepes Ikan Salmon & Nasi Merah",
      category: "Protein & Omega-3",
      servingLabel: "1 porsi",
      gram: 280,
      cal: 420,
      prot: 32.0,
      carb: 45.0,
      fat: 11.0,
      tag: "Padat nutrisi",
      image: resolveMenuImage("Pepes Ikan Salmon", "Lauk"),
    },
  ],
  "Makan malam": [
    {
      id_catalog: 14,
      title: "Ikan Nila Bakar & Sayur Bening Bayam",
      category: "Ringan Malam",
      servingLabel: "1 ekor + 1 mangkuk",
      gram: 250,
      cal: 173,
      prot: 28.8,
      carb: 8.5,
      fat: 3.1,
      tag: "Rendah kalori",
      image: resolveMenuImage("Ikan Nila Bakar", "Lauk"),
    },
    {
      id_catalog: 13,
      title: "Tahu Putih Kukus, Tempe & Brokoli Kukus",
      category: "Nabati Sehat",
      servingLabel: "1 porsi nabati",
      gram: 250,
      cal: 229,
      prot: 18.0,
      carb: 18.9,
      fat: 10.0,
      tag: "Ramah pencernaan",
      image: resolveMenuImage("Tahu Putih Kukus", "Lauk"),
    },
    {
      id_catalog: 7,
      title: "Dada Ayam Rebus & Capcay Kuah Komplit",
      category: "Tinggi Protein",
      servingLabel: "1 potong + 1 mangkuk",
      gram: 250,
      cal: 260,
      prot: 36.0,
      carb: 10.0,
      fat: 7.6,
      tag: "Tinggi protein",
      image: resolveMenuImage("Dada Ayam Rebus", "Lauk"),
    },
    {
      id_catalog: 4,
      title: "Soto Ayam Bening & Kentang Rebus",
      category: "Hangat & Seimbang",
      servingLabel: "1 mangkuk",
      gram: 350,
      cal: 350,
      prot: 27.0,
      carb: 30.0,
      fat: 12.0,
      tag: "Hangat & nyaman",
      image: resolveMenuImage("Soto Ayam Bening", "Lauk"),
    },
  ],
  Camilan: [
    {
      id_catalog: 24,
      title: "Greek Yogurt Plain Low Fat",
      category: "Snack Protein",
      servingLabel: "1 cup",
      gram: 150,
      cal: 100,
      prot: 15.0,
      carb: 6.0,
      fat: 1.5,
      tag: "Tinggi protein",
      image: resolveMenuImage("Greek Yogurt Plain Low Fat", "Camilan"),
    },
    {
      id_catalog: 25,
      title: "Edamame Rebus Segar",
      category: "Snack Nabati",
      servingLabel: "1 mangkuk kecil",
      gram: 100,
      cal: 122,
      prot: 11.0,
      carb: 10.0,
      fat: 5.0,
      tag: "Kaya serat",
      image: resolveMenuImage("Edamame Rebus", "Camilan"),
    },
    {
      id_catalog: 19,
      title: "Pepaya Potong & Jeruk Manis Sunkist",
      category: "Buah Segar",
      servingLabel: "1 mangkuk buah",
      gram: 280,
      cal: 124,
      prot: 2.1,
      carb: 30.4,
      fat: 0.6,
      tag: "Segar & ringan",
      image: resolveMenuImage("Pepaya Potong", "Buah"),
    },
    {
      id_catalog: 23,
      title: "Almond Panggang Tanpa Garam",
      category: "Kacang Sehat",
      servingLabel: "1 genggam",
      gram: 30,
      cal: 170,
      prot: 6.0,
      carb: 6.0,
      fat: 15.0,
      tag: "Lemak sehat",
      image: resolveMenuImage("Almond Panggang Tanpa Garam", "Camilan"),
    },
  ],
};

function computeSlotQuotaInfo(
  slotKey: string,
  meals: Meal[],
  dailyTargetCal = 1958,
  customMenusBySlot?: Record<string, MenuRecommendationItem[]>
) {
  const meta =
    MEAL_SLOTS_META.find((m) => m.slotKey === slotKey) || MEAL_SLOTS_META[1];
  const allocatedCal = Math.round(dailyTargetCal * meta.share);
  const allocatedProt = Math.round(((dailyTargetCal * 0.25) / 4) * meta.share);
  const allocatedCarb = Math.round(((dailyTargetCal * 0.5) / 4) * meta.share);
  const allocatedFat = Math.round(((dailyTargetCal * 0.25) / 9) * meta.share);

  const slotMeal = meals.find(
    (m) => m.name.toLowerCase() === meta.slotKey.toLowerCase()
  );
  let consumedCal = 0;
  let consumedProt = 0;
  let consumedCarb = 0;
  let consumedFat = 0;

  if (slotMeal) {
    slotMeal.items.forEach((it) => {
      consumedCal += Math.max(0, parseFloat(it.calories) || 0);
      if (it.nutrients && it.nutrients.length === 3) {
        consumedProt += Math.max(0, Number(it.nutrients[0]) || 0);
        consumedCarb += Math.max(0, Number(it.nutrients[1]) || 0);
        consumedFat += Math.max(0, Number(it.nutrients[2]) || 0);
      }
    });
  }

  const remainingCal = Math.max(0, allocatedCal - Math.round(consumedCal));
  const remainingProt = Math.max(0, allocatedProt - Math.round(consumedProt));
  const remainingCarb = Math.max(0, allocatedCarb - Math.round(consumedCarb));
  const remainingFat = Math.max(0, allocatedFat - Math.round(consumedFat));

  const apiSlotPool = customMenusBySlot?.[meta.slotKey];
  const pool =
    apiSlotPool && apiSlotPool.length >= 3
      ? apiSlotPool
      : MENU_RECOMMENDATIONS_BY_SLOT[meta.slotKey] ||
        MENU_RECOMMENDATIONS_BY_SLOT["Makan siang"];

  const fitting = pool.filter((item) => item.cal <= remainingCal);
  const others = pool
    .filter((item) => item.cal > remainingCal)
    .sort((a, b) => a.cal - b.cal);

  // Pastikan minimal 3 rekomendasi menu sehat ditampilkan (prioritas yang pas sisa kuota)
  const selectedMenus = [...fitting, ...others].slice(
    0,
    Math.max(3, fitting.length)
  );

  return {
    meta,
    allocatedCal,
    consumedCal: Math.round(consumedCal),
    remainingCal,
    remainingProt,
    remainingCarb,
    remainingFat,
    fittingCount: fitting.length,
    menus: selectedMenus.map((item) => ({
      ...item,
      fitsQuota: item.cal <= remainingCal,
    })),
  };
}

const tabs = ["Katalog", "Rekomendasi Menu", "Foto AI", "Barcode", "Quick Add"];
const mealTabs = ["Sarapan", "Makan siang", "Makan malam", "Camilan"];

const textClass = "[font-family:'Inter-Regular',Helvetica] font-normal";
const mediumClass = "[font-family:'Inter-Medium',Helvetica] font-medium";
const semiboldClass = "[font-family:'Inter-SemiBold',Helvetica] font-semibold";
const boldClass = "[font-family:'Inter-Bold',Helvetica] font-bold";

function SegmentedTabs({
  values,
  selected,
  onSelect,
  small = false,
  testIdPrefix,
}: {
  values: string[];
  selected: string;
  onSelect: (value: string) => void;
  small?: boolean;
  testIdPrefix?: string;
}) {
  const isDense = values.length > 4;
  return (
    <div
      className={`flex w-full ${
        isDense ? "flex-wrap xl:flex-nowrap gap-1" : "gap-[5px]"
      } rounded-[10px] bg-[#f0f3ec] p-[5px]`}
    >
      {values.map((value) => {
        const slug = value.toLowerCase().replace(/\s+/g, "-");
        return (
          <button
            key={value}
            type="button"
            data-testid={testIdPrefix ? `${testIdPrefix}-${slug}` : undefined}
            onClick={() => onSelect(value)}
            className={`flex flex-1 items-center justify-center rounded-[7px] ${
              isDense ? "px-2 py-2" : "px-3 py-[9px]"
            } ${small ? "py-2" : ""} transition-all cursor-pointer ${
              selected === value
                ? "bg-white shadow-xs"
                : "hover:bg-white/50 text-[#728078]"
            }`}
            aria-pressed={selected === value}
          >
            <span
              className={`whitespace-nowrap ${
                isDense
                  ? "text-[11px] 2xl:text-xs leading-[17px]"
                  : "text-xs leading-[18px]"
              } ${
                selected === value
                  ? `${boldClass} text-[#167653]`
                  : `${mediumClass} text-[#728078]`
              }`}
            >
              {value}
            </span>
          </button>
        );
      })}
    </div>
  );
}

function MealCard({
  meal,
  onUpdateMeal,
  onUpdateItemOnServer,
  onDeleteFromServer,
  onValidationError,
}: {
  meal: Meal;
  onUpdateMeal?: (updated: Meal) => void;
  onUpdateItemOnServer?: (item: MealItem) => void;
  onDeleteFromServer?: (id_food_log?: number) => void;
  onValidationError?: (msg: string) => void;
}) {
  const [isOpen, setIsOpen] = useState(true);
  const [editingIndex, setEditingIndex] = useState<number | null>(null);
  const [editError, setEditError] = useState("");
  const [editForm, setEditForm] = useState({
    name: "",
    detail: "",
    calories: "",
  });

  const handleStartEdit = (idx: number, item: MealItem) => {
    setEditingIndex(idx);
    setEditError("");
    setEditForm({
      name: item.name,
      detail: item.detail,
      calories: item.calories,
    });
  };

  const handleCancelEdit = () => {
    setEditingIndex(null);
    setEditError("");
  };

  const handleSaveEdit = (idx: number) => {
    const rawCal = parseFloat(editForm.calories.replace(",", "."));
    if (isNaN(rawCal) || rawCal < 0) {
      const errMsg = "Nilai kalori tidak boleh bernilai negatif.";
      setEditError(errMsg);
      onValidationError?.(errMsg);
      return;
    }

    const newItems = [...meal.items];
    const oldCal = parseFloat(newItems[idx].calories) || 1;
    const ratio = oldCal > 0 ? rawCal / oldCal : 1;

    const oldNutrients = newItems[idx].nutrients || [0, 0, 0];
    newItems[idx] = {
      ...newItems[idx],
      name: editForm.name.trim() || newItems[idx].name,
      detail: editForm.detail.trim(),
      calories: String(Math.round(rawCal)),
      nutrients: [
        Number((oldNutrients[0] * ratio).toFixed(1)),
        Number((oldNutrients[1] * ratio).toFixed(1)),
        Number((oldNutrients[2] * ratio).toFixed(1)),
      ],
    };

    const updatedMeal = recalculateMealSlot(meal, newItems);
    onUpdateMeal?.(updatedMeal);
    if (newItems[idx].id_food_log) {
      onUpdateItemOnServer?.(newItems[idx]);
    }
    setEditingIndex(null);
    setEditError("");
  };

  const handleDeleteItem = (idx: number) => {
    const targetItem = meal.items[idx];
    if (targetItem?.id_food_log) {
      onDeleteFromServer?.(targetItem.id_food_log);
    }
    const newItems = meal.items.filter((_, i) => i !== idx);
    const updatedMeal = recalculateMealSlot(meal, newItems);
    onUpdateMeal?.(updatedMeal);
    if (editingIndex === idx) {
      setEditingIndex(null);
    }
  };

  return (
    <article className="flex flex-col items-start gap-[13px] rounded-2xl border border-solid border-[#e1e7df] bg-white p-5 transition-shadow hover:shadow-xs">
      <header className="flex w-full items-center justify-between">
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <h3 className={`text-base leading-6 text-[#203d32] ${boldClass}`}>
            {meal.name}
          </h3>
          <p
            className={`text-[10px] leading-[15px] text-[#728078] ${textClass}`}
          >
            {meal.time}
          </p>
        </div>
        <span
          className={`rounded-full bg-[#eaf3e9] px-2.5 py-1 text-[11px] leading-[16.5px] text-[#167653] ${semiboldClass}`}
        >
          {meal.calories}
        </span>
        <button
          type="button"
          aria-label={`Buka ${meal.name}`}
          onClick={() => setIsOpen(!isOpen)}
          className="ml-2 rounded-md p-1 text-[#728078] transition-colors hover:bg-[#f0f3ec] hover:text-[#167653]"
        >
          <ChevronDown
            className={`h-[18px] w-[18px] transition-transform duration-200 ${
              isOpen ? "rotate-180" : ""
            }`}
          />
        </button>
      </header>

      {isOpen && (
        <>
          {meal.items.length === 0 ? (
            <p className={`text-xs text-[#728078] italic py-1 ${textClass}`}>
              Belum ada item makanan di slot ini.
            </p>
          ) : (
            meal.items.map((item, idx) => (
              <div
                key={`${item.name}-${idx}`}
                className="group flex w-full flex-col gap-1 rounded-lg p-1 transition-colors hover:bg-[#f8faf6]"
              >
                <div className="flex w-full items-center gap-[13px]">
                  {editingIndex === idx ? (
                    <div className="flex w-full flex-wrap items-center gap-2">
                      <div className="flex min-w-0 flex-1 flex-col gap-1">
                        <input
                          type="text"
                          value={editForm.name}
                          onChange={(e) =>
                            setEditForm({ ...editForm, name: e.target.value })
                          }
                          placeholder="Nama makanan"
                          className="rounded border border-[#167653] bg-white px-2 py-1 text-xs font-semibold text-[#203d32] outline-none"
                        />
                        <input
                          type="text"
                          value={editForm.detail}
                          onChange={(e) =>
                            setEditForm({ ...editForm, detail: e.target.value })
                          }
                          placeholder="Porsi / Keterangan"
                          className="rounded border border-[#e1e7df] bg-white px-2 py-0.5 text-[10px] text-[#728078] outline-none"
                        />
                      </div>
                      <div className="w-20">
                        <input
                          type="number"
                          value={editForm.calories}
                          onChange={(e) =>
                            setEditForm({
                              ...editForm,
                              calories: e.target.value,
                            })
                          }
                          placeholder="Kkal"
                          className="w-full rounded border border-[#e1e7df] bg-white px-2 py-1 text-center text-xs text-[#203d32] outline-none focus:border-[#167653]"
                        />
                      </div>
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => handleSaveEdit(idx)}
                          title="Simpan perubahan"
                          className="rounded-md bg-[#167653] p-1.5 text-white hover:bg-[#125f43] transition-colors"
                        >
                          <Check className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={handleCancelEdit}
                          title="Batal edit"
                          className="rounded-md border border-[#e1e7df] bg-white p-1.5 text-[#728078] hover:bg-[#f0f3ec] transition-colors"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  ) : (
                    <>
                      <div className="flex min-w-0 flex-1 flex-col gap-px">
                        <span
                          className={`text-xs leading-[18px] text-[#203d32] ${mediumClass}`}
                        >
                          {item.name}
                        </span>
                        <span
                          className={`text-[10px] leading-[15px] text-[#728078] ${textClass}`}
                        >
                          {item.detail}
                        </span>
                      </div>
                      <span
                        className={`text-xs leading-[18px] text-[#203d32] ${semiboldClass}`}
                      >
                        {item.calories} kkal
                      </span>
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => handleStartEdit(idx, item)}
                          aria-label={`Edit ${item.name}`}
                          title="Edit porsi atau kalori"
                          className="rounded-md p-1.5 text-[#728078] transition-colors hover:bg-[#eaf3e9] hover:text-[#167653]"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteItem(idx)}
                          aria-label={`Hapus ${item.name}`}
                          title="Hapus makanan ini"
                          className="rounded-md p-1.5 text-[#728078] opacity-60 group-hover:opacity-100 transition-all hover:bg-red-50 hover:text-red-500"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </>
                  )}
                </div>
                {editingIndex === idx && editError && (
                  <p className="text-[11px] font-medium text-red-600">
                    {editError}
                  </p>
                )}
              </div>
            ))
          )}

          <div className="h-px w-full bg-[#e1e7df]" />
          <p className={`text-[10px] leading-[15px] text-[#728078] ${textClass}`}>
            {meal.macros}
          </p>
        </>
      )}
    </article>
  );
}

function Field({
  label,
  value,
  unit,
  placeholder,
  type = "text",
  min,
  step,
  onChange,
}: {
  label: string;
  value: string;
  unit?: string;
  placeholder?: string;
  type?: string;
  min?: string | number;
  step?: string | number;
  onChange?: (value: string) => void;
}) {
  return (
    <label className="flex min-w-0 flex-1 flex-col items-start gap-[7px]">
      <span
        className={`text-[13px] leading-[19.5px] text-[#203d32] ${semiboldClass}`}
      >
        {label}
      </span>
      <span className="flex min-h-[47px] w-full items-center gap-2.5 rounded-[10px] border border-solid border-[#e1e7df] bg-white px-3.5 py-[11px] focus-within:border-[#167653] transition-colors">
        <input
          type={type}
          min={min}
          step={step}
          value={value}
          placeholder={placeholder}
          onChange={(event) => onChange?.(event.target.value)}
          className={`min-w-0 flex-1 bg-transparent text-sm leading-[21px] text-[#203d32] outline-none placeholder:text-[#a0aba4] ${textClass}`}
          aria-label={label}
        />
        {unit && (
          <span
            className={`whitespace-nowrap text-xs leading-[18px] text-[#728078] ${textClass}`}
          >
            {unit}
          </span>
        )}
      </span>
    </label>
  );
}

function AddFoodPanel({
  onSubmitFoodLog,
  onLogRecommendation,
  loggingMenuKey,
  justLoggedMenuKey,
  savingLoading,
  mealsList,
  selectedDate,
  dailyTargetCal = 1958,
  todayTotalCalories,
  apiMenusBySlot,
}: {
  onSubmitFoodLog: (payload: {
    slotName: string;
    method: string;
    id_catalog?: string | number;
    barcode?: string;
    name: string;
    portionMultiplier: number;
    baseGram: number;
    calPer100g: number;
    protPer100g: number;
    carbPer100g: number;
    fatPer100g: number;
    customDetail?: string;
    onSuccessTotal?: (totalCal: number) => void;
  }) => Promise<boolean>;
  onLogRecommendation: (
    slotName: string,
    menu: MenuRecommendationItem,
    cardKey: string
  ) => Promise<boolean>;
  loggingMenuKey: string | null;
  justLoggedMenuKey: string | null;
  savingLoading: boolean;
  mealsList: Meal[];
  selectedDate: string;
  dailyTargetCal?: number;
  todayTotalCalories?: number;
  apiMenusBySlot?: Record<string, MenuRecommendationItem[]>;
}) {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState("Katalog");
  const [activeMeal, setActiveMeal] = useState("Makan siang");
  const [searchQuery, setSearchQuery] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [calorieRange, setCalorieRange] = useState<string>("all");
  const [activeSourceFilter, setActiveSourceFilter] = useState<string>("semua");
  const [catalogItems, setCatalogItems] =
    useState<CatalogFoodItem[]>(fallbackCatalogFoods);
  const [catalogLoading, setCatalogLoading] = useState(false);
  const [catalogError, setCatalogError] = useState("");
  const [catalogElapsedMs, setCatalogElapsedMs] = useState<number | null>(null);
  const [catalogRefreshTick, setCatalogRefreshTick] = useState(0);
  const [selectedCatalog, setSelectedCatalog] =
    useState<CatalogFoodItem | null>(fallbackCatalogFoods[0]);
  const [portion, setPortion] = useState("1,5");
  const [barcode, setBarcode] = useState("8992696404441");
  const [externalBarcodeLookup, setExternalBarcodeLookup] = useState<{
    code: string;
    seq: number;
  } | null>(null);
  const [notice, setNotice] = useState("");
  const [activeCategory, setActiveCategory] = useState("Semua");

  const [qaName, setQaName] = useState("");
  const [qaPortion, setQaPortion] = useState("");
  const [qaCalories, setQaCalories] = useState("");
  const [qaMealType, setQaMealType] = useState("Makan siang");
  const [qaProtein, setQaProtein] = useState("");
  const [qaCarb, setQaCarb] = useState("");
  const [qaFat, setQaFat] = useState("");
  const [qaError, setQaError] = useState("");
  const [qaSuccess, setQaSuccess] = useState("");

  useEffect(() => {
    setQaSuccess("");
    setQaError("");
  }, [selectedDate]);

  const handleSelectMealSlot = (slot: string) => {
    setActiveMeal(slot);
    setQaMealType(slot);
  };

  // FIT-103: Debounce 300 ms untuk input kata kunci sebelum mengirim kueri ke backend
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQuery(searchQuery.trim());
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchQuery]);

  // FIT-104: Ambil hasil pencarian & filter dari tabel food_catalog via GET /api/foods/search
  useEffect(() => {
    const controller = new AbortController();
    setCatalogLoading(true);
    setCatalogError("");

    const params: Record<string, string | number> = {
      limit: 50,
    };
    if (debouncedQuery) {
      params.q = debouncedQuery;
    }
    if (activeCategory !== "Semua") {
      params.kategori = activeCategory;
    }
    if (calorieRange !== "all") {
      params.kalori_range = calorieRange;
    }
    if (activeSourceFilter !== "semua") {
      params.sumber = activeSourceFilter;
    }

    axios
      .get("http://127.0.0.1:8000/api/foods/search", {
        params,
        signal: controller.signal,
        timeout: 5000,
      })
      .then((res) => {
        const rows = Array.isArray(res.data?.data) ? res.data.data : [];
        const mapped: CatalogFoodItem[] = rows.map((row: any) => ({
          id_catalog: row.id_catalog,
          name: row.nama_makanan,
          category: row.kategori,
          servingLabel: row.ukuran_sajian,
          baseGram: Number(row.berat_gram) || 100,
          calPer100g: Number(row.kalori_per_100g) || 0,
          protPer100g: Number(row.protein_per_100g) || 0,
          carbPer100g: Number(row.karbo_per_100g) || 0,
          fatPer100g: Number(row.lemak_per_100g) || 0,
          source: row.sumber || "Katalog Lokal",
          verified: Boolean(row.verified ?? true),
        }));

        setCatalogItems(mapped);
        setCatalogElapsedMs(
          typeof res.data?.elapsed_ms === "number" ? res.data.elapsed_ms : null
        );
        setSelectedCatalog((prev) => {
          if (mapped.length === 0) return null;
          if (
            prev &&
            mapped.some((item) => item.id_catalog === prev.id_catalog)
          ) {
            return prev;
          }
          return mapped[0];
        });
      })
      .catch((err) => {
        if (axios.isCancel(err) || err?.code === "ERR_CANCELED") return;
        setCatalogError(
          "Gagal memuat katalog makanan dari server. Pastikan backend berjalan di port 8000."
        );
        setCatalogItems([]);
        setSelectedCatalog(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setCatalogLoading(false);
        }
      });

    return () => controller.abort();
  }, [
    debouncedQuery,
    activeCategory,
    calorieRange,
    activeSourceFilter,
    catalogRefreshTick,
  ]);

  const parsedPortion = Math.max(0, parseFloat(portion.replace(",", ".")) || 0);
  const previewGram = selectedCatalog ? Math.round(parsedPortion * 100) : 0;
  const previewCal = selectedCatalog
    ? Math.round(selectedCatalog.calPer100g * parsedPortion)
    : 0;
  const previewProt = selectedCatalog
    ? Number((selectedCatalog.protPer100g * parsedPortion).toFixed(1))
    : 0;
  const previewCarb = selectedCatalog
    ? Number((selectedCatalog.carbPer100g * parsedPortion).toFixed(1))
    : 0;
  const previewFat = selectedCatalog
    ? Number((selectedCatalog.fatPer100g * parsedPortion).toFixed(1))
    : 0;

  const hasActiveCatalogFilters =
    searchQuery.trim() !== "" ||
    activeCategory !== "Semua" ||
    calorieRange !== "all" ||
    activeSourceFilter !== "semua";

  const handleResetCatalogFilters = () => {
    setSearchQuery("");
    setDebouncedQuery("");
    setActiveCategory("Semua");
    setCalorieRange("all");
    setActiveSourceFilter("semua");
  };

  const handleOpenQuickAddFromEmpty = () => {
    const keyword = searchQuery.trim();
    if (keyword) {
      setQaName(keyword);
    }
    setQaError("");
    setActiveTab("Quick Add");
  };

  const handleAddCatalogItem = async () => {
    setNotice("");
    if (!selectedCatalog) {
      setNotice("Pilih makanan dari katalog terlebih dahulu.");
      return;
    }
    if (parsedPortion <= 0) {
      setNotice("Jumlah porsi harus lebih besar dari 0.");
      return;
    }

    const ok = await onSubmitFoodLog({
      slotName: activeMeal,
      method: "katalog",
      id_catalog: selectedCatalog.id_catalog,
      name: selectedCatalog.name,
      portionMultiplier: parsedPortion,
      baseGram: 100,
      calPer100g: selectedCatalog.calPer100g,
      protPer100g: selectedCatalog.protPer100g,
      carbPer100g: selectedCatalog.carbPer100g,
      fatPer100g: selectedCatalog.fatPer100g,
    });

    if (ok) {
      setNotice(
        `✓ ${selectedCatalog.name} (${previewCal} kkal) berhasil disimpan ke ${activeMeal}!`
      );
    }
  };

  const handleExecuteQuickAdd = async () => {
    setQaError("");
    setQaSuccess("");
    setNotice("");
    const trimmedName = qaName.trim();
    if (!trimmedName) {
      setQaError("Nama makanan wajib diisi.");
      return;
    }

    const parsedCal = parseFloat(qaCalories.replace(",", "."));
    if (isNaN(parsedCal) || parsedCal <= 0) {
      setQaError("Jumlah kalori wajib diisi dan harus lebih dari 0 kkal.");
      return;
    }

    const targetMealType = mealTabs.includes(qaMealType)
      ? qaMealType
      : activeMeal;

    let p = 0;
    if (qaProtein.trim() !== "") {
      const parsedP = parseFloat(qaProtein.replace(",", "."));
      if (isNaN(parsedP) || parsedP < 0) {
        setQaError("Nilai protein tidak boleh bernilai negatif.");
        return;
      }
      p = parsedP;
    }

    let k = 0;
    if (qaCarb.trim() !== "") {
      const parsedK = parseFloat(qaCarb.replace(",", "."));
      if (isNaN(parsedK) || parsedK < 0) {
        setQaError("Nilai karbohidrat tidak boleh bernilai negatif.");
        return;
      }
      k = parsedK;
    }

    let l = 0;
    if (qaFat.trim() !== "") {
      const parsedL = parseFloat(qaFat.replace(",", "."));
      if (isNaN(parsedL) || parsedL < 0) {
        setQaError("Nilai lemak tidak boleh bernilai negatif.");
        return;
      }
      l = parsedL;
    }

    const portionText = qaPortion.trim();
    const gramMatch = portionText.match(/(\d+(?:[.,]\d+)?)\s*(?:g|gr|gram)\b/i);
    const parsedGram = gramMatch ? parseFloat(gramMatch[1].replace(",", ".")) : NaN;
    const effectiveBaseGram =
      Number.isFinite(parsedGram) && parsedGram > 0 ? parsedGram : 100;

    let serverUpdatedTotal: number | null = null;
    const ok = await onSubmitFoodLog({
      slotName: targetMealType,
      method: "quick_add",
      name: trimmedName,
      portionMultiplier: 1,
      baseGram: effectiveBaseGram,
      calPer100g: parsedCal,
      protPer100g: p,
      carbPer100g: k,
      fatPer100g: l,
      customDetail: portionText || "Quick Add",
      onSuccessTotal: (total) => {
        serverUpdatedTotal = total;
      },
    });

    if (ok) {
      const addedCal = Math.round(parsedCal);
      const nextTotal =
        serverUpdatedTotal ?? Math.round((todayTotalCalories ?? 0) + addedCal);
      const successMsg = `${trimmedName} (+${addedCal} kkal) berhasil disimpan ke ${targetMealType}. Today's Total: ${nextTotal.toLocaleString("id-ID")} kkal.`;
      setQaSuccess(successMsg);
      setQaName("");
      setQaPortion("");
      setQaCalories("");
      setQaProtein("");
      setQaCarb("");
      setQaFat("");
      setQaError("");
    }
  };

  return (
    <div className="flex flex-col items-start gap-[18px]">
      <section className="flex w-full flex-col items-start gap-[18px] rounded-[18px] border border-solid border-[#e1e7df] bg-white p-6 shadow-xs">
        <header>
          <h2 className={`text-lg leading-[27px] text-[#203d32] ${boldClass}`}>
            Tambah makanan
          </h2>
          <p className={`text-xs leading-[18px] text-[#728078] ${textClass}`}>
            Pilih cara yang paling nyaman untukmu.
          </p>
        </header>
        <SegmentedTabs
          values={tabs}
          selected={activeTab}
          onSelect={setActiveTab}
          testIdPrefix="tab"
        />
        <SegmentedTabs
          values={mealTabs}
          selected={activeMeal}
          onSelect={handleSelectMealSlot}
          testIdPrefix="slot-tab"
        />
        {activeTab === "Rekomendasi Menu" &&
          (() => {
            const slotInfo = computeSlotQuotaInfo(
              activeMeal,
              mealsList,
              dailyTargetCal,
              apiMenusBySlot
            );
            return (
              <div
                data-testid="panel-rekomendasi-menu"
                className="flex w-full flex-col items-start gap-3.5"
              >
                {/* Ringkasan 4 Waktu Makan & Sisa Kuota Slot */}
                <div className="flex w-full flex-col gap-2.5 rounded-[12px] border border-[#dcebb2] bg-[#eaf3e9] p-4 text-[#203d32]">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 text-xs text-[#167653]">
                      <Sparkles className="h-4 w-4 shrink-0 text-[#167653]" />
                      <strong className={boldClass}>
                        Rekomendasi {slotInfo.meta.displayLabel}
                      </strong>
                    </div>
                    <span
                      className={`rounded-full bg-white/80 px-2.5 py-0.5 text-[10px] text-[#167653] ${semiboldClass}`}
                    >
                      Alokasi {Math.round(slotInfo.meta.share * 100)}% •{" "}
                      {slotInfo.meta.timeRange}
                    </span>
                  </div>

                  <div className="grid grid-cols-3 gap-2 rounded-[9px] bg-white/85 p-2.5 text-center">
                    <div className="flex flex-col">
                      <span className="text-[10px] text-[#728078]">
                        Kuota Slot
                      </span>
                      <strong className={`text-xs text-[#203d32] ${boldClass}`}>
                        {slotInfo.allocatedCal} kkal
                      </strong>
                    </div>
                    <div className="flex flex-col border-x border-[#e1e7df]">
                      <span className="text-[10px] text-[#728078]">
                        Terpakai
                      </span>
                      <strong className={`text-xs text-[#203d32] ${boldClass}`}>
                        {slotInfo.consumedCal} kkal
                      </strong>
                    </div>
                    <div className="flex flex-col">
                      <span className="text-[10px] text-[#728078]">
                        Sisa Kuota
                      </span>
                      <strong
                        data-testid="sisa-kuota-slot-tab"
                        className={`text-xs text-[#167653] ${boldClass}`}
                      >
                        {slotInfo.remainingCal} kkal
                      </strong>
                    </div>
                  </div>

                  <p
                    className={`text-[11px] leading-[16px] text-[#5c6b62] ${textClass}`}
                  >
                    Target makro slot tersisa:{" "}
                    <strong className={semiboldClass}>
                      Protein {slotInfo.remainingProt} g
                    </strong>{" "}
                    ·{" "}
                    <strong className={semiboldClass}>
                      Karbo {slotInfo.remainingCarb} g
                    </strong>{" "}
                    ·{" "}
                    <strong className={semiboldClass}>
                      Lemak {slotInfo.remainingFat} g
                    </strong>
                  </p>
                </div>

                {/* Pilihan Cepat 4 Waktu Makan */}
                <div
                  role="group"
                  aria-label="Pilihan 4 waktu makan rekomendasi"
                  className="grid w-full grid-cols-2 sm:grid-cols-4 gap-2"
                >
                  {MEAL_SLOTS_META.map((slotMeta) => {
                    const info = computeSlotQuotaInfo(
                      slotMeta.slotKey,
                      mealsList,
                      dailyTargetCal,
                      apiMenusBySlot
                    );
                    const isSelectedSlot = activeMeal === slotMeta.slotKey;
                    return (
                      <button
                        key={slotMeta.slotKey}
                        type="button"
                        data-testid={`pilihan-waktu-${slotMeta.shortLabel
                          .toLowerCase()
                          .replace(/\s+/g, "-")}`}
                        aria-pressed={isSelectedSlot}
                        onClick={() => setActiveMeal(slotMeta.slotKey)}
                        className={`flex flex-col items-start gap-0.5 rounded-[10px] border p-2.5 text-left transition-colors cursor-pointer ${
                          isSelectedSlot
                            ? "border-[#167653] bg-[#eaf3e9]"
                            : "border-[#e1e7df] bg-[#f8faf6] hover:bg-[#eaf3e9]/60"
                        }`}
                      >
                        <span
                          className={`text-[11px] leading-4 ${
                            isSelectedSlot
                              ? `${boldClass} text-[#167653]`
                              : `${semiboldClass} text-[#203d32]`
                          }`}
                        >
                          {slotMeta.shortLabel}
                        </span>
                        <span className="text-[10px] text-[#728078]">
                          Sisa {info.remainingCal} kkal
                        </span>
                      </button>
                    );
                  })}
                </div>

                {/* Daftar Kartu Saran Menu */}
                <div
                  data-testid="daftar-kartu-saran-menu-tab"
                  className="flex w-full flex-col gap-2.5"
                >
                  {slotInfo.menus.map((menu) => {
                    const cardKey = `tab-${activeMeal}-${menu.title}`;
                    const isLoggingThis = loggingMenuKey === cardKey;
                    const isLoggedThis = justLoggedMenuKey === cardKey;
                    return (
                      <article
                        key={`${activeMeal}-${menu.title}`}
                        data-testid="kartu-saran-menu-tab"
                        className="flex w-full flex-col gap-2.5 rounded-[12px] border border-[#e1e7df] bg-[#f8faf6] p-3 transition-shadow hover:shadow-xs"
                      >
                        <div className="flex items-start gap-3">
                          <img
                            src={menu.image}
                            alt={menu.title}
                            className="h-16 w-16 shrink-0 rounded-[9px] object-cover"
                          />
                          <div className="flex min-w-0 flex-1 flex-col gap-1">
                            <div className="flex flex-wrap items-center justify-between gap-1.5">
                              <span
                                className={`rounded-full px-2 py-0.5 text-[10px] ${
                                  menu.fitsQuota
                                    ? "bg-[#eaf3e9] text-[#167653]"
                                    : "bg-[#fbf2e2] text-[#a86c24]"
                                } ${semiboldClass}`}
                              >
                                {menu.fitsQuota
                                  ? "Pas dengan sisa kuota"
                                  : "Opsi porsi ringan"}
                              </span>
                              <span
                                className={`text-xs text-[#167653] ${boldClass}`}
                              >
                                {menu.cal} kkal
                              </span>
                            </div>
                            <h4
                              className={`text-[13px] leading-[19px] text-[#203d32] ${boldClass}`}
                            >
                              {menu.title}
                            </h4>
                            <p
                              className={`text-[11px] text-[#728078] ${textClass}`}
                            >
                              {menu.servingLabel} ({menu.gram} g) • {menu.tag}
                            </p>
                            <div className="flex flex-wrap items-center gap-1.5 pt-0.5 text-[10px] text-[#5c6b62]">
                              <span className="rounded bg-white px-1.5 py-0.5 border border-[#e1e7df]">
                                Protein {String(menu.prot).replace(".", ",")} g
                              </span>
                              <span className="rounded bg-white px-1.5 py-0.5 border border-[#e1e7df]">
                                Karbo {String(menu.carb).replace(".", ",")} g
                              </span>
                              <span className="rounded bg-white px-1.5 py-0.5 border border-[#e1e7df]">
                                Lemak {String(menu.fat).replace(".", ",")} g
                              </span>
                            </div>
                          </div>
                        </div>
                        <button
                          type="button"
                          data-testid="btn-pilih-catat-rekomendasi-tab"
                          aria-label={`Pilih & Catat ${menu.title} ke Jurnal (${activeMeal})`}
                          disabled={savingLoading || isLoggingThis}
                          onClick={async () => {
                            setNotice("");
                            const ok = await onLogRecommendation(
                              activeMeal,
                              menu,
                              cardKey
                            );
                            if (ok) {
                              setNotice(
                                `✓ ${menu.title} (${menu.cal} kkal) berhasil disimpan ke food_log (${activeMeal})!`
                              );
                            }
                          }}
                          className={`flex min-h-8 w-full items-center justify-center gap-1.5 rounded-[8px] px-2.5 py-1.5 text-[11px] leading-4 whitespace-nowrap text-white transition-colors disabled:opacity-60 cursor-pointer ${
                            isLoggedThis
                              ? "bg-[#125f43]"
                              : "bg-[#167653] hover:bg-[#125f43]"
                          } ${semiboldClass}`}
                        >
                          {isLoggingThis ? (
                            <>
                              <Loader2 className="h-3.5 w-3.5 animate-spin shrink-0" />
                              <span>Menyimpan...</span>
                            </>
                          ) : isLoggedThis ? (
                            <>
                              <Check className="h-3.5 w-3.5 shrink-0" />
                              <span>Tercatat ke Jurnal</span>
                            </>
                          ) : (
                            <>
                              <Plus className="h-3.5 w-3.5 shrink-0" />
                              <span>Pilih &amp; Catat ke Jurnal</span>
                            </>
                          )}
                        </button>
                      </article>
                    );
                  })}
                </div>
              </div>
            );
          })()}
        {activeTab === "Katalog" && (
          <>
            {/* FIT-103: Search bar (debounce 300 ms) + dropdown filter kalori */}
            <div className="flex w-full flex-col gap-2.5">
              <div className="grid w-full grid-cols-1 gap-2.5 sm:grid-cols-[1fr_175px]">
                <label className="flex w-full flex-col items-start gap-[7px]">
                  <span
                    className={`text-[13px] leading-[19.5px] text-[#203d32] ${semiboldClass}`}
                  >
                    Cari di katalog
                  </span>
                  <span className="flex min-h-[45px] w-full items-center gap-2 rounded-[10px] border border-solid border-[#e1e7df] bg-white px-3.5 py-2.5 focus-within:border-[#167653] transition-colors">
                    <input
                      value={searchQuery}
                      onChange={(event) => setSearchQuery(event.target.value)}
                      placeholder="Cari nama, kategori, kalori, porsi, atau barcode..."
                      className={`min-w-0 flex-1 bg-transparent text-sm leading-[21px] text-[#203d32] outline-none placeholder:text-[#a0aba4] ${textClass}`}
                      aria-label="Cari di katalog"
                    />
                    {searchQuery && (
                      <button
                        type="button"
                        onClick={() => {
                          setSearchQuery("");
                          setDebouncedQuery("");
                        }}
                        aria-label="Hapus kata kunci pencarian"
                        className="rounded-full p-0.5 text-[#728078] hover:bg-[#f0f3ec] hover:text-[#203d32] transition-colors cursor-pointer"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    )}
                    <Search className="h-[17px] w-[17px] shrink-0 text-[#728078]" />
                  </span>
                </label>

                <label className="flex w-full flex-col items-start gap-[7px]">
                  <span
                    className={`text-[13px] leading-[19.5px] text-[#203d32] ${semiboldClass}`}
                  >
                    Filter kalori
                  </span>
                  <span className="relative flex min-h-[45px] w-full items-center rounded-[10px] border border-solid border-[#e1e7df] bg-white px-3 focus-within:border-[#167653] transition-colors">
                    <select
                      value={calorieRange}
                      onChange={(event) => setCalorieRange(event.target.value)}
                      aria-label="Filter rentang kalori"
                      className={`w-full appearance-none bg-transparent pr-6 text-xs leading-[18px] text-[#203d32] outline-none cursor-pointer ${semiboldClass}`}
                    >
                      {calorieFilterOptions.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                    <ChevronDown className="pointer-events-none absolute right-3 h-4 w-4 text-[#728078]" />
                  </span>
                </label>
              </div>
            </div>

            <div className="flex flex-wrap items-start gap-2">
              {catalogSourceFilters.map((filter) => {
                const isActive = activeSourceFilter === filter.key;
                return (
                  <button
                    key={filter.key}
                    type="button"
                    aria-pressed={isActive}
                    onClick={() => setActiveSourceFilter(filter.key)}
                    className={`rounded-full px-2.5 py-1 text-[11px] leading-[16.5px] transition-colors cursor-pointer ${
                      isActive
                        ? "bg-[#eaf3e9] text-[#167653]"
                        : "bg-[#f0f3ec] text-[#728078] hover:bg-[#e4ebd0]"
                    } ${semiboldClass}`}
                  >
                    {filter.label}
                  </button>
                );
              })}
            </div>

            {/* Filter kategori makanan (PBI-07 / UC-21) */}
            <div
              className="flex flex-wrap items-start gap-2"
              role="group"
              aria-label="Filter kategori makanan"
            >
              {catalogCategories.map((category) => {
                const isActive = activeCategory === category;
                return (
                  <button
                    key={category}
                    type="button"
                    aria-pressed={isActive}
                    onClick={() => setActiveCategory(category)}
                    className={`rounded-full px-2.5 py-1 text-[11px] leading-[16.5px] transition-colors cursor-pointer ${
                      isActive
                        ? "bg-[#167653] text-white"
                        : "bg-[#f0f3ec] text-[#728078] hover:bg-[#e4ebd0]"
                    } ${semiboldClass}`}
                  >
                    {category}
                  </button>
                );
              })}
            </div>

            {/* FIT-105: Info jumlah hasil + daftar terurut atau empty state */}
            <div className="flex w-full items-center justify-between text-[11px] text-[#728078]">
              <span>
                {catalogLoading
                  ? "Mencari makanan di katalog..."
                  : `${catalogItems.length} makanan ditemukan`}
              </span>
              {!catalogLoading && catalogElapsedMs !== null && (
                <span>{catalogElapsedMs} ms</span>
              )}
            </div>

            <div className="flex max-h-[260px] w-full flex-col items-start gap-2.5 overflow-y-auto pr-1">
              {catalogLoading ? (
                <div className="flex w-full items-center justify-center gap-2 rounded-[10px] bg-[#f8faf6] px-4 py-6 text-xs text-[#728078]">
                  <Loader2 className="h-4 w-4 animate-spin text-[#167653]" />
                  <span>Memuat hasil dari katalog makanan...</span>
                </div>
              ) : catalogError ? (
                <div className="flex w-full flex-col items-start gap-2.5 rounded-[10px] border border-red-200 bg-red-50/70 p-4 text-xs text-red-700">
                  <p className={semiboldClass}>{catalogError}</p>
                  <button
                    type="button"
                    onClick={() => setCatalogRefreshTick((t) => t + 1)}
                    className={`rounded-lg border border-red-300 bg-white px-3 py-1.5 text-[11px] text-red-700 hover:bg-red-50 cursor-pointer ${semiboldClass}`}
                  >
                    Coba lagi
                  </button>
                </div>
              ) : catalogItems.length === 0 ? (
                <div
                  className="flex w-full flex-col items-center gap-2.5 rounded-[12px] border border-dashed border-[#d8e1d5] bg-[#f8faf6] p-5 text-center"
                  data-testid="catalog-empty-state"
                >
                  <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[#eaf3e9]">
                    <Search className="h-5 w-5 text-[#167653]" />
                  </div>
                  <p className={`text-xs text-[#203d32] ${semiboldClass}`}>
                    Makanan tidak ditemukan di katalog
                    {debouncedQuery ? ` untuk "${debouncedQuery}"` : ""}.
                  </p>
                  <p
                    className={`text-[11px] leading-[16.5px] text-[#728078] ${textClass}`}
                  >
                    Coba ubah kata kunci atau filter kalori, atau catat makanan
                    langsung menggunakan Quick Add.
                  </p>
                  <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
                    <button
                      type="button"
                      onClick={handleOpenQuickAddFromEmpty}
                      className={`inline-flex items-center gap-1.5 rounded-lg bg-[#167653] px-3.5 py-2 text-xs text-white transition-colors hover:bg-[#125f43] cursor-pointer ${semiboldClass}`}
                    >
                      <Plus className="h-3.5 w-3.5" />
                      <span>Gunakan Quick Add</span>
                    </button>
                    {hasActiveCatalogFilters && (
                      <button
                        type="button"
                        onClick={handleResetCatalogFilters}
                        className={`rounded-lg border border-[#e1e7df] bg-white px-3 py-2 text-xs text-[#203d32] transition-colors hover:bg-[#f0f3ec] cursor-pointer ${semiboldClass}`}
                      >
                        Reset filter
                      </button>
                    )}
                  </div>
                </div>
              ) : (
                catalogItems.map((item) => {
                  const isSelected =
                    selectedCatalog?.id_catalog === item.id_catalog;
                  return (
                    <button
                      key={item.id_catalog}
                      type="button"
                      onClick={() => setSelectedCatalog(item)}
                      className={`flex w-full items-start gap-3 rounded-[10px] p-[13px] text-left transition-colors cursor-pointer ${
                        isSelected
                          ? "bg-[#eaf3e9] border border-[#167653]/30"
                          : "bg-[#f8faf6] hover:bg-[#eaf3e9]/60"
                      }`}
                    >
                      <CheckCircle2
                        className={`h-5 w-5 shrink-0 mt-0.5 ${
                          isSelected ? "text-[#167653]" : "text-[#a0aba4]"
                        }`}
                      />
                      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                        <span
                          className={`text-[13px] leading-[19.5px] text-[#203d32] ${semiboldClass}`}
                        >
                          {item.name}
                        </span>
                        <span
                          className={`text-[11px] leading-[16.5px] text-[#728078] ${textClass}`}
                        >
                          Per 100 g • {item.calPer100g} kkal • P{" "}
                          {String(item.protPer100g).replace(".", ",")} · K{" "}
                          {String(item.carbPer100g).replace(".", ",")} · L{" "}
                          {String(item.fatPer100g).replace(".", ",")} g
                        </span>
                      </span>
                      <span
                        className={`shrink-0 text-[11px] text-[#167653] ${semiboldClass}`}
                      >
                        {isSelected ? "Terverifikasi" : "Pilih"}
                      </span>
                    </button>
                  );
                })
              )}
            </div>

            <div className="h-px w-full bg-[#e1e7df]" />
            <div className="flex w-full items-end gap-3.5">
              <Field
                label="Jumlah porsi"
                value={portion}
                onChange={setPortion}
                type="number"
                min="0.1"
                step="0.5"
              />
              <Field label="Basis porsi" value="100 g" />
            </div>
            <div className="flex w-full items-center gap-2.5">
              <div className="flex min-w-0 flex-1 flex-col gap-[3px]">
                <strong
                  className={`text-[22px] leading-[33px] text-[#203d32] ${boldClass}`}
                >
                  {previewCal} kkal
                </strong>
                <span
                  className={`text-[11px] leading-[16.5px] text-[#728078] ${textClass}`}
                >
                  {previewGram} g • P {String(previewProt).replace(".", ",")} · K{" "}
                  {String(previewCarb).replace(".", ",")} · L{" "}
                  {String(previewFat).replace(".", ",")} g
                </span>
              </div>
              <button
                type="button"
                disabled={savingLoading || !selectedCatalog}
                onClick={handleAddCatalogItem}
                className={`flex min-h-11 items-center justify-center gap-2 rounded-[10px] bg-[#167653] px-[18px] py-[11px] text-sm leading-[21px] text-white transition-colors hover:bg-[#125f43] disabled:opacity-60 cursor-pointer ${semiboldClass}`}
              >
                {savingLoading ? (
                  <Loader2 className="h-[17px] w-[17px] animate-spin" />
                ) : (
                  <Plus className="h-[17px] w-[17px]" />
                )}
                Tambah ke {activeMeal}
              </button>
            </div>
            <p
              className={`text-[10px] leading-[15px] text-[#728078] ${textClass}`}
            >
              Klik tombol di atas untuk menyimpan makanan ini ke jurnal{" "}
              {activeMeal} (tabel <code>food_log</code>).
            </p>
          </>
        )}

        {activeTab === "Quick Add" && (
          <QuickAddFoodForm
            variant="tab"
            name={qaName}
            onNameChange={setQaName}
            portion={qaPortion}
            onPortionChange={setQaPortion}
            calories={qaCalories}
            onCaloriesChange={setQaCalories}
            mealType={qaMealType}
            onMealTypeChange={handleSelectMealSlot}
            protein={qaProtein}
            onProteinChange={setQaProtein}
            carb={qaCarb}
            onCarbChange={setQaCarb}
            fat={qaFat}
            onFatChange={setQaFat}
            errorMessage={qaError}
            successMessage={qaSuccess || undefined}
            savingLoading={savingLoading}
            onSubmit={handleExecuteQuickAdd}
          />
        )}

        {activeTab === "Foto AI" && (
          <div className="flex w-full flex-col items-start gap-3.5 rounded-[12px] bg-[#eaf3e9] p-4 text-[#203d32] border border-[#dcebb2]">
            <div className="flex items-center gap-2 font-bold text-xs text-[#167653]">
              <Sparkles className="h-4 w-4 shrink-0 text-[#167653]" />
              <span>Smart Food Recognition (Gemini Vision AI)</span>
            </div>
            <p className={`text-xs text-[#728078] leading-relaxed ${textClass}`}>
              Ambil foto piring makanmu atau unggah gambar untuk dideteksi
              porsi, kalori, dan makronutrisinya secara otomatis dalam hitungan
              detik.
            </p>
            <button
              type="button"
              onClick={() =>
                navigate("/foto-ai", {
                  state: { selectedDate, selectedMealType: activeMeal },
                })
              }
              className={`inline-flex items-center gap-2 rounded-lg bg-[#167653] px-4 py-2.5 text-xs text-white transition-colors hover:bg-[#125f43] ${semiboldClass}`}
            >
              <Camera className="h-4 w-4" />
              <span>Buka Foto AI &amp; Analisis Piring</span>
            </button>
          </div>
        )}

        {activeTab === "Barcode" && (
          <BarcodeScannerPanel
            activeMeal={activeMeal}
            mealTabs={mealTabs}
            savingLoading={savingLoading}
            onSubmitBarcodeLog={onSubmitFoodLog}
            onSwitchToQuickAdd={() => setActiveTab("Quick Add")}
          />
        )}

        {notice && (
          <div className="flex w-full items-center gap-2 rounded-lg bg-[#eaf3e9] px-3.5 py-2.5 text-xs text-[#167653] border border-[#dcebb2] font-semibold">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-[#167653]" />
            <span>{notice}</span>
          </div>
        )}
      </section>
    </div>
  );
}

export const FoodJournalWorkspaceSection = (): ReactElement => {
  const location = useLocation();
  const navState = location.state as { selectedDate?: string } | null;
  const authUser = getAuthUser();
  const numericUserId = getNumericUserId(authUser);
  const [recommendationMeal, setRecommendationMeal] = useState("Makan siang");
  const [savingLoading, setSavingLoading] = useState(false);
  const [isDateMenuOpen, setIsDateMenuOpen] = useState(false);
  const [syncStatus, setSyncStatus] = useState<SyncStatus>("Memuat data");
  const markSynced = (): void => {
    setSyncStatus((current) =>
      current === "Gagal sinkron" || current === "Data tersimpan"
        ? current
        : "Data tersinkron",
    );
  };

  const [toast, setToast] = useState<{
    show: boolean;
    title: string;
    message: string;
    type: "success" | "error";
  }>({
    show: false,
    title: "",
    message: "",
    type: "success",
  });

  const showToast = (
    title: string,
    message: string,
    type: "success" | "error" = "success"
  ) => {
    setToast({ show: true, title, message, type });
    setTimeout(() => {
      setToast((prev) => ({ ...prev, show: false }));
    }, 3500);
  };

  const getLocalISODate = (d: Date) => {
    const year = d.getFullYear();
    const month = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
  };

  const todayStr = getLocalISODate(new Date());
  const yesterdayObj = new Date();
  yesterdayObj.setDate(yesterdayObj.getDate() - 1);
  const yesterdayStr = getLocalISODate(yesterdayObj);

  const [selectedDate, setSelectedDate] = useState<string>(() =>
    navState?.selectedDate && /^\d{4}-\d{2}-\d{2}$/.test(navState.selectedDate)
      ? navState.selectedDate
      : todayStr
  );

  const dateObj = new Date(`${selectedDate}T00:00:00`);
  const formattedDateLong = isNaN(dateObj.getTime())
    ? "Kamis, 12 November 2026"
    : dateObj.toLocaleDateString("id-ID", {
        weekday: "long",
        day: "numeric",
        month: "long",
        year: "numeric",
      });

  const formattedDateShort = isNaN(dateObj.getTime())
    ? "12 Nov 2026"
    : dateObj.toLocaleDateString("id-ID", {
        day: "numeric",
        month: "short",
        year: "numeric",
      });

  const shiftDateByDays = (deltaDays: number) => {
    const current = new Date(`${selectedDate}T00:00:00`);
    current.setDate(current.getDate() + deltaDays);
    const nextDateStr = getLocalISODate(current);
    handleSelectDate(nextDateStr);
  };

  const handleSelectDate = (newDateStr: string) => {
    setSelectedDate(newDateStr);
    setIsDateMenuOpen(false);
    showToast(
      "Tanggal Jurnal Diubah",
      `Menampilkan catatan makanan untuk tanggal ${newDateStr}.`,
      "success"
    );
  };

  const loadMealsForDate = (targetDate: string): Meal[] => {
    return getDefaultMealsForDate(targetDate, todayStr);
  };

  const [mealsList, setMealsList] = useState<Meal[]>(() =>
    loadMealsForDate(selectedDate)
  );
  const [apiTdeeDinamis, setApiTdeeDinamis] = useState<number>(1958);
  const [apiMenusBySlot, setApiMenusBySlot] = useState<
    Record<string, MenuRecommendationItem[]> | undefined
  >(undefined);
  const [loggingMenuKey, setLoggingMenuKey] = useState<string | null>(null);
  const [justLoggedMenuKey, setJustLoggedMenuKey] = useState<string | null>(
    null
  );

  const [dailySummary, setDailySummary] = useState({
    totalCalNum: 0,
    targetCalNum: 1958,
    progressPercent: 0,
    totalCalories: "0 kkal",
    protein: "0 / 100 g",
    karbo: "0 / 190 g",
    lemak: "0 / 60 g",
    sisaEnergi: "1.958 kkal",
  });
  const [lastAddedDelta, setLastAddedDelta] = useState<{
    cal: number;
    name: string;
  } | null>(null);

  const flashTodayTotalDelta = (addedCal: number, itemName: string) => {
    const rounded = Math.round(addedCal);
    if (rounded <= 0) return;
    setLastAddedDelta({ cal: rounded, name: itemName });
    window.setTimeout(() => {
      setLastAddedDelta((prev) =>
        prev && prev.cal === rounded && prev.name === itemName ? null : prev
      );
    }, 4500);
  };

  const updateSummaryFromMeals = (
    meals: Meal[],
    targetOverride?: number,
    serverTotals?: {
      total_kalori_kkal?: number;
      total_protein_g?: number;
      total_karbo_g?: number;
      total_lemak_g?: number;
    }
  ): number => {
    let totalCal = 0;
    let totalProt = 0;
    let totalCarb = 0;
    let totalFat = 0;

    if (
      serverTotals &&
      typeof serverTotals.total_kalori_kkal === "number" &&
      Number.isFinite(serverTotals.total_kalori_kkal)
    ) {
      totalCal = Math.max(0, serverTotals.total_kalori_kkal);
      totalProt = Math.max(0, Number(serverTotals.total_protein_g) || 0);
      totalCarb = Math.max(0, Number(serverTotals.total_karbo_g) || 0);
      totalFat = Math.max(0, Number(serverTotals.total_lemak_g) || 0);
    } else {
      meals.forEach((m) => {
        m.items.forEach((it) => {
          totalCal += Math.max(0, parseFloat(it.calories) || 0);
          if (it.nutrients && it.nutrients.length === 3) {
            totalProt += Math.max(0, Number(it.nutrients[0]) || 0);
            totalCarb += Math.max(0, Number(it.nutrients[1]) || 0);
            totalFat += Math.max(0, Number(it.nutrients[2]) || 0);
          }
        });
      });
    }

    const roundedTotalCal = Math.round(totalCal);
    const targetCal = Math.round(targetOverride ?? apiTdeeDinamis ?? 1958);
    const sisa = Math.max(0, targetCal - roundedTotalCal);
    const progressPercent =
      targetCal > 0
        ? Math.min(100, Math.round((roundedTotalCal / targetCal) * 100))
        : 0;

    setDailySummary({
      totalCalNum: roundedTotalCal,
      targetCalNum: targetCal,
      progressPercent,
      totalCalories: `${roundedTotalCal.toLocaleString("id-ID")} kkal`,
      protein: `${Math.round(totalProt)} / 100 g`,
      karbo: `${Math.round(totalCarb)} / 190 g`,
      lemak: `${Math.round(totalFat)} / 60 g`,
      sisaEnergi: `${sisa.toLocaleString("id-ID")} kkal`,
    });
    return roundedTotalCal;
  };

  useEffect(() => {
    let active = true;
    axios
      .get(
        `http://127.0.0.1:8000/api/menu-recommendations?id_user=${numericUserId}&tanggal=${selectedDate}&slot_makan=Makan%20siang`
      )
      .then((res) => {
        if (!active) return;
        const data = res.data?.data;
        if (!data) throw new Error("Respons rekomendasi tidak valid.");
        const tdeeVal = Number(data.tdee_dinamis_kkal);
        if (Number.isFinite(tdeeVal) && tdeeVal > 0) {
          setApiTdeeDinamis(tdeeVal);
          updateSummaryFromMeals(mealsList, tdeeVal);
        }
        if (
          data.rekomendasi_per_slot &&
          typeof data.rekomendasi_per_slot === "object"
        ) {
          const mapped: Record<string, MenuRecommendationItem[]> = {};
          Object.entries(data.rekomendasi_per_slot).forEach(
            ([slotKey, items]: [string, any]) => {
              if (Array.isArray(items)) {
                mapped[slotKey] = items.map((it: any) => {
                  const numId = Number(it.id_catalog);
                  const menuName = String(it.nama_makanan);
                  const menuCategory = String(it.kategori);
                  return {
                    id_catalog: Number.isInteger(numId) ? numId : undefined,
                    catalogUuid: it.id_catalog
                      ? String(it.id_catalog)
                      : undefined,
                    title: menuName,
                    category: menuCategory,
                    servingLabel: String(
                      it.ukuran_sajian ||
                        `${Math.round(Number(it.berat_gram) || 100)} g`
                    ),
                    gram: Math.round(Number(it.berat_gram) || 100),
                    cal: Math.round(Number(it.kalori) || 0),
                    prot: Number(it.protein_g) || 0,
                    carb: Number(it.karbohidrat_g) || 0,
                    fat: Number(it.lemak_g) || 0,
                    tag: String(it.label_gizi || "Menu sehat"),
                    image: resolveMenuImage(menuName, menuCategory),
                  };
                });
              }
            }
          );
          setApiMenusBySlot(mapped);
        }
        markSynced();
      })
      .catch(() => {
        setSyncStatus("Gagal sinkron");
      });
    return () => {
      active = false;
    };
  }, [numericUserId, selectedDate, mealsList]);

  useEffect(() => {
    let active = true;
    setSyncStatus("Memuat data");
    localStorage.setItem("fitbite_journal_active_date", selectedDate);
    const initialForDate = loadMealsForDate(selectedDate);
    setMealsList(initialForDate);
    updateSummaryFromMeals(initialForDate);

    axios
      .get(
        `http://127.0.0.1:8000/api/food-logs/${numericUserId}?tanggal=${selectedDate}`
      )
      .then((res) => {
        if (!active) return;
        const dbLogs = res.data?.data;
        if (Array.isArray(dbLogs)) {
          const grouped: Record<string, MealItem[]> = {
            Sarapan: [],
            "Makan siang": [],
            "Makan malam": [],
            Camilan: [],
          };

          dbLogs.forEach((row: any) => {
            const slotKey = normalizeSlotName(row.slot_makan);
            grouped[slotKey].push({
              id_food_log: row.id_food_log,
              name: row.nama_makanan,
              detail: `${Math.round(row.estimasi_gram)} g`,
              calories: String(Math.round(row.kalori)),
              nutrients: [
                Number(row.protein_g) || 0,
                Number(row.karbo_g) || 0,
                Number(row.lemak_g) || 0,
              ],
            });
          });

          const baseForDate = getDefaultMealsForDate(selectedDate, todayStr);
          const syncedMeals = baseForDate.map((meal) =>
            recalculateMealSlot(meal, grouped[meal.name] ?? [])
          );

          setMealsList(syncedMeals);
          updateSummaryFromMeals(syncedMeals);
          markSynced();
        } else {
          throw new Error("Respons jurnal makanan tidak valid.");
        }
      })
      .catch(() => {
        setSyncStatus("Gagal sinkron");
        showToast(
          "Gagal Memuat Jurnal",
          "Catatan makanan gagal dimuat dari server. Periksa koneksi lalu muat ulang halaman.",
          "error"
        );
      });
    return () => {
      active = false;
    };
  }, [numericUserId, selectedDate]);

  const handleUpdateMealSlot = (updatedSlot: Meal) => {
    const newMeals = mealsList.map((m) =>
      m.name === updatedSlot.name ? updatedSlot : m
    );
    setMealsList(newMeals);
    updateSummaryFromMeals(newMeals);
    window.dispatchEvent(new Event("fitbite-dashboard-refresh"));
  };

  const handleUpdateItemOnServer = (item: MealItem) => {
    if (!item.id_food_log) return;
    const gramMatch = item.detail.match(/(\d+(?:[.,]\d+)?)\s*(?:g|gr|gram)\b/i);
    const parsedGram = gramMatch ? Number(gramMatch[1].replace(",", ".")) : null;
    axios
      .put(`http://127.0.0.1:8000/api/food-logs/${item.id_food_log}`, {
        nama_makanan: item.name,
        kalori: Number(item.calories) || 0,
        protein_g: item.nutrients?.[0] ?? 0,
        karbo_g: item.nutrients?.[1] ?? 0,
        lemak_g: item.nutrients?.[2] ?? 0,
        ...(parsedGram && parsedGram > 0 ? { estimasi_gram: parsedGram } : {}),
      })
      .then(() => {
        window.dispatchEvent(new Event("fitbite-dashboard-refresh"));
      })
      .catch((err) => {
        console.warn("Gagal memperbarui log di DB:", err);
        showToast(
          "Gagal Memperbarui Makanan",
          "Perubahan makanan gagal disimpan ke server. Periksa koneksi lalu muat ulang halaman.",
          "error"
        );
      });
  };

  const handleDeleteFromServer = (id_food_log?: number) => {
    if (!id_food_log) return;
    axios
      .delete(`http://127.0.0.1:8000/api/food-logs/${id_food_log}`)
      .then(() => {
        setSyncStatus("Data tersimpan");
        window.dispatchEvent(new Event("fitbite-dashboard-refresh"));
      })
      .catch((err) => {
        setSyncStatus("Gagal sinkron");
        console.warn("Gagal hapus log dari DB:", err);
      });
  };

  const handleSubmitFoodLog = async (payload: {
    slotName: string;
    method: string;
    id_catalog?: string | number;
    barcode?: string;
    name: string;
    portionMultiplier: number;
    baseGram: number;
    calPer100g: number;
    protPer100g: number;
    carbPer100g: number;
    fatPer100g: number;
    customDetail?: string;
    onSuccessTotal?: (totalCal: number) => void;
  }): Promise<boolean> => {
    setSavingLoading(true);
    try {
      const isBarcodeMethod =
        payload.method === "barcode" && Boolean(payload.barcode);
      const isQuickAddMethod = payload.method === "quick_add";
      const endpoint = isBarcodeMethod
        ? "http://127.0.0.1:8000/api/foods/barcode/log"
        : isQuickAddMethod
          ? "http://127.0.0.1:8000/api/food-logs/quick-add"
          : "http://127.0.0.1:8000/api/food-logs";
      const requestBody = isBarcodeMethod
        ? {
            id_user: numericUserId,
            id_catalog: payload.id_catalog ? String(payload.id_catalog) : null,
            barcode: payload.barcode,
            tanggal: selectedDate,
            slot_makan: payload.slotName,
            nama_makanan: payload.name,
            jumlah_porsi: payload.portionMultiplier,
            berat_gram_per_sajian: payload.baseGram,
            kalori_per_sajian: payload.calPer100g,
            protein_per_sajian: payload.protPer100g,
            karbo_per_sajian: payload.carbPer100g,
            lemak_per_sajian: payload.fatPer100g,
          }
        : isQuickAddMethod
          ? {
              id_user: numericUserId,
              tanggal: selectedDate,
              slot_makan: payload.slotName,
              nama_makanan: payload.name,
              kalori: payload.calPer100g,
              protein_g: payload.protPer100g,
              karbo_g: payload.carbPer100g,
              lemak_g: payload.fatPer100g,
              estimasi_gram: payload.baseGram,
              catatan_porsi: payload.customDetail,
            }
          : {
              id_user: numericUserId,
              id_catalog:
                typeof payload.id_catalog === "number"
                  ? payload.id_catalog
                  : null,
              tanggal: selectedDate,
              slot_makan: payload.slotName,
              metode_input: payload.method,
              nama_makanan: payload.name,
              jumlah_porsi: payload.portionMultiplier,
              basis_gram: payload.baseGram,
              kalori_per_100g: payload.calPer100g,
              protein_per_100g: payload.protPer100g,
              karbo_per_100g: payload.carbPer100g,
              lemak_per_100g: payload.fatPer100g,
            };
      const response = await axios.post(endpoint, requestBody);
      setSyncStatus("Data tersimpan");

      const savedRow = response.data?.data;
      const newMealItem: MealItem = {
        id_food_log: savedRow?.id_food_log,
        name: savedRow?.nama_makanan || payload.name,
        detail:
          payload.customDetail ||
          `${Math.round(
            savedRow?.estimasi_gram ||
              payload.portionMultiplier * payload.baseGram
          )} g`,
        calories: String(
          Math.round(
            savedRow?.kalori ?? payload.calPer100g * payload.portionMultiplier
          )
        ),
        nutrients: [
          Number(
            savedRow?.protein_g ??
              (payload.protPer100g * payload.portionMultiplier).toFixed(1)
          ),
          Number(
            savedRow?.karbo_g ??
              (payload.carbPer100g * payload.portionMultiplier).toFixed(1)
          ),
          Number(
            savedRow?.lemak_g ??
              (payload.fatPer100g * payload.portionMultiplier).toFixed(1)
          ),
        ],
      };

      const canonicalTargetSlot = normalizeSlotName(
        savedRow?.slot_makan || payload.slotName
      );
      const newMeals = mealsList.map((m) => {
        if (m.name === canonicalTargetSlot) {
          return recalculateMealSlot(m, [...m.items, newMealItem]);
        }
        return m;
      });

      setMealsList(newMeals);
      const updatedTotalCal = updateSummaryFromMeals(
        newMeals,
        apiTdeeDinamis,
        response.data?.ringkasan_harian
      );
      payload.onSuccessTotal?.(updatedTotalCal);
      flashTodayTotalDelta(Number(newMealItem.calories), newMealItem.name);
      window.dispatchEvent(new Event("fitbite-dashboard-refresh"));

      showToast(
        "Berhasil Dicatat ke Jurnal",
        `${newMealItem.name} (+${newMealItem.calories} kkal) disimpan ke ${payload.slotName} • Today's Total: ${updatedTotalCal.toLocaleString("id-ID")} kkal.`,
        "success"
      );
      return true;
    } catch (error: any) {
      setSyncStatus("Gagal sinkron");
      console.error("Error POST /api/food-logs:", error);
      const errMsg =
        error?.response?.data?.detail?.[0]?.msg ||
        error?.response?.data?.detail ||
        "Pastikan server FastAPI (port 8000) aktif.";
      showToast("Gagal Menyimpan Makanan", String(errMsg), "error");
      return false;
    } finally {
      setSavingLoading(false);
    }
  };

  const handleLogRecommendedMenu = async (
    slotName: string,
    menu: MenuRecommendationItem,
    cardKey: string
  ): Promise<boolean> => {
    setLoggingMenuKey(cardKey);
    setSavingLoading(true);
    try {
      const response = await axios.post(
        "http://127.0.0.1:8000/api/menu-recommendations/log",
        {
          id_user: numericUserId,
          tanggal: selectedDate,
          slot_makan: slotName,
          id_catalog: menu.catalogUuid ?? null,
          nama_makanan: menu.title,
          jumlah_porsi: 1,
          berat_gram: menu.gram,
          kalori: menu.cal,
          protein_g: menu.prot,
          karbohidrat_g: menu.carb,
          lemak_g: menu.fat,
          tdee_dinamis: apiTdeeDinamis,
        }
      );
      setSyncStatus("Data tersimpan");

      const savedRow = response.data?.data;
      const newMealItem: MealItem = {
        id_food_log: savedRow?.id_food_log,
        name: savedRow?.nama_makanan || menu.title,
        detail: `${menu.servingLabel} • ${Math.round(
          savedRow?.estimasi_gram || menu.gram
        )} g`,
        calories: String(Math.round(savedRow?.kalori ?? menu.cal)),
        nutrients: [
          Number(savedRow?.protein_g ?? menu.prot),
          Number(savedRow?.karbo_g ?? menu.carb),
          Number(savedRow?.lemak_g ?? menu.fat),
        ],
      };

      const targetSlotName = normalizeSlotName(
        savedRow?.slot_makan || slotName
      );
      const newMeals = mealsList.map((m) => {
        if (m.name === targetSlotName) {
          return recalculateMealSlot(m, [...m.items, newMealItem]);
        }
        return m;
      });

      setMealsList(newMeals);
      updateSummaryFromMeals(newMeals, apiTdeeDinamis);
      flashTodayTotalDelta(Number(newMealItem.calories), newMealItem.name);
      window.dispatchEvent(new Event("fitbite-dashboard-refresh"));
      setJustLoggedMenuKey(cardKey);
      window.setTimeout(() => {
        setJustLoggedMenuKey((prev) => (prev === cardKey ? null : prev));
      }, 2500);

      showToast(
        "Berhasil Dicatat ke Jurnal",
        response.data?.message ||
          `${newMealItem.name} (${newMealItem.calories} kkal) disimpan ke food_log (${targetSlotName}).`,
        "success"
      );
      return true;
    } catch (error: any) {
      setSyncStatus("Gagal sinkron");
      console.error("Error POST /api/menu-recommendations/log:", error);
      const errMsg =
        error?.response?.data?.detail?.[0]?.msg ||
        error?.response?.data?.detail ||
        "Pastikan server FastAPI (port 8000) aktif.";
      showToast("Gagal Menyimpan Rekomendasi", String(errMsg), "error");
      return false;
    } finally {
      setLoggingMenuKey(null);
      setSavingLoading(false);
    }
  };

  return (
    <main className="relative flex h-screen min-h-0 min-w-0 flex-1 flex-col overflow-y-auto bg-[#f8faf6]">
      <aside
        aria-live="polite"
        data-testid="toast-notification"
        data-toast-type={toast.type}
        data-toast-visible={toast.show ? "true" : "false"}
        className={`fixed top-6 right-8 z-50 flex items-start gap-3.5 rounded-[14px] border px-4 py-3.5 shadow-[0_8px_24px_rgba(22,118,83,0.14)] transition-all duration-300 ease-out ${
          toast.show
            ? "translate-y-0 opacity-100 scale-100"
            : "-translate-y-4 opacity-0 pointer-events-none scale-95"
        } ${
          toast.type === "success"
            ? "border-[#cce1d8] bg-[#f2f7f4] text-[#167653]"
            : "border-[#e9cdc6] bg-[#fcf0ed] text-[#b15348]"
        }`}
      >
        <div
          className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${
            toast.type === "success"
              ? "bg-[#167653] text-white"
              : "bg-[#b15348] text-white"
          }`}
        >
          {toast.type === "success" ? (
            <CheckCircle2 className="h-5 w-5" strokeWidth={2.3} />
          ) : (
            <AlertTriangle className="h-4 w-4" />
          )}
        </div>

        <div className="flex flex-col pr-3">
          <strong
            className={`text-xs leading-[18px] text-[#203d32] ${boldClass}`}
          >
            {toast.title}
          </strong>
          <span
            className={`text-[11px] leading-[16px] text-[#5c6b62] ${textClass}`}
          >
            {toast.message}
          </span>
        </div>

        <button
          type="button"
          onClick={() => setToast((prev) => ({ ...prev, show: false }))}
          className="ml-auto -mr-1 -mt-1 rounded-md p-1 text-[#728078] hover:bg-[#e1e7df]/60 hover:text-[#203d32] transition-colors"
        >
          <X className="h-4 w-4" />
        </button>
      </aside>

      <header className="sticky top-0 z-10 flex h-[78px] w-full shrink-0 items-center justify-between border-b border-solid border-[#e1e7df] bg-white px-9">
        <nav className="flex items-center gap-2" aria-label="Breadcrumb">
          <span
            className={`text-xs leading-[18px] text-[#728078] ${textClass}`}
          >
            Ruang sehat
          </span>
          <ChevronRight className="h-3.5 w-3.5 text-[#728078]" />
          <span
            className={`text-xs leading-[18px] text-[#203d32] ${semiboldClass}`}
          >
            Jurnal makanan
          </span>
        </nav>
        <div className="flex items-center gap-[18px]">
          <span
            className={`rounded-full bg-[#f0f3ec] px-2.5 py-1 text-[11px] text-[#728078] ${semiboldClass}`}
          >
            {syncStatus}
          </span>
          <MemberHeaderActions />
        </div>
      </header>

      <div className="flex w-full flex-col gap-6 px-4 sm:px-6 lg:px-9 pb-7 pt-[30px]">
        <section className="flex w-full items-center justify-between gap-6">
          <div className="flex min-w-0 flex-1 flex-col gap-[5px]">
            <h1
              className={`text-3xl leading-[37.5px] tracking-[-0.24px] text-[#203d32] ${textClass}`}
            >
              Makan dengan sadar, catat dengan mudah.
            </h1>
            <p
              className={`text-[13px] leading-[19.5px] text-[#728078] ${textClass}`}
            >
              {formattedDateLong} • Catatan hingga 18.30 WIB
            </p>
          </div>

          <div className="relative flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => shiftDateByDays(-1)}
              title="Hari sebelumnya (Kemarin)"
              className="flex h-11 w-9 items-center justify-center rounded-[10px] border border-[#e1e7df] bg-white text-[#203d32] hover:bg-[#eaf3e9] hover:text-[#167653] transition-colors cursor-pointer"
            >
              ‹
            </button>

            <button
              type="button"
              onClick={() => setIsDateMenuOpen((prev) => !prev)}
              className={`flex min-h-11 items-center gap-2 rounded-[10px] border border-solid border-[#167653]/40 bg-white px-[16px] py-[11px] text-sm text-[#167653] shadow-2xs transition-colors hover:bg-[#eaf3e9] cursor-pointer ${semiboldClass}`}
            >
              <Calendar className="h-[17px] w-[17px]" />
              <span>{formattedDateShort}</span>
              <ChevronDown className="h-4 w-4 text-[#728078]" />
            </button>

            <button
              type="button"
              onClick={() => shiftDateByDays(1)}
              title="Hari berikutnya"
              className="flex h-11 w-9 items-center justify-center rounded-[10px] border border-[#e1e7df] bg-white text-[#203d32] hover:bg-[#eaf3e9] hover:text-[#167653] transition-colors cursor-pointer"
            >
              ›
            </button>

            {isDateMenuOpen && (
              <div className="absolute right-0 top-[52px] z-40 flex w-[260px] flex-col gap-2 rounded-[14px] border border-[#e1e7df] bg-white p-3.5 shadow-lg">
                <span className="text-[11px] font-bold uppercase tracking-wider text-[#728078]">
                  Pilih Tanggal Jurnal
                </span>

                <button
                  type="button"
                  onClick={() => handleSelectDate(todayStr)}
                  className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs transition-colors cursor-pointer ${
                    selectedDate === todayStr
                      ? "bg-[#167653] font-bold text-white"
                      : "bg-[#f8faf6] text-[#203d32] hover:bg-[#eaf3e9]"
                  }`}
                >
                  <span>Hari Ini</span>
                  <span className="text-[11px] opacity-85">{todayStr}</span>
                </button>

                <button
                  type="button"
                  onClick={() => handleSelectDate(yesterdayStr)}
                  className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs transition-colors cursor-pointer ${
                    selectedDate === yesterdayStr
                      ? "bg-[#167653] font-bold text-white"
                      : "bg-[#f8faf6] text-[#203d32] hover:bg-[#eaf3e9]"
                  }`}
                >
                  <span>Kemarin (1.200 kkal)</span>
                  <span className="text-[11px] opacity-85">{yesterdayStr}</span>
                </button>

                <div className="my-1 h-px w-full bg-[#e1e7df]" />

                <label className="flex flex-col gap-1 text-[11px] text-[#728078]">
                  <span>Pilih dari kalender:</span>
                  <input
                    type="date"
                    value={selectedDate}
                    aria-label="Pilih tanggal kalender"
                    onChange={(e) => {
                      if (/^\d{4}-\d{2}-\d{2}$/.test(e.target.value)) {
                        handleSelectDate(e.target.value);
                      }
                    }}
                    className="rounded-lg border border-[#e1e7df] bg-[#f8faf6] px-2.5 py-1.5 text-xs font-medium text-[#203d32] outline-none focus:border-[#167653]"
                  />
                </label>

                <label className="flex flex-col gap-1 text-[11px] text-[#728078]">
                  <span>Atau ketik tanggal (YYYY-MM-DD):</span>
                  <input
                    type="text"
                    defaultValue={selectedDate}
                    placeholder="2026-11-11"
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        const val = (e.target as HTMLInputElement).value.trim();
                        if (/^\d{4}-\d{2}-\d{2}$/.test(val)) {
                          handleSelectDate(val);
                        }
                      }
                    }}
                    className="rounded-lg border border-[#e1e7df] bg-[#f8faf6] px-2.5 py-1.5 text-xs font-medium text-[#203d32] outline-none focus:border-[#167653]"
                  />
                </label>
              </div>
            )}
          </div>
        </section>

        <section
          data-testid="todays-total-indicator"
          className={`flex w-full flex-col gap-4 rounded-[18px] bg-[#124b39] p-[22px] shadow-sm transition-all duration-300 ${
            lastAddedDelta ? "ring-2 ring-[#7ad39c] shadow-[0_0_0_4px_rgba(122,211,156,0.18)]" : ""
          }`}
          aria-label="Ringkasan nutrisi"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-3">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`text-xs uppercase tracking-wider text-[#c1d4c8] ${semiboldClass}`}
              >
                Today&apos;s Total
              </span>
              <span className="text-[11px] text-white/60">
                • {formattedDateShort}
              </span>
              {lastAddedDelta && (
                <span
                  data-testid="todays-total-delta"
                  className={`inline-flex items-center gap-1 rounded-full bg-[#7ad39c]/20 px-2.5 py-0.5 text-[11px] text-[#b9f6ce] ${semiboldClass}`}
                >
                  +{lastAddedDelta.cal} kkal ({lastAddedDelta.name})
                </span>
              )}
            </div>
            <span
              data-testid="todays-total-progress-label"
              className={`text-[11px] text-[#c1d4c8] ${semiboldClass}`}
            >
              {dailySummary.totalCalNum.toLocaleString("id-ID")} /{" "}
              {dailySummary.targetCalNum.toLocaleString("id-ID")} kkal (
              {dailySummary.progressPercent}%)
            </span>
          </div>

          <div className="grid w-full grid-cols-2 sm:grid-cols-5 gap-4">
            {[
              [
                "Kalori masuk",
                dailySummary.totalCalories,
                "todays-total-calories",
              ],
              ["Protein", dailySummary.protein, "todays-total-protein"],
              ["Karbohidrat", dailySummary.karbo, "todays-total-karbo"],
              ["Lemak", dailySummary.lemak, "todays-total-lemak"],
              ["Sisa energi", dailySummary.sisaEnergi, "todays-total-sisa"],
            ].map(([label, value, testId]) => (
              <div key={label} className="flex flex-1 flex-col gap-[5px]">
                <span
                  className={`text-[11px] leading-[16.5px] text-[#c1d4c8] ${textClass}`}
                >
                  {label}
                </span>
                <strong
                  data-testid={testId}
                  className={`text-[21px] leading-[31.5px] text-white ${textClass}`}
                >
                  {value}
                </strong>
              </div>
            ))}
          </div>

          <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/15">
            <div
              data-testid="todays-total-progress-bar"
              className="h-full rounded-full bg-[#7ad39c] transition-all duration-500 ease-out"
              style={{ width: `${dailySummary.progressPercent}%` }}
            />
          </div>
        </section>

        <section className="flex w-full flex-col lg:flex-row items-start gap-6">
          <div className="flex w-full lg:w-[400px] xl:w-[500px] shrink-0 flex-col gap-4">
            {mealsList.map((meal) => (
              <MealCard
                key={meal.name}
                meal={meal}
                onUpdateMeal={handleUpdateMealSlot}
                onUpdateItemOnServer={handleUpdateItemOnServer}
                onDeleteFromServer={handleDeleteFromServer}
                onValidationError={(msg) =>
                  showToast("Validasi Gagal", msg, "error")
                }
              />
            ))}
            <p
              className={`text-[10px] leading-[15px] text-[#728078] ${textClass}`}
            >
              Kalori per item dalam kkal. Nutrisi dan porsi merupakan estimasi;
              pembulatan dapat membuat kalori sedikit berbeda dari perhitungan
              makro.
            </p>
          </div>
          <div className="w-full min-w-0 flex-1">
            <AddFoodPanel
              onSubmitFoodLog={handleSubmitFoodLog}
              onLogRecommendation={handleLogRecommendedMenu}
              loggingMenuKey={loggingMenuKey}
              justLoggedMenuKey={justLoggedMenuKey}
              savingLoading={savingLoading}
              mealsList={mealsList}
              selectedDate={selectedDate}
              dailyTargetCal={apiTdeeDinamis}
              todayTotalCalories={dailySummary.totalCalNum}
              apiMenusBySlot={apiMenusBySlot}
            />
          </div>
        </section>

        <section
          id="rekomendasi-menu"
          data-testid="section-rekomendasi-menu"
          className="flex w-full flex-col gap-[15px]"
        >
          {(() => {
            const bottomSlotInfo = computeSlotQuotaInfo(
              recommendationMeal,
              mealsList,
              apiTdeeDinamis,
              apiMenusBySlot
            );
            return (
              <>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="flex flex-col gap-0.5">
                    <h2
                      className={`text-[19px] leading-[28.5px] text-[#203d32] ${boldClass}`}
                    >
                      Rekomendasi Menu Sesuai Kuota
                    </h2>
                    <p
                      className={`text-xs leading-[18px] text-[#728078] ${textClass}`}
                    >
                      Saran menu sehat dari katalog untuk{" "}
                      <strong className={semiboldClass}>
                        {bottomSlotInfo.meta.displayLabel}
                      </strong>{" "}
                      • Sisa kuota slot:{" "}
                      <strong className={`text-[#167653] ${semiboldClass}`}>
                        {bottomSlotInfo.remainingCal} kkal
                      </strong>{" "}
                      (dari {bottomSlotInfo.allocatedCal} kkal) • Kebutuhan
                      makro: P {bottomSlotInfo.remainingProt} g · K{" "}
                      {bottomSlotInfo.remainingCarb} g · L{" "}
                      {bottomSlotInfo.remainingFat} g
                    </p>
                  </div>
                  <span
                    className={`rounded-full bg-[#eaf3e9] px-3 py-1 text-[11px] leading-[16.5px] text-[#167653] ${semiboldClass}`}
                  >
                    Alokasi {Math.round(bottomSlotInfo.meta.share * 100)}% •
                    nilai estimasi
                  </span>
                </div>

                <SegmentedTabs
                  values={mealTabs}
                  selected={recommendationMeal}
                  onSelect={setRecommendationMeal}
                  testIdPrefix="rekomendasi-waktu"
                />

                <div
                  data-testid="daftar-kartu-saran-menu"
                  className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4"
                >
                  {bottomSlotInfo.menus.map((rec) => {
                    const cardKey = `grid-${recommendationMeal}-${rec.title}`;
                    const isLoggingThis = loggingMenuKey === cardKey;
                    const isLoggedThis = justLoggedMenuKey === cardKey;
                    return (
                    <article
                      key={`${recommendationMeal}-${rec.title}`}
                      data-testid="kartu-saran-menu"
                      className="flex flex-col gap-2.5 overflow-hidden rounded-2xl border border-solid border-[#e1e7df] bg-white p-3 shadow-xs hover:shadow-sm transition-shadow"
                    >
                      <div className="relative">
                        <img
                          className="h-[136px] w-full rounded-[10px] object-cover"
                          src={rec.image}
                          alt={rec.title}
                        />
                        <span
                          className={`absolute top-2.5 left-2.5 rounded-full px-2.5 py-0.5 text-[10px] shadow-2xs ${
                            rec.fitsQuota
                              ? "bg-[#167653] text-white"
                              : "bg-[#fbf2e2] text-[#a86c24]"
                          } ${semiboldClass}`}
                        >
                          {rec.fitsQuota
                            ? "Pas sisa kuota"
                            : "Opsi porsi ringan"}
                        </span>
                        <span
                          className={`absolute top-2.5 right-2.5 rounded-full bg-white/95 px-2.5 py-0.5 text-[11px] text-[#203d32] shadow-2xs ${boldClass}`}
                        >
                          {rec.cal} kkal
                        </span>
                      </div>

                      <div className="flex flex-col gap-[5px] px-[2px] flex-1">
                        <span
                          className={`text-[10px] leading-3.5 uppercase tracking-wider text-[#167653] ${semiboldClass}`}
                        >
                          {rec.category} • {rec.tag}
                        </span>
                        <h3
                          className={`text-[14px] leading-[20px] text-[#203d32] ${boldClass}`}
                        >
                          {rec.title}
                        </h3>
                        <p
                          className={`text-[11px] leading-[16px] text-[#728078] ${textClass}`}
                        >
                          {rec.servingLabel} • {rec.gram} g
                        </p>
                        <div className="mt-auto flex flex-wrap items-center gap-1 pt-1.5 text-[10px] text-[#5c6b62]">
                          <span className="rounded-md bg-[#f0f3ec] px-1.5 py-0.5 font-medium text-[#203d32]">
                            P {String(rec.prot).replace(".", ",")} g
                          </span>
                          <span className="rounded-md bg-[#f0f3ec] px-1.5 py-0.5 font-medium text-[#203d32]">
                            K {String(rec.carb).replace(".", ",")} g
                          </span>
                          <span className="rounded-md bg-[#f0f3ec] px-1.5 py-0.5 font-medium text-[#203d32]">
                            L {String(rec.fat).replace(".", ",")} g
                          </span>
                        </div>
                      </div>

                      <button
                        type="button"
                        data-testid="btn-pilih-catat-rekomendasi"
                        aria-label={`Pilih & Catat ${rec.title} ke Jurnal (${recommendationMeal})`}
                        disabled={savingLoading || isLoggingThis}
                        onClick={() => {
                          handleLogRecommendedMenu(
                            recommendationMeal,
                            rec,
                            cardKey
                          );
                        }}
                        className={`flex min-h-8 w-full items-center justify-center gap-1 rounded-[8px] border border-solid px-2.5 py-1.5 text-[11px] leading-4 whitespace-nowrap transition-colors disabled:opacity-60 cursor-pointer ${
                          isLoggedThis
                            ? "border-[#167653] bg-[#eaf3e9] text-[#125f43]"
                            : "border-[#cfe0d5] bg-[#f8faf6] text-[#167653] hover:bg-[#eaf3e9] hover:border-[#167653]/40"
                        } ${semiboldClass}`}
                      >
                        {isLoggingThis ? (
                          <>
                            <Loader2 className="h-3.5 w-3.5 animate-spin shrink-0" />
                            <span>Menyimpan...</span>
                          </>
                        ) : isLoggedThis ? (
                          <>
                            <Check className="h-3.5 w-3.5 shrink-0" />
                            <span>Tercatat ke Jurnal</span>
                          </>
                        ) : (
                          <>
                            <Plus className="h-3.5 w-3.5 shrink-0" />
                            <span>Pilih &amp; Catat ke Jurnal</span>
                          </>
                        )}
                      </button>
                    </article>
                    );
                  })}
                </div>
              </>
            );
          })()}
        </section>
      </div>

      <footer className="flex w-full items-start justify-between px-9 pb-6 pt-2">
        <p className={`text-[10px] leading-[15px] text-[#728078] ${textClass}`}>
          FitBite mendukung kebiasaan sehat, bukan pengganti dokter atau ahli
          gizi.
        </p>
        <span
          className={`text-[10px] leading-[15px] text-[#728078] ${textClass}`}
        >
          FitBite © 2026
        </span>
      </footer>
    </main>
  );
};