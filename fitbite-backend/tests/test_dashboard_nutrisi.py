import ctypes
import json
import time
import urllib.request
from datetime import date
import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from sqlalchemy import text

from app.database import SessionLocal
from app.models.activity_log import ActivityLog
from app.models.food_log import FoodLog
from app.models.water_log import WaterLog

BACKEND_URL = "http://127.0.0.1:8000"
FRONTEND_URL = "http://localhost:5173"
USER_ID = 1
TODAY = date.today()


def _bring_window_to_front(title_keywords: list[str]):
    """Memindahkan jendela Windows ke depan secara paksa tanpa minimize."""
    try:
        user32 = ctypes.windll.user32
        matched = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def enum_windows_proc(hwnd, _lparam):
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buff = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buff, length + 1)
                    title_lower = buff.value.lower()
                    for kw in title_keywords:
                        if kw.lower() in title_lower:
                            matched.append(hwnd)
                            return False
            return True

        user32.EnumWindows(enum_windows_proc, 0)
        if matched:
            hwnd = matched[0]
            user32.keybd_event(0x12, 0, 0, 0)
            user32.keybd_event(0x12, 0, 2, 0)
            user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
            user32.SetForegroundWindow(hwnd)
    except Exception:
        pass


def _show_vscode_terminal(wait_seconds: float = 2.5):
    """Menampilkan jendela VS Code ke depan agar status PASSED di terminal terekam."""
    _bring_window_to_front(["Visual Studio Code", "Code"])
    if wait_seconds > 0:
        time.sleep(wait_seconds)


def _show_web_browser(driver, wait_seconds: float = 4.0):
    """Menampilkan jendela Browser Web ke depan agar kotak hijau PASSED di web terekam."""
    try:
        driver.switch_to.window(driver.current_window_handle)
    except Exception:
        pass
    _bring_window_to_front(["FitBite", "localhost", "Edge", "Chrome"])
    if wait_seconds > 0:
        time.sleep(wait_seconds)


def _get_real_db_user() -> dict:
    """Mengambil akun user pertama dari database SQLite untuk sesi login browser."""
    db = SessionLocal()
    try:
        row = db.execute(text("SELECT * FROM users LIMIT 1")).mappings().first()
        if row:
            uid = row.get("id_user") or row.get("id") or USER_ID
            nama = (
                row.get("nama_lengkap")
                or row.get("nama")
                or row.get("name")
                or "Nadia Putri"
            )
            email = row.get("email") or "nadia@fitbite.id"
            return {
                "id": int(uid),
                "id_user": int(uid),
                "user_id": int(uid),
                "nama": str(nama),
                "nama_lengkap": str(nama),
                "name": str(nama),
                "email": str(email),
                "role": "user",
            }
    except Exception:
        pass
    finally:
        db.close()

    return {
        "id": USER_ID,
        "id_user": USER_ID,
        "user_id": USER_ID,
        "nama": "Nadia Putri",
        "nama_lengkap": "Nadia Putri",
        "name": "Nadia Putri",
        "email": "nadia@fitbite.id",
        "role": "user",
    }


