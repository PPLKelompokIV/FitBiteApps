"""
Pengujian Fungsional & E2E - Fitur Quick Add Makanan (PBI-18 / UC-24 / FIT-144 / FIT-148)
=========================================================================================
Subtask  : FIT-148 — Pengujian halaman /jurnal-makanan (fitur quick-add-makanan)
           berdasarkan 7 skenario inti Test Case tim (TC-PBI18-001 s.d. TC-PBI18-007).
Halaman  : http://localhost:5173/jurnal-makanan
Backend  : http://127.0.0.1:8000
Teknik   : Positive, Negative, Boundary Value, Format Check, Self Healing / Integrity
           (termasuk persistensi DB id_catalog=NULL, akumulasi Today's Total, dan
           sinkronisasi lintas user UUID & tanggal ke Jurnal Evaluasi dan Dashboard).

Jalankan (buka jendela browser Chrome nyata + log live di terminal):
    .venv\\Scripts\\python.exe -m pytest test_quick_add_makanan.py -v -s
Atau langsung:
    .venv\\Scripts\\python.exe test_quick_add_makanan.py
Jalankan mode cepat tanpa jendela (headless):
    $env:HEADLESS="1"; .venv\\Scripts\\python.exe -m pytest test_quick_add_makanan.py -v
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from typing import Any

import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

FRONTEND_URL = os.getenv("FITBITE_FRONTEND_URL", "http://localhost:5173").rstrip("/")
API_BASE = os.getenv("FITBITE_API_BASE", "http://127.0.0.1:8000").rstrip("/")
URL_LOGIN = f"{FRONTEND_URL}/login"
URL_JURNAL = f"{FRONTEND_URL}/jurnal-makanan"
URL_EVALUASI = f"{FRONTEND_URL}/jurnal-evaluasi"
URL_DASHBOARD = f"{FRONTEND_URL}/dashboard-hari-ini"
TIMEOUT = int(os.getenv("FITBITE_WAIT", "15"))

# Secara default membuka jendela browser Chrome nyata seperti QA sedang menguji langsung
IS_HEADLESS = os.getenv("HEADLESS") == "1" or os.getenv("FITBITE_HEADLESS") == "1"
VISUAL_DELAY = 0.0 if IS_HEADLESS else float(os.getenv("FITBITE_VISUAL_DELAY", "0.5"))

TEST_USER = {
    "id_user": 1,
    "nama": "Sayyidina Adha Revaldito",
    "email": "penguji.fit148@fitbite.com",
    "role": "user",
    "status_akun": "active",
    "profile_complete": True,
}
TEST_UUID_USER = {
    "id_user": "f1480000-0000-4000-8000-000000000148",
    "nama": "Nadia Putri PM",
    "email": "nadia.fit148@fitbite.com",
    "role": "user",
    "status_akun": "active",
    "profile_complete": True,
}
TEST_TOKEN = "e2e-user-session-token-fit148"
TEST_AUDIT = {
    "session_id": "e2e-fit148-session",
    "login_at": "2026-12-13T08:00:00+00:00",
}

_NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


# ─── Helper DOM, Auth & HTTP ─────────────────────────────────────────────────

def tid(test_id: str):
    return (By.CSS_SELECTOR, f"[data-testid='{test_id}']")


def wait(driver, timeout: int = TIMEOUT):
    return WebDriverWait(driver, timeout)


def jeda_visual(faktor: float = 1.0):
    """Memberi jeda natural saat jendela Chrome tampil agar proses pengujian terlihat jelas."""
    if VISUAL_DELAY > 0:
        time.sleep(VISUAL_DELAY * faktor)


def compute_numeric_user_id(raw_id: str | int) -> int:
    """Replikasi presisi fungsi getNumericUserId() dari src/utils/auth.ts."""
    raw = str(raw_id)
    if raw.isdigit():
        val = int(raw)
        if val > 0:
            return val
    h = 2166136261
    for ch in raw:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return 1000 + (h % 800000000)


def safe_click(driver, element):
    driver.execute_script(
        "arguments[0].scrollIntoView({behavior: arguments[1], block: 'center'});",
        element,
        "instant" if IS_HEADLESS else "smooth",
    )
    time.sleep(0.12 if IS_HEADLESS else 0.3)
    driver.execute_script("arguments[0].click();", element)
    jeda_visual(0.6)


def set_react_input(driver, element, value: str):
    driver.execute_script(
        "arguments[0].scrollIntoView({behavior: arguments[1], block: 'center'});",
        element,
        "instant" if IS_HEADLESS else "smooth",
    )
    time.sleep(0.08 if IS_HEADLESS else 0.4)
    driver.execute_script("arguments[0].focus();", element)
    element.send_keys(Keys.CONTROL + "a")
    element.send_keys(Keys.BACKSPACE)
    if value:
        element.send_keys(value)
    jeda_visual(0.45)


def parse_angka(teks: str) -> int:
    angka = re.sub(r"[^\d]", "", teks or "")
    return int(angka) if angka else 0


def api_request(
    method: str, path: str, body: dict[str, Any] | None = None
) -> tuple[int, dict[str, Any]]:
    url = f"{API_BASE}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
    try:
        with _NO_PROXY_OPENER.open(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8")
            parsed_ok: dict[str, Any] = json.loads(raw) if raw else {}
            return resp.status, parsed_ok
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8")
        try:
            parsed: dict[str, Any] = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            parsed = {"raw": raw}
        return err.code, parsed


def ambil_food_logs(id_user: int = 1, tanggal: str | None = None) -> list[dict[str, Any]]:
    tgl = tanggal or date.today().isoformat()
    status, payload = api_request("GET", f"/api/food-logs/{id_user}?tanggal={tgl}")
    assert status == 200, f"Gagal memuat food_logs harian: HTTP {status} -> {payload}"
    rows = payload.get("data")
    return rows if isinstance(rows, list) else []


def hapus_food_log(id_food_log: int):
    api_request("DELETE", f"/api/food-logs/{id_food_log}")


def bersihkan_user_uji_postgres(numeric_user_id: int):
    backend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fitbite-backend")
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)
    from app.database import SessionLocal
    from app.models.daily_evaluation import DailyEvaluation
    from app.models.food_log import FoodLog
    from app.models.notification import Notification

    db = SessionLocal()
    try:
        db.query(FoodLog).filter(FoodLog.id_user == numeric_user_id).delete(synchronize_session=False)
        db.query(DailyEvaluation).filter(DailyEvaluation.id_user == numeric_user_id).delete(
            synchronize_session=False
        )
        db.query(Notification).filter(Notification.id_user == numeric_user_id).delete(
            synchronize_session=False
        )
        db.commit()
    finally:
        db.close()


def seed_user_session(driver, user_dict: dict | None = None):
    target_user = user_dict or TEST_USER
    driver.get(URL_LOGIN)
    wait(driver).until(lambda d: d.execute_script("return document.readyState") == "complete")
    driver.execute_script(
        """
        localStorage.setItem('fitbite_token', arguments[0]);
        localStorage.setItem('fitbite_user', arguments[1]);
        localStorage.setItem('fitbite_role', 'user');
        localStorage.setItem('fitbite_session', arguments[2]);
        """,
        TEST_TOKEN,
        json.dumps(target_user),
        json.dumps(TEST_AUDIT),
    )


def buka_tab_quick_add(driver):
    tab_qa = wait(driver).until(EC.element_to_be_clickable(tid("tab-quick-add")))
    safe_click(driver, tab_qa)
    wait(driver).until(EC.visibility_of_element_located(tid("form-quick-add")))


def pilih_tanggal_jurnal(driver, tanggal_iso: str):
    toggle = wait(driver).until(
        EC.element_to_be_clickable(
            (By.XPATH, "//button[.//*[local-name()='svg'] and contains(., '2026')]")
        )
    )
    safe_click(driver, toggle)
    input_tgl = wait(driver).until(
        EC.visibility_of_element_located(
            (By.CSS_SELECTOR, "input[placeholder='2026-11-11']")
        )
    )
    set_react_input(driver, input_tgl, tanggal_iso)
    input_tgl.send_keys(Keys.ENTER)
    wait(driver).until(
        lambda d: d.execute_script("return localStorage.getItem('fitbite_journal_active_date')")
        == tanggal_iso
    )
    time.sleep(0.5)
    jeda_visual(0.6)


def ambil_kalori_slot_jurnal(driver, slot_makan: str) -> int:
    teks = wait(driver).until(
        EC.visibility_of_element_located(
            (
                By.XPATH,
                f"//article[.//h3[normalize-space()='{slot_makan}']]//header//span[contains(., 'kkal')]",
            )
        )
    ).text
    return parse_angka(teks)


def ambil_todays_total(driver) -> int:
    teks = wait(driver).until(EC.visibility_of_element_located(tid("todays-total-calories"))).text
    return parse_angka(teks)


def ambil_console_errors_severe(driver) -> list[dict]:
    try:
        logs = driver.get_log("browser")
    except Exception:
        return []
    return [
        entry
        for entry in logs
        if entry.get("level") == "SEVERE"
        and "favicon" not in str(entry.get("message", "")).lower()
    ]


# ─── Fixture WebDriver (1 jendela browser segar per skenario seperti test_pengelolaan.py) ─

@pytest.fixture
def driver():
    """Membuka jendela Chrome baru untuk setiap skenario uji, lalu menutupnya setelah selesai."""
    saved_proxy_env = {
        k: os.environ.pop(k)
        for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy")
        if k in os.environ
    }
    options = webdriver.ChromeOptions()
    if IS_HEADLESS:
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1366,900")
    else:
        options.add_argument("--start-maximized")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--no-proxy-server")
    options.set_capability("goog:loggingPrefs", {"browser": "ALL"})

    d = webdriver.Chrome(options=options)
    try:
        if not IS_HEADLESS:
            try:
                d.maximize_window()
            except Exception:
                d.set_window_size(1366, 900)
        seed_user_session(d, TEST_USER)
        d.get(URL_JURNAL)
        wait(d).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//h1[contains(normalize-space(), 'Makan dengan sadar')]")
            )
        )
        wait(d).until(EC.presence_of_element_located(tid("todays-total-indicator")))
        time.sleep(0.5)
        jeda_visual(0.6)
        try:
            d.get_log("browser")
        except Exception:
            pass
        yield d
    finally:
        d.quit()
        os.environ.update(saved_proxy_env)


# ─── 7 Skenario Inti Pengujian PBI-18 / UC-24 (FIT-148) ──────────────────────

def test_tc_pbi18_001_quick_add_nama_dan_kalori_valid(driver):
    """
    TC-PBI18-001 (Positive | Critical):
    Pengguna menambahkan makanan secara cepat (Quick Add) hanya dengan Nama ('Jus Jambu Biji Merah')
    dan Kalori ('120' kkal) valid pada slot 'Makan siang' tanpa mengisi porsi & makro opsional.
    """
    print("\n[TC-PBI18-001] Menguji Quick Add nama & kalori valid (Jus Jambu Biji Merah, 120 kkal)...")
    today_iso = date.today().isoformat()
    ids_awal = {row["id_food_log"] for row in ambil_food_logs(1, today_iso)}
    created_ids: list[int] = []

    try:
        buka_tab_quick_add(driver)
        assert len(driver.find_elements(*tid("form-quick-add-card"))) == 0
        assert "Cara cepat lainnya" not in driver.page_source

        total_awal = ambil_todays_total(driver)
        slot_awal = ambil_kalori_slot_jurnal(driver, "Makan siang")

        Select(driver.find_element(*tid("select-quick-add-meal-type"))).select_by_value("Makan siang")
        set_react_input(driver, driver.find_element(*tid("input-quick-add-nama")), "Jus Jambu Biji Merah")
        set_react_input(driver, driver.find_element(*tid("input-quick-add-kalori")), "120")
        safe_click(driver, driver.find_element(*tid("btn-submit-quick-add")))

        toast_el = wait(driver).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//*[@data-testid='toast-notification' and @data-toast-visible='true']")
            )
        )
        assert "Berhasil Dicatat ke Jurnal" in toast_el.text
        assert "Today's Total" in toast_el.text

        banner = wait(driver).until(EC.visibility_of_element_located(tid("success-quick-add")))
        assert "Jus Jambu Biji Merah (+120 kkal) berhasil disimpan ke Makan siang" in banner.text

        wait(driver).until(lambda d: ambil_todays_total(d) == total_awal + 120)
        wait(driver).until(lambda d: ambil_kalori_slot_jurnal(d, "Makan siang") == slot_awal + 120)
        jeda_visual(1.4)

        baru = [row for row in ambil_food_logs(1, today_iso) if row["id_food_log"] not in ids_awal]
        assert len(baru) == 1
        row = baru[0]
        created_ids.append(row["id_food_log"])

        assert row["id_catalog"] is None
        assert row["metode_input"] == "quick_add"
        assert row["slot_makan"] == "Makan siang"
        assert row["nama_makanan"] == "Jus Jambu Biji Merah"
        assert row["kalori"] == 120.0
        assert row["protein_g"] == 0.0 and row["karbo_g"] == 0.0 and row["lemak_g"] == 0.0

        driver.refresh()
        wait(driver).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//article[.//h3[text()='Makan siang']]//*[contains(., 'Jus Jambu Biji Merah')]")
            )
        )
        assert ambil_todays_total(driver) == total_awal + 120
        jeda_visual(1.0)
    finally:
        for log_id in created_ids:
            hapus_food_log(log_id)


def test_tc_pbi18_002_quick_add_porsi_dan_makronutrisi_lengkap(driver):
    """
    TC-PBI18-002 (Positive | High):
    Pengguna melakukan Quick Add dengan rincian takaran porsi ('150 g') dan makronutrisi lengkap
    ('Dada Ayam Fillet Bakar', 250 kkal, Protein 40 g, Karbo 2 g, Lemak 5 g) pada slot 'Makan siang',
    serta verifikasi persisten & sinkron ke Dashboard Hari Ini.
    """
    print("\n[TC-PBI18-002] Menguji Quick Add porsi & makronutrisi lengkap (Dada Ayam Fillet Bakar, 150 g, 250 kkal)...")
    today_iso = date.today().isoformat()
    ids_awal = {row["id_food_log"] for row in ambil_food_logs(1, today_iso)}
    created_ids: list[int] = []

    try:
        buka_tab_quick_add(driver)
        total_awal = ambil_todays_total(driver)
        slot_awal = ambil_kalori_slot_jurnal(driver, "Makan siang")

        Select(driver.find_element(*tid("select-quick-add-meal-type"))).select_by_value("Makan siang")
        set_react_input(driver, driver.find_element(*tid("input-quick-add-nama")), "Dada Ayam Fillet Bakar")
        set_react_input(driver, driver.find_element(*tid("input-quick-add-porsi")), "150 g")
        set_react_input(driver, driver.find_element(*tid("input-quick-add-kalori")), "250")
        set_react_input(driver, driver.find_element(*tid("input-quick-add-protein")), "40")
        set_react_input(driver, driver.find_element(*tid("input-quick-add-karbo")), "2")
        set_react_input(driver, driver.find_element(*tid("input-quick-add-lemak")), "5")
        safe_click(driver, driver.find_element(*tid("btn-submit-quick-add")))

        wait(driver).until(EC.visibility_of_element_located(tid("success-quick-add")))
        wait(driver).until(lambda d: ambil_todays_total(d) == total_awal + 250)
        wait(driver).until(lambda d: ambil_kalori_slot_jurnal(d, "Makan siang") == slot_awal + 250)
        jeda_visual(1.2)

        baru = [row for row in ambil_food_logs(1, today_iso) if row["id_food_log"] not in ids_awal]
        assert len(baru) == 1
        row = baru[0]
        created_ids.append(row["id_food_log"])

        assert row["id_catalog"] is None
        assert row["metode_input"] == "quick_add"
        assert row["estimasi_gram"] == 150.0
        assert row["kalori"] == 250.0
        assert row["protein_g"] == 40.0
        assert row["karbo_g"] == 2.0
        assert row["lemak_g"] == 5.0

        driver.refresh()
        wait(driver).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//article[.//h3[text()='Makan siang']]//*[contains(., 'Dada Ayam Fillet Bakar')]")
            )
        )
        assert driver.find_element(
            By.XPATH, "//article[.//h3[text()='Makan siang']]//*[contains(., '150 g')]"
        ).is_displayed()
        jeda_visual(1.0)

        driver.get(URL_DASHBOARD)
        wait(driver).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//*[contains(normalize-space(), 'Dada Ayam Fillet Bakar')]")
            )
        )
        jeda_visual(1.6)
    finally:
        for log_id in created_ids:
            hapus_food_log(log_id)


def test_tc_pbi18_003_validasi_nama_makanan_kosong_atau_spasi(driver):
    """
    TC-PBI18-003 (Negative | Critical):
    Submit Quick Add dengan kolom Nama Makanan dikosongkan atau hanya spasi harus ditolak.
    """
    print("\n[TC-PBI18-003] Menguji validasi nama makanan kosong / hanya spasi...")
    today_iso = date.today().isoformat()
    count_awal = len(ambil_food_logs(1, today_iso))

    buka_tab_quick_add(driver)
    for nama_invalid in ("", "   "):
        set_react_input(driver, driver.find_element(*tid("input-quick-add-nama")), nama_invalid)
        set_react_input(driver, driver.find_element(*tid("input-quick-add-kalori")), "150")
        safe_click(driver, driver.find_element(*tid("btn-submit-quick-add")))

        err = wait(driver).until(EC.visibility_of_element_located(tid("error-quick-add"))).text
        assert "nama" in err.lower(), f"Pesan error tidak sesuai: {err}"
        jeda_visual(1.0)

    assert len(ambil_food_logs(1, today_iso)) == count_awal


def test_tc_pbi18_004_bva_kalori_negatif_atau_nol(driver):
    """
    TC-PBI18-004 (Boundary Value | Critical):
    Submit Quick Add dengan nilai Kalori minus ('-100' kkal) atau nol ('0' kkal) harus ditolak
    baik di frontend maupun di endpoint POST /api/food-logs/quick-add (HTTP 422).
    """
    print("\n[TC-PBI18-004] Menguji boundary value kalori negatif (-100) & nol (0)...")
    today_iso = date.today().isoformat()
    count_awal = len(ambil_food_logs(1, today_iso))

    buka_tab_quick_add(driver)
    for kal_invalid in ("-100", "0"):
        set_react_input(driver, driver.find_element(*tid("input-quick-add-nama")), "Kopi Hitam")
        set_react_input(driver, driver.find_element(*tid("input-quick-add-kalori")), kal_invalid)
        safe_click(driver, driver.find_element(*tid("btn-submit-quick-add")))

        err = wait(driver).until(EC.visibility_of_element_located(tid("error-quick-add"))).text
        assert "kalori" in err.lower(), f"Pesan error kalori tidak muncul untuk {kal_invalid}: {err}"
        jeda_visual(1.0)

    st_neg, _ = api_request(
        "POST",
        "/api/food-logs/quick-add",
        {"id_user": 1, "slot_makan": "Sarapan", "nama_makanan": "Kopi Hitam", "kalori": -100},
    )
    st_zero, _ = api_request(
        "POST",
        "/api/food-logs/quick-add",
        {"id_user": 1, "slot_makan": "Sarapan", "nama_makanan": "Kopi Hitam", "kalori": 0},
    )
    assert st_neg == 422 and st_zero == 422
    assert len(ambil_food_logs(1, today_iso)) == count_awal


def test_tc_pbi18_005_bva_makronutrisi_negatif(driver):
    """
    TC-PBI18-005 (Boundary Value | Critical):
    Submit Quick Add dengan nilai Makronutrisi negatif (Protein '-1000', Karbo '-50', atau Lemak '-20')
    harus ditolak tanpa menyimpan data ke database.
    """
    print("\n[TC-PBI18-005] Menguji boundary value makronutrisi negatif (Protein -1000, Karbo -50, Lemak -20)...")
    today_iso = date.today().isoformat()
    count_awal = len(ambil_food_logs(1, today_iso))

    buka_tab_quick_add(driver)
    skenario_makro = [
        ("-1000", "", "", "protein"),
        ("", "-50", "", "karbohidrat"),
        ("", "", "-20", "lemak"),
    ]
    for prot, karbo, lemak, keyword in skenario_makro:
        set_react_input(driver, driver.find_element(*tid("input-quick-add-nama")), "Smoothie Sehat")
        set_react_input(driver, driver.find_element(*tid("input-quick-add-kalori")), "150")
        set_react_input(driver, driver.find_element(*tid("input-quick-add-protein")), prot)
        set_react_input(driver, driver.find_element(*tid("input-quick-add-karbo")), karbo)
        set_react_input(driver, driver.find_element(*tid("input-quick-add-lemak")), lemak)
        safe_click(driver, driver.find_element(*tid("btn-submit-quick-add")))

        err = wait(driver).until(EC.visibility_of_element_located(tid("error-quick-add"))).text
        assert keyword in err.lower(), f"Error '{err}' tidak menyebutkan '{keyword}'"
        jeda_visual(1.0)

    assert len(ambil_food_logs(1, today_iso)) == count_awal


def test_tc_pbi18_006_format_check_kalori_huruf_atau_simbol(driver):
    """
    TC-PBI18-006 (Format Check | Medium):
    Input nilai kalori menggunakan karakter huruf ('seratus lima puluh') atau simbol ('@#!')
    harus ditolak tanpa crash atau menyimpan data korup ke database.
    """
    print("\n[TC-PBI18-006] Menguji format check kalori berupa huruf & simbol...")
    today_iso = date.today().isoformat()
    count_awal = len(ambil_food_logs(1, today_iso))

    buka_tab_quick_add(driver)
    for teks_invalid in ("seratus lima puluh", "@#!"):
        set_react_input(driver, driver.find_element(*tid("input-quick-add-nama")), "Kopi Susu")
        set_react_input(driver, driver.find_element(*tid("input-quick-add-kalori")), teks_invalid)
        safe_click(driver, driver.find_element(*tid("btn-submit-quick-add")))

        err = wait(driver).until(EC.visibility_of_element_located(tid("error-quick-add"))).text
        assert "kalori" in err.lower(), f"Pesan error format tidak muncul untuk '{teks_invalid}': {err}"
        jeda_visual(1.0)

    assert len(ambil_food_logs(1, today_iso)) == count_awal
    assert not ambil_console_errors_severe(driver)


def test_tc_pbi18_007_self_healing_integritas_storage_dan_sinkron_evaluasi(driver):
    """
    TC-PBI18-007 (Self Healing / Integrity | High):
    1. Pembersihan otomatis data korup/nutrisi negatif di localStorage ('Protein -963 g' & tanggal lawas)
       saat refresh halaman Jurnal Makanan (sumber kebenaran selalu dari PostgreSQL).
    2. Regresi integritas PM: User ber-UUID mencatat Quick Add pada tanggal lampau (2026-12-05),
       tetap persisten saat refresh, dan langsung tersinkron ke /jurnal-evaluasi (bukan 0 & bebas Failed to fetch).
    """
    print("\n[TC-PBI18-007] Menguji self-healing localStorage negatif & sinkronisasi UUID user tanggal 2026-12-05 ke Evaluasi...")
    today_iso = date.today().isoformat()
    numeric_uid = compute_numeric_user_id(TEST_UUID_USER["id_user"])
    bersihkan_user_uji_postgres(numeric_uid)
    target_date = "2026-12-05"

    try:
        seed_user_session(driver, TEST_UUID_USER)
        driver.get(URL_JURNAL)
        wait(driver).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//h1[contains(normalize-space(), 'Makan dengan sadar')]")
            )
        )

        # Bagian 1: Suntikkan storage korup (nutrisi negatif & tanggal lawas) lalu refresh (F5)
        corrupted_slots = {
            "Makan siang": {
                "name": "Makan siang",
                "calories": "-963 kkal",
                "macros": "Protein -963 g  ·  Karbo -50 g  ·  Lemak -20 g",
                "items": [{"name": "Data Korup", "detail": "100 g", "calories": "-963"}],
            }
        }
        driver.execute_script(
            """
            localStorage.setItem(arguments[0], arguments[1]);
            localStorage.setItem('fitbite_journal_active_date', '2026-11-13');
            """,
            f"fitbite_journal_slots_{today_iso}",
            json.dumps(corrupted_slots),
        )
        driver.refresh()
        wait(driver).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//h1[contains(normalize-space(), 'Makan dengan sadar')]")
            )
        )
        time.sleep(0.5)
        jeda_visual(1.0)

        assert "-963" not in driver.page_source
        assert "Data Korup" not in driver.page_source
        assert (
            driver.execute_script("return localStorage.getItem('fitbite_journal_active_date')")
            == today_iso
        )

        # Bagian 2: Regresi PM — catat Quick Add di 2026-12-05 -> persisten -> hitung di /jurnal-evaluasi
        pilih_tanggal_jurnal(driver, target_date)
        buka_tab_quick_add(driver)
        set_react_input(driver, driver.find_element(*tid("input-quick-add-nama")), "Nasi Goreng Kampung")
        Select(driver.find_element(*tid("select-quick-add-meal-type"))).select_by_value("Makan siang")
        set_react_input(driver, driver.find_element(*tid("input-quick-add-kalori")), "420")
        safe_click(driver, driver.find_element(*tid("btn-submit-quick-add")))
        wait(driver).until(lambda d: ambil_todays_total(d) == 420)
        jeda_visual(1.2)

        driver.refresh()
        wait(driver).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//h1[contains(normalize-space(), 'Makan dengan sadar')]")
            )
        )
        pilih_tanggal_jurnal(driver, target_date)
        wait(driver).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//article[.//h3[text()='Makan siang']]//*[contains(., 'Nasi Goreng Kampung')]")
            )
        )
        jeda_visual(1.0)

        driver.get(URL_EVALUASI)
        wait(driver).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//h1[contains(normalize-space(), 'Lihat kembali')]")
            )
        )
        day_5_btn = wait(driver).until(
            EC.element_to_be_clickable(
                (By.XPATH, "//aside//button[normalize-space()='5' and contains(@aria-label, '2026')]")
            )
        )
        safe_click(driver, day_5_btn)
        wait(driver).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//*[contains(normalize-space(), 'Nasi Goreng Kampung')]")
            )
        )
        btn_hitung = wait(driver).until(
            EC.element_to_be_clickable(
                (By.XPATH, "//button[contains(normalize-space(), 'Hitung & simpan evaluasi')]")
            )
        )
        safe_click(driver, btn_hitung)
        wait(driver).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//*[contains(normalize-space(), 'Evaluasi Malam Tersimpan')]")
            )
        )
        assert "Failed to fetch" not in driver.page_source
        jeda_visual(1.8)

        st, eval_payload = api_request("GET", f"/api/evaluations/{numeric_uid}/{target_date}")
        assert st == 200
        assert eval_payload["data"]["detail"]["jumlah_log_makan"] == 1
        assert eval_payload["data"]["detail"]["aktual_energi"] == 420.0
    finally:
        bersihkan_user_uji_postgres(numeric_uid)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v", "-s"]))
