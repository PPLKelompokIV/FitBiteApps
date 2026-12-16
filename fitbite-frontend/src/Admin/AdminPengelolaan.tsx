import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { AdministratorNavigationSection } from './AdministratorNavigationSection';
import { AdminPageHeader } from './AdminPageHeader';
import { AdminSummaryCards, type AdminFoodStats } from './AdminSummaryCards';
import type { SyncStatus } from '../utils/syncStatus';
import { getAuthToken } from '../utils/auth';

// ─── Types ───────────────────────────────────────────────────────────────────

type Verifikasi = 'Terverifikasi' | 'Perlu tinjau';

interface Food {
  id: string;
  nama: string;
  kategori: string;
  basis: number;
  kkal: number;
  protein: number;
  karbo: number;
  lemak: number;
  sumber: string;
  verifikasi: Verifikasi;
  aktif: boolean;
}

interface FoodForm {
  nama: string;
  kategori: string;
  basis: string;
  kkal: string;
  protein: string;
  karbo: string;
  lemak: string;
  sumber: string;
  verifikasi: Verifikasi;
}

type FormErrors = Partial<Record<keyof FoodForm, string>>;

interface NotificationState {
  type: 'success' | 'error';
  title: string;
  message: string;
}

// ─── Seed Data ────────────────────────────────────────────────────────────────

const SUMBER_DEFAULT = 'Katalog referensi';

const KATEGORI_LIST = [
  'Pokok', 'Lauk', 'Sayur', 'Buah', 'Camilan',
  'Serealia', 'Lauk hewani', 'Lauk nabati', 'Susu & olahan',
];
const VERIFIKASI_LIST: Verifikasi[] = ['Terverifikasi', 'Perlu tinjau'];
const STATUS_LIST = ['Aktif', 'Nonaktif', 'Semua'];

const VERIFIKASI_BADGE: Record<Verifikasi, string> = {
  Terverifikasi: 'bg-green-100 text-green-700',
  'Perlu tinjau': 'bg-amber-100 text-amber-700',
};

// ─── Helpers ──────────────────────────────────────────────────────────────────

const API_URL = 'http://localhost:8000/api/admin/foods';
const PAGE_SIZE = 7;

const fmt = (n: number | undefined | null): string =>
  typeof n === 'number' && !isNaN(n)
    ? n.toLocaleString('id-ID', { minimumFractionDigits: 0, maximumFractionDigits: 1 })
    : String(n ?? '');

const toNum = (s: string): number => {
  if (!s || !s.trim()) return NaN;
  return Number(s.trim().replace(',', '.'));
};

const EMPTY_FORM: FoodForm = {
  nama: '',
  kategori: '',
  basis: '100',
  kkal: '',
  protein: '',
  karbo: '',
  lemak: '',
  sumber: SUMBER_DEFAULT,
  verifikasi: 'Perlu tinjau',
};

const toForm = (f: Food): FoodForm => ({
  nama: f?.nama || '',
  kategori: f?.kategori || '',
  basis: fmt(f?.basis ?? 100),
  kkal: fmt(f?.kkal ?? 0),
  protein: fmt(f?.protein ?? 0),
  karbo: fmt(f?.karbo ?? 0),
  lemak: fmt(f?.lemak ?? 0),
  sumber: f?.sumber || SUMBER_DEFAULT,
  verifikasi: f?.verifikasi || 'Perlu tinjau',
});

// Validasi data gizi positif (FIT-32)
const validateFoodForm = (formData: FoodForm): FormErrors => {
  const errors: FormErrors = {};

  if (!formData.nama.trim()) {
    errors.nama = 'Nama makanan wajib diisi';
  }

  if (!formData.kategori) {
    errors.kategori = 'Kategori makanan wajib dipilih';
  }

  const basis = toNum(formData.basis);
  if (Number.isNaN(basis) || basis <= 0) {
    errors.basis = 'Basis berat harus bernilai positif (> 0 g)';
  }

  const kkal = toNum(formData.kkal);
  if (Number.isNaN(kkal) || kkal <= 0) {
    errors.kkal = 'Energi wajib diisi angka positif (> 0 kkal)';
  }

  const protein = toNum(formData.protein);
  if (Number.isNaN(protein) || protein < 0) {
    errors.protein = 'Protein harus bernilai positif (≥ 0 g)';
  }

  const karbo = toNum(formData.karbo);
  if (Number.isNaN(karbo) || karbo < 0) {
    errors.karbo = 'Karbo harus bernilai positif (≥ 0 g)';
  }

  const lemak = toNum(formData.lemak);
  if (Number.isNaN(lemak) || lemak < 0) {
    errors.lemak = 'Lemak harus bernilai positif (≥ 0 g)';
  }

  return errors;
};