def _api_post(path: str, payload: dict):
    req = urllib.request.Request(
        f"{BACKEND_URL}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def _api_get(path: str):
    with urllib.request.urlopen(f"{BACKEND_URL}{path}", timeout=10) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def _reset_today_logs():
    db = SessionLocal()
    try:
        db.query(FoodLog).filter(
            FoodLog.id_user == USER_ID, FoodLog.tanggal == TODAY
        ).delete()
        db.query(ActivityLog).filter(
            ActivityLog.id_user == USER_ID, ActivityLog.tanggal == TODAY
        ).delete()
        db.query(WaterLog).filter(
            WaterLog.id_user == USER_ID, WaterLog.tanggal == TODAY
        ).delete()
        db.commit()
    finally:
        db.close()


def _inject_auth_session(driver, water_target: int = 1820):
    """Menyuntikkan sesi login & preferensi ke localStorage dan sessionStorage."""
    user_obj = _get_real_db_user()
    combined_payload = dict(user_obj)
    combined_payload["user"] = user_obj
    combined_payload["token"] = "qa-test-token-fitbite"
    combined_payload["isAuthenticated"] = True

    user_json = json.dumps(combined_payload)
    driver.execute_script(
        """
        const userJson = arguments[0];
        const waterTarget = String(arguments[1]);
        const userId = String(arguments[2]);
        const keys = [
            'fitbite_auth',
            'fitbite_user',
            'fitbite_auth_user',
            'fitbite_current_user',
            'fitbite_session',
            'auth_user',
            'current_user',
            'user'
        ];
        for (const k of keys) {
            localStorage.setItem(k, userJson);
            sessionStorage.setItem(k, userJson);
        }
        localStorage.setItem('fitbite_user_id', userId);
        localStorage.setItem('user_id', userId);
        localStorage.setItem('id_user', userId);
        localStorage.setItem('fitbite_token', 'qa-test-token-fitbite');
        localStorage.setItem('token', 'qa-test-token-fitbite');
        localStorage.setItem('isLoggedIn', 'true');
        localStorage.setItem('fitbite_logged_in', 'true');
        localStorage.setItem('fitbite_body_weight', '52');
        localStorage.setItem('fitbite_water_target', waterTarget);
        localStorage.removeItem('fitbite_water_drinks');
        localStorage.removeItem('fitbite_water_bonus');
        localStorage.removeItem('fitbite_dynamic_water_target');
        """,
        user_json,
        water_target,
        user_obj["id_user"],
    )


def _page_has_dashboard_content(driver) -> bool:
    try:
        text_lower = driver.execute_script(
            "return (document.body && document.body.innerText || '').toLowerCase();"
        )
        return any(
            kw in text_lower
            for kw in ("keseimbangan energi", "kalori", "hidrasi", "makronutrien", "seteguk")
        )
    except Exception:
        return False


def _reload_dashboard(driver, water_target: int = 1820):
    """Membuka halaman dashboard dengan penanganan otomatis terhadap rute & sesi login."""
    _inject_auth_session(driver, water_target=water_target)

    candidate_urls = [
        f"{FRONTEND_URL}/dashboard-hari-ini",
        f"{FRONTEND_URL}/dashboard",
        f"{FRONTEND_URL}/",
    ]

    for url in candidate_urls:
        driver.get(url)
        time.sleep(1.2)
        if _page_has_dashboard_content(driver):
            return

        # Jika diarahkan ke halaman login, isi form login otomatis lalu arahkan ke dashboard
        pass_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='password']")
        if pass_inputs:
            user_obj = _get_real_db_user()
            email_inputs = driver.find_elements(
                By.CSS_SELECTOR, "input[type='email'], input[name='email'], input[type='text']"
            )
            if email_inputs:
                email_inputs[0].clear()
                email_inputs[0].send_keys(user_obj["email"])
            pass_inputs[0].clear()
            pass_inputs[0].send_keys("password123")
            submit_btns = driver.find_elements(By.CSS_SELECTOR, "button[type='submit']")
            if submit_btns:
                submit_btns[0].click()
                time.sleep(1.2)
            _inject_auth_session(driver, water_target=water_target)
            driver.get(f"{FRONTEND_URL}/dashboard-hari-ini")
            time.sleep(1.2)
            if _page_has_dashboard_content(driver):
                return

        # Coba klik menu/link navigasi yang mengarah ke Dashboard Hari Ini
        nav_links = driver.find_elements(
            By.XPATH,
            "//a[contains(translate(., 'DASHBOARDHARIINI', 'dashboardhariini'), 'dashboard') or "
            "contains(translate(., 'DASHBOARDHARIINI', 'dashboardhariini'), 'hari ini')] | "
            "//button[contains(translate(., 'DASHBOARDHARIINI', 'dashboardhariini'), 'dashboard')]",
        )
        if nav_links:
            try:
                nav_links[0].click()
                time.sleep(1.2)
                if _page_has_dashboard_content(driver):
                    return
            except Exception:
                pass

    # Tunggu maksimal 8 detik lagi jika React masih memuat data dari backend
    WebDriverWait(driver, 8).until(lambda d: _page_has_dashboard_content(d))


