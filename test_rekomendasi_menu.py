"""
Pengujian Fungsional & E2E - Fitur Rekomendasi Menu Makanan Sesuai Sisa Kuota (FIT-137 / FIT-141 / FIT-142)
===========================================================================================================
Subtask  : FIT-141 / Re-Test FIT-137 — 10 skenario pengujian (TC-FIT141-001 s.d. TC-FIT141-010)
           mencakup UI tab & grid Rekomendasi Menu (FIT-138), API alokasiKaloriSlot & rekomendasiMenu
           (FIT-139), aksi 1-klik Pilih & Catat (FIT-140), serta regresi temuan PM (user ber-UUID,
           tanggal lampau, persistensi, dan sinkronisasi ke /jurnal-evaluasi & /dashboard-hari-ini).
Halaman  : http://localhost:5173/jurnal-makanan
Backend  : http://127.0.0.1:8000
Teknik   : Smoke, Positive E2E, Persistence, Asset/Image Integrity, Negative, Boundary (BVA),
           Responsive Layout Check, Regression & PM Cross-User/Date Integrity Audit.

Jalankan (buka jendela browser Chrome nyata per skenario + log live di terminal):
    .venv\\Scripts\\python.exe -m pytest test_rekomendasi_menu.py -v -s
Atau langsung:
    .venv\\Scripts\\python.exe test_rekomendasi_menu.py
Jalankan mode cepat tanpa jendela (headless):
    $env:HEADLESS="1"; .venv\\Scripts\\python.exe -m pytest test_rekomendasi_menu.py -v
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from typing import Any

import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

FRONTEND_URL = os.getenv("FITBITE_FRONTEND_URL", "http://localhost:5173").rstrip("/")
API_BASE = os.getenv("FITBITE_API_BASE", "http://127.0.0.1:8000").rstrip("/")
URL_LOGIN = f"{FRONTEND_URL}/login"
URL_JURNAL = f"{FRONTEND_URL}/jurnal-makanan"
URL_EVALUASI = f"{FRONTEND_URL}/jurnal-evaluasi"
TIMEOUT = int(os.getenv("FITBITE_WAIT", "15"))

IS_HEADLESS = os.getenv("HEADLESS") == "1" or os.getenv("FITBITE_HEADLESS") == "1"
VISUAL_DELAY = 0.0 if IS_HEADLESS else float(os.getenv("FITBITE_VISUAL_DELAY", "0.5"))

# Sesi pengguna uji standar (ProtectedRoute + onboarding guard)
TEST_USER = {
    "id_user": 1,
    "nama": "Penguji FitBite",
    "email": "penguji@fitbite.com",
    "role": "user",
    "status_akun": "active",
    "profile_complete": True,
}
# Sesi pengguna uji ber-UUID (untuk regresi temuan PM pada TC-FIT141-010)
TEST_UUID_USER = {
    "id_user": "f1370000-0000-4000-8000-000000000141",
    "nama": "Nadia Putri PM",
    "email": "nadia.fit141@fitbite.com",
    "role": "user",
    "status_akun": "active",
    "profile_complete": True,
}
TEST_TOKEN = "e2e-user-session-token-fit141"
TEST_AUDIT = {
    "session_id": "e2e-fit141-session",
    "login_at": "2026-12-13T08:00:00+00:00",
}

_NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


# ─── Helper DOM, Auth & HTTP ─────────────────────────────────────────────────

def tid(test_id: str):
    """Selektor stabil berbasis atribut data-testid."""
    return (By.CSS_SELECTOR, f"[data-testid='{test_id}']")


def wait(driver, timeout: int = TIMEOUT):
    return WebDriverWait(driver, timeout)


def jeda_visual(faktor: float = 1.0):
    """Memberi jeda natural saat jendela Chrome tampil agar proses uji mudah diamati."""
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
    jeda_visual(0.55)


def set_react_input(driver, element, value: str):
    driver.execute_script(
        "arguments[0].scrollIntoView({behavior: arguments[1], block: 'center'});",
        element,
        "instant" if IS_HEADLESS else "smooth",
    )
    time.sleep(0.08 if IS_HEADLESS else 0.35)
    driver.execute_script("arguments[0].focus();", element)
    element.send_keys(Keys.CONTROL + "a")
    element.send_keys(Keys.BACKSPACE)
    if value:
        element.send_keys(value)
    jeda_visual(0.4)


def parse_angka(teks: str) -> int:
    angka = re.sub(r"[^\d]", "", teks or "")
    return int(angka) if angka else 0


def api_request(
    method: str, path: str, body: dict[str, Any] | None = None
) -> tuple[int, dict[str, Any]]:
    """Panggil REST API backend lokal tanpa terganggu proxy sistem."""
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


def ambil_food_logs_hari_ini(
    id_user: int = 1, tanggal: str | None = None
) -> list[dict[str, Any]]:
    tgl = tanggal or date.today().isoformat()
    status, payload = api_request("GET", f"/api/food-logs/{id_user}?tanggal={tgl}")
    assert status == 200, f"Gagal memuat food_logs harian: HTTP {status} -> {payload}"
    rows = payload.get("data")
    return rows if isinstance(rows, list) else []


def hapus_food_log(id_food_log: int):
    api_request("DELETE", f"/api/food-logs/{id_food_log}")


def bersihkan_user_uji_postgres(numeric_user_id: int):
    """Menghapus data uji food_logs, daily_evaluations, dan notifications untuk user UUID uji."""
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


def ekstrak_kalori_kartu(kartu_element) -> int:
    """Mengekstrak nilai kalori (kkal) dari teks kartu rekomendasi."""
    match = re.search(r"(\d+)\s*kkal", kartu_element.text)
    assert match, f"Label kalori (kkal) tidak ditemukan pada kartu:\n{kartu_element.text}"
    return int(match.group(1))


def seed_user_session(driver, user_dict: dict[str, Any] | None = None):
    """Menyuntikkan sesi pengguna ke LocalStorage agar /jurnal-makanan terbuka langsung."""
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


def pilih_tanggal_jurnal(driver, tanggal_iso: str):
    """Memilih tanggal tertentu pada dropdown date picker di /jurnal-makanan."""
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


def ambil_console_errors_severe(driver) -> list[dict[str, Any]]:
    """Mengambil error level SEVERE dari console Chrome (mengabaikan favicon 404 jika ada)."""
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
        wait(d).until(EC.presence_of_element_located(tid("section-rekomendasi-menu")))
        time.sleep(0.6)
        jeda_visual(0.6)
        try:
            d.get_log("browser")
        except Exception:
            pass
        yield d
    finally:
        d.quit()
        os.environ.update(saved_proxy_env)


# ─── 10 Skenario Pengujian Re-Test Rekomendasi Menu (TC-FIT141-001 s.d. 010) ──

def test_tc_fit141_001_halaman_rekomendasi_tampil_tanpa_console_error(driver):
    """TC-FIT141-001 (Smoke/Positive): Halaman /jurnal-makanan & bagian rekomendasi menu tampil tanpa error JS."""
    print("\n[TC-FIT141-001] Memeriksa tampilan section Rekomendasi Menu & 0 console error...")
    section = wait(driver).until(EC.visibility_of_element_located(tid("section-rekomendasi-menu")))
    driver.execute_script(
        "arguments[0].scrollIntoView({behavior: arguments[1], block: 'center'});",
        section,
        "instant" if IS_HEADLESS else "smooth",
    )
    jeda_visual(0.8)
    assert "Rekomendasi Menu Sesuai Kuota" in section.text

    for slug in ("sarapan", "makan-siang", "makan-malam", "camilan"):
        btn = driver.find_element(*tid(f"rekomendasi-waktu-{slug}"))
        assert btn.is_displayed(), f"Tombol slot {slug} tidak tampil"

    kartu = driver.find_elements(*tid("kartu-saran-menu"))
    assert len(kartu) >= 3, f"Minimal 3 kartu rekomendasi harus tampil, aktual: {len(kartu)}"

    severe_errors = ambil_console_errors_severe(driver)
    assert not severe_errors, f"Ditemukan error console SEVERE saat memuat halaman: {severe_errors}"


def test_tc_fit141_002_tab_rekomendasi_menu_dan_4_pilihan_waktu_makan(driver):
    """TC-FIT141-002 (Positive - FIT-138): Tab Rekomendasi Menu dan perpindahan 4 waktu makan berfungsi akurat."""
    print("\n[TC-FIT141-002] Menguji tab Rekomendasi Menu & perpindahan 4 slot waktu makan...")
    tab_rekom = wait(driver).until(EC.element_to_be_clickable(tid("tab-rekomendasi-menu")))
    safe_click(driver, tab_rekom)

    panel = wait(driver).until(EC.visibility_of_element_located(tid("panel-rekomendasi-menu")))
    assert "Target makro slot tersisa:" in panel.text

    expected_slots = [
        ("pilihan-waktu-sarapan", "Sarapan", "Alokasi 25%"),
        ("pilihan-waktu-makan-siang", "Makan Siang", "Alokasi 35%"),
        ("pilihan-waktu-makan-malam", "Makan Malam", "Alokasi 25%"),
        ("pilihan-waktu-snack", "Snack", "Alokasi 15%"),
    ]

    for slot_testid, label, alokasi_txt in expected_slots:
        btn = wait(driver).until(EC.element_to_be_clickable(tid(slot_testid)))
        safe_click(driver, btn)
        wait(driver).until(
            lambda d, tid_val=slot_testid: d.find_element(*tid(tid_val)).get_attribute("aria-pressed")
            == "true"
        )

        panel_text = driver.find_element(*tid("panel-rekomendasi-menu")).text
        assert alokasi_txt in panel_text, f"Slot {label} harus menampilkan '{alokasi_txt}', aktual:\n{panel_text}"

        sisa_text = driver.find_element(*tid("sisa-kuota-slot-tab")).text
        assert "kkal" in sisa_text, f"Sisa kuota slot {label} harus memuat satuan kkal, aktual: {sisa_text}"

        kartu_tab = driver.find_elements(*tid("kartu-saran-menu-tab"))
        assert len(kartu_tab) >= 3, f"Tab Rekomendasi slot {label} harus memuat >= 3 kartu, aktual: {len(kartu_tab)}"
        jeda_visual(0.6)


def test_tc_fit141_003_navigasi_4_slot_dan_integritas_foto_menu(driver):
    """TC-FIT141-003 (Positive - UI & Asset): Semua foto kartu rekomendasi ter-load utuh & sesuai nama hidangan."""
    print("\n[TC-FIT141-003] Memverifikasi integritas & kesesuaian foto menu di seluruh 4 slot...")
    expected_keyword_paths = {
        "dada ayam panggang": "dada-ayam-panggang.jpg",
        "dada ayam rebus": "dada-ayam-rebus.jpg",
        "daging sapi": "daging-sapi-panggang.jpg",
        "ikan nila": "ikan-nila-bakar.jpg",
        "ikan salmon": "ikan-salmon-panggang.jpg",
        "telur ayam rebus": "telur-rebus.jpg",
        "telur dadar": "telur-dadar.jpg",
        "tahu putih": "tahu-kukus.jpg",
        "tempe bacem": "tempe-bacem.jpg",
        "tempe goreng": "tempe-goreng.jpg",
        "sayur bening bayam": "sayur-bayam.jpg",
        "sayur asem": "sayur-asem.jpg",
        "tumis kangkung": "tumis-kangkung.jpg",
        "brokoli": "brokoli-kukus.jpg",
        "capcay": "capcay-kuah.jpg",
        "oatmeal": "oatmeal.jpg",
        "roti gandum": "roti-gandum.jpg",
        "greek yogurt": "greek-yogurt.jpg",
        "edamame": "edamame.jpg",
        "almond": "almond.jpg",
        "alpukat": "alpukat.jpg",
        "apel": "apel.jpg",
        "jeruk": "jeruk.jpg",
        "pepaya": "pepaya.jpg",
        "pisang": "pisang.jpg",
    }

    for slug in ("sarapan", "makan-siang", "makan-malam", "camilan"):
        btn_slot = wait(driver).until(EC.element_to_be_clickable(tid(f"rekomendasi-waktu-{slug}")))
        safe_click(driver, btn_slot)
        time.sleep(0.35)

        kartu_list = driver.find_elements(*tid("kartu-saran-menu"))
        assert len(kartu_list) >= 3, f"Slot {slug} harus menampilkan >= 3 kartu menu"

        for kartu in kartu_list:
            judul = kartu.find_element(By.TAG_NAME, "h3").text.strip()
            img = kartu.find_element(By.TAG_NAME, "img")
            src = img.get_attribute("src") or ""

            wait(driver, 8).until(
                lambda d, el=img: d.execute_script(
                    "return arguments[0].complete && arguments[0].naturalWidth > 0;", el
                )
            )

            low = judul.lower()
            for keyword, expected_file in expected_keyword_paths.items():
                if keyword in low:
                    assert expected_file in src, (
                        f"Foto untuk '{judul}' tidak sesuai! Diharapkan '{expected_file}', aktual src='{src}'"
                    )
                    break

            teks_kartu = kartu.text
            assert "kkal" in teks_kartu
            assert "P " in teks_kartu and "K " in teks_kartu and "L " in teks_kartu
            btn_catat = kartu.find_element(*tid("btn-pilih-catat-rekomendasi"))
            assert btn_catat.is_displayed() and btn_catat.is_enabled()


def test_tc_fit141_004_pilih_catat_kartu_grid_simpan_db_dan_persisten(driver):
    """TC-FIT141-004 (Critical E2E - FIT-140): Klik 'Pilih & Catat ke Jurnal' menyimpan ke DB & bertahan saat refresh."""
    print("\n[TC-FIT141-004] Menguji 1-klik Pilih & Catat dari kartu grid + persistensi setelah refresh...")
    today_iso = date.today().isoformat()
    logs_sebelum = ambil_food_logs_hari_ini(1, today_iso)
    ids_sebelum = {row["id_food_log"] for row in logs_sebelum}
    created_ids: list[int] = []

    try:
        btn_siang = wait(driver).until(EC.element_to_be_clickable(tid("rekomendasi-waktu-makan-siang")))
        safe_click(driver, btn_siang)
        time.sleep(0.3)

        kalori_slot_awal = ambil_kalori_slot_jurnal(driver, "Makan siang")

        kartu_pertama = wait(driver).until(EC.presence_of_all_elements_located(tid("kartu-saran-menu")))[0]
        judul_menu = kartu_pertama.find_element(By.TAG_NAME, "h3").text.strip()
        kalori_menu = ekstrak_kalori_kartu(kartu_pertama)

        btn_catat = kartu_pertama.find_element(*tid("btn-pilih-catat-rekomendasi"))
        safe_click(driver, btn_catat)

        wait(driver).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//*[contains(normalize-space(), 'Berhasil Dicatat ke Jurnal')]")
            )
        )
        wait(driver).until(
            lambda d: ambil_kalori_slot_jurnal(d, "Makan siang") == kalori_slot_awal + kalori_menu
        )
        jeda_visual(1.0)

        logs_sesudah = ambil_food_logs_hari_ini(1, today_iso)
        baris_baru = [row for row in logs_sesudah if row["id_food_log"] not in ids_sebelum]
        assert len(baris_baru) == 1, f"Seharusnya ada 1 food_log baru, aktual: {baris_baru}"
        created_ids.append(baris_baru[0]["id_food_log"])

        assert baris_baru[0]["nama_makanan"] == judul_menu
        assert baris_baru[0]["slot_makan"] == "Makan siang"
        assert baris_baru[0]["metode_input"] == "rekomendasi"
        assert round(float(baris_baru[0]["kalori"])) == kalori_menu

        driver.refresh()
        wait(driver).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//h1[contains(normalize-space(), 'Makan dengan sadar')]")
            )
        )
        time.sleep(0.7)
        kalori_setelah_refresh = ambil_kalori_slot_jurnal(driver, "Makan siang")
        assert kalori_setelah_refresh >= kalori_menu, (
            f"Setelah refresh, kalori slot Makan siang ({kalori_setelah_refresh}) "
            f"seharusnya tetap memuat menu '{judul_menu}' ({kalori_menu} kkal)"
        )
        jeda_visual(0.8)

        severe_errors = ambil_console_errors_severe(driver)
        assert not severe_errors, f"Ada error console SEVERE selama alur Pilih & Catat: {severe_errors}"
    finally:
        for fid in created_ids:
            hapus_food_log(fid)


def test_tc_fit141_005_pilih_catat_dari_tab_rekomendasi_update_sisa_kuota(driver):
    """TC-FIT141-005 (Positive E2E - FIT-140): Pilih & Catat dari tab Rekomendasi Menu memperbarui sisa kuota slot."""
    print("\n[TC-FIT141-005] Menguji Pilih & Catat dari Tab Rekomendasi (slot Snack -> Camilan) & update sisa kuota...")
    today_iso = date.today().isoformat()
    ids_sebelum = {row["id_food_log"] for row in ambil_food_logs_hari_ini(1, today_iso)}
    created_ids: list[int] = []

    try:
        safe_click(driver, wait(driver).until(EC.element_to_be_clickable(tid("tab-rekomendasi-menu"))))
        safe_click(driver, wait(driver).until(EC.element_to_be_clickable(tid("pilihan-waktu-snack"))))
        time.sleep(0.3)

        sisa_awal = parse_angka(driver.find_element(*tid("sisa-kuota-slot-tab")).text)
        kartu_tab = wait(driver).until(EC.presence_of_all_elements_located(tid("kartu-saran-menu-tab")))[0]
        judul_menu = kartu_tab.find_element(By.TAG_NAME, "h4").text.strip()
        kalori_menu = ekstrak_kalori_kartu(kartu_tab)

        btn_catat_tab = kartu_tab.find_element(*tid("btn-pilih-catat-rekomendasi-tab"))
        safe_click(driver, btn_catat_tab)

        wait(driver).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//*[contains(normalize-space(), 'berhasil disimpan ke food_log')]")
            )
        )

        expected_sisa = max(0, sisa_awal - kalori_menu)
        wait(driver).until(
            lambda d: parse_angka(d.find_element(*tid("sisa-kuota-slot-tab")).text) == expected_sisa
        )
        jeda_visual(1.0)

        logs_sesudah = ambil_food_logs_hari_ini(1, today_iso)
        baris_baru = [row for row in logs_sesudah if row["id_food_log"] not in ids_sebelum]
        assert len(baris_baru) == 1
        created_ids.append(baris_baru[0]["id_food_log"])

        assert baris_baru[0]["nama_makanan"] == judul_menu
        assert baris_baru[0]["slot_makan"] == "Camilan"
        assert baris_baru[0]["metode_input"] == "rekomendasi"
    finally:
        for fid in created_ids:
            hapus_food_log(fid)


def test_tc_fit141_006_api_live_alokasi_kalori_slot_dan_rekomendasi_menu():
    """TC-FIT141-006 (Positive API - FIT-139): Endpoint live alokasiKaloriSlot & rekomendasiMenu akurat."""
    print("\n[TC-FIT141-006] Menguji endpoint live alokasiKaloriSlot() dan rekomendasiMenu()...")
    status_alloc, body_alloc = api_request(
        "GET", "/api/menu-recommendations/slot-allocations?tdee_dinamis=2000"
    )
    assert status_alloc == 200, f"Gagal GET slot-allocations: {status_alloc} {body_alloc}"
    slots = {
        s["slot_makan"]: s["kuota_kalori_kkal"]
        for s in body_alloc["data"]["alokasi_slot"]
    }
    assert slots == {
        "Sarapan": 500.0,
        "Makan siang": 700.0,
        "Makan malam": 500.0,
        "Camilan": 300.0,
    }

    query = urllib.parse.urlencode(
        {
            "slot_makan": "Makan siang",
            "tdee_dinamis": 2000,
            "kalori_terpakai_slot": 200,
            "limit": 4,
        }
    )
    status_rec, body_rec = api_request("GET", f"/api/menu-recommendations?{query}")
    assert status_rec == 200, f"Gagal GET menu-recommendations: {status_rec} {body_rec}"

    data = body_rec["data"]
    assert data["slot_aktif"]["sisa_kuota_kalori_kkal"] == 500.0
    assert len(data["rekomendasi_menu"]) >= 3
    for item in data["rekomendasi_menu"]:
        assert item["id_catalog"]
        assert item["nama_makanan"]
        assert item["kalori"] >= 0
        assert item["protein_g"] >= 0
        assert item["karbohidrat_g"] >= 0
        assert item["lemak_g"] >= 0


def test_tc_fit141_007_validasi_negatif_dan_bva_api_rekomendasi():
    """TC-FIT141-007 (Negative & BVA): Input tidak valid ditolak dengan kode 422/404 tanpa crash 500."""
    print("\n[TC-FIT141-007] Menguji validasi negatif & BVA pada endpoint API rekomendasi menu...")
    st1, _ = api_request("GET", "/api/menu-recommendations?slot_makan=Tengah+Malam")
    assert st1 == 422

    st2, _ = api_request("GET", "/api/menu-recommendations?tdee_dinamis=0")
    assert st2 == 422

    st3, _ = api_request(
        "POST",
        "/api/menu-recommendations/log",
        {"id_user": 1, "slot_makan": "Tengah Malam", "nama_makanan": "Ikan Nila Bakar", "kalori": 128},
    )
    assert st3 == 422

    st4, _ = api_request(
        "POST",
        "/api/menu-recommendations/log",
        {
            "id_user": 1,
            "slot_makan": "Makan siang",
            "id_catalog": "00000000-0000-0000-0000-000000000000",
        },
    )
    assert st4 == 404

    st5, _ = api_request(
        "POST",
        "/api/menu-recommendations/log",
        {"id_user": 1, "slot_makan": "Sarapan"},
    )
    assert st5 == 422


def test_tc_fit141_008_layout_compact_dan_tidak_overflow_multi_viewport(driver):
    """TC-FIT141-008 (UI/Responsive): Tombol Pilih & Catat dan tab Rekomendasi tidak overflow di 1366px & 1024px."""
    print("\n[TC-FIT141-008] Menguji responsivitas & kekompakan tombol/tab pada viewport 1366x900 & 1024x768...")
    for width, height in ((1366, 900), (1024, 768)):
        driver.set_window_size(width, height)
        time.sleep(0.35)
        jeda_visual(0.6)

        tab_btn = driver.find_element(*tid("tab-rekomendasi-menu"))
        tab_overflow = driver.execute_script(
            "return arguments[0].scrollWidth > arguments[0].clientWidth + 2;", tab_btn
        )
        assert not tab_overflow, f"Tab 'Rekomendasi Menu' teksnya terpotong di viewport {width}x{height}"

        kartu_list = driver.find_elements(*tid("kartu-saran-menu"))
        assert len(kartu_list) >= 3
        for kartu in kartu_list:
            btn = kartu.find_element(*tid("btn-pilih-catat-rekomendasi"))
            metrics = driver.execute_script(
                """
                const cardRect = arguments[0].getBoundingClientRect();
                const btnRect = arguments[1].getBoundingClientRect();
                return {
                    btnExceedsCard: btnRect.right > cardRect.right + 1.5,
                    textClipped: arguments[1].scrollWidth > arguments[1].clientWidth + 2,
                    height: btnRect.height
                };
                """,
                kartu,
                btn,
            )
            assert not metrics["btnExceedsCard"], (
                f"Tombol keluar batas kartu pada viewport {width}x{height}: {metrics}"
            )
            assert not metrics["textClipped"], (
                f"Teks tombol terpotong pada viewport {width}x{height}: {metrics}"
            )
            assert metrics["height"] <= 44, (
                f"Tombol terlalu besar/tidak compact ({metrics['height']}px) di {width}x{height}"
            )


def test_tc_fit141_009_kompatibilitas_perpindahan_tab_jurnal_makanan(driver):
    """TC-FIT141-009 (Regression): Berpindah antar tab (Rekomendasi -> Katalog -> Quick Add -> Barcode -> Rekomendasi) bebas error."""
    print("\n[TC-FIT141-009] Menguji perpindahan antar tab Jurnal Makanan tanpa console error...")
    for tab_id in (
        "tab-rekomendasi-menu",
        "tab-katalog",
        "tab-quick-add",
        "tab-barcode",
        "tab-rekomendasi-menu",
    ):
        btn = wait(driver).until(EC.element_to_be_clickable(tid(tab_id)))
        safe_click(driver, btn)
        time.sleep(0.2)
        assert driver.find_element(*tid(tab_id)).get_attribute("aria-pressed") == "true"

    panel = wait(driver).until(EC.visibility_of_element_located(tid("panel-rekomendasi-menu")))
    assert panel.is_displayed()
    assert len(driver.find_elements(*tid("kartu-saran-menu-tab"))) >= 3

    severe_errors = ambil_console_errors_severe(driver)
    assert not severe_errors, f"Ditemukan error console saat berpindah tab: {severe_errors}"


def test_tc_fit141_010_regresi_pm_uuid_user_tanggal_lampau_sinkron_evaluasi(driver):
    """
    TC-FIT141-010 (Regression / Integrity — Temuan PM):
    User ber-UUID mencatat menu dari Rekomendasi Menu pada tanggal lampau (2026-12-05) slot Makan siang,
    memastikan catatan tidak hilang setelah refresh / pindah halaman, dan terhitung akurat di /jurnal-evaluasi
    (bukan 0 kkal & bebas 'Failed to fetch').
    """
    print("\n[TC-FIT141-010] Menguji regresi PM: UUID user + tanggal 2026-12-05 -> Rekomendasi Menu -> Evaluasi...")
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
        time.sleep(0.5)

        pilih_tanggal_jurnal(driver, target_date)

        # Buka tab Rekomendasi Menu pada slot Makan siang lalu klik Pilih & Catat ke Jurnal
        safe_click(driver, wait(driver).until(EC.element_to_be_clickable(tid("tab-rekomendasi-menu"))))
        safe_click(driver, wait(driver).until(EC.element_to_be_clickable(tid("pilihan-waktu-makan-siang"))))
        time.sleep(0.3)

        kartu_tab = wait(driver).until(EC.presence_of_all_elements_located(tid("kartu-saran-menu-tab")))[0]
        judul_menu = kartu_tab.find_element(By.TAG_NAME, "h4").text.strip()
        kalori_menu = ekstrak_kalori_kartu(kartu_tab)

        btn_catat_tab = kartu_tab.find_element(*tid("btn-pilih-catat-rekomendasi-tab"))
        safe_click(driver, btn_catat_tab)

        wait(driver).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//*[contains(normalize-space(), 'Berhasil Dicatat ke Jurnal')]")
            )
        )
        wait(driver).until(
            lambda d: ambil_kalori_slot_jurnal(d, "Makan siang") == kalori_menu
        )
        jeda_visual(1.0)

        # Refresh halaman & pilih ulang 2026-12-05 — data tidak boleh hilang
        driver.refresh()
        wait(driver).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//h1[contains(normalize-space(), 'Makan dengan sadar')]")
            )
        )
        pilih_tanggal_jurnal(driver, target_date)
        wait(driver).until(
            lambda d: ambil_kalori_slot_jurnal(d, "Makan siang") == kalori_menu
        )
        jeda_visual(0.8)

        # Pindah ke /jurnal-evaluasi, pilih tanggal 5 Desember 2026, klik Hitung & simpan evaluasi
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
                (By.XPATH, f"//*[contains(normalize-space(), \"{judul_menu}\")]")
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
        jeda_visual(1.5)

        st_ev, eval_payload = api_request("GET", f"/api/evaluations/{numeric_uid}/{target_date}")
        assert st_ev == 200
        assert eval_payload["data"]["detail"]["jumlah_log_makan"] == 1
        assert round(float(eval_payload["data"]["detail"]["aktual_energi"])) == kalori_menu

        st_dash, dash_payload = api_request(
            "GET", f"/api/dashboard/today?id_user={numeric_uid}&tanggal={target_date}"
        )
        assert st_dash == 200
        assert round(float(dash_payload["energi"]["kalori_masuk"])) == kalori_menu
    finally:
        bersihkan_user_uji_postgres(numeric_uid)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v", "-s"]))