// ─── Icons ────────────────────────────────────────────────────────────────────

const Svg: React.FC<{ size?: number; sw?: number; children: React.ReactNode }> = ({ size = 16, sw = 1.8, children }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={sw} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {children}
  </svg>
);

const IconShield = () => <Svg size={16}><path d="M12 3l8 3v6c0 4.5-3.2 8-8 9-4.8-1-8-4.5-8-9V6l8-3z" /></Svg>;
const IconSearch = () => <Svg size={16}><circle cx="11" cy="11" r="7" /><path d="M20 20l-3.5-3.5" /></Svg>;
const IconPencil = () => <Svg size={16} sw={2}><path d="M4 20h4L19 9a2.1 2.1 0 0 0-3-3L5 17l-1 3z" /><path d="M14 7l3 3" /></Svg>;
const IconPower = () => <Svg size={16} sw={2}><path d="M12 3v8" /><path d="M7 6.3a8 8 0 1 0 10 0" /></Svg>;
const IconPlus = () => <Svg size={16} sw={2.2}><path d="M12 5v14M5 12h14" /></Svg>;
const IconTick = () => <Svg size={16} sw={2.2}><path d="M5 12.5l4.5 4.5L19 7.5" /></Svg>;
const IconAlert = () => <Svg size={16}><circle cx="12" cy="12" r="10" /><line x1="12" y1="8" x2="12" y2="12" /><line x1="12" y1="16" x2="12.01" y2="16" /></Svg>;
const IconClose = () => <Svg size={14} sw={2.2}><path d="M18 6L6 18M6 6l12 12" /></Svg>;
const IconScale = () => (
  <Svg size={16}>
    <path d="M12 3v18M7 21h10" />
    <path d="M5 7h14" />
    <path d="M5 7l-3 7a3.5 3.5 0 0 0 6 0L5 7zM19 7l-3 7a3.5 3.5 0 0 0 6 0l-3-7z" />
  </Svg>
);

// ─── Component ────────────────────────────────────────────────────────────────