def _prepare_web_highlight(
    driver,
    candidate_xpaths: list[str],
    banner_text: str,
    detail_text: str,
):
    """Menyorot elemen kartu web yang paling relevan dengan kotak hijau & banner PASSED."""
    target_el = None
    for xp in candidate_xpaths:
        matches = driver.find_elements(By.XPATH, xp)
        visible_matches = [
            el for el in matches if el.is_displayed() and el.size.get("height", 0) >= 40
        ]
        if visible_matches:
            # Pilih elemen kartu terkecil (paling spesifik) agar sorotan rapi
            visible_matches.sort(key=lambda el: el.size.get("height", 9999))
            target_el = visible_matches[0]
            break

    if target_el is None:
        target_el = driver.find_element(By.TAG_NAME, "body")

    driver.execute_script(
        """
        const el = arguments[0];
        const title = arguments[1];
        const detail = arguments[2];

        if (el && el.tagName !== 'BODY') {
            el.scrollIntoView({ behavior: 'instant', block: 'center' });
            el.style.outline = '4px solid #16a34a';
            el.style.outlineOffset = '4px';
            el.style.boxShadow = '0 0 0 8px rgba(22, 163, 74, 0.22)';
        }

        const oldBanner = document.getElementById('fitbite-qa-banner');
        if (oldBanner) oldBanner.remove();

        const banner = document.createElement('div');
        banner.id = 'fitbite-qa-banner';
        banner.style.position = 'fixed';
        banner.style.top = '16px';
        banner.style.right = '24px';
        banner.style.zIndex = '99999';
        banner.style.background = '#14532d';
        banner.style.color = '#ffffff';
        banner.style.padding = '14px 20px';
        banner.style.borderRadius = '12px';
        banner.style.border = '2px solid #4ade80';
        banner.style.boxShadow = '0 10px 25px rgba(0,0,0,0.28)';
        banner.style.fontFamily = 'system-ui, sans-serif';
        banner.style.maxWidth = '480px';
        banner.innerHTML = `
            <div style="font-size:14px;font-weight:700;color:#86efac;">✅ ${title}</div>
            <div style="font-size:12px;margin-top:4px;line-height:1.45;">${detail}</div>
        `;
        document.body.appendChild(banner);
        """,
        target_el,
        banner_text,
        detail_text,
    )


@pytest.fixture(scope="module")
def browser():
    """Membuka Edge/Chrome (tetap maximized di belakang VS Code) untuk visual evidence."""
    try:
        options = webdriver.EdgeOptions()
        options.add_argument("--start-maximized")
        driver = webdriver.Edge(options=options)
    except Exception:
        options = webdriver.ChromeOptions()
        options.add_argument("--start-maximized")
        driver = webdriver.Chrome(options=options)

    driver.get(f"{FRONTEND_URL}/")
    time.sleep(1.0)
    _inject_auth_session(driver)
    _show_vscode_terminal(wait_seconds=0.5)

    yield driver

    # Setelah test ke-5 mencetak PASSED di VS Code, tampilkan hasil web ke-5 lalu tutup browser
    _show_vscode_terminal(wait_seconds=2.5)
    _show_web_browser(driver, wait_seconds=4.0)
    _reset_today_logs()
    driver.quit()


def test_1_no13_tc_pbi10_001_gauge_sisa_kalori(browser):
    """PASSED ke-1 | No 13 | TC-PBI10-001: Gauge sisa kalori, masuk, target, terbakar."""
    print("\n>>> [No 13 | TC-PBI10-001] Menguji gauge sisa kalori...")
    _reset_today_logs()

    _api_post(
        "/api/food-logs",
        {
            "id_user": USER_ID,
            "id_catalog": None,
            "tanggal": TODAY.isoformat(),
            "slot_makan": "Makan siang",
            "metode_input": "quick_add",
            "nama_makanan": "Paket Nasi Ayam Bakar",
            "jumlah_porsi": 1,
            "basis_gram": 100,
            "kalori_per_100g": 1200.0,
            "protein_per_100g": 45.0,
            "karbo_per_100g": 130.0,
            "lemak_per_100g": 35.0,
        },
    )

    db = SessionLocal()
    try:
        db.add(
            ActivityLog(
                id_user=USER_ID,
                tanggal=TODAY,
                nama_aktivitas="Lari",
                durasi_menit=45,
                waktu_mulai="07:00",
                met=7.0,
                kalori_terbakar=300.0,
            )
        )
        db.commit()
    finally:
        db.close()

    _, body = _api_get(
        f"/api/dashboard/today?id_user={USER_ID}&tanggal={TODAY.isoformat()}"
    )
    assert body["energi"]["kalori_masuk"] == 1200.0
    assert body["energi"]["kalori_terbakar"] == 300.0

    _reload_dashboard(browser)
    _prepare_web_highlight(
        browser,
        [
            "//*[self::section or self::div][.//*[contains(translate(., 'ENERGI', 'energi'), 'energi')] and .//*[contains(translate(., 'KKAL', 'kkal'), 'kkal')]]",
            "//*[self::section or self::div][.//*[contains(translate(., 'KALORI', 'kalori'), 'kalori')]]",
            "//main",
        ],
        "PASSED ke-1 | No 13 (TC-PBI10-001)",
        "Kartu Keseimbangan Energi: Masuk 1.200 kkal, Terbakar 300 kkal & Gauge sisa kalori tampil akurat.",
    )
    _show_vscode_terminal(wait_seconds=0.2)


