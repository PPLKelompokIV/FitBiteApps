import {
  useEffect,
  useMemo,
  useState,
  type ChangeEvent,
  type FormEvent,
  type KeyboardEvent,
} from "react";
import { useNavigate } from "react-router-dom";
import identitasFitbite from "../assets/Identitas FitBite (1).png";
import { getAuthUserName, logout, setAuthProfileComplete } from "../utils/auth";
import {
  getCurrentBodyWeight,
  loadHealthProfile,
  saveHealthProfile,
  setCurrentBodyWeight,
  type ActivityLevel,
  type FitnessGoal,
} from "../utils/healthProfile";

type FormData = {
  tanggalLahir: string;
  jenisKelamin: "laki-laki" | "perempuan";
  tinggiBadan: string;
  beratAwal: string;
  targetBerat: string;
  aktivitas: ActivityLevel;
  tujuan: FitnessGoal;
  persetujuan: boolean;
};

const initialFormData: FormData = {
  tanggalLahir: "",
  jenisKelamin: "perempuan",
  tinggiBadan: "",
  beratAwal: "",
  targetBerat: "",
  aktivitas: "ringan",
  tujuan: "lose",
  persetujuan: false,
};

const activityOptions: { value: ActivityLevel; label: string }[] = [
  { value: "sedentari", label: "Sedentari — banyak duduk, jarang olahraga" },
  { value: "ringan", label: "Ringan — aktif 1–3 hari per minggu" },
  { value: "sedang", label: "Sedang — aktif 3–5 hari per minggu" },
  { value: "aktif", label: "Aktif — olahraga 6–7 hari per minggu" },
  { value: "sangat_aktif", label: "Sangat aktif — aktivitas fisik intensif" },
];

const goalOptions: {
  value: FitnessGoal;
  title: string;
  description: string;
  icon: string;
}[] = [
  {
    value: "lose",
    title: "Turunkan berat badan",
    description: "Defisit energi yang bertahap",
    icon: "M13 7h8m0 0v8m0-8l-8 8-4-4-6 6",
  },
  {
    value: "maintain",
    title: "Pertahankan berat badan",
    description: "Jaga pola yang seimbang",
    icon: "M4 8h16M4 16h16",
  },
  {
    value: "gain",
    title: "Tambah massa otot",
    description: "Dukung latihan dan pemulihan",
    icon: "M3 6l3 1m0 0l-3 9a5.002 5.002 0 006.001 0M6 7l3 9M6 7l6-2m6 2l3-1m-3 1l-3 9a5.002 5.002 0 006.001 0M18 7l3 9m-3-9l-6-2m0-2v2m0 16V5m0 16H9m3 0h3",
  },
];

const calculateAge = (dateOfBirth: string) => {
  if (!dateOfBirth) return null;
  const birthDate = new Date(`${dateOfBirth}T00:00:00`);
  if (Number.isNaN(birthDate.getTime())) return null;
  const today = new Date();
  return (
    today.getFullYear() -
    birthDate.getFullYear() -
    (today.getMonth() < birthDate.getMonth() ||
    (today.getMonth() === birthDate.getMonth() &&
      today.getDate() < birthDate.getDate())
      ? 1
      : 0)
  );
};

