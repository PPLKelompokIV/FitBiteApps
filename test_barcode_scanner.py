"""
Pengujian E2E - PBI-20 / UC-23: Barcode Scanner Produk Kemasan
================================================================================
PIC      : David Febrian Pramusti
Halaman  : http://localhost:5173/jurnal-makanan (tab "Barcode")
API      : http://127.0.0.1:8000/api/food-logs
Test Case: TC-PBI20-001 s.d. TC-PBI20-005 (5 test case)
Teknik   : Positive, Negative/Fallback, Hardware Exception, Boundary (timeout)

Catatan:
Karena browser otomasi tidak memiliki kamera fisik, skenario "hasil scan" disimulasikan
lewat kolom input kode barcode manual pada tab Barcode (jalur yang sama dengan
hasil pembacaan kamera).

Jalankan:
    .venv/Scripts/python.exe -m pytest test_barcode_scanner.py -v
"""

import pytest
import requests
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from david_e2e_helper import (
    API_BASE,
    DEFAULT_WAIT,
    find_by_text,
    food_logs,
    make_driver,
    open_page,
    safe_click,
    set_input_value,
    today_str,
)

HALAMAN_JURNAL = "/jurnal-makanan"
SIAP = "//h1[contains(., 'Makan dengan sadar')]"
INPUT_KODE = "input[aria-label='Tidak bisa memindai? Masukkan kode']"

# Kode dari PostgreSQL food_catalog (database/02_seed_data.sql)
BARCODE_TERDAFTAR = "8992753211012"  # Ultra Milk UHT Cokelat 250ml (180 kkal)
BARCODE_TERDAFTAR_KEDUA = "8998866200222"  # Teh Botol Sosro Kotak 250ml (120 kkal)
BARCODE_TIDAK_TERDAFTAR = "9999998887771"


@pytest.fixture
def driver():
    d = make_driver()
    yield d
    d.quit()


def buka_tab_barcode(driver):
    open_page(driver, HALAMAN_JURNAL, SIAP)
    safe_click(driver, find_by_text(driver, "Barcode"))
    WebDriverWait(driver, DEFAULT_WAIT).until(
        EC.presence_of_element_located((By.XPATH, "//span[contains(., 'Pindai Barcode Kemasan')]"))
    )


def cari_kode(driver, kode):
    input_element = WebDriverWait(driver, DEFAULT_WAIT).until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, INPUT_KODE))
    )
    set_input_value(driver, input_element, kode)
    safe_click(driver, find_by_text(driver, "Cari kode"))


def teks_halaman(driver):
    return driver.find_element(By.TAG_NAME, "body").text.lower()


# ---------------------------------------------------------------------------
# TC-PBI20-001 - Positive / Critical
# Barcode terdaftar -> tampil nama produk, nilai gizi, dan konfirmasi porsi & slot
# ---------------------------------------------------------------------------
def test_tc_pbi20_001_barcode_terdaftar(driver):
    buka_tab_barcode(driver)

    cari_kode(driver, BARCODE_TERDAFTAR)

    # Expected: produk ditemukan dari food_catalog beserta informasi nilai gizi
    WebDriverWait(driver, DEFAULT_WAIT).until(
        lambda d: "ultra milk" in teks_halaman(d) and "180 kkal" in teks_halaman(d)
    )

    halaman = teks_halaman(driver)
    assert BARCODE_TERDAFTAR in halaman, "Kode barcode produk harus ditampilkan"
    assert "katalog lokal" in halaman, "Sumber katalog lokal harus ditampilkan"
    assert "konfirmasi porsi" in halaman, "Form konfirmasi porsi harus tampil"
    assert any(
        kata in halaman for kata in ("konfirmasi", "catat ke jurnal", "pilih slot")
    ), "Sistem harus meminta konfirmasi slot makan"


# ---------------------------------------------------------------------------
# TC-PBI20-002 - Negative / Fallback / High
# Barcode tidak terdaftar -> notifikasi + tombol pintas Quick Add
# ---------------------------------------------------------------------------
def test_tc_pbi20_002_barcode_tidak_terdaftar(driver):
    buka_tab_barcode(driver)

    cari_kode(driver, BARCODE_TIDAK_TERDAFTAR)

    WebDriverWait(driver, DEFAULT_WAIT).until(
        lambda d: "tidak ditemukan di database" in teks_halaman(d)
    )
    halaman = teks_halaman(driver)
    assert "produk tidak ditemukan" in halaman, "Harus ada notifikasi produk tidak ditemukan"
    assert any(
        kata in halaman for kata in ("quick add", "input manual")
    ), "Harus ditawarkan jalan pintas Quick Add / input manual"


# ---------------------------------------------------------------------------
# TC-PBI20-003 - Hardware / Exception / High
# Kamera tidak tersedia -> pesan informatif + input manual tetap tersedia
# ---------------------------------------------------------------------------
def test_tc_pbi20_003_kamera_tidak_tersedia(driver):
    buka_tab_barcode(driver)

    WebDriverWait(driver, DEFAULT_WAIT).until(
        lambda d: "kamera tidak dapat diakses" in teks_halaman(d)
        or "kamera tidak tersedia" in teks_halaman(d)
    )

    # Alternatif: kolom input manual nomor barcode harus tetap bisa dipakai
    input_manual = driver.find_element(By.CSS_SELECTOR, INPUT_KODE)
    assert input_manual.is_displayed(), "Kolom input manual barcode harus tersedia"


# ---------------------------------------------------------------------------
# TC-PBI20-004 - Boundary Value / Medium
# Barcode buram / minim cahaya -> petunjuk posisi & pencahayaan
# ---------------------------------------------------------------------------
def test_tc_pbi20_004_petunjuk_barcode_buram(driver):
    buka_tab_barcode(driver)

    WebDriverWait(driver, DEFAULT_WAIT).until(
        lambda d: "tegak lurus" in teks_halaman(d) and "cahaya" in teks_halaman(d)
    )
    halaman = teks_halaman(driver)
    assert "kotak pemindai" in halaman, "Petunjuk harus menyebut area kotak pemindai"


# ---------------------------------------------------------------------------
# TC-PBI20-005 - Positive / Critical
# Konfirmasi porsi & simpan produk hasil scan ke slot waktu makan (food_log)
# ---------------------------------------------------------------------------
def test_tc_pbi20_005_konfirmasi_dan_simpan_ke_jurnal(driver):
    buka_tab_barcode(driver)
    jumlah_awal = len(food_logs(today_str()))

    cari_kode(driver, BARCODE_TERDAFTAR_KEDUA)  # Teh Botol Sosro Kotak 250ml - 120 kkal

    WebDriverWait(driver, DEFAULT_WAIT).until(
        lambda d: "teh botol sosro" in teks_halaman(d)
    )

    # Ubah porsi menjadi 1.5x -> total estimasi berubah menjadi 180 kkal
    tombol_porsi = WebDriverWait(driver, DEFAULT_WAIT).until(
        EC.element_to_be_clickable((By.XPATH, "//button[normalize-space()='1,5×']"))
    )
    safe_click(driver, tombol_porsi)
    WebDriverWait(driver, DEFAULT_WAIT).until(
        lambda d: "total: 180 kkal" in teks_halaman(d)
    )

    slot_camilan = WebDriverWait(driver, DEFAULT_WAIT).until(
        EC.element_to_be_clickable(
            (By.CSS_SELECTOR, "button[aria-label='Pilih slot barcode Camilan']")
        )
    )
    safe_click(driver, slot_camilan)
    safe_click(driver, find_by_text(driver, "Konfirmasi & Catat ke Jurnal"))

    WebDriverWait(driver, DEFAULT_WAIT).until(
        lambda d: len(food_logs(today_str())) == jumlah_awal + 1
    )

    log_baru = food_logs(today_str())[-1]
    try:
        assert "teh botol sosro" in str(log_baru["nama_makanan"]).lower(), f"Log baru tidak sesuai: {log_baru}"
        assert log_baru["slot_makan"] == "Camilan", log_baru
        assert log_baru["metode_input"] == "barcode", log_baru
        assert log_baru["kalori"] == 180.0, log_baru
    finally:
        if "id_food_log" in log_baru:
            requests.delete(f"{API_BASE}/api/food-logs/{log_baru['id_food_log']}", timeout=5)
