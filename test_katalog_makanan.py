"""
Pengujian E2E - PBI-07 / UC-21: Search & Filter Katalog Makanan
================================================================================
PIC      : David Febrian Pramusti
Halaman  : http://localhost:5173/jurnal-makanan (tab "Katalog")
Test Case: TC-PBI07-001 s.d. TC-PBI07-005 (5 test case)
Teknik   : Positive, Performance (debounce), Negative/Zero Result, Security (XSS)

Jalankan:
    .venv/Scripts/python.exe -m pytest test_katalog_makanan.py -v
"""

import time

import pytest
from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from david_e2e_helper import (
    DEFAULT_WAIT,
    enable_request_logging,
    katalog_empty_state,
    katalog_items,
    ketik_katalog,
    make_driver,
    open_page,
    recorded_requests,
    safe_click,
)

HALAMAN_JURNAL = "/jurnal-makanan"
SIAP = "//h1[contains(., 'Makan dengan sadar')]"


@pytest.fixture
def driver():
    d = make_driver()
    yield d
    d.quit()


def _tunggu_katalog(driver, predikat):
    def _cek(d):
        items = katalog_items(d)
        return items if predikat(items) else False

    return WebDriverWait(
        driver,
        DEFAULT_WAIT,
        ignored_exceptions=(StaleElementReferenceException,),
    ).until(_cek)


# ---------------------------------------------------------------------------
# TC-PBI07-001 - Positive / Critical
# Pencarian makanan berdasarkan kata kunci spesifik "Ayam"
# ---------------------------------------------------------------------------
def test_tc_pbi07_001_pencarian_kata_kunci_ayam(driver):
    open_page(driver, HALAMAN_JURNAL, SIAP)
    _tunggu_katalog(driver, lambda items: len(items) > 0)

    ketik_katalog(driver, "Ayam")

    hasil = _tunggu_katalog(
        driver,
        lambda items: len(items) > 0 and all("ayam" in nama.lower() for nama in items),
    )

    assert hasil, "Kata kunci 'Ayam' harus menampilkan minimal satu makanan"
    assert all("ayam" in nama.lower() for nama in hasil), (
        f"Seluruh hasil pencarian harus mengandung kata 'Ayam', hasil: {hasil}"
    )


# ---------------------------------------------------------------------------
# TC-PBI07-002 - Positive / High
# Penyaringan katalog berdasarkan kategori "Buah"
# ---------------------------------------------------------------------------
def test_tc_pbi07_002_filter_kategori_buah(driver):
    open_page(driver, HALAMAN_JURNAL, SIAP)
    _tunggu_katalog(driver, lambda items: len(items) > 0)

    tombol_buah = WebDriverWait(driver, DEFAULT_WAIT).until(
        EC.element_to_be_clickable(
            (By.XPATH, "//button[normalize-space()='Buah']")
        )
    )
    safe_click(driver, tombol_buah)

    nama_buah = ["pisang", "apel", "jeruk", "alpukat", "pepaya"]
    hasil = _tunggu_katalog(
        driver,
        lambda items: len(items) > 0
        and all(any(buah in nama.lower() for buah in nama_buah) for nama in items),
    )

    assert hasil, "Filter kategori 'Buah' tidak boleh kosong"
    assert all(any(buah in nama.lower() for buah in nama_buah) for nama in hasil), (
        f"Hanya item kategori Buah yang boleh tampil, hasil: {hasil}"
    )


# ---------------------------------------------------------------------------
# TC-PBI07-003 - Performance / Medium
# Debounce 300 ms: pengetikan cepat tidak boleh memicu spam request
# ---------------------------------------------------------------------------
def test_tc_pbi07_003_debounce_pencarian(driver):
    enable_request_logging(driver)
    open_page(driver, HALAMAN_JURNAL, SIAP)
    _tunggu_katalog(driver, lambda items: len(items) > 0)

    # Reset log request agar fetch awal saat halaman dibuka tidak ikut terhitung
    driver.execute_script("window.__fitbiteRequests = [];")

    # Mengetik "sate" secepat mungkin (4 huruf < 300 ms)
    ketik_katalog(driver, "sate")

    # Tunggu jeda debounce 300 ms + respons backend
    WebDriverWait(driver, DEFAULT_WAIT).until(
        lambda d: "Makanan tidak ditemukan" in katalog_empty_state(d)
    )
    time.sleep(0.5)

    request_pencarian = [
        url
        for url in recorded_requests(driver)
        if "/api/foods/search" in url.lower()
    ]

    assert len(request_pencarian) == 1, (
        "Pencarian debounced harus mengirim tepat 1 request setelah berhenti mengetik, "
        f"terekam: {request_pencarian}"
    )
    assert "q=sate" in request_pencarian[0].lower()

    # Hasil filter tetap benar walau pengetikan cepat
    assert "Makanan tidak ditemukan" in katalog_empty_state(driver)