const HealthProfileSetup = () => {
  const navigate = useNavigate();
  const [formData, setFormData] = useState<FormData>(initialFormData);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    loadHealthProfile()
      .then((profile) => {
        if (!active) return;
        const currentWeight = getCurrentBodyWeight(profile);
        setFormData({
          tanggalLahir: profile.tanggal_lahir || "",
          jenisKelamin: profile.jenis_kelamin || "perempuan",
          tinggiBadan: profile.tinggi_badan_cm?.toString() || "",
          beratAwal:
            profile.berat_badan_awal_kg?.toString() ||
            currentWeight?.toString() ||
            "",
          targetBerat: profile.target_berat_badan_kg?.toString() || "",
          aktivitas: profile.tingkat_aktivitas || "ringan",
          tujuan: profile.tujuan_kebugaran || "lose",
          persetujuan: profile.persetujuan_personalisasi,
        });
      })
      .catch((error: unknown) => {
        if (active) {
          setErrorMessage(
            error instanceof Error
              ? error.message
              : "Gagal memuat profil kesehatan.",
          );
        }
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const age = useMemo(
    () => calculateAge(formData.tanggalLahir),
    [formData.tanggalLahir],
  );
  const bmi = useMemo(() => {
    const height = Number(formData.tinggiBadan);
    const weight = Number(formData.beratAwal);
    if (!height || !weight || height <= 0 || weight <= 0) return null;
    return Math.round((weight / (height / 100) ** 2) * 10) / 10;
  }, [formData.beratAwal, formData.tinggiBadan]);
  const bmiCategory =
    bmi === null
      ? ""
      : bmi < 18.5
        ? "Berat badan kurang"
        : bmi < 25
          ? "Rentang normal"
          : bmi < 30
            ? "Berat badan berlebih"
            : "Obesitas";

  const handleChange = (
    event: ChangeEvent<HTMLInputElement | HTMLSelectElement>,
  ) => {
    const { name, value } = event.target;
    if (
      name === "tinggiBadan" ||
      name === "beratAwal" ||
      name === "targetBerat"
    ) {
      // Hanya izinkan angka dan desimal positif (tolak huruf, simbol, dan tanda minus)
      if (value !== "" && !/^\d*\.?\d*$/.test(value)) {
        return;
      }
    }
    setFormData((previous) => ({ ...previous, [name]: value }));
  };

  const preventInvalidNumberKey = (event: KeyboardEvent<HTMLInputElement>) => {
    if (["-", "+", "e", "E"].includes(event.key)) {
      event.preventDefault();
    }
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorMessage(null);
    setSuccessMessage(null);

    if (!formData.persetujuan) {
      setErrorMessage("Persetujuan penggunaan profil wajib diberikan.");
      return;
    }

    if (
      !formData.tinggiBadan.trim() ||
      !formData.beratAwal.trim() ||
      !formData.targetBerat.trim() ||
      !formData.jenisKelamin
    ) {
      setErrorMessage("Tinggi badan, berat badan, dan jenis kelamin wajib diisi.");
      return;
    }

    const height = Number(formData.tinggiBadan);
    const initialWeight = Number(formData.beratAwal);
    const targetWeight = Number(formData.targetBerat);

    if (!age || age < 1 || age > 120) {
      setErrorMessage("Masukkan tanggal lahir yang valid untuk usia 1–120 tahun.");
      return;
    }

    if (
      !Number.isFinite(height) ||
      !Number.isFinite(initialWeight) ||
      !Number.isFinite(targetWeight) ||
      height <= 0 ||
      initialWeight <= 0 ||
      targetWeight <= 0
    ) {
      setErrorMessage("Tinggi dan berat badan harus berupa angka positif.");
      return;
    }

    if (
      height < 50 ||
      height > 250 ||
      initialWeight < 20 ||
      initialWeight > 300 ||
      targetWeight < 20 ||
      targetWeight > 300
    ) {
      setErrorMessage(
        "Nilai di luar rentang validasi biologis wajar (TB: 50–250 cm, BB: 20–300 kg).",
      );
      return;
    }

    setIsSaving(true);
    try {
      const savedProfile = await saveHealthProfile({
        tanggal_lahir: formData.tanggalLahir,
        jenis_kelamin: formData.jenisKelamin,
        tinggi_badan_cm: height,
        berat_badan_awal_kg: initialWeight,
        target_berat_badan_kg: targetWeight,
        tujuan_kebugaran: formData.tujuan,
        tingkat_aktivitas: formData.aktivitas,
        persetujuan_personalisasi: true,
      });
      setCurrentBodyWeight(initialWeight);
      setAuthProfileComplete(savedProfile.profile_complete);
      setSuccessMessage(
        `Profil berhasil disimpan. BMI ${savedProfile.bmi ?? bmi} (${savedProfile.bmi_category ?? bmiCategory}).`,
      );
      window.setTimeout(() => navigate("/bodycheckpagi"), 800);
    } catch (error) {
      setErrorMessage(
        error instanceof Error
          ? error.message
          : "Gagal menyimpan profil kesehatan. Silakan coba lagi.",
      );
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="flex h-screen min-h-[620px] flex-col overflow-hidden bg-[#f9fafb] font-sans">
      <header className="z-10 flex h-[60px] shrink-0 items-center justify-between border-b border-gray-200 bg-white px-5 sm:px-8">
        <img
          src={identitasFitbite}
          alt="FitBite"
          className="h-7 w-auto object-contain"
        />

        <div className="flex items-center gap-3 text-xs text-gray-500 sm:gap-5 sm:text-sm">
          <span className="hidden text-gray-700 sm:inline">
            {getAuthUserName()}
          </span>
          <button
            type="button"
            onClick={() => logout(navigate)}
            className="font-medium transition-colors hover:text-red-500"
          >
            Keluar
          </button>
        </div>
      </header>

      <div className="flex min-h-0 flex-1 overflow-hidden">
        <aside className="hidden w-[260px] shrink-0 flex-col justify-between overflow-hidden border-r border-gray-200 bg-[#f8faf9] p-6 lg:flex xl:w-[280px] xl:p-7">
          <div>
            <p className="mb-2 text-[9px] font-bold uppercase tracking-widest text-[#18553e]">
              Kenali dirimu
            </p>
            <h1 className="mb-3 text-[26px] font-semibold leading-[1.18] text-[#203d32] xl:text-[28px]">
              Kebutuhanmu,
              <br />
              bukan angka
              <br />
              orang lain.
            </h1>
            <p className="mb-7 text-[12px] leading-[1.55] text-gray-500">
              Beberapa detail membantu kami menyiapkan titik awal yang lebih
              personal.
            </p>

            <div className="relative ml-[10px] space-y-6 border-l border-gray-200">
              <div className="relative -ml-[10px] flex items-start gap-3">
                <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[#e8f3ed] text-[#18553e]">
                  <svg
                    className="h-3 w-3"
                    fill="none"
                    viewBox="0 0 24 24"
                    stroke="currentColor"
                    strokeWidth="3"
                    aria-hidden="true"
                  >
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      d="M5 13l4 4L19 7"
                    />
                  </svg>
                </span>
                <div>
                  <p className="text-[11px] font-bold text-gray-900">Buat akun</p>
                  <p className="mt-0.5 text-[9px] text-gray-400">Selesai</p>
                </div>
              </div>
              <div className="relative -ml-[10px] flex items-start gap-3">
                <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[#18553e] text-[10px] font-bold text-white">
                  2
                </span>
                <div>
                  <p className="text-[11px] font-bold text-gray-900">
                    Profil kesehatan
                  </p>
                  <p className="mt-0.5 text-[9px] text-gray-400">Sedang diisi</p>
                </div>
              </div>
              <div className="relative -ml-[10px] flex items-start gap-3">
                <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-gray-100 text-[10px] font-bold text-gray-400">
                  3
                </span>
                <div>
                  <p className="text-[11px] font-bold text-gray-500">
                    Body Check pagi
                  </p>
                  <p className="mt-0.5 text-[9px] text-gray-400">
                    Langkah berikutnya
                  </p>
                </div>
              </div>
            </div>

            <div className="mt-7 flex gap-2.5 rounded-lg bg-[#e8f3ed] p-3">
              <svg
                className="h-4 w-4 shrink-0 text-[#18553e]"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                aria-hidden="true"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="2"
                  d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"
                />
              </svg>
              <p className="text-[10px] font-medium leading-[1.45] text-[#18553e]">
                Profil dan catatan kesehatan hanya dapat dilihat olehmu.
              </p>
            </div>
          </div>
          <p className="mt-5 text-[10px] leading-[1.4] text-gray-400">
            Bisa diubah kapan saja melalui Profil &amp; pengingat.
          </p>
        </aside>

        <main className="min-w-0 flex-1 overflow-y-auto bg-[#f8faf9] px-5 py-7 sm:px-8 lg:px-10 xl:px-12">
          <div className="mx-auto max-w-[920px]">
            <div className="mb-7 flex flex-wrap items-end justify-between gap-3">
              <div>
                <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-[#18553e] lg:hidden">
                  Langkah 2 dari 3
                </p>
                <h2 className="text-2xl font-bold text-gray-900">
                  Lengkapi profil kesehatan
                </h2>
                <p className="mt-1 text-sm text-gray-500">
                  Data ini membantu FitBite menghitung kebutuhan yang sesuai
                  denganmu.
                </p>
              </div>
              <span className="hidden rounded-full bg-[#e8f3ed] px-3 py-1.5 text-[11px] font-bold text-[#18553e] lg:inline-flex">
                Langkah 2 dari 3
              </span>
            </div>

            {errorMessage && (
              <div
                role="alert"
                className="mb-5 flex items-center justify-between gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
              >
                <span>{errorMessage}</span>
                {!isLoading && (
                  <button
                    type="button"
                    onClick={() => window.location.reload()}
                    className="shrink-0 font-semibold underline"
                  >
                    Coba lagi
                  </button>
                )}
              </div>
            )}
            {successMessage && (
              <p
                role="status"
                className="mb-5 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
              >
                {successMessage}
              </p>
            )}

            {isLoading ? (
              <div
                role="status"
                className="rounded-2xl border border-gray-200 p-8 text-sm text-gray-500"
              >
                Memuat profil kesehatan…
              </div>
            ) : (
              <form onSubmit={handleSubmit} noValidate>
                <section className="mb-6 rounded-2xl border border-gray-200 p-5 shadow-sm sm:p-7">
                  <h3 className="text-lg font-bold text-gray-900">
                    Tentang tubuhmu
                  </h3>
                  <p className="mb-6 mt-1 text-sm text-gray-500">
                    Gunakan kondisi saat ini. Semua angka dapat diperbarui.
                  </p>

                  <div className="mb-5 grid grid-cols-1 gap-5 sm:grid-cols-2">
                    <div>
                      <label
                        htmlFor="tanggalLahir"
                        className="mb-2 block text-sm font-semibold text-gray-800"
                      >
                        Tanggal lahir
                      </label>
                      <input
                        id="tanggalLahir"
                        name="tanggalLahir"
                        type="date"
                        max={new Date().toISOString().slice(0, 10)}
                        value={formData.tanggalLahir}
                        onChange={handleChange}
                        className="w-full rounded-lg border border-gray-200 p-3 text-sm text-gray-700 outline-none transition-all focus:border-[#18553e] focus:ring-1 focus:ring-[#18553e]"
                      />
                      <p className="mt-2 text-[11px] text-gray-400">
                        Usia saat ini: {age && age > 0 ? `${age} tahun` : "—"}
                      </p>
                    </div>
                    <div>
                      <label
                        htmlFor="jenisKelamin"
                        className="mb-2 block text-sm font-semibold text-gray-800"
                      >
                        Jenis kelamin untuk perhitungan
                      </label>
                      <select
                        id="jenisKelamin"
                        name="jenisKelamin"
                        value={formData.jenisKelamin}
                        onChange={handleChange}
                        className="w-full rounded-lg border border-gray-200 bg-white p-3 text-sm text-gray-700 outline-none transition-all focus:border-[#18553e] focus:ring-1 focus:ring-[#18553e]"
                      >
                        <option value="perempuan">Perempuan</option>
                        <option value="laki-laki">Laki-laki</option>
                      </select>
                      <p className="mt-2 text-[11px] text-gray-400">
                        Digunakan dalam rumus kebutuhan energi.
                      </p>
                    </div>
                  </div>

                  <div className="mb-5 grid grid-cols-1 gap-5 sm:grid-cols-3">
                    {[
                      {
                        id: "tinggiBadan",
                        label: "Tinggi badan",
                        value: formData.tinggiBadan,
                        unit: "cm",
                      },
                      {
                        id: "beratAwal",
                        label: "Berat awal / saat ini",
                        value: formData.beratAwal,
                        unit: "kg",
                      },
                      {
                        id: "targetBerat",
                        label: "Target berat badan",
                        value: formData.targetBerat,
                        unit: "kg",
                      },
                    ].map((field) => (
                      <div key={field.id}>
                        <label
                          htmlFor={field.id}
                          className="mb-2 block text-sm font-semibold text-gray-800"
                        >
                          {field.label}
                        </label>
                        <div className="relative">
                          <input
                            id={field.id}
                            name={field.id}
                            type="text"
                            inputMode="decimal"
                            value={field.value}
                            onKeyDown={preventInvalidNumberKey}
                            onChange={handleChange}
                            className="w-full rounded-lg border border-gray-200 p-3 pr-12 text-sm text-gray-700 outline-none transition-all focus:border-[#18553e] focus:ring-1 focus:ring-[#18553e]"
                          />
                          <span className="absolute right-4 top-3.5 text-sm text-gray-400">
                            {field.unit}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>

                  <div>
                    <label
                      htmlFor="aktivitas"
                      className="mb-2 block text-sm font-semibold text-gray-800"
                    >
                      Tingkat aktivitas rutin
                    </label>
                    <select
                      id="aktivitas"
                      name="aktivitas"
                      value={formData.aktivitas}
                      onChange={handleChange}
                      className="w-full rounded-lg border border-gray-200 bg-white p-3 text-sm text-gray-700 outline-none transition-all focus:border-[#18553e] focus:ring-1 focus:ring-[#18553e]"
                    >
                      {activityOptions.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                  </div>

                  {bmi !== null && (
                    <div className="mt-5 flex items-center justify-between rounded-xl bg-[#f3f7f4] px-4 py-3">
                      <div>
                        <p className="text-xs font-medium text-gray-500">
                          Perkiraan BMI
                        </p>
                        <p className="text-xs text-gray-500">{bmiCategory}</p>
                      </div>
                      <strong className="text-xl font-bold text-[#18553e]">
                        {bmi.toFixed(1)}
                      </strong>
                    </div>
                  )}
                </section>

                <section className="mb-6 rounded-2xl border border-gray-200 p-5 shadow-sm sm:p-7">
                  <h3 className="text-lg font-bold text-gray-900">
                    Apa tujuan utamamu?
                  </h3>
                  <p className="mb-6 mt-1 text-sm text-gray-500">
                    Sasaran kalori disesuaikan dengan pilihanmu.
                  </p>
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                    {goalOptions.map((goal) => (
                      <button
                        key={goal.value}
                        type="button"
                        aria-pressed={formData.tujuan === goal.value}
                        onClick={() =>
                          setFormData((previous) => ({
                            ...previous,
                            tujuan: goal.value,
                          }))
                        }
                        className={`relative rounded-xl border p-4 text-left transition-all ${
                          formData.tujuan === goal.value
                            ? "border-[#18553e] bg-[#eef5f1]"
                            : "border-gray-200 hover:border-gray-300"
                        }`}
                      >
                        <svg
                          className={`mb-5 h-6 w-6 ${
                            formData.tujuan === goal.value
                              ? "text-[#18553e]"
                              : "text-gray-400"
                          }`}
                          fill="none"
                          stroke="currentColor"
                          viewBox="0 0 24 24"
                          aria-hidden="true"
                        >
                          <path
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            strokeWidth="2"
                            d={goal.icon}
                          />
                        </svg>
                        <span
                          className={`block text-sm font-bold ${
                            formData.tujuan === goal.value
                              ? "text-[#18553e]"
                              : "text-gray-700"
                          }`}
                        >
                          {goal.title}
                        </span>
                        <span className="mt-1 block text-xs text-gray-500">
                          {goal.description}
                        </span>
                      </button>
                    ))}
                  </div>
                </section>

                <div className="mb-6 flex items-start gap-3 rounded-xl bg-[#eef5f1] p-4">
                  <svg
                    className="mt-0.5 h-5 w-5 shrink-0 text-[#18553e]"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                    aria-hidden="true"
                  >
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth="2"
                      d="M9 7h6m0 10v-3m-3 3h.01M9 17h.01M9 14h.01M12 14h.01M15 11h.01M12 11h.01M9 11h.01M7 21h10a2 2 0 002-2V5a2 2 0 00-2-2H7a2 2 0 00-2 2v14a2 2 0 002 2z"
                    />
                  </svg>
                  <p className="text-[13px] font-medium leading-relaxed text-[#18553e]">
                    BMI dan target kalori adalah estimasi untuk membantu
                    personalisasi, bukan diagnosis medis.
                  </p>
                </div>

                <div className="flex flex-col-reverse items-start justify-between gap-4 border-t border-gray-100 pt-5 sm:flex-row sm:items-center">
                  <label className="flex cursor-pointer items-start gap-3">
                    <input
                      type="checkbox"
                      checked={formData.persetujuan}
                      onChange={(event) =>
                        setFormData((previous) => ({
                          ...previous,
                          persetujuan: event.target.checked,
                        }))
                      }
                      className="mt-0.5 h-4 w-4 rounded border-gray-300 text-[#18553e] focus:ring-[#18553e]"
                    />
                    <span className="text-xs leading-relaxed text-gray-500">
                      Saya setuju profil digunakan untuk personalisasi target.
                    </span>
                  </label>
                  <button
                    type="submit"
                    disabled={isSaving || !formData.persetujuan}
                    className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#18553e] px-6 py-3.5 text-sm font-bold text-white shadow-sm transition-colors hover:bg-[#12422f] disabled:cursor-not-allowed disabled:bg-gray-300 disabled:text-gray-500 sm:w-auto"
                  >
                    {isSaving ? "Menyimpan..." : "Simpan & lanjutkan"}
                    {!isSaving && (
                      <svg
                        className="h-4 w-4"
                        fill="none"
                        stroke="currentColor"
                        viewBox="0 0 24 24"
                        strokeWidth="2.5"
                        aria-hidden="true"
                      >
                        <path
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          d="M14 5l7 7m0 0l-7 7m7-7H3"
                        />
                      </svg>
                    )}
                  </button>
                </div>
                <p className="mt-8 border-t border-gray-100 pt-5 text-[11px] text-gray-400">
                  FitBite mendukung kebiasaan sehat, bukan pengganti dokter atau
                  ahli gizi.
                </p>
              </form>
            )}
          </div>
        </main>
      </div>
    </div>
  );
};

export default HealthProfileSetup;