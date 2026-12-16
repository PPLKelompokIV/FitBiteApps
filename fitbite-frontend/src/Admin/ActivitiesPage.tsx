import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { AdministratorNavigationSection } from './AdministratorNavigationSection';
import { AdminPageHeader } from './AdminPageHeader';
import type { SyncStatus } from '../utils/syncStatus';
import { AdminSummaryCards, type AdminActivityStats } from './AdminSummaryCards';
import { getAuthToken } from '../utils/auth';

// ─── Types ───────────────────────────────────────────────────────────────────

type TabKey = 'katalog' | 'aktivitas' | 'akun';
type KategoriEnergi = 'Ringan' | 'Sedang' | 'Berat';

interface Activity {
  id: string;
  nama: string;
  kategori: string;
  kategoriEnergi: KategoriEnergi;
  met: number;
  aktif: boolean;
}

interface ActivityForm {
  nama: string;
  kategori: string;
  kategoriEnergi: string;
  met: string;
}

const KATEGORI_LIST = [
  'Jalan kaki', 'Lari', 'Bersepeda', 'Renang',
  'Latihan kekuatan', 'Fleksibilitas', 'Kardio', 'Lainnya',
];
const KATEGORI_ENERGI_LIST = ['Ringan', 'Sedang', 'Berat'];
const STATUS_LIST = ['Aktif', 'Nonaktif', 'Semua'];

// ─── Helpers ──────────────────────────────────────────────────────────────────

const API_URL = 'http://localhost:8000/api/admin/activities';
const PAGE_SIZE = 7;

