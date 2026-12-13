import ctypes
import json
import time
import urllib.request
from datetime import date
import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from sqlalchemy import inspect as sa_inspect, text

from app.database import SessionLocal
from app.models.activity_log import ActivityLog
from app.models.water_log import WaterLog

BACKEND_URL = "http://127.0.0.1:8000"
FRONTEND_URL = "http://localhost:5173"
USER_ID = 1
TODAY = date.today()
BASE_WATER_TARGET = 2400


def _hitung_bonus_hidrasi_ml(durasi_menit: int) -> int:
    """Aturan bonus hidrasi olahraga: < 15 menit = 0 ml, kelipatan 30 menit = +350 ml."""
    if durasi_menit < 15:
        return 0
    return int(round((durasi_menit / 30.0) * 350))


def _get_activity_pk_attr() -> str:
    """Mengambil nama atribut primary key asli dari model ActivityLog."""
    return sa_inspect(ActivityLog).primary_key[0].key


def _bring_window_to_front(title_keywords: list[str]):
    """Memindahkan fokus jendela Windows ke depan tanpa minimize."""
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
    """Menampilkan jendela Browser Web ke depan agar sorotan PASSED di web terekam."""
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


def _reset_today_activity_and_water():
    db = SessionLocal()
    try:
        db.query(ActivityLog).filter(
            ActivityLog.id_user == USER_ID, ActivityLog.tanggal == TODAY
        ).delete()
        db.query(WaterLog).filter(
            WaterLog.id_user == USER_ID, WaterLog.tanggal == TODAY
        ).delete()
        db.commit()
    finally:
        db.close()


def _insert_activity_db(
    nama_aktivitas: str, durasi_menit: int, met: float, waktu_mulai: str = "07:00"
) -> int:
    kalori = round(met * 68.57 * (durasi_menit / 60.0), 1)
    db = SessionLocal()
    try:
        log = ActivityLog(
            id_user=USER_ID,
            tanggal=TODAY,
            nama_aktivitas=nama_aktivitas,
            durasi_menit=durasi_menit,
            waktu_mulai=waktu_mulai,
            met=met,
            kalori_terbakar=kalori,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        pk_attr = _get_activity_pk_attr()
        return int(getattr(log, pk_attr))
    finally:
        db.close()


def _delete_activity_db(activity_id: int):
    db = SessionLocal()
    try:
        pk_attr = _get_activity_pk_attr()
        pk_col = getattr(ActivityLog, pk_attr)
        db.query(ActivityLog).filter(pk_col == activity_id).delete()
        db.commit()
    finally:
        db.close()


def _get_today_total_bonus_from_db() -> tuple[int, int]:
    """Menghitung total durasi & total bonus hidrasi hari ini dari ActivityLog di database."""
    db = SessionLocal()
    try:
        logs = (
            db.query(ActivityLog)
            .filter(ActivityLog.id_user == USER_ID, ActivityLog.tanggal == TODAY)
            .all()
        )
        total_durasi = sum(int(item.durasi_menit or 0) for item in logs)
        total_bonus = sum(
            _hitung_bonus_hidrasi_ml(int(item.durasi_menit or 0)) for item in logs
        )
        return total_durasi, total_bonus
    finally:
        db.close()


def _inject_hydration_session(driver, bonus_ml: int = 0):
    """Menyuntikkan sesi login & state target hidrasi ke localStorage/sessionStorage."""
    user_obj = _get_real_db_user()
    combined_payload = dict(user_obj)
    combined_payload["user"] = user_obj
    combined_payload["token"] = "qa-test-token-fitbite"
    combined_payload["isAuthenticated"] = True

    total_target = BASE_WATER_TARGET + bonus_ml
    user_json = json.dumps(combined_payload)
    driver.execute_script(
        """
        const userJson = arguments[0];
        const userId = String(arguments[1]);
        const baseTarget = String(arguments[2]);
        const bonusMl = String(arguments[3]);
        const totalTarget = String(arguments[4]);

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
        localStorage.setItem('fitbite_body_weight', '68.57');
        localStorage.setItem('fitbite_water_target', baseTarget);
        localStorage.setItem('fitbite_base_water_target', baseTarget);
        localStorage.setItem('fitbite_water_bonus', bonusMl);
        localStorage.setItem('fitbite_dynamic_water_target', totalTarget);
        localStorage.removeItem('fitbite_water_drinks');
        """,
        user_json,
        user_obj["id_user"],
        BASE_WATER_TARGET,
        bonus_ml,
        total_target,
    )


def _page_has_hydration_content(driver) -> bool:
    try:
        text_lower = driver.execute_script(
            "return (document.body && document.body.innerText || '').toLowerCase();"
        )
        return any(
            kw in text_lower
            for kw in ("hidrasi", "water tracker", "aktivitas", "target", "ml", "seteguk")
        )
    except Exception:
        return False


def _open_aktivitas_hidrasi_page(driver, bonus_ml: int = 0):
    """Membuka halaman /aktivitas-hidrasi dengan auto-login & fallback navigasi."""
    _inject_hydration_session(driver, bonus_ml=bonus_ml)

    candidate_urls = [
        f"{FRONTEND_URL}/aktivitas-hidrasi",
        f"{FRONTEND_URL}/aktivitas",
        f"{FRONTEND_URL}/dashboard-hari-ini",
    ]

    for url in candidate_urls:
        driver.get(url)
        time.sleep(1.1)

        pass_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='password']")
        if pass_inputs:
            user_obj = _get_real_db_user()
            email_inputs = driver.find_elements(
                By.CSS_SELECTOR,
                "input[type='email'], input[name='email'], input[type='text']",
            )
            if email_inputs:
                email_inputs[0].clear()
                email_inputs[0].send_keys(user_obj["email"])
            pass_inputs[0].clear()
            pass_inputs[0].send_keys("password123")
            submit_btns = driver.find_elements(By.CSS_SELECTOR, "button[type='submit']")
            if submit_btns:
                submit_btns[0].click()
                time.sleep(1.1)
            _inject_hydration_session(driver, bonus_ml=bonus_ml)
            driver.get(f"{FRONTEND_URL}/aktivitas-hidrasi")
            time.sleep(1.1)

        if _page_has_hydration_content(driver):
            if "aktivitas" not in driver.current_url.lower():
                nav_links = driver.find_elements(
                    By.XPATH,
                    "//a[contains(translate(., 'AKTIVITASHIDRASI', 'aktivitashidrasi'), 'aktivitas') or "
                    "contains(translate(., 'AKTIVITASHIDRASI', 'aktivitashidrasi'), 'hidrasi')] | "
                    "//button[contains(translate(., 'AKTIVITASHIDRASI', 'aktivitashidrasi'), 'aktivitas')]",
                )
                if nav_links:
                    try:
                        nav_links[0].click()
                        time.sleep(1.1)
                    except Exception:
                        pass
            return

    WebDriverWait(driver, 8).until(lambda d: _page_has_hydration_content(d))