const AdminPengelolaan: React.FC = () => {
  const [foods, setFoods] = useState<Food[]>([]);
  const [loading, setLoading] = useState(true);
  const [syncStatus, setSyncStatus] = useState<SyncStatus>('Memuat data');
  const [search, setSearch] = useState('');
  const [filterKategori, setFilterKategori] = useState('semua');
  const [filterStatus, setFilterStatus] = useState('Aktif');
  const [page, setPage] = useState(1);
  const [currentItem, setCurrentItem] = useState<Food | null>(null);
  const [formData, setFormData] = useState<FoodForm>(EMPTY_FORM);
  const [formErrors, setFormErrors] = useState<FormErrors>({});
  const [notification, setNotification] = useState<NotificationState | null>(null);
  const [isAddMode, setIsAddMode] = useState(false);

  useEffect(() => {
    if (!notification || notification.type !== 'success') return;
    const timer = setTimeout(() => setNotification(null), 6000);
    return () => clearTimeout(timer);
  }, [notification]);

  const fetchFoods = async (): Promise<void> => {
    setLoading(true);
    const token = getAuthToken();
    if (!token) {
      setNotification({
        type: 'error',
        title: 'Sesi administrator tidak ditemukan',
        message: 'Silakan masuk kembali untuk memuat katalog makanan.',
      });
      setSyncStatus('Belum disinkronkan');
      setLoading(false);
      return;
    }

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch(API_URL, {
        headers: { Authorization: `Bearer ${token}` },
        signal: controller.signal,
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(
          typeof result.detail === 'string'
            ? result.detail
            : `Server mengembalikan ${response.status}`
        );
      }
      if (!Array.isArray(result.data)) throw new Error('Format data katalog tidak valid.');
      const list = result.data as Food[];
      setFoods(list);
      const selected = list[0] ?? null;
      setCurrentItem(selected);
      if (selected) setFormData(toForm(selected));
      setSyncStatus('Data tersinkron');
      setNotification(null);
    } catch (error) {
      const message =
        error instanceof Error ? error.message : 'Gagal memuat katalog makanan.';
      setNotification({
        type: 'error',
        title: 'Gagal memuat katalog makanan',
        message:
          error instanceof DOMException && error.name === 'AbortError'
            ? 'Permintaan ke server melewati batas waktu. Coba muat ulang halaman.'
            : message,
      });
      setSyncStatus('Gagal sinkron');
    } finally {
      clearTimeout(timer);
      setLoading(false);
    }
  };

  useEffect(() => { void fetchFoods(); }, []);

  const setField = <K extends keyof FoodForm>(key: K, value: FoodForm[K]): void => {
    setFormData(prev => ({ ...prev, [key]: value }));
    if (formErrors[key]) {
      setFormErrors(prev => {
        const next = { ...prev };
        delete next[key];
        return next;
      });
    }
  };

  const handleAddNew = (): void => {
    setIsAddMode(true);
    setCurrentItem(null);
    setFormData(EMPTY_FORM);
    setFormErrors({});
    setNotification(null);
  };

  const handleEdit = (item: Food): void => {
    setIsAddMode(false);
    setCurrentItem(item);
    setFormData(toForm(item));
    setFormErrors({});
  };

  const handleCancelAdd = (): void => {
    setIsAddMode(false);
    if (currentItem) {
      handleEdit(currentItem);
    } else if (foods[0]) {
      handleEdit(foods[0]);
    } else {
      setFormData(EMPTY_FORM);
    }
  };

  const handleSubmit = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();

    const errors = validateFoodForm(formData);
    if (Object.keys(errors).length > 0) {
      setFormErrors(errors);
      setNotification({
        type: 'error',
        title: 'Validasi Data Gizi Gagal',
        message: 'Pastikan seluruh nilai gizi (energi, protein, karbo, lemak, dan basis berat) bernilai positif dan tidak kosong.',
      });
      return;
    }

    setFormErrors({});

    const basis = toNum(formData.basis);
    const kkal = toNum(formData.kkal);
    const protein = toNum(formData.protein);
    const karbo = toNum(formData.karbo);
    const lemak = toNum(formData.lemak);

    const values = {
      nama: formData.nama.trim(),
      kategori: formData.kategori,
      basis,
      kkal,
      protein,
      karbo,
      lemak,
      sumber: formData.sumber.trim() || SUMBER_DEFAULT,
      verifikasi: formData.verifikasi,
    };

    const token = getAuthToken();
    if (!token) {
      setNotification({
        type: 'error',
        title: 'Sesi administrator tidak ditemukan',
        message: 'Silakan masuk kembali sebelum menyimpan perubahan.',
      });
      return;
    }

    const isCreating = isAddMode || !currentItem;
    const url = isCreating ? API_URL : `${API_URL}/${currentItem.id}`;
    setSyncStatus('Memuat data');
    try {
      const response = await fetch(url, {
        method: isCreating ? 'POST' : 'PUT',
        headers: {
          Authorization: `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(values),
      });
      const result = await response.json();
      if (!response.ok) {
        const detail =
          typeof result.detail === 'string'
            ? result.detail
            : result.message || `Server mengembalikan ${response.status}`;
        throw new Error(detail);
      }

      const savedFood = result.data as Food;
      if (!savedFood?.id) throw new Error('Server tidak mengembalikan data makanan.');
      setFoods((previous) =>
        isCreating
          ? [...previous, savedFood]
          : previous.map((food) => (food.id === savedFood.id ? savedFood : food))
      );
      setCurrentItem(savedFood);
      setFormData(toForm(savedFood));
      setIsAddMode(false);
      setFormErrors({});
      setSyncStatus('Data tersimpan');
      setNotification({
        type: 'success',
        title: isCreating ? 'Berhasil Disimpan!' : 'Perubahan Berhasil Disimpan!',
        message: result.message || `Data "${savedFood.nama}" berhasil disimpan.`,
      });
    } catch (error) {
      setSyncStatus('Gagal sinkron');
      setNotification({
        type: 'error',
        title: 'Gagal menyimpan makanan',
        message: error instanceof Error ? error.message : 'Terjadi kesalahan saat menyimpan data.',
      });
    }
  };

  const handleToggleAktif = async (id: string): Promise<void> => {
    const target = foods.find((food) => food.id === id);
    if (!target) return;
    const next = !target.aktif;
    if (!next && !confirm('Nonaktifkan makanan ini? Catatan lama pengguna tetap tersimpan.')) return;

    const token = getAuthToken();
    if (!token) {
      setNotification({
        type: 'error',
        title: 'Sesi administrator tidak ditemukan',
        message: 'Silakan masuk kembali sebelum mengubah status makanan.',
      });
      return;
    }

    try {
      const response = await fetch(`${API_URL}/${id}/status`, {
        method: 'PATCH',
        headers: {
          Authorization: `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ aktif: next }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(
          typeof result.detail === 'string'
            ? result.detail
            : `Server mengembalikan ${response.status}`
        );
      }
      const updatedFood = result.data as Food;
      setFoods((previous) =>
        previous.map((food) => (food.id === updatedFood.id ? updatedFood : food))
      );
      if (currentItem?.id === updatedFood.id) {
        setCurrentItem(updatedFood);
        setFormData(toForm(updatedFood));
      }
      setNotification({
        type: 'success',
        title: next ? 'Makanan Diaktifkan' : 'Makanan Dinonaktifkan',
        message: result.message || `Status "${target.nama}" berhasil diubah.`,
      });
      setSyncStatus('Data tersimpan');
    } catch (error) {
      setNotification({
        type: 'error',
        title: 'Gagal mengubah status makanan',
        message: error instanceof Error ? error.message : 'Terjadi kesalahan saat memperbarui status.',
      });
      setSyncStatus('Gagal sinkron');
    }
  };

  const filtered = (Array.isArray(foods) ? foods : []).filter(f => {
    if (!f) return false;
    const q = String(search || '').trim().toLowerCase();
    let matchSearch = true;
    if (q) {
      const numTokens = (val: number | undefined | null) => {
        if (val === undefined || val === null) return '';
        const raw = String(val);
        const formatted = fmt(val);
        return `${raw} ${formatted} ${raw.replace('.', ',')} ${raw.replace(',', '.')}`;
      };
      const haystack = [
        f.nama,
        f.kategori,
        f.sumber,
        f.verifikasi,
        numTokens(f.basis),
        `${f.basis}g ${f.basis} g ${fmt(f.basis)}g ${fmt(f.basis)} g`,
        numTokens(f.kkal),
        `${f.kkal}kkal ${f.kkal} kkal ${f.kkal} kal`,
        numTokens(f.protein),
        numTokens(f.karbo),
        numTokens(f.lemak),
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase();

      const tokens = q.split(/\s+/).filter(Boolean);
      matchSearch = tokens.every(t => {
        const altComma = t.replace('.', ',');
        const altDot = t.replace(',', '.');
        return haystack.includes(t) || haystack.includes(altComma) || haystack.includes(altDot);
      });
    }
    const matchKategori = filterKategori === 'semua' || f.kategori === filterKategori;
    const matchStatus =
      filterStatus === 'Semua' || (filterStatus === 'Aktif' ? Boolean(f.aktif) : !f.aktif);
    return matchSearch && matchKategori && matchStatus;
  });

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const startItem = filtered.length === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const endItem = Math.min(page * PAGE_SIZE, filtered.length);
  const visibleFoods = filtered.slice(startItem - 1, endItem);
  const foodStats: AdminFoodStats = {
    total: foods.length,
    active: foods.filter((food) => food.aktif).length,
    inactive: foods.filter((food) => !food.aktif).length,
    verified: foods.filter((food) => food.verifikasi === 'Terverifikasi').length,
    pending: foods.filter((food) => food.verifikasi === 'Perlu tinjau').length,
  };

  useEffect(() => {
    setPage((currentPage) => Math.min(currentPage, totalPages));
  }, [totalPages]);

  const baseInputCls =
    'w-full text-sm rounded-lg px-3 py-2 outline-none transition-colors duration-200';
  const getInputCls = (field?: keyof FoodForm): string =>
    field && formErrors[field]
      ? `${baseInputCls} border border-red-400 bg-red-50/40 text-red-900 focus:border-red-600`
      : `${baseInputCls} border border-[#d0dbd5] bg-white focus:border-[#124b39]`;
  const labelCls = 'text-xs font-medium text-[#4a7060]';

  return (
    <>
      <style>{`
        @keyframes fadeSlideUp {
          from { opacity: 0; transform: translateY(8px); }
          to { opacity: 1; transform: translateY(0); }
        }
        .animate-tab-content {
          animation: fadeSlideUp 0.3s cubic-bezier(0.16, 1, 0.3, 1) forwards;
        }
      `}</style>

      {/* Toast Notifikasi Melayang di Kanan Atas (FIT-32) */}
      {notification && (
        <div
          role="status"
          aria-live="polite"
          data-testid="toast-notifikasi"
          data-status={notification.type}
          className={`fixed top-5 right-6 z-50 max-w-md flex items-start gap-3 px-4 py-3.5 rounded-xl shadow-lg border animate-tab-content ${
            notification.type === 'success'
              ? 'bg-[#eaf3e9] border-[#167653]/30 text-[#124b39]'
              : 'bg-red-50 border-red-300 text-red-800'
          }`}
        >
          <span
            className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full ${
              notification.type === 'success'
                ? 'bg-[#124b39] text-white'
                : 'bg-red-600 text-white'
            }`}
          >
            {notification.type === 'success' ? <IconTick /> : <IconAlert />}
          </span>
          <div className="flex-1 text-xs">
            <p className="font-bold text-sm">{notification.title}</p>
            <p className="mt-0.5 leading-relaxed">{notification.message}</p>
          </div>
          <button
            type="button"
            aria-label="Tutup notifikasi"
            onClick={() => setNotification(null)}
            className="opacity-70 hover:opacity-100 p-1 rounded-md transition-opacity"
          >
            <IconClose />
          </button>
        </div>
      )}

      <div className="flex h-screen items-start overflow-hidden bg-[#f6f7f2] text-[#1d2926]">
        <AdministratorNavigationSection />

        <main className="flex-1 min-w-0 h-screen overflow-y-auto flex flex-col">
          <AdminPageHeader currentPage="Katalog makanan" syncStatus={syncStatus} />

          <div className="flex flex-col gap-5 p-8">
            {/* Hero */}
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="text-[11px] font-bold tracking-wider text-[#124b39]">PENGELOLAAN FITBITE</p>
                <h1 className="text-3xl font-medium tracking-tight text-[#1d2926] mt-1">
                  Referensi rapi, pengalaman lebih baik.
                </h1>
                <p className="text-xs text-[#6b8c7a] mt-1.5">Ruang administrator • Senin, 19 Oktober 2026</p>
              </div>
              <button
                type="button"
                data-testid="btn-tambah-makanan"
                onClick={handleAddNew}
                className="flex items-center gap-2 bg-[#124b39] text-white text-sm font-medium px-4 py-2 rounded-lg hover:bg-[#0e3a2c] hover:shadow-md transition-all duration-300 whitespace-nowrap active:scale-95"
              >
                <IconPlus /> Tambah makanan
              </button>
            </div>

            {/* Banner */}
            <div className="flex items-center gap-2 bg-[#eaf3e9] text-[#124b39] text-xs rounded-lg px-4 py-2.5">
              <IconShield />
              <span>
                Batas akses admin: katalog makanan, aktivitas &amp; MET, serta metadata akun. Berat badan, profil
                kesehatan, foto, dan jurnal pribadi tidak tersedia di area ini.
              </span>
            </div>

            {/* Stats */}
            <AdminSummaryCards
              foodStats={
                syncStatus === 'Data tersinkron' || syncStatus === 'Data tersimpan'
                  ? foodStats
                  : undefined
              }
            />

            {/* Tabs */}
            <div role="tablist" className="grid grid-cols-3 bg-[#eaf3e9] rounded-xl p-1 relative">
              <button
                type="button"
                role="tab"
                aria-selected="true"
                aria-current="page"
                className="py-2 text-sm rounded-lg relative z-10 bg-white font-bold text-[#124b39] shadow-sm transform scale-[1.02]"
              >
                Katalog makanan
              </button>
              <Link
                to="/admin/aktivitas"
                role="tab"
                aria-selected="false"
                className="py-2 text-center text-sm rounded-lg transition-all duration-300 ease-out relative z-10 text-[#4a7060] hover:bg-white/40"
              >
                Aktivitas &amp; MET
              </Link>
              <Link
                to="/admin/pantau"
                role="tab"
                aria-selected="false"
                className="py-2 text-center text-sm rounded-lg transition-all duration-300 ease-out relative z-10 text-[#4a7060] hover:bg-white/40"
              >
                Akun pengguna
              </Link>
            </div>

            {/* AREA KONTEN TAB DENGAN ANIMASI */}
            <div className="animate-tab-content">
              <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_340px] gap-6 items-start">
                {/* Tabel */}
                <section className="bg-white rounded-2xl border border-[#e1e7df] p-6 shadow-sm min-w-0">
                  <h2 className="text-base font-bold text-[#1d2926]">Katalog makanan</h2>
                  <p className="text-xs text-[#6b8c7a] mt-0.5">
                    Nilai nutrisi mengikuti basis berat yang tercantum pada setiap makanan.
                  </p>

                  <div className="grid grid-cols-[1fr_140px_120px] gap-3 mt-4">
                    <div className="flex flex-col gap-1">
                      <label className={labelCls}>Cari makanan</label>
                      <div className="relative">
                        <input
                          type="text"
                          data-testid="input-cari"
                          placeholder="Cari nama, kategori, basis (100), kkal, makro..."
                          value={search}
                          onChange={e => { setSearch(e.target.value); setPage(1); }}
                          className={`${getInputCls()} pr-9 transition-shadow focus:shadow-sm`}
                        />
                        <span className="absolute right-3 top-1/2 -translate-y-1/2 text-[#4a7060] pointer-events-none">
                          <IconSearch />
                        </span>
                      </div>
                    </div>
                    <div className="flex flex-col gap-1">
                      <label className={labelCls}>Kategori</label>
                      <select data-testid="filter-kategori" value={filterKategori} onChange={e => { setFilterKategori(e.target.value); setPage(1); }} className={getInputCls()}>
                        <option value="semua">Semua</option>
                        {KATEGORI_LIST.map(k => <option key={k} value={k}>{k}</option>)}
                      </select>
                    </div>
                    <div className="flex flex-col gap-1">
                      <label className={labelCls}>Status</label>
                      <select data-testid="filter-status" value={filterStatus} onChange={e => { setFilterStatus(e.target.value); setPage(1); }} className={getInputCls()}>
                        {STATUS_LIST.map(s => <option key={s} value={s}>{s}</option>)}
                      </select>
                    </div>
                  </div>

                  <div className="mt-4 overflow-x-auto">
                    {loading ? (
                      <div className="flex items-center justify-center h-32 text-sm text-[#6b8c7a]">Memuat data...</div>
                    ) : filtered.length === 0 ? (
                      <div className="flex items-center justify-center h-32 text-sm text-[#6b8c7a]">Tidak ada data.</div>
                    ) : (
                      <table className="w-full text-sm">
                        <thead className="bg-[#f0f5f2] text-[11px] text-[#6b8c7a] uppercase tracking-wide">
                          <tr>
                            <th className="text-left px-4 py-3 rounded-l-lg">Makanan</th>
                            <th className="text-right px-2 py-3">Basis</th>
                            <th className="text-right px-2 py-3">Kkal</th>
                            <th className="text-right px-2 py-3">P (g)</th>
                            <th className="text-right px-2 py-3">K (g)</th>
                            <th className="text-right px-2 py-3">L (g)</th>
                            <th className="text-center px-3 py-3">Verifikasi</th>
                            <th className="text-center px-3 py-3 rounded-r-lg">Aksi</th>
                          </tr>
                        </thead>
                        <tbody data-testid="tabel-makanan">
                          {visibleFoods.map(f => (
                            <tr
                              key={f.id}
                              data-testid="baris-makanan"
                              onClick={() => handleEdit(f)}
                              className={`border-t border-[#f0f5f2] cursor-pointer transition-all duration-200 ${
                                currentItem?.id === f.id ? 'bg-[#eaf3e9]' : 'hover:bg-[#f6f9f7]'
                              } ${f.aktif ? '' : 'opacity-60 grayscale-[30%]'}`}
                            >
                              <td className="px-4 py-3">
                                <p className="font-medium text-[#1d2926]">{f.nama}</p>
                                <p className="text-xs text-[#6b8c7a] mt-0.5">{f.kategori}</p>
                              </td>
                              <td className="px-2 py-3 text-right whitespace-nowrap text-[#4a7060]">{fmt(f.basis)} g</td>
                              <td className="px-2 py-3 text-right font-bold text-[#1d2926]">{fmt(f.kkal)}</td>
                              <td className="px-2 py-3 text-right text-[#4a7060]">{fmt(f.protein)}</td>
                              <td className="px-2 py-3 text-right text-[#4a7060]">{fmt(f.karbo)}</td>
                              <td className="px-2 py-3 text-right text-[#4a7060]">{fmt(f.lemak)}</td>
                              <td className="px-3 py-3 text-center">
                                <span
                                  className={`text-xs font-medium px-2.5 py-1 rounded-full whitespace-nowrap transition-colors duration-200 ${VERIFIKASI_BADGE[f.verifikasi]}`}
                                >
                                  {f.verifikasi}
                                </span>
                              </td>
                              <td className="px-3 py-3">
                                <div className="flex gap-2 justify-center">
                                  <button
                                    type="button"
                                    aria-label={`Edit ${f.nama}`}
                                    onClick={e => { e.stopPropagation(); handleEdit(f); }}
                                    className="text-[#124b39] hover:text-[#0e3a2c] hover:bg-[#eaf3e9] p-1.5 rounded-md transition-colors"
                                  >
                                    <IconPencil />
                                  </button>
                                  <button
                                    type="button"
                                    aria-label={f.aktif ? `Nonaktifkan ${f.nama}` : `Aktifkan ${f.nama}`}
                                    onClick={e => { e.stopPropagation(); handleToggleAktif(f.id); }}
                                    className="text-[#6b8c7a] hover:text-red-600 hover:bg-red-50 p-1.5 rounded-md transition-colors"
                                  >
                                    <IconPower />
                                  </button>
                                </div>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    )}
                  </div>

                  <div className="flex items-center justify-between border-t border-[#e1e7df] mt-2 pt-3 text-xs text-[#6b8c7a]">
                    <span>
                      {filtered.length === 0
                        ? 'Menampilkan 0 makanan'
                        : `Menampilkan ${startItem}–${endItem} dari ${filtered.length} makanan`}
                    </span>
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={page <= 1 || loading}
                        onClick={() => setPage((currentPage) => Math.max(1, currentPage - 1))}
                        aria-label="Halaman sebelumnya"
                        className="p-1 rounded-md border border-[#d0dbd5] text-[#124b39] disabled:opacity-40 hover:bg-[#eaf3e9]"
                      >
                        ‹
                      </button>
                      <span className="px-2 font-medium text-[#124b39]">
                        Halaman {page} / {totalPages}
                      </span>
                      <button
                        type="button"
                        disabled={page >= totalPages || loading}
                        onClick={() => setPage((currentPage) => Math.min(totalPages, currentPage + 1))}
                        aria-label="Halaman berikutnya"
                        className="p-1 rounded-md border border-[#d0dbd5] text-[#124b39] disabled:opacity-40 hover:bg-[#eaf3e9]"
                      >
                        ›
                      </button>
                    </div>
                  </div>
                  <p className="border-t border-[#e1e7df] mt-3 pt-3 text-xs text-[#6b8c7a] leading-relaxed">
                    Data katalog diambil dari database. Status verifikasi menunjukkan alur tinjauan internal, bukan
                    klaim validasi klinis.
                  </p>
                </section>

                {/* Form edit + catatan */}
                <div className="flex flex-col gap-4 min-w-0">
                  <aside className="flex flex-col bg-white rounded-2xl border border-[#e1e7df] p-6 gap-4 shadow-sm transition-all duration-300">
                    <div>
                      <h2 className="text-base font-bold text-[#1d2926]">
                        {isAddMode || !currentItem ? 'Tambah makanan' : 'Edit makanan'}
                      </h2>
                      <p className="text-xs text-[#6b8c7a] mt-0.5">
                        {isAddMode || !currentItem
                          ? 'Entri baru • validasi gizi positif aktif'
                          : `${currentItem?.nama ?? '-'} • entri ${currentItem?.aktif ? 'aktif' : 'nonaktif'}`}
                      </p>
                    </div>

                    {/* Banner Inline Notifikasi Sukses / Error di dalam Form (FIT-32) */}
                    {notification && (
                      <div
                        className={`flex items-start gap-2.5 p-3 rounded-xl text-xs border animate-tab-content ${
                          notification.type === 'success'
                            ? 'bg-[#eaf3e9] border-[#167653]/30 text-[#124b39]'
                            : 'bg-red-50 border-red-200 text-red-700'
                        }`}
                      >
                        <span className="mt-0.5 shrink-0">
                          {notification.type === 'success' ? <IconTick /> : <IconAlert />}
                        </span>
                        <div className="flex-1">
                          <p className="font-bold">{notification.title}</p>
                          <p className="mt-0.5 leading-relaxed">{notification.message}</p>
                        </div>
                      </div>
                    )}

                    <form onSubmit={handleSubmit} className="flex flex-col gap-3" noValidate>
                      <div className="flex flex-col gap-1">
                        <label className={labelCls}>Nama makanan</label>
                        <input
                          type="text"
                          data-testid="input-nama"
                          value={formData.nama}
                          onChange={e => setField('nama', e.target.value)}
                          placeholder="cth. Nasi merah matang"
                          className={getInputCls('nama')}
                        />
                        {formErrors.nama && (
                          <span data-testid="error-nama" className="text-[11px] text-red-600 font-medium">{formErrors.nama}</span>
                        )}
                      </div>

                      <div className="flex flex-col gap-1">
                        <label className={labelCls}>Kategori</label>
                        <select
                          data-testid="select-kategori"
                          value={formData.kategori}
                          onChange={e => setField('kategori', e.target.value)}
                          className={getInputCls('kategori')}
                        >
                          <option value="">Pilih kategori</option>
                          {KATEGORI_LIST.map(k => <option key={k} value={k}>{k}</option>)}
                        </select>
                        {formErrors.kategori && (
                          <span className="text-[11px] text-red-600 font-medium">{formErrors.kategori}</span>
                        )}
                      </div>

                      <div className="grid grid-cols-2 gap-3">
                        <div className="flex flex-col gap-1">
                          <label className={labelCls}>Basis berat</label>
                          <div className="relative">
                            <input
                              type="text"
                              inputMode="decimal"
                              data-testid="input-basis"
                              value={formData.basis}
                              onChange={e => setField('basis', e.target.value)}
                              className={`${getInputCls('basis')} pr-8`}
                            />
                            <span className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-[#6b8c7a] pointer-events-none">g</span>
                          </div>
                          {formErrors.basis && (
                            <span data-testid="error-basis" className="text-[10px] text-red-600 font-medium leading-tight">{formErrors.basis}</span>
                          )}
                        </div>
                        <div className="flex flex-col gap-1">
                          <label className={labelCls}>Energi</label>
                          <div className="relative">
                            <input
                              type="text"
                              inputMode="decimal"
                              data-testid="input-kkal"
                              value={formData.kkal}
                              onChange={e => setField('kkal', e.target.value)}
                              placeholder="> 0"
                              className={`${getInputCls('kkal')} pr-11`}
                            />
                            <span className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-[#6b8c7a] pointer-events-none">kkal</span>
                          </div>
                          {formErrors.kkal && (
                            <span data-testid="error-kkal" className="text-[10px] text-red-600 font-medium leading-tight">{formErrors.kkal}</span>
                          )}
                        </div>
                      </div>

                      <div className="grid grid-cols-3 gap-3">
                        {([
                          ['Protein', 'protein'],
                          ['Karbo', 'karbo'],
                          ['Lemak', 'lemak'],
                        ] as const).map(([label, key]) => (
                          <div key={key} className="flex flex-col gap-1">
                            <label className={labelCls}>{label}</label>
                            <div className="relative">
                              <input
                                type="text"
                                inputMode="decimal"
                                data-testid={`input-${key}`}
                                value={formData[key]}
                                onChange={e => setField(key, e.target.value)}
                                placeholder="≥ 0"
                                className={`${getInputCls(key)} pr-7 px-2`}
                              />
                              <span className="absolute right-2 top-1/2 -translate-y-1/2 text-xs text-[#6b8c7a] pointer-events-none">g</span>
                            </div>
                            {formErrors[key] && (
                              <span data-testid={`error-${key}`} className="text-[10px] text-red-600 font-medium leading-tight">{formErrors[key]}</span>
                            )}
                          </div>
                        ))}
                      </div>

                      <div className="flex flex-col gap-1">
                        <label className={labelCls}>Sumber referensi</label>
                        <input
                          type="text"
                          value={formData.sumber}
                          onChange={e => setField('sumber', e.target.value)}
                          className={getInputCls('sumber')}
                        />
                      </div>

                      <div className="flex flex-col gap-1">
                        <label className={labelCls}>Status verifikasi</label>
                        <select
                          value={formData.verifikasi}
                          onChange={e => setField('verifikasi', e.target.value as Verifikasi)}
                          className={getInputCls('verifikasi')}
                        >
                          {VERIFIKASI_LIST.map(v => <option key={v} value={v}>{v}</option>)}
                        </select>
                      </div>

                      <div className="flex flex-col gap-2 pt-2">
                        <button
                          type="submit"
                          data-testid="btn-simpan"
                          className="flex items-center justify-center gap-2 bg-[#124b39] text-white text-sm font-medium py-2 rounded-lg hover:bg-[#0e3a2c] active:scale-[0.98] transition-all duration-200"
                        >
                          <IconTick /> {isAddMode || !currentItem ? 'Tambah makanan' : 'Simpan perubahan'}
                        </button>
                        {!isAddMode && currentItem && (
                          <button
                            type="button"
                            onClick={() => handleToggleAktif(currentItem.id)}
                            className="flex items-center justify-center gap-2 bg-white border border-red-200 text-red-600 text-sm font-medium py-2 rounded-lg hover:bg-red-50 active:scale-[0.98] transition-all duration-200"
                          >
                            <IconPower /> {currentItem.aktif ? 'Nonaktifkan makanan' : 'Aktifkan makanan'}
                          </button>
                        )}
                      </div>

                      {!isAddMode ? (
                        <p className="text-xs text-[#6b8c7a] leading-relaxed mt-2 text-center">
                          Nonaktif menghilangkan entri dari pilihan baru, bukan menghapus catatan lama pengguna.
                        </p>
                      ) : (
                        <button
                          type="button"
                          onClick={handleCancelAdd}
                          className="text-xs text-[#6b8c7a] hover:text-[#1d2926] hover:underline text-center mt-2 transition-colors"
                        >
                          Batal
                        </button>
                      )}
                    </form>
                  </aside>

                  <div className="flex gap-2 bg-[#eaf3e9] text-[#124b39] text-xs rounded-xl p-4 leading-relaxed border border-[#cfe2d3]">
                    <span className="mt-0.5 shrink-0"><IconScale /></span>
                    <p>
                      Nilai katalog menggunakan basis berat pada tabel. Jurnal pengguna menyesuaikan energi dan makro secara
                      proporsional terhadap porsi yang dipilih.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <footer className="mt-auto flex items-center justify-between px-8 pb-6 text-xs text-[#6b8c7a]">
            <span>Area administrasi • Tidak memuat data kesehatan pribadi pengguna.</span>
            <span>FitBite © 2026</span>
          </footer>
        </main>
      </div>
    </>
  );
};

export default AdminPengelolaan;
