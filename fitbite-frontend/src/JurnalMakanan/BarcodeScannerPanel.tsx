import { useEffect, useRef, useState } from "react";
import axios from "axios";
import { Html5Qrcode, Html5QrcodeSupportedFormats } from "html5-qrcode";
import {
  AlertTriangle,
  Camera,
  Check,
  CheckCircle2,
  Loader2,
  Plus,
  RotateCcw,
  ScanBarcode,
  VideoOff,
} from "lucide-react";

export type BarcodeLookupProduct = {
  id_catalog: string | null;
  barcode: string;
  nama_makanan: string;
  kategori: string;
  ukuran_sajian: string;
  berat_gram: number;
  kalori_per_sajian: number;
  protein_per_sajian: number;
  karbo_per_sajian: number;
  lemak_per_sajian: number;
  serat_per_sajian?: number;
  source: "food_catalog" | "open_food_facts";
  sumber: string;
};

type BarcodeScannerPanelProps = {
  activeMeal: string;
  mealTabs: string[];
  savingLoading: boolean;
  externalLookup?: { code: string; seq: number } | null;
  onSubmitBarcodeLog: (payload: {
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
  }) => Promise<boolean>;
  onSwitchToQuickAdd: () => void;
};

const READER_ELEMENT_ID = "fitbite-barcode-reader";

const BARCODE_FORMATS = [
  Html5QrcodeSupportedFormats.EAN_13,
  Html5QrcodeSupportedFormats.EAN_8,
  Html5QrcodeSupportedFormats.UPC_A,
  Html5QrcodeSupportedFormats.UPC_E,
  Html5QrcodeSupportedFormats.CODE_128,
  Html5QrcodeSupportedFormats.CODE_39,
  Html5QrcodeSupportedFormats.ITF,
];

function formatDecimal(value: number): string {
  const rounded = Math.round(value * 10) / 10;
  return Number.isInteger(rounded)
    ? String(rounded)
    : rounded.toFixed(1).replace(".", ",");
}