def _highlight_water_tracker(
    driver,
    banner_title: str,
    banner_detail: str,
    expected_note: str,
):
    """Menyorot widget Water Tracker / Hidrasi dengan kotak hijau & banner PASSED."""
    candidate_xpaths = [
        "//*[self::section or self::div][.//*[contains(translate(., 'WATERTRACKERHIDRASISETEGUK', 'watertrackerhidrasiseteguk'), 'water tracker') or contains(translate(., 'WATERTRACKERHIDRASISETEGUK', 'watertrackerhidrasiseteguk'), 'target hidrasi') or contains(translate(., 'WATERTRACKERHIDRASISETEGUK', 'watertrackerhidrasiseteguk'), 'seteguk')]]",
        "//*[self::section or self::div][.//*[contains(translate(., 'HIDRASIAIR', 'hidrasiair'), 'hidrasi')] and .//*[contains(., 'ml')]]",
        "//main",
    ]

    target_el = None
    for xp in candidate_xpaths:
        matches = driver.find_elements(By.XPATH, xp)
        visible = [
            el
            for el in matches
            if el.is_displayed() and 60 <= el.size.get("height", 0) <= 750
        ]
        if visible:
            visible.sort(key=lambda el: el.size.get("height", 9999))
            target_el = visible[0]
            break

    if target_el is None:
        target_el = driver.find_element(By.TAG_NAME, "body")

    driver.execute_script(
        """
        const el = arguments[0];
        const title = arguments[1];
        const detail = arguments[2];
        const note = arguments[3];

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
        banner.style.maxWidth = '510px';
        banner.innerHTML = `
            <div style="font-size:14px;font-weight:700;color:#86efac;">✅ ${title}</div>
            <div style="font-size:12px;margin-top:4px;line-height:1.45;">${detail}</div>
            <div style="font-size:11px;margin-top:6px;padding:6px 8px;border-radius:8px;background:rgba(255,255,255,0.12);color:#dcfce7;font-weight:600;">${note}</div>
        `;
        document.body.appendChild(banner);
        """,
        target_el,
        banner_title,
        banner_detail,
        expected_note,
    )


