"""
Pengujian Fungsional & E2E - Fitur Pengelolaan Katalog Makanan (Admin) FitBite (PBI-05)
Halaman  : http://localhost:5173/admin/pengelolaan
Teknik   : Equivalence Partitioning (EP), Boundary Value Analysis (BVA), Negative, Constraint
Jalankan : python -m pytest test_pengelolaan.py -v
"""

import json
import os
import time
import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

URL_LOGIN = "http://localhost:5173/login"
URL_PENGELOLAAN = "http://localhost:5173/admin/pengelolaan"
TIMEOUT = 12

# Sesi Admin untuk 4A Security & ProtectedRoute
ADMIN_USER = {
    "id_user": "11111111-1111-1111-1111-111111111111",
    "nama": "Administrator FitBite",
    "email": "admin@fitbite.com",
    "role": "admin",
    "status_akun": "active",
}
ADMIN_TOKEN = "e2e-admin-session-token-fitbite-pbi05"
ADMIN_AUDIT = {
    "session_id": "e2e-admin-session-audit",
    "login_at": "2026-11-16T08:00:00+00:00",
}


def tid(test_id):
    """Selektor stabil berbasis atribut data-testid."""
    return (By.CSS_SELECTOR, f"[data-testid='{test_id}']")


def wait(driver):
    return WebDriverWait(driver, TIMEOUT)


def set_react_input(driver, element, value: str):
    """Mengubah nilai input React secara native agar event onChange terpicu sempurna."""
    driver.execute_script(
        """
        const input = arguments[0];
        const lastValue = input.value;
        input.value = arguments[1];
        const event = new Event('input', { bubbles: true });
        const tracker = input._valueTracker;
        if (tracker) {
            tracker.setValue(lastValue);
        }
        input.dispatchEvent(event);
        input.dispatchEvent(new Event('change', { bubbles: true }));
        """,
        element,
        value,
    )


def seed_admin_session(driver):
    """Menyuntikkan sesi autentikasi admin ke LocalStorage agar rute ProtectedRoute terbuka."""
    driver.get(URL_LOGIN)
    WebDriverWait(driver, TIMEOUT).until(
        lambda d: d.execute_script("return document.readyState") == "complete"
    )
    driver.execute_script(
        """
        localStorage.setItem('fitbite_token', arguments[0]);
        localStorage.setItem('fitbite_user', arguments[1]);
        localStorage.setItem('fitbite_role', 'admin');
        localStorage.setItem('fitbite_session', arguments[2]);
        """,
        ADMIN_TOKEN,
        json.dumps(ADMIN_USER),
        json.dumps(ADMIN_AUDIT),
    )


# ─── Fixture Driver ──────────────────────────────────────────────────────────

@pytest.fixture
def driver():
    options = webdriver.ChromeOptions()
    if os.getenv("HEADLESS") == "1":
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1366,900")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")

    d = webdriver.Chrome(options=options)
    try:
        # Seeding sesi admin terlebih dahulu
        seed_admin_session(d)
        d.get(URL_PENGELOLAAN)

        # Tunggu sampai tabel katalog selesai dimuat
        wait(d).until(
            EC.presence_of_all_elements_located(tid("baris-makanan"))
        )
        yield d
    finally:
        d.quit()


# ─── Fungsi Bantu Tabel & Form ───────────────────────────────────────────────

def nama_di_tabel(driver):
    """Daftar nama makanan yang sedang tampil di tabel katalog."""
    rows = driver.find_elements(*tid("baris-makanan"))
    return [r.find_elements(By.CSS_SELECTOR, "td p")[0].text for r in rows]


def kategori_di_tabel(driver):
    """Daftar kategori makanan yang sedang tampil di tabel katalog."""
    rows = driver.find_elements(*tid("baris-makanan"))
    return [r.find_elements(By.CSS_SELECTOR, "td p")[1].text for r in rows]


def isi_form_makanan(driver, nama, kategori, kkal, protein="", karbo="", lemak=""):
    """Membuka modal form tambah makanan lalu mengisi seluruh field."""
    btn_tambah = wait(driver).until(EC.element_to_be_clickable(tid("btn-tambah-makanan")))
    btn_tambah.click()

    nama_input = wait(driver).until(EC.visibility_of_element_located(tid("input-nama")))
    set_react_input(driver, nama_input, nama)

    Select(driver.find_element(*tid("select-kategori"))).select_by_visible_text(kategori)

    for field, nilai in (("kkal", kkal), ("protein", protein), ("karbo", karbo), ("lemak", lemak)):
        el = driver.find_element(*tid(f"input-{field}"))
        set_react_input(driver, el, nilai)

    btn_simpan = driver.find_element(*tid("btn-simpan"))
    btn_simpan.click()