export function BarcodeScannerPanel({
  activeMeal,
  mealTabs,
  savingLoading,
  externalLookup,
  onSubmitBarcodeLog,
  onSwitchToQuickAdd,
}: BarcodeScannerPanelProps) {
  const [barcode, setBarcode] = useState("8992696404441");
  const [barcodeStatus, setBarcodeStatus] = useState<
    "idle" | "loading" | "found" | "not_found" | "error"
  >("idle");
  const [scannedProduct, setScannedProduct] =
    useState<BarcodeLookupProduct | null>(null);
  const [portionMultiplier, setPortionMultiplier] = useState("1");
  const [barcodeSlot, setBarcodeSlot] = useState(activeMeal);
  const [notice, setNotice] = useState("");
  const [errorMessage, setErrorMessage] = useState("");
  const [cameraNotice, setCameraNotice] = useState("");
  const [isStartingCamera, setIsStartingCamera] = useState(false);
  const [isCameraActive, setIsCameraActive] = useState(false);

  const scannerRef = useRef<Html5Qrcode | null>(null);
  const scanCandidateRef = useRef<{ code: string; count: number; at: number }>({
    code: "",
    count: 0,
    at: 0,
  });
  const lastDecodedRef = useRef<{ code: string; at: number }>({
    code: "",
    at: 0,
  });

  useEffect(() => {
    setBarcodeSlot(activeMeal);
  }, [activeMeal]);

  useEffect(() => {
    if (externalLookup?.code) {
      setBarcode(externalLookup.code);
      void lookupBarcode(externalLookup.code);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [externalLookup]);

  const stopCamera = async () => {
    const instance = scannerRef.current;
    if (!instance) {
      setIsCameraActive(false);
      return;
    }
    try {
      if (instance.isScanning) {
        await instance.stop();
      }
      instance.clear();
    } catch {
      // Abaikan error cleanup saat kamera sudah berhenti
    } finally {
      scannerRef.current = null;
      setIsCameraActive(false);
    }
  };

  useEffect(() => {
    return () => {
      void stopCamera();
    };
  }, []);

  const lookupBarcode = async (rawCode: string) => {
    const kode = rawCode.trim();
    setNotice("");
    setErrorMessage("");

    if (!kode) {
      setBarcodeStatus("idle");
      setScannedProduct(null);
      setNotice("Masukkan kode barcode terlebih dahulu.");
      return;
    }

    setBarcodeStatus("loading");
    setScannedProduct(null);

    try {
      const response = await axios.get(
        `http://127.0.0.1:8000/api/foods/barcode/${encodeURIComponent(kode)}`
      );
      const product: BarcodeLookupProduct | undefined = response.data?.data;
      if (!product) {
        setBarcodeStatus("not_found");
        setErrorMessage("Data produk dari server tidak lengkap.");
        return;
      }

      setScannedProduct(product);
      setBarcodeStatus("found");
      setPortionMultiplier("1");
      setBarcodeSlot(activeMeal);
      setNotice(
        `Barcode ${kode} ditemukan dari ${product.sumber}. Sesuaikan porsi lalu konfirmasi.`
      );
    } catch (error: any) {
      const statusCode = error?.response?.status;
      const detail =
        error?.response?.data?.detail ||
        "Gagal mencari produk barcode. Periksa koneksi backend.";

      if (statusCode === 404) {
        setBarcodeStatus("not_found");
        setErrorMessage(detail);
      } else {
        setBarcodeStatus("error");
        setErrorMessage(detail);
      }
    }
  };

  const handleStartCamera = async () => {
    setCameraNotice("");
    setNotice("");
    setErrorMessage("");

    if (isCameraActive) {
      await stopCamera();
      setCameraNotice("Pemindai kamera dihentikan.");
      return;
    }

    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraNotice(
        "Kamera tidak tersedia pada browser ini. Gunakan kolom input kode barcode manual di bawah."
      );
      return;
    }

    setIsStartingCamera(true);
    scanCandidateRef.current = { code: "", count: 0, at: 0 };
    await new Promise<void>((resolve) =>
      window.requestAnimationFrame(() =>
        window.requestAnimationFrame(() => resolve())
      )
    );
    try {
      const instance = new Html5Qrcode(READER_ELEMENT_ID, {
        formatsToSupport: BARCODE_FORMATS,
        useBarCodeDetectorIfSupported: true,
        experimentalFeatures: { useBarCodeDetectorIfSupported: true },
        verbose: false,
      });
      scannerRef.current = instance;

      const qrbox = (viewfinderWidth: number, viewfinderHeight: number) => ({
        width: Math.max(200, Math.min(320, Math.floor(viewfinderWidth * 0.85))),
        height: Math.max(100, Math.min(150, Math.floor(viewfinderHeight * 0.55))),
      });

      const scanConfig = {
        fps: 20,
        disableFlip: true,
        qrbox,
        videoConstraints: {
          facingMode: "environment",
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
      };

      const onDecoded = (decodedText: string) => {
        const cleaned = decodedText.trim();
        const now = Date.now();
        const candidate = scanCandidateRef.current;
        if (candidate.code === cleaned && now - candidate.at < 1500) {
          candidate.count += 1;
          candidate.at = now;
        } else {
          scanCandidateRef.current = { code: cleaned, count: 1, at: now };
        }
        if (scanCandidateRef.current.count < 2) {
          return;
        }
        if (
          cleaned === lastDecodedRef.current.code &&
          now - lastDecodedRef.current.at < 2000
        ) {
          return;
        }
        lastDecodedRef.current = { code: cleaned, at: now };
        setBarcode(cleaned);
        setCameraNotice(`Barcode ${cleaned} berhasil terbaca dari kamera.`);
        void stopCamera().then(() => lookupBarcode(cleaned));
      };

      const onScanError = () => {
        // Frame tanpa barcode terbaca diabaikan agar pemindaian terus berjalan mulus
      };

      try {
        await instance.start(
          { facingMode: "environment" },
          scanConfig,
          onDecoded,
          onScanError
        );
      } catch {
        const cameras = await Html5Qrcode.getCameras();
        if (!cameras.length) {
          throw new Error("Kamera tidak ditemukan");
        }
        await instance.start(
          cameras[0].id,
          { fps: 20, disableFlip: true, qrbox },
          onDecoded,
          onScanError
        );
      }

      setIsCameraActive(true);
      setCameraNotice(
        "Kamera aktif. Arahkan barcode kemasan ke dalam kotak pemindai."
      );
    } catch {
      await stopCamera();
      setCameraNotice(
        "Kamera tidak dapat diakses atau izin kamera ditolak. Gunakan kolom input kode barcode manual di bawah."
      );
    } finally {
      setIsStartingCamera(false);
    }
  };

  const parsedPortion = Number(portionMultiplier.replace(",", "."));
  const validPortion =
    Number.isFinite(parsedPortion) && parsedPortion > 0 ? parsedPortion : 1;

  const handleConfirmSave = async () => {
    if (!scannedProduct) return;
    if (!Number.isFinite(parsedPortion) || parsedPortion <= 0) {
      setErrorMessage("Jumlah porsi harus lebih besar dari 0.");
      return;
    }

    const ok = await onSubmitBarcodeLog({
      slotName: barcodeSlot,
      method: "barcode",
      id_catalog: scannedProduct.id_catalog ?? undefined,
      barcode: scannedProduct.barcode,
      name: scannedProduct.nama_makanan,
      portionMultiplier: validPortion,
      baseGram: scannedProduct.berat_gram,
      calPer100g: scannedProduct.kalori_per_sajian,
      protPer100g: scannedProduct.protein_per_sajian,
      carbPer100g: scannedProduct.karbo_per_sajian,
      fatPer100g: scannedProduct.lemak_per_sajian,
      customDetail: `${validPortion}× ${scannedProduct.ukuran_sajian}`,
    });

    if (ok) {
      const totalKal = Math.round(
        scannedProduct.kalori_per_sajian * validPortion
      );
      setNotice(
        `✓ ${scannedProduct.nama_makanan} (${totalKal} kkal) berhasil dicatat ke ${barcodeSlot}!`
      );
      setBarcodeStatus("idle");
      setScannedProduct(null);
      setPortionMultiplier("1");
      setErrorMessage("");
    }
  };

  return (
    <div className="flex w-full flex-col items-start gap-3">
      <div className="flex w-full flex-col items-start gap-3 rounded-[12px] bg-[#eaf3e9] p-4 text-[#203d32] border border-[#dcebb2]">
        <div className="flex w-full items-center justify-between gap-2">
          <div className="flex items-center gap-2 font-bold text-xs text-[#167653]">
            <ScanBarcode className="h-4 w-4 text-[#167653]" />
            <span>Pindai Barcode Kemasan</span>
          </div>
          {isCameraActive && (
            <span className="rounded-full bg-[#167653] px-2.5 py-0.5 text-[10px] font-semibold text-white">
              Kamera Aktif
            </span>
          )}
        </div>

        <p className="text-xs text-[#728078] leading-relaxed">
          Arahkan kamera ke barcode produk makanan atau masukkan kode produk
          secara manual.
        </p>

        <div className="flex w-full flex-col items-center justify-center rounded-[10px] border-2 border-dashed border-[#167653]/40 bg-white/80 px-4 py-5 text-center overflow-hidden">
          <div
            id={READER_ELEMENT_ID}
            className={
              isCameraActive || isStartingCamera
                ? "w-full max-w-[360px] min-h-[240px] [&_video]:w-full [&_video]:rounded-lg [&_video]:object-cover"
                : "hidden"
            }
          />
          {!isCameraActive && !isStartingCamera && (
            <p className="text-[11px] leading-[16.5px] text-[#728078]">
              Posisikan barcode tegak lurus di dalam kotak pemindai dan pastikan
              cahaya cukup.
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={isStartingCamera}
            onClick={handleStartCamera}
            className="inline-flex items-center gap-2 rounded-lg bg-[#167653] px-4 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-[#125f43] disabled:opacity-60 cursor-pointer"
          >
            {isCameraActive ? (
              <>
                <VideoOff className="h-4 w-4" />
                <span>Hentikan Kamera</span>
              </>
            ) : (
              <>
                <Camera className="h-4 w-4" />
                <span>
                  {isStartingCamera ? "Membuka kamera..." : "Mulai Pindai Kamera"}
                </span>
              </>
            )}
          </button>
        </div>

        <p className="text-[11px] leading-[16.5px] text-[#728078]">
          Kamera tidak dapat diakses atau izin kamera ditolak? Masukkan kode
          barcode secara manual di bawah ini.
        </p>

        {cameraNotice && (
          <p
            role="status"
            className="text-[11px] leading-[16.5px] font-medium text-[#124b39]"
          >
            {cameraNotice}
          </p>
        )}
      </div>

      <div className="flex w-full items-end gap-2.5">
        <label className="flex min-w-0 flex-1 flex-col items-start gap-[7px]">
          <span className="text-[13px] leading-[19.5px] font-semibold text-[#203d32]">
            Tidak bisa memindai? Masukkan kode
          </span>
          <span className="flex min-h-[47px] w-full items-center gap-2.5 rounded-[10px] border border-solid border-[#e1e7df] bg-white px-3.5 py-[11px] focus-within:border-[#167653] transition-colors">
            <input
              type="text"
              inputMode="numeric"
              value={barcode}
              placeholder="Contoh: 8992696404441"
              onChange={(event) => setBarcode(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  void lookupBarcode(barcode);
                }
              }}
              className="min-w-0 flex-1 bg-transparent text-sm leading-[21px] text-[#203d32] outline-none placeholder:text-[#a0aba4]"
              aria-label="Tidak bisa memindai? Masukkan kode"
            />
          </span>
        </label>
        <button
          type="button"
          disabled={barcodeStatus === "loading"}
          onClick={() => void lookupBarcode(barcode)}
          className="inline-flex min-h-11 items-center gap-2 rounded-[10px] border border-solid border-[#e1e7df] bg-white px-[18px] py-[11px] text-sm font-semibold text-[#167653] transition-colors hover:bg-[#f0f3ec] disabled:opacity-60 cursor-pointer"
        >
          {barcodeStatus === "loading" && (
            <Loader2 className="h-4 w-4 animate-spin" />
          )}
          <span>{barcodeStatus === "loading" ? "Mencari..." : "Cari kode"}</span>
        </button>
      </div>

      {barcodeStatus === "found" && scannedProduct && (
        <div
          data-testid="barcode-result-card"
          className="flex w-full flex-col items-start gap-3 rounded-[12px] border border-[#dcebb2] bg-[#f8faf6] p-4"
        >
          <div className="flex w-full flex-wrap items-center justify-between gap-2">
            <p className="text-[11px] text-[#728078]">
              Barcode {scannedProduct.barcode} • {scannedProduct.ukuran_sajian}
            </p>
            <span className="rounded-full bg-[#eaf3e9] border border-[#dcebb2] px-2.5 py-0.5 text-[10px] font-semibold text-[#167653]">
              {scannedProduct.sumber}
            </span>
          </div>

          <h4 className="text-sm font-bold text-[#203d32]">
            {scannedProduct.nama_makanan}
          </h4>

          <p className="text-xs text-[#728078]">
            Per sajian ({scannedProduct.ukuran_sajian}):{" "}
            {formatDecimal(scannedProduct.kalori_per_sajian)} kkal • P{" "}
            {formatDecimal(scannedProduct.protein_per_sajian)} · K{" "}
            {formatDecimal(scannedProduct.karbo_per_sajian)} · L{" "}
            {formatDecimal(scannedProduct.lemak_per_sajian)} g
          </p>

          {/* Form konfirmasi porsi */}
          <div className="flex w-full flex-col gap-2 rounded-[10px] border border-[#e1e7df] bg-white p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-[#203d32]">
                Konfirmasi Porsi
              </span>
              <div className="flex flex-wrap items-center gap-1.5">
                {["0.5", "1", "1.5", "2"].map((preset) => {
                  const isActive = portionMultiplier === preset;
                  return (
                    <button
                      key={preset}
                      type="button"
                      onClick={() => setPortionMultiplier(preset)}
                      className={`rounded-full px-2.5 py-1 text-[11px] font-semibold transition-colors cursor-pointer ${
                        isActive
                          ? "bg-[#167653] text-white"
                          : "bg-[#f0f3ec] text-[#728078] hover:bg-[#e4ebd0]"
                      }`}
                    >
                      {preset.replace(".", ",")}×
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <label className="flex items-center gap-2 text-xs text-[#203d32]">
                <span>Jumlah porsi:</span>
                <input
                  type="number"
                  min="0.1"
                  step="0.5"
                  value={portionMultiplier}
                  onChange={(event) => {
                    setPortionMultiplier(event.target.value);
                    setErrorMessage("");
                  }}
                  aria-label="Jumlah porsi barcode"
                  className="w-20 rounded-lg border border-[#e1e7df] px-2.5 py-1.5 text-sm font-semibold text-[#203d32] outline-none focus:border-[#167653]"
                />
              </label>

              <span className="text-xs font-semibold text-[#167653]">
                Total:{" "}
                {formatDecimal(scannedProduct.kalori_per_sajian * validPortion)}{" "}
                kkal ({formatDecimal(scannedProduct.berat_gram * validPortion)}{" "}
                g) • P{" "}
                {formatDecimal(
                  scannedProduct.protein_per_sajian * validPortion
                )}{" "}
                · K{" "}
                {formatDecimal(scannedProduct.karbo_per_sajian * validPortion)}{" "}
                · L{" "}
                {formatDecimal(scannedProduct.lemak_per_sajian * validPortion)}{" "}
                g
              </span>
            </div>
          </div>

          <p className="text-[11px] font-semibold text-[#203d32]">
            Pilih slot makan lalu konfirmasi untuk mencatat produk ini.
          </p>
          <div className="flex flex-wrap items-center gap-2">
            {mealTabs.map((slot) => {
              const isActive = barcodeSlot === slot;
              return (
                <button
                  key={slot}
                  type="button"
                  aria-label={`Pilih slot barcode ${slot}`}
                  aria-pressed={isActive}
                  onClick={() => setBarcodeSlot(slot)}
                  className={`rounded-full px-3 py-1 text-[11px] font-semibold transition-colors cursor-pointer ${
                    isActive
                      ? "bg-[#167653] text-white"
                      : "bg-[#f0f3ec] text-[#728078] hover:bg-[#e4ebd0]"
                  }`}
                >
                  {slot}
                </button>
              );
            })}
          </div>

          {errorMessage && (
            <p className="text-xs font-medium text-[#b4432a]">{errorMessage}</p>
          )}

          <button
            type="button"
            disabled={savingLoading}
            onClick={() => void handleConfirmSave()}
            className="inline-flex items-center gap-2 rounded-lg bg-[#167653] px-4 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-[#125f43] disabled:opacity-60 cursor-pointer"
          >
            <Check className="h-4 w-4" />
            <span>
              {savingLoading ? "Menyimpan..." : "Konfirmasi & Catat ke Jurnal"}
            </span>
          </button>
        </div>
      )}

      {(barcodeStatus === "not_found" || barcodeStatus === "error") && (
        <div
          data-testid="barcode-empty-state"
          className="flex w-full flex-col items-start gap-2.5 rounded-[12px] border border-[#f2d3c0] bg-[#fdf4ee] p-4"
        >
          <div className="flex items-center gap-2 text-xs font-semibold text-[#8a4b22]">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>
              {barcodeStatus === "not_found"
                ? "Produk tidak ditemukan di database lokal maupun Open Food Facts."
                : "Pencarian barcode belum berhasil."}
            </span>
          </div>
          <p className="text-[11px] text-[#728078]">
            {errorMessage ||
              "Coba periksa kembali kode barcode, atau catat produk ini secara manual."}
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => {
                setBarcodeStatus("idle");
                setErrorMessage("");
                setBarcode("");
              }}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#e1e7df] bg-white px-3.5 py-2 text-xs font-semibold text-[#203d32] transition-colors hover:bg-[#f0f3ec] cursor-pointer"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>Coba Kode Lain</span>
            </button>
            <button
              type="button"
              onClick={onSwitchToQuickAdd}
              className="inline-flex items-center gap-2 rounded-lg border border-[#167653] bg-white px-4 py-2 text-xs font-semibold text-[#167653] transition-colors hover:bg-[#eaf3e9] cursor-pointer"
            >
              <Plus className="h-4 w-4" />
              <span>Input Manual via Quick Add</span>
            </button>
          </div>
        </div>
      )}

      {notice && (
        <div className="flex w-full items-center gap-2 rounded-lg bg-[#eaf3e9] px-3.5 py-2.5 text-xs text-[#167653] border border-[#dcebb2] font-semibold">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-[#167653]" />
          <span>{notice}</span>
        </div>
      )}
    </div>
  );
}