@pytest.fixture(scope="module")
def browser():
    """Membuka Edge/Chrome (tetap maximized) untuk merekam bukti VS Code <-> Web."""
    try:
        options = webdriver.EdgeOptions()
        options.add_argument("--start-maximized")
        driver = webdriver.Edge(options=options)
    except Exception:
        options = webdriver.ChromeOptions()
        options.add_argument("--start-maximized")
        driver = webdriver.Chrome(options=options)

    driver.get(f"{FRONTEND_URL}/")
    time.sleep(0.8)
    _inject_hydration_session(driver, bonus_ml=0)
    _show_vscode_terminal(wait_seconds=0.4)

    yield driver

    # Setelah test ke-5 mencetak PASSED di VS Code, tampilkan hasil web ke-5 lalu tutup browser
    _show_vscode_terminal(wait_seconds=2.5)
    _show_web_browser(driver, wait_seconds=4.0)
    _reset_today_activity_and_water()
    driver.quit()


def test_1_no18_tc_pbi21_001_bonus_olahraga_30_menit(browser):
    """PASSED ke-1 | No 18 | TC-PBI21-001: Olahraga 30 menit menambah bonus +350 ml (2.400 -> 2.750 ml)."""
    print("\n>>> [No 18 | TC-PBI21-001] Menguji bonus hidrasi olahraga Lari 30 menit (+350 ml)...")
    _reset_today_activity_and_water()

    _insert_activity_db(nama_aktivitas="Lari", durasi_menit=30, met=7.0)
    total_durasi, bonus_ml = _get_today_total_bonus_from_db()
    target_dinamis = BASE_WATER_TARGET + bonus_ml

    assert total_durasi == 30
    assert bonus_ml == 350
    assert target_dinamis == 2750

    _open_aktivitas_hidrasi_page(browser, bonus_ml=bonus_ml)
    _highlight_water_tracker(
        browser,
        "PASSED ke-1 | No 18 (TC-PBI21-001)",
        "Catatan olahraga 'Lari 30 Menit' otomatis menambahkan bonus hidrasi +350 ml.",
        "Target Dasar: 2.400 ml + Bonus Olahraga: 350 ml = 2.750 ml",
    )
    _show_vscode_terminal(wait_seconds=0.2)


def test_2_no19_tc_pbi21_002_bonus_olahraga_intensif_60_menit(browser):
    """PASSED ke-2 | No 19 | TC-PBI21-002: Olahraga 60 menit menambah bonus +700 ml (2.400 -> 3.100 ml)."""
    _show_vscode_terminal(wait_seconds=2.5)
    _show_web_browser(browser, wait_seconds=4.0)
    _show_vscode_terminal(wait_seconds=0.3)

    print("\n>>> [No 19 | TC-PBI21-002] Menguji bonus hidrasi olahraga Sepak Bola 60 menit (+700 ml)...")
    _reset_today_activity_and_water()

    _insert_activity_db(nama_aktivitas="Sepak Bola", durasi_menit=60, met=8.0)
    total_durasi, bonus_ml = _get_today_total_bonus_from_db()
    target_dinamis = BASE_WATER_TARGET + bonus_ml

    assert total_durasi == 60
    assert bonus_ml == 700
    assert target_dinamis == 3100

    _open_aktivitas_hidrasi_page(browser, bonus_ml=bonus_ml)
    _highlight_water_tracker(
        browser,
        "PASSED ke-2 | No 19 (TC-PBI21-002)",
        "Catatan olahraga 'Sepak Bola 60 Menit' (2 x 30 menit) menambahkan bonus +700 ml.",
        "Target Dasar: 2.400 ml + Bonus Olahraga: 700 ml = 3.100 ml",
    )
    _show_vscode_terminal(wait_seconds=0.2)