# ─── Skenario Pengujian Master Makanan (PBI-05) ───────────────────────────────

def test_tc_pbi05_001_halaman_katalog_tampil(driver):
    """TC-PBI05-001 (Positive): Halaman katalog makanan master berhasil dimuat dengan data default."""
    judul = wait(driver).until(EC.visibility_of_element_located((By.TAG_NAME, "h1"))).text
    assert "Referensi rapi, pengalaman lebih baik" in judul

    nama = nama_di_tabel(driver)
    assert len(nama) >= 7, f"Tabel seharusnya berisi minimal 7 makanan awal, ternyata {len(nama)}"
    assert "Nasi merah matang" in nama
    assert "Ayam panggang" in nama


def test_tc_pbi05_002_cari_dan_filter_makanan(driver):
    """TC-PBI05-002 (Positive): Pencarian kata kunci dan filter kategori makanan berfungsi akurat."""
    # 1. Cari kata kunci "Ayam"
    cari = driver.find_element(*tid("input-cari"))
    set_react_input(driver, cari, "Ayam")

    wait(driver).until(lambda d: "Ayam panggang" in nama_di_tabel(d))
    assert all("ayam" in n.lower() for n in nama_di_tabel(driver))

    # Reset pencarian
    set_react_input(driver, cari, "")
    wait(driver).until(lambda d: len(nama_di_tabel(d)) >= 7)

    # 2. Filter Kategori "Buah"
    Select(driver.find_element(*tid("filter-kategori"))).select_by_visible_text("Buah")
    wait(driver).until(lambda d: set(kategori_di_tabel(d)) == {"Buah"})
    assert "Pisang" in nama_di_tabel(driver)
    assert "Pepaya" in nama_di_tabel(driver)
    assert "Nasi merah matang" not in nama_di_tabel(driver)


def test_tc_pbi05_003_energi_nol_atau_negatif_ditolak(driver):
    """TC-PBI05-003 (Boundary Value): Input energi 0 kkal ditolak dan memunculkan pesan validasi."""
    nama_uji = "Uji Energi Nol"
    isi_form_makanan(driver, nama_uji, "Serealia", kkal="0", protein="1", karbo="1", lemak="1")

    toast = wait(driver).until(EC.visibility_of_element_located(tid("toast-notifikasi")))
    assert toast.get_attribute("data-status") == "error"
    assert "Validasi Data Gizi Gagal" in toast.text

    pesan_error = driver.find_element(*tid("error-kkal")).text
    assert "Energi wajib diisi angka positif (> 0 kkal)" in pesan_error
    assert nama_uji not in nama_di_tabel(driver)


def test_tc_pbi05_004_tambah_makanan_valid(driver):
    """TC-PBI05-004 (Positive): Tambah makanan dengan nilai gizi positif berhasil disimpan ke tabel katalog."""
    nama_uji = f"Alpukat Uji {int(time.time())}"
    isi_form_makanan(driver, nama_uji, "Buah", kkal="160", protein="2", karbo="8.5", lemak="14.7")

    toast = wait(driver).until(EC.visibility_of_element_located(tid("toast-notifikasi")))
    assert toast.get_attribute("data-status") == "success"
    assert "Berhasil Disimpan!" in toast.text

    wait(driver).until(EC.text_to_be_present_in_element(tid("tabel-makanan"), nama_uji))
    assert nama_uji in nama_di_tabel(driver)


def test_tc_pbi05_005_nama_kosong_ditolak(driver):
    """TC-PBI05-005 (Negative): Submit form master makanan dengan nama kosong menampilkan pesan error."""
    isi_form_makanan(driver, nama="", kategori="Serealia", kkal="150", protein="10", karbo="20", lemak="5")

    pesan = wait(driver).until(EC.visibility_of_element_located(tid("error-nama"))).text
    assert "Nama makanan wajib diisi" in pesan


def test_tc_pbi05_006_duplikasi_nama_ditolak(driver):
    """TC-PBI05-006 (Constraint): Menambahkan makanan master dengan nama yang sudah terdaftar ditolak."""
    isi_form_makanan(
        driver,
        nama="Nasi merah matang",
        kategori="Serealia",
        kkal="110",
        protein="2.6",
        karbo="23",
        lemak="0.9",
    )

    toast = wait(driver).until(EC.visibility_of_element_located(tid("toast-notifikasi")))
    assert toast.get_attribute("data-status") == "error"
    assert "sudah ada di katalog" in toast.text

    pesan_error = driver.find_element(*tid("error-nama")).text
    assert "sudah ada di katalog" in pesan_error