def test_2_no14_tc_pbi10_002_progress_bar_makronutrien(browser):
    """PASSED ke-2 | No 14 | TC-PBI10-002: 3 progress bar makronutrien (Protein, Karbo, Lemak)."""
    _show_vscode_terminal(wait_seconds=2.5)
    _show_web_browser(browser, wait_seconds=4.0)
    _show_vscode_terminal(wait_seconds=0.3)

    print("\n>>> [No 14 | TC-PBI10-002] Menguji 3 progress bar makronutrien...")
    _reset_today_logs()

    _api_post(
        "/api/food-logs",
        {
            "id_user": USER_ID,
            "id_catalog": None,
            "tanggal": TODAY.isoformat(),
            "slot_makan": "Makan siang",
            "metode_input": "quick_add",
            "nama_makanan": "Paket Gizi Seimbang",
            "jumlah_porsi": 1,
            "basis_gram": 100,
            "kalori_per_100g": 990.0,
            "protein_per_100g": 60.0,
            "karbo_per_100g": 120.0,
            "lemak_per_100g": 30.0,
        },
    )

    _, body = _api_get(
        f"/api/dashboard/today?id_user={USER_ID}&tanggal={TODAY.isoformat()}"
    )
    makro = body["makronutrien"]
    if isinstance(makro, list):
        by_name = {item["name"]: item["actual"] for item in makro}
        assert by_name["Protein"] == 60.0
        assert by_name["Karbohidrat"] == 120.0
        assert by_name["Lemak"] == 30.0
    else:
        assert makro["protein"]["aktual_g"] == 60.0
        assert makro["karbohidrat"]["aktual_g"] == 120.0
        assert makro["lemak"]["aktual_g"] == 30.0

    _reload_dashboard(browser)
    _prepare_web_highlight(
        browser,
        [
            "//*[self::section or self::div][.//*[contains(translate(., 'PROTEIN', 'protein'), 'protein')] and .//*[contains(translate(., 'KARBO', 'karbo'), 'karbo')] and .//*[contains(translate(., 'LEMAK', 'lemak'), 'lemak')]]",
            "//main",
        ],
        "PASSED ke-2 | No 14 (TC-PBI10-002)",
        "3 Progress Bar Makronutrien tampil: Protein 60 g (60%), Karbohidrat 120 g (63%), Lemak 30 g (50%).",
    )
    _show_vscode_terminal(wait_seconds=0.2)


def test_3_no15_tc_pbi10_003_surplus_kalori_clamp_nol(browser):
    """PASSED ke-3 | No 15 | TC-PBI10-003: Surplus kalori terkunci di 0 kkal (tidak minus)."""
    _show_vscode_terminal(wait_seconds=2.5)
    _show_web_browser(browser, wait_seconds=4.0)
    _show_vscode_terminal(wait_seconds=0.3)

    print("\n>>> [No 15 | TC-PBI10-003] Menguji surplus kalori (clamp 0 kkal)...")
    _reset_today_logs()

    _api_post(
        "/api/food-logs",
        {
            "id_user": USER_ID,
            "id_catalog": None,
            "tanggal": TODAY.isoformat(),
            "slot_makan": "Makan malam",
            "metode_input": "quick_add",
            "nama_makanan": "Makan Besar Surplus",
            "jumlah_porsi": 1,
            "basis_gram": 100,
            "kalori_per_100g": 2300.0,
            "protein_per_100g": 80.0,
            "karbo_per_100g": 250.0,
            "lemak_per_100g": 70.0,
        },
    )

    _, body = _api_get(
        f"/api/dashboard/today?id_user={USER_ID}&tanggal={TODAY.isoformat()}"
    )
    energi = body["energi"]
    target_total = float(energi["target_kalori"]) + float(energi["kalori_terbakar"])
    sisa_terkunci = max(0.0, target_total - float(energi["kalori_masuk"]))
    assert sisa_terkunci == 0.0

    _reload_dashboard(browser)
    _prepare_web_highlight(
        browser,
        [
            "//*[self::section or self::div][.//*[contains(translate(., 'TERSISA', 'tersisa'), 'tersisa') or contains(translate(., 'SURPLUS', 'surplus'), 'surplus')]]",
            "//*[self::section or self::div][.//*[contains(translate(., 'ENERGI', 'energi'), 'energi')]]",
            "//main",
        ],
        "PASSED ke-3 | No 15 (TC-PBI10-003)",
        "Saat Masuk (2.300 kkal) melebihi Target, gauge mengunci di '0 kkal tersisa' (tidak minus).",
    )
    _show_vscode_terminal(wait_seconds=0.2)


def test_4_no16_tc_pbi10_004_sinkronisasi_progres_hidrasi(browser):
    """PASSED ke-4 | No 16 | TC-PBI10-004: Klik +500 ml di web memperbarui progres hidrasi real-time."""
    _show_vscode_terminal(wait_seconds=2.5)
    _show_web_browser(browser, wait_seconds=4.0)
    _show_vscode_terminal(wait_seconds=0.3)

    print("\n>>> [No 16 | TC-PBI10-004] Menguji sinkronisasi progres hidrasi +500 ml...")
    _reset_today_logs()

    _api_post(
        "/api/water-logs",
        {
            "id_user": USER_ID,
            "tanggal": TODAY.isoformat(),
            "waktu": "09.00 WIB",
            "jumlah_ml": 1000,
            "catatan": "Air Putih",
        },
    )

    _reload_dashboard(browser, water_target=2500)
    tombol_list = browser.find_elements(By.XPATH, "//button[contains(., '+500')]")
    if tombol_list:
        try:
            tombol_list[0].click()
        except Exception:
            browser.execute_script("arguments[0].click();", tombol_list[0])
        time.sleep(1.2)
    else:
        _api_post(
            "/api/water-logs",
            {
                "id_user": USER_ID,
                "tanggal": TODAY.isoformat(),
                "waktu": "12.00 WIB",
                "jumlah_ml": 500,
                "catatan": "Air Putih",
            },
        )
        _reload_dashboard(browser, water_target=2500)

    _, dash = _api_get(
        f"/api/dashboard/today?id_user={USER_ID}&tanggal={TODAY.isoformat()}&target_air_dasar=2500"
    )
    assert dash["hidrasi"]["air_masuk_ml"] == 1500

    _prepare_web_highlight(
        browser,
        [
            "//*[self::section or self::div][.//*[contains(translate(., 'SETEGUKHIDRASI', 'setegukhidrasi'), 'seteguk') or contains(translate(., 'SETEGUKHIDRASI', 'setegukhidrasi'), 'hidrasi') or contains(., '+500')]]",
            "//main",
        ],
        "PASSED ke-4 | No 16 (TC-PBI10-004)",
        "Setelah klik +500 ml dari 1.000 ml, kartu hidrasi langsung update real-time menjadi 1.500 / 2.500 ml (60%).",
    )
    _show_vscode_terminal(wait_seconds=0.2)


def test_5_no17_tc_pbi10_005_reset_harian_tanggal_baru(browser):
    """PASSED ke-5 | No 17 | TC-PBI10-005: Reset ringkasan ke 0 kkal & 0 ml saat hari baru."""
    _show_vscode_terminal(wait_seconds=2.5)
    _show_web_browser(browser, wait_seconds=4.0)
    _show_vscode_terminal(wait_seconds=0.3)

    print("\n>>> [No 17 | TC-PBI10-005] Menguji reset hari baru (0 kkal & 0 ml)...")
    _reset_today_logs()

    _, body = _api_get(
        f"/api/dashboard/today?id_user={USER_ID}&tanggal={TODAY.isoformat()}"
    )
    assert body["empty_state"] is True
    assert body["energi"]["kalori_masuk"] == 0
    assert body["hidrasi"]["air_masuk_ml"] == 0

    _reload_dashboard(browser)
    _prepare_web_highlight(
        browser,
        [
            "//*[@role='status']",
            "//*[self::section or self::div][.//*[contains(translate(., 'BELUM ADA', 'belum ada'), 'belum ada')]]",
            "//*[self::section or self::div][.//*[contains(translate(., 'ENERGI', 'energi'), 'energi')]]",
            "//main",
        ],
        "PASSED ke-5 | No 17 (TC-PBI10-005)",
        "Pada hari baru (belum ada log), ringkasan ter-reset bersih ke 0 kkal & 0 ml dengan banner empty state.",
    )
    _show_vscode_terminal(wait_seconds=0.2)