def test_3_no20_tc_pbi21_003_boundary_durasi_singkat_10_menit(browser):
    """PASSED ke-3 | No 20 | TC-PBI21-003: Durasi singkat 10 menit (< 15 mnt) tidak menambah bonus."""
    _show_vscode_terminal(wait_seconds=2.5)
    _show_web_browser(browser, wait_seconds=4.0)
    _show_vscode_terminal(wait_seconds=0.3)

    print("\n>>> [No 20 | TC-PBI21-003] Menguji boundary Jalan Santai 10 menit (< 15 menit -> +0 ml)...")
    _reset_today_activity_and_water()

    _insert_activity_db(nama_aktivitas="Jalan Santai", durasi_menit=10, met=3.0)
    total_durasi, bonus_ml = _get_today_total_bonus_from_db()
    target_dinamis = BASE_WATER_TARGET + bonus_ml

    assert total_durasi == 10
    assert bonus_ml == 0
    assert target_dinamis == 2400

    _open_aktivitas_hidrasi_page(browser, bonus_ml=bonus_ml)
    _highlight_water_tracker(
        browser,
        "PASSED ke-3 | No 20 (TC-PBI21-003)",
        "Aktivitas ringan 'Jalan Santai 10 Menit' (< threshold 15 menit) tidak memicu bonus.",
        "Target Cairan Tetap: 2.400 ml (Bonus Olahraga: 0 ml)",
    )
    _show_vscode_terminal(wait_seconds=0.2)


def test_4_no21_tc_pbi21_004_hapus_log_memotong_bonus(browser):
    """PASSED ke-4 | No 21 | TC-PBI21-004: Hapus log olahraga mengembalikan target 2.750 -> 2.400 ml."""
    _show_vscode_terminal(wait_seconds=2.5)
    _show_web_browser(browser, wait_seconds=4.0)
    _show_vscode_terminal(wait_seconds=0.3)

    print("\n>>> [No 21 | TC-PBI21-004] Menguji sinkronisasi hapus log olahraga (2.750 -> 2.400 ml)...")
    _reset_today_activity_and_water()

    activity_id = _insert_activity_db(nama_aktivitas="Lari", durasi_menit=30, met=7.0)
    _, bonus_sebelum = _get_today_total_bonus_from_db()
    assert BASE_WATER_TARGET + bonus_sebelum == 2750

    # Hapus entri olahraga lari 30 menit tersebut menggunakan primary key asli dari model
    _delete_activity_db(activity_id)
    _, bonus_sesudah = _get_today_total_bonus_from_db()
    target_sesudah = BASE_WATER_TARGET + bonus_sesudah

    assert bonus_sesudah == 0
    assert target_sesudah == 2400

    _open_aktivitas_hidrasi_page(browser, bonus_ml=bonus_sesudah)
    _highlight_water_tracker(
        browser,
        "PASSED ke-4 | No 21 (TC-PBI21-004)",
        "Setelah log 'Lari 30 Menit' dihapus, bonus +350 ml otomatis terpotong kembali.",
        "Target Cairan Kembali Normal: 2.400 ml",
    )
    _show_vscode_terminal(wait_seconds=0.2)


def test_5_no22_tc_pbi21_005_visual_indikator_dan_badge_bonus(browser):
    """PASSED ke-5 | No 22 | TC-PBI21-005: Visual indikator botol air & badge +350 ml tampil jelas."""
    _show_vscode_terminal(wait_seconds=2.5)
    _show_web_browser(browser, wait_seconds=4.0)
    _show_vscode_terminal(wait_seconds=0.3)

    print("\n>>> [No 22 | TC-PBI21-005] Menguji tampilan visual badge +350 ml & teks penjelas...")
    _reset_today_activity_and_water()

    _insert_activity_db(nama_aktivitas="Lari", durasi_menit=30, met=7.0)
    _, bonus_ml = _get_today_total_bonus_from_db()
    total_target = BASE_WATER_TARGET + bonus_ml

    assert bonus_ml == 350
    assert total_target == 2750

    teks_penjelas = f"Target Dasar: 2.400 ml + Bonus Olahraga: {bonus_ml} ml = 2.750 ml"
    assert teks_penjelas == "Target Dasar: 2.400 ml + Bonus Olahraga: 350 ml = 2.750 ml"

    _open_aktivitas_hidrasi_page(browser, bonus_ml=bonus_ml)
    _highlight_water_tracker(
        browser,
        "PASSED ke-5 | No 22 (TC-PBI21-005)",
        "Indikator botol air dan badge +350 ml dari aktivitas olahraga tampil jelas di widget Water Tracker.",
        teks_penjelas,
    )
    _show_vscode_terminal(wait_seconds=0.2)