# ---------------------------------------------------------------------------
# TC-PBI07-004 - Negative / Zero Result / Medium
# Pencarian kata kunci yang tidak terdaftar
# ---------------------------------------------------------------------------
def test_tc_pbi07_004_kata_kunci_tidak_ditemukan(driver):
    open_page(driver, HALAMAN_JURNAL, SIAP)
    _tunggu_katalog(driver, lambda items: len(items) > 0)

    ketik_katalog(driver, "MakananAsingXYZ123")

    WebDriverWait(driver, DEFAULT_WAIT).until(
        lambda d: "Makanan tidak ditemukan" in katalog_empty_state(d)
    )

    assert katalog_items(driver) == [], "Tidak boleh ada item yang tampil"

    # Recovery: pengguna diarahkan memakai Quick Add atau Reset filter
    quick_add = driver.find_elements(
        By.XPATH,
        "//div[@data-testid='catalog-empty-state']//button[contains(normalize-space(), 'Gunakan Quick Add')]",
    )
    reset_filter = driver.find_elements(
        By.XPATH,
        "//div[@data-testid='catalog-empty-state']//button[contains(normalize-space(), 'Reset filter')]",
    )
    assert quick_add and quick_add[0].is_displayed(), "Harus tersedia tombol cepat 'Gunakan Quick Add'"
    assert reset_filter and reset_filter[0].is_displayed(), "Harus tersedia tombol 'Reset filter'"


# ---------------------------------------------------------------------------
# FIT-103 - Positive / Filter Rentang Kalori Dropdown
# Dropdown filter rentang kalori (> 200 kkal / 100 g) menampilkan makanan tinggi kalori
# ---------------------------------------------------------------------------
def test_fit103_filter_rentang_kalori_tinggi(driver):
    open_page(driver, HALAMAN_JURNAL, SIAP)
    _tunggu_katalog(driver, lambda items: len(items) > 0)

    dropdown = WebDriverWait(driver, DEFAULT_WAIT).until(
        EC.element_to_be_clickable(
            (By.CSS_SELECTOR, "select[aria-label='Filter rentang kalori']")
        )
    )
    Select(dropdown).select_by_value("high")

    hasil = _tunggu_katalog(
        driver,
        lambda items: any("nasi goreng ayam spesial" in nama.lower() for nama in items),
    )
    assert any("nasi goreng ayam spesial" in nama.lower() for nama in hasil), (
        f"Filter kalori tinggi harus menampilkan 'Nasi Goreng Ayam Spesial', hasil: {hasil}"
    )


# ---------------------------------------------------------------------------
# TC-PBI07-005 - Security / Format / High
# Input pencarian berisi tag HTML / wildcard tidak boleh memicu XSS
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("payload", ["<script>alert(1)</script>", "100%_"])
def test_tc_pbi07_005_sanitasi_input_pencarian(driver, payload):
    open_page(driver, HALAMAN_JURNAL, SIAP)

    ketik_katalog(driver, payload)

    WebDriverWait(driver, DEFAULT_WAIT).until(
        lambda d: "Makanan tidak ditemukan" in katalog_empty_state(d)
    )

    # Tidak ada dialog alert() yang dieksekusi
    with pytest.raises(Exception):
        driver.switch_to.alert

    # Tidak ada elemen <script> baru hasil injeksi
    injeksi = driver.find_elements(By.XPATH, "//script[contains(., 'alert(1)')]")
    assert injeksi == [], "Input pencarian tidak boleh dieksekusi sebagai HTML/JS"

    # Halaman tetap sehat dan input tetap tersimpan sebagai teks biasa
    assert driver.find_element(By.XPATH, SIAP).is_displayed()
    assert driver.find_element(By.CSS_SELECTOR, "input[aria-label='Cari di katalog']").get_attribute("value") == payload