const fmtMet = (n: number): string =>
  n.toLocaleString('id-ID', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

const toNum = (s: string): number => parseFloat(s.replace(',', '.'));

const EMPTY_FORM: ActivityForm = {
  nama: '',
  kategori: '',
  kategoriEnergi: '',
  met: '',
};

const toForm = (a: Activity): ActivityForm => ({
  nama: a.nama,
  kategori: a.kategori,
  kategoriEnergi: a.kategoriEnergi,
  met: fmtMet(a.met),
});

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
const IconAlert = () => <Svg size={16}><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></Svg>;

// ─── Component ────────────────────────────────────────────────────────────────

const ActivitiesPage: React.FC = () => {
  const tab: TabKey = 'aktivitas';
  const [activities, setActivities] = useState<Activity[]>([]);
  const [loading, setLoading] = useState(true);
  const [syncStatus, setSyncStatus] = useState<SyncStatus>('Memuat data');
  const [loadError, setLoadError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [filterKategori, setFilterKategori] = useState('semua');
  const [filterStatus, setFilterStatus] = useState('Aktif');
  const [page, setPage] = useState(1);
  const [formData, setFormData] = useState<ActivityForm>(EMPTY_FORM);
  const [isAddMode, setIsAddMode] = useState(false);
  const [currentItem, setCurrentItem] = useState<Activity | null>(null);

  const fetchActivities = async (): Promise<void> => {
    setLoading(true);
    const token = getAuthToken();
    if (!token) {
      setLoadError('Sesi administrator tidak ditemukan. Silakan masuk kembali.');
      setSyncStatus('Belum disinkronkan');
      setLoading(false);
      return;
    }

    try {
      const response = await fetch(API_URL, {
        headers: { Authorization: `Bearer ${token}` },
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(
          typeof result.detail === 'string'
            ? result.detail
            : `Server mengembalikan ${response.status}`
        );
      }
      if (!Array.isArray(result.data)) throw new Error('Format data aktivitas tidak valid.');
      const list = result.data as Activity[];
      setActivities(list);
      setCurrentItem(list[0] ?? null);
      if (list[0]) setFormData(toForm(list[0]));
      setLoadError(null);
      setSyncStatus('Data tersinkron');
    } catch (error) {
      const message =
        error instanceof Error ? error.message : 'Gagal memuat katalog aktivitas.';
      setLoadError(message);
      setActivities([]);
      setCurrentItem(null);
      setSyncStatus('Gagal sinkron');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { void fetchActivities(); }, []);

  const setField = <K extends keyof ActivityForm>(key: K, value: ActivityForm[K]): void =>
    setFormData(prev => ({ ...prev, [key]: value }));

  const handleAddNew = (): void => {
    setIsAddMode(true);
    setCurrentItem(null);
    setFormData(EMPTY_FORM);
  };

  const handleEdit = (item: Activity): void => {
    setIsAddMode(false);
    setCurrentItem(item);
    setFormData(toForm(item));
  };

  const handleSubmit = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!formData.nama.trim()) { alert('Nama aktivitas wajib diisi'); return; }
    if (!formData.kategori) { alert('Kategori aktivitas wajib dipilih'); return; }
    if (!formData.kategoriEnergi) { alert('Kategori energi wajib dipilih'); return; }

    const metValue = toNum(formData.met);
    if (!Number.isFinite(metValue) || metValue <= 0 || metValue > 30) {
      alert('Nilai MET wajib berupa angka lebih dari 0 dan maksimal 30.');
      return; 
    }

    const values = {
      nama: formData.nama.trim(),
      kategori: formData.kategori,
      kategoriEnergi: formData.kategoriEnergi as KategoriEnergi,
      met: metValue,
    };

    const token = getAuthToken();
    if (!token) {
      alert('Sesi administrator tidak ditemukan. Silakan masuk kembali.');
      return;
    }

    const isCreating = isAddMode || !currentItem;
    setSyncStatus('Memuat data');
    try {
      const response = await fetch(
        isCreating || !currentItem
          ? API_URL
          : `${API_URL}/${encodeURIComponent(currentItem.id)}`,
        {
          method: isCreating ? 'POST' : 'PUT',
          headers: {
            Authorization: `Bearer ${token}`,
            'Content-Type': 'application/json',
          },
          body: JSON.stringify(values),
        }
      );
      const result = await response.json();
      if (!response.ok) {
        throw new Error(
          typeof result.detail === 'string'
            ? result.detail
            : `Server mengembalikan ${response.status}`
        );
      }

      const savedActivity = result.data as Activity;
      if (!savedActivity?.id) throw new Error('Server tidak mengembalikan data aktivitas.');
      const nextActivities = isCreating
        ? [...activities, savedActivity]
        : activities.map((activity) =>
            activity.id === savedActivity.id ? savedActivity : activity
          );
      setActivities(nextActivities);
      setIsAddMode(false);
      setCurrentItem(savedActivity);
      setFormData(toForm(savedActivity));
      setSyncStatus('Data tersimpan');
      if (isCreating) {
        setPage(Math.max(1, Math.ceil(nextActivities.length / PAGE_SIZE)));
        alert('Aktivitas berhasil ditambahkan');
      } else {
        alert('Perubahan berhasil disimpan');
      }
    } catch (error) {
      setSyncStatus('Gagal sinkron');
      alert(error instanceof Error ? error.message : 'Gagal menyimpan aktivitas.');
    }
  };

  const handleToggleAktif = async (id: string): Promise<void> => {
    const target = activities.find(a => a.id === id);
    if (!target) return;
    const next = !target.aktif;
    if (!next && !confirm('Nonaktifkan aktivitas ini? Catatan lama pengguna tetap tersimpan.')) return;
    const token = getAuthToken();
    if (!token) {
      alert('Sesi administrator tidak ditemukan. Silakan masuk kembali.');
      return;
    }

    try {
      const response = await fetch(
        `${API_URL}/${encodeURIComponent(id)}/status`,
        {
          method: 'PATCH',
          headers: {
            Authorization: `Bearer ${token}`,
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({ aktif: next }),
        }
      );
      const result = await response.json();
      if (!response.ok) {
        throw new Error(
          typeof result.detail === 'string'
            ? result.detail
            : `Server mengembalikan ${response.status}`
        );
      }
      const updatedActivity = result.data as Activity;
      setActivities((previous) =>
        previous.map((activity) =>
          activity.id === updatedActivity.id ? updatedActivity : activity
        )
      );
      if (currentItem?.id === updatedActivity.id) setCurrentItem(updatedActivity);
      setSyncStatus('Data tersimpan');
    } catch (error) {
      setSyncStatus('Gagal sinkron');
      alert(error instanceof Error ? error.message : 'Gagal memperbarui status aktivitas.');
    }
  };

  const filtered = activities.filter(a => {
    const tokens = search.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const metFormatted = fmtMet(a.met);
    const metDot = metFormatted.replace(',', '.');
    const metInt = Number.isInteger(a.met) ? String(a.met) : '';
    const baseHaystack = [
      a.nama,
      a.kategori,
      a.kategoriEnergi,
      String(a.met),
      metFormatted,
      metDot,
      metInt,
      `${a.met} met`,
      `${metFormatted} met`,
      `${metDot} met`,
      `${a.met}met`,
      `${metFormatted}met`,
      `${metDot}met`,
    ]
      .filter(Boolean)
      .join(' ')
      .toLowerCase();
    const statusText = a.aktif ? 'aktif active' : 'nonaktif inactive';
    const fullHaystack = `${baseHaystack} ${statusText}`;

    const matchSearch =
      tokens.length === 0 ||
      tokens.every((token) => {
        if (token === 'aktif' || token === 'active') {
          return a.aktif || baseHaystack.includes(token);
        }
        if (token === 'nonaktif' || token === 'inactive') {
          return !a.aktif || baseHaystack.includes(token);
        }
        const altComma = token.replace(/\./g, ',');
        const altDot = token.replace(/,/g, '.');
        return (
          fullHaystack.includes(token) ||
          fullHaystack.includes(altComma) ||
          fullHaystack.includes(altDot)
        );
      });
    const matchKategori = filterKategori === 'semua' || a.kategori === filterKategori;
    const matchStatus = filterStatus === 'Semua' || (filterStatus === 'Aktif' ? a.aktif : !a.aktif);
    return matchSearch && matchKategori && matchStatus;
  });

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const startItem = filtered.length === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const endItem = Math.min(page * PAGE_SIZE, filtered.length);
  const visibleActivities = filtered.slice(startItem - 1, endItem);
  const activityStats: AdminActivityStats = {
    total: activities.length,
    active: activities.filter((activity) => activity.aktif).length,
    inactive: activities.filter((activity) => !activity.aktif).length,
    categories: new Set(activities.map((activity) => activity.kategori)).size,
  };

  useEffect(() => {
    setPage((currentPage) => Math.min(currentPage, totalPages));
  }, [totalPages]);

  // const tabs: { key: TabKey; label: string }[] = [
  //   { key: 'katalog', label: 'Katalog makanan' },
  //   { key: 'aktivitas', label: 'Aktivitas & MET' },
  //   { key: 'akun', label: 'Akun pengguna' },
  // ];

  const inputCls =
    'w-full text-sm border border-[#d0dbd5] rounded-lg px-3 py-2 outline-none focus:border-[#124b39] bg-white transition-colors duration-200';
  const labelCls = 'text-xs font-medium text-[#4a7060]';

  return (
    <>
      <div className="flex h-screen items-start overflow-hidden bg-[#f6f7f2] text-[#1d2926]">
        <AdministratorNavigationSection />

        <main className="flex-1 min-w-0 h-screen overflow-y-auto flex flex-col">
          <AdminPageHeader currentPage="Aktivitas & MET" syncStatus={syncStatus} />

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
                onClick={handleAddNew}
                className="flex items-center gap-2 bg-[#124b39] text-white text-sm font-medium px-4 py-2 rounded-lg hover:bg-[#0e3a2c] hover:shadow-md transition-all duration-300 whitespace-nowrap active:scale-95"
              >
                <IconPlus /> Tambah aktivitas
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
              activityStats={!loading && !loadError ? activityStats : undefined}
            />

            {/* Tabs */}
            <div role="tablist" className="grid grid-cols-3 bg-[#eaf3e9] rounded-xl p-1 relative">
              <Link
                to="/admin/pengelolaan"
                role="tab"
                aria-selected="false"
                className="py-2 text-center text-sm rounded-lg transition-all duration-300 ease-out relative z-10 text-[#4a7060] hover:bg-white/40"
              >
                Katalog makanan
              </Link>
              <button
                type="button"
                role="tab"
                aria-selected="true"
                aria-current="page"
                className="py-2 text-sm rounded-lg relative z-10 bg-white font-bold text-[#124b39] shadow-sm transform scale-[1.02]"
              >
                Aktivitas &amp; MET
              </button>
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
            <div key={tab} className="animate-tab-content">
              
              {/* Tab: Aktivitas */}
              {tab === 'aktivitas' && (
                <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_320px] gap-6 items-start">
                  {/* Tabel */}
                  <section className="bg-white rounded-2xl border border-[#e1e7df] p-6 shadow-sm">
                    <h2 className="text-base font-bold text-[#1d2926]">Katalog aktivitas & MET</h2>
                    <p className="text-xs text-[#6b8c7a] mt-0.5">
                      Referensi aktivitas, kategori energi, dan nilai MET untuk estimasi energi.
                    </p>

                    <div className="grid grid-cols-[1fr_140px_120px] gap-3 mt-4">
                      <div className="flex flex-col gap-1">
                        <label className={labelCls}>Cari aktivitas</label>
                        <div className="relative">
                          <input
                            type="text"
                            placeholder="Cari nama, kategori, energi, MET, atau status..."
                            value={search}
                            onChange={e => { setSearch(e.target.value); setPage(1); }}
                            className={`${inputCls} pr-9 transition-shadow focus:shadow-sm`}
                          />
                          <span className="absolute right-3 top-1/2 -translate-y-1/2 text-[#4a7060] pointer-events-none">
                            <IconSearch />
                          </span>
                        </div>
                      </div>
                      <div className="flex flex-col gap-1">
                        <label className={labelCls}>Kategori</label>
                        <select value={filterKategori} onChange={e => { setFilterKategori(e.target.value); setPage(1); }} className={inputCls}>
                          <option value="semua">Semua</option>
                          {KATEGORI_LIST.map(k => <option key={k} value={k}>{k}</option>)}
                        </select>
                      </div>
                      <div className="flex flex-col gap-1">
                        <label className={labelCls}>Status</label>
                        <select value={filterStatus} onChange={e => { setFilterStatus(e.target.value); setPage(1); }} className={inputCls}>
                          {STATUS_LIST.map(s => <option key={s} value={s}>{s}</option>)}
                        </select>
                      </div>
                    </div>

                    <div className="mt-4 overflow-x-auto">
                      {loading ? (
                        <div className="flex items-center justify-center h-32 text-sm text-[#6b8c7a]">Memuat data...</div>
                      ) : loadError && activities.length === 0 ? (
                        <div role="alert" className="flex items-center justify-center h-32 text-sm text-red-700">{loadError}</div>
                      ) : filtered.length === 0 ? (
                        <div className="flex items-center justify-center h-32 text-sm text-[#6b8c7a]">Tidak ada data.</div>
                      ) : (
                        <table className="w-full text-sm">
                          <thead className="bg-[#f0f5f2] text-[11px] text-[#6b8c7a] uppercase tracking-wide">
                            <tr>
                              <th className="text-left px-4 py-3 rounded-l-lg">Aktivitas (Kategori)</th>
                              <th className="text-left px-4 py-3">Kategori Energi</th>
                              <th className="text-left px-4 py-3">MET</th>
                              <th className="text-center px-4 py-3">Status</th>
                              <th className="text-center px-4 py-3 rounded-r-lg">Aksi</th>
                            </tr>
                          </thead>
                          <tbody>
                            {visibleActivities.map(a => (
                              <tr
                                key={a.id}
                                onClick={() => handleEdit(a)}
                                className={`border-t border-[#f0f5f2] cursor-pointer transition-all duration-200 ${
                                  currentItem?.id === a.id ? 'bg-[#eaf3e9]' : 'hover:bg-[#f6f9f7]'
                                } ${a.aktif ? '' : 'opacity-60 grayscale-[30%]'}`}
                              >
                                <td className="px-4 py-3">
                                  <p className="font-medium text-[#1d2926]">{a.nama}</p>
                                  <p className="text-xs text-[#6b8c7a] mt-0.5">{a.kategori}</p>
                                </td>
                                <td className="px-4 py-3 text-left text-[#4a7060]">{a.kategoriEnergi}</td>
                                <td className="px-4 py-3 text-left font-bold text-[#1d2926]">{fmtMet(a.met)}</td>
                                <td className="px-4 py-3 text-center">
                                  <span
                                    className={`text-xs font-medium px-2.5 py-1 rounded-full whitespace-nowrap transition-colors duration-200 ${
                                      a.aktif ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-500'
                                    }`}
                                  >
                                    {a.aktif ? 'Aktif' : 'Nonaktif'}
                                  </span>
                                </td>
                                <td className="px-4 py-3">
                                  <div className="flex gap-2 justify-center">
                                    <button
                                      type="button"
                                      onClick={e => { e.stopPropagation(); handleEdit(a); }}
                                      className="text-[#124b39] hover:text-[#0e3a2c] hover:bg-[#eaf3e9] p-1.5 rounded-md transition-colors"
                                    >
                                      <IconPencil />
                                    </button>
                                    <button
                                      type="button"
                                      onClick={e => { e.stopPropagation(); handleToggleAktif(a.id); }}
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
                          ? 'Menampilkan 0 aktivitas'
                          : `Menampilkan ${startItem}–${endItem} dari ${filtered.length} aktivitas`}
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
                      Data aktivitas dan nilai MET dikelola di database katalog bersama dengan fitur rekomendasi aktivitas.
                    </p>
                  </section>

                  {/* Form edit + catatan */}
                  <div className="flex flex-col gap-4">
                    <aside className="flex flex-col bg-white rounded-2xl border border-[#e1e7df] p-6 gap-4 shadow-sm transition-all duration-300">
                      <div>
                        <h2 className="text-base font-bold text-[#1d2926]">
                          {isAddMode ? 'Tambah aktivitas' : 'Edit aktivitas'}
                        </h2>
                        <p className="text-xs text-[#6b8c7a] mt-0.5">
                          {isAddMode
                            ? 'Entri baru'
                            : `${currentItem?.nama ?? '-'} • entri ${currentItem?.aktif ? 'aktif' : 'nonaktif'}`}
                        </p>
                      </div>

                      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
                        <div className="flex flex-col gap-1">
                          <label className={labelCls}>Nama aktivitas</label>
                          <input
                            type="text"
                            value={formData.nama}
                            onChange={e => setField('nama', e.target.value)}
                            placeholder="cth. Jalan kaki sedang"
                            className={inputCls}
                          />
                        </div>

                        <div className="flex flex-col gap-1">
                          <label className={labelCls}>Kategori</label>
                          <select value={formData.kategori} onChange={e => setField('kategori', e.target.value)} className={inputCls}>
                            <option value="">Pilih kategori</option>
                            {KATEGORI_LIST.map(k => <option key={k} value={k}>{k}</option>)}
                          </select>
                        </div>

                        <div className="flex flex-col gap-1">
                          <label className={labelCls}>Kategori Energi</label>
                          <select value={formData.kategoriEnergi} onChange={e => setField('kategoriEnergi', e.target.value)} className={inputCls}>
                            <option value="">Pilih energi</option>
                            {KATEGORI_ENERGI_LIST.map(k => <option key={k} value={k}>{k}</option>)}
                          </select>
                        </div>

                        <div className="flex flex-col gap-1">
                          <label className={labelCls}>Nilai MET</label>
                          <input
                            type="text"
                            inputMode="decimal"
                            value={formData.met}
                            onChange={e => setField('met', e.target.value)}
                            placeholder="cth. 3,5"
                            className={inputCls}
                          />
                        </div>

                        <div className="flex flex-col gap-2 pt-2">
                          <button
                            type="submit"
                            className="flex items-center justify-center gap-2 bg-[#124b39] text-white text-sm font-medium py-2 rounded-lg hover:bg-[#0e3a2c] active:scale-[0.98] transition-all duration-200"
                          >
                            <IconTick /> {isAddMode ? 'Tambah aktivitas' : 'Simpan perubahan'}
                          </button>
                          {!isAddMode && currentItem && (
                            <button
                              type="button"
                              onClick={() => handleToggleAktif(currentItem.id)}
                              className="flex items-center justify-center gap-2 bg-white border border-red-200 text-red-600 text-sm font-medium py-2 rounded-lg hover:bg-red-50 active:scale-[0.98] transition-all duration-200"
                            >
                              <IconPower /> {currentItem.aktif ? 'Nonaktifkan aktivitas' : 'Aktifkan aktivitas'}
                            </button>
                          )}
                        </div>

                        {!isAddMode ? (
                          <p className="text-xs text-[#6b8c7a] leading-relaxed mt-2 text-center">
                            Nonaktif menghilangkan entri dari pilihan pengguna, bukan menghapus catatan lama.
                          </p>
                        ) : (
                          <button type="button" onClick={() => currentItem ? handleEdit(currentItem) : void fetchActivities()} className="text-xs text-[#6b8c7a] hover:text-[#1d2926] hover:underline text-center mt-2 transition-colors">
                            Batal
                          </button>
                        )}
                      </form>
                    </aside>

                    <div className="flex gap-2 bg-[#eaf3e9] text-[#124b39] text-xs rounded-xl p-4 leading-relaxed border border-[#cfe2d3]">
                      <span className="mt-0.5 shrink-0"><IconAlert /></span>
                      <p>
                        Wajib berupa angka lebih dari 0. Nilai kosong, nol, negatif, atau bukan angka ditolak saat disimpan.
                      </p>
                    </div>
                  </div>
                </div>
              )}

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

export default ActivitiesPage;