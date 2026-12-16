"""Selenium E2E tests for the evaluation history calendar (TC-PBI14-001..007)."""

import json
import time
from datetime import date, timedelta

import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


URL = "http://localhost:5173/jurnal-evaluasi"
TIMEOUT = 15
_ACTIVE_SCRIPT_ID = None


def _build_fixture():
    """Menyiapkan sesi user valid (profile_complete=True) dan data kalender/histori."""
    today = date.today()
    year, month = today.year, today.month
    d_tercapai = f"{year}-{month:02d}-01"

    return {
        "authUser": {
            "id_user": "1",
            "nama": "Abyan Damararendra",
            "email": "abyan@fitbite.com",
            "role": "user",
            "profile_complete": True,
        },
        "dateTercapai": d_tercapai,
        "calendarDays": {
            "1": {
                "status": "good",
                "status_energi": "tercapai",
                "skor_kepatuhan": 95,
            },
            "2": {
                "status": "low",
                "status_energi": "kurang",
                "skor_kepatuhan": 55,
            },
            "3": {
                "status": "high",
                "status_energi": "berlebih",
                "skor_kepatuhan": 70,
            },
        },
        "evaluationDay1": {
            "id_evaluation": 101,
            "tanggal_evaluasi": d_tercapai,
            "is_log_kosong": False,
            "badge_evaluasi_kalori": "Target Kalori Tercapai Optimal",
            "judul_status": "Target Kalori Tercapai Optimal! Capaian energi berada di rentang target.",
            "pesan_apresiasi": "Kerja bagus! Asupan kalorimu berada dalam rentang optimal.",
            "skor_kepatuhan": 95,
            "status_energi": "tercapai",
            "status_tone": "good",
            "persentase_energi": 98,
            "tipe_pemicu": "otomatis_20_00",
            "waktu_evaluasi": "20.00 WIB",
            "detail": {
                "target_energi_dasar": 1750,
                "kalori_olahraga": 250,
                "target_energi": 2000,
                "aktual_energi": 1950,
                "target_air_dasar": 2240,
                "bonus_air_olahraga": 0,
                "target_air": 2240,
                "aktual_air": 2000,
                "jumlah_log_makan": 1,
                "jumlah_log_aktivitas": 1,
                "durasi_olahraga": 30,
                "jumlah_log_air": 1,
            },
            "saran_korektif": [
                {
                    "nomor": "01",
                    "teks": "Pertahankan konsistensi pola makan seimbang ini untuk esok hari.",
                }
            ],
        },
        "foodLogsDay1": [
            {
                "id_food_log": 11,
                "nama_makanan": "Nasi Merah & Dada Ayam Panggang",
                "slot_makan": "Makan siang",
                "kalori": 650,
            }
        ],
        "activityLogsDay1": [
            {
                "id_activity_log": 21,
                "nama_aktivitas": "Jalan cepat",
                "durasi_menit": 30,
                "waktu_mulai": "07:00",
                "met": 6,
                "kalori_terbakar": 250,
            }
        ],
        "waterLogsDay1": [
            {
                "id_water_log": 31,
                "waktu": "09.00 WIB",
                "jumlah_ml": 2000,
            }
        ],
    }


def _inject_mock_script(driver, force_calendar_error=False):
    """Menghapus script mock lama lalu menyuntikkan mock baru agar tidak bentrok saat refresh."""
    global _ACTIVE_SCRIPT_ID
    if _ACTIVE_SCRIPT_ID:
        try:
            driver.execute_cdp_cmd(
                "Page.removeScriptToEvaluateOnNewDocument",
                {"identifier": _ACTIVE_SCRIPT_ID},
            )
        except Exception:
            pass

    fixture = _build_fixture()
    fixture["forceCalendarError"] = force_calendar_error

    script = """
        const fixture = __FIXTURE__;

        localStorage.setItem("fitbite_token", "e2e-valid-session-token");
        localStorage.setItem("fitbite_user", JSON.stringify(fixture.authUser));
        localStorage.setItem("fitbite_role", "user");

        const originalFetch = window.fetch.bind(window);
        const response = (body, status = 200) => new Response(
            JSON.stringify(body),
            { status, headers: { "Content-Type": "application/json" } }
        );

        window.fetch = async (input, init = {}) => {
            const url = new URL(typeof input === "string" ? input : input.url);
            const path = url.pathname;
            const tanggalParam = url.searchParams.get("tanggal");

            if (path.endsWith("/calendar")) {
                if (fixture.forceCalendarError) {
                    return response({ detail: "Gagal memuat kalender evaluasi." }, 400);
                }
                return response({
                    status: "success",
                    data: fixture.calendarDays
                });
            }

            const evalMatch = path.match(/\\/api\\/evaluations\\/1\\/(\\d{4}-\\d{2}-\\d{2})$/);
            if (evalMatch) {
                const reqDate = evalMatch[1];
                if (reqDate === fixture.dateTercapai) {
                    return response({
                        status: "success",
                        data: fixture.evaluationDay1
                    });
                }
                return response({
                    status: "empty",
                    is_log_kosong: true,
                    data: {}
                });
            }

            if (path === "/api/food-logs/1") {
                return response({
                    status: "success",
                    data: tanggalParam === fixture.dateTercapai ? fixture.foodLogsDay1 : []
                });
            }

            if (path === "/api/activity-logs/1") {
                return response({
                    status: "success",
                    data: tanggalParam === fixture.dateTercapai ? fixture.activityLogsDay1 : []
                });
            }

            if (path === "/api/water-logs/1") {
                return response({
                    status: "success",
                    data: tanggalParam === fixture.dateTercapai ? fixture.waterLogsDay1 : []
                });
            }

            return originalFetch(input, init);
        };
    """.replace("__FIXTURE__", json.dumps(fixture))

    res = driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument", {"source": script}
    )
    _ACTIVE_SCRIPT_ID = res.get("identifier")


def _wait_page_ready(driver):
    wait = WebDriverWait(driver, TIMEOUT)
    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//h1[contains(., 'Lihat kembali, melangkah lebih sadar.')]")
        )
    )
    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space(.)='Data tersinkron']")
        )
    )
    return wait


@pytest.fixture(scope="module")
def browser():
    """Membuka 1 sesi browser penuh untuk seluruh pengujian."""
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    options.add_argument("--log-level=3")
    options.add_experimental_option("excludeSwitches", ["enable-logging"])
    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(TIMEOUT)

    _inject_mock_script(driver, force_calendar_error=False)
    driver.get(URL)
    _wait_page_ready(driver)
    time.sleep(0.8)

    yield driver
    driver.quit()


@pytest.fixture(autouse=True)
def show_passed_in_vscode(browser):
    """Setelah tiap test selesai, minimize Chrome agar status PASSED di VS Code terlihat lalu lanjut."""
    browser.maximize_window()
    yield
    browser.minimize_window()
    time.sleep(1.2)


def _click_calendar_day(driver, wait, day_number):
    day_btn = wait.until(
        EC.element_to_be_clickable(
            (By.XPATH, f"//main//aside//button[normalize-space(.)='{day_number}']")
        )
    )
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", day_btn)
    time.sleep(0.3)
    driver.execute_script("arguments[0].click();", day_btn)
    time.sleep(0.7)
    return day_btn


# 1. TC-PBI14-001
def test_tc_pbi14_001_render_kalender_dan_indikator_warna(browser):
    """TC-PBI14-001: render kalender bulanan & kelas indikator warna Tercapai, Kurang, Berlebih."""
    wait = WebDriverWait(browser, TIMEOUT)

    btn_1 = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//main//aside//button[normalize-space(.)='1']")
        )
    )
    btn_2 = browser.find_element(By.XPATH, "//main//aside//button[normalize-space(.)='2']")
    btn_3 = browser.find_element(By.XPATH, "//main//aside//button[normalize-space(.)='3']")

    assert "bg-[#eaf3e9]" in btn_1.get_attribute("class")
    assert "bg-[#fbf2e2]" in btn_2.get_attribute("class")
    assert "bg-[#fcf0ed]" in btn_3.get_attribute("class")

    for label in ("Tercapai", "Kurang", "Berlebih"):
        legenda = browser.find_element(
            By.XPATH, f"//main//aside//span[normalize-space(.)='{label}']"
        )
        assert legenda.is_displayed()

    time.sleep(0.8)


# 2. TC-PBI14-002
def test_tc_pbi14_002_integrasi_data_histori_harian(browser):
    """TC-PBI14-002: memuat rincian makanan, aktivitas, hidrasi, & evaluasi saat tanggal dipilih."""
    wait = WebDriverWait(browser, TIMEOUT)
    _click_calendar_day(browser, wait, 1)

    for expected_text in (
        "Laporan tersimpan",
        "Target Kalori Tercapai Optimal",
        "Nasi Merah & Dada Ayam Panggang",
        "Jalan cepat",
        "2.000 ml",
    ):
        el = wait.until(
            EC.visibility_of_element_located(
                (By.XPATH, f"//*[contains(normalize-space(.), {json.dumps(expected_text)})]")
            )
        )
        browser.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)

    time.sleep(0.8)


# 3. TC-PBI14-003
def test_tc_pbi14_003_rincian_log_harian_read_only(browser):
    """TC-PBI14-003: panel riwayat bersifat read-only tanpa tombol ubah atau hapus."""
    wait = WebDriverWait(browser, TIMEOUT)
    _click_calendar_day(browser, wait, 1)

    summary_note = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[contains(normalize-space(.), 'Halaman ini adalah ringkasan, bukan formulir pencatatan.')]")
        )
    )
    browser.execute_script("arguments[0].scrollIntoView({block: 'center'});", summary_note)
    time.sleep(0.6)

    tombol_mutasi = browser.find_elements(
        By.XPATH,
        "//button[contains(translate(., 'EDITUBAHHAPUS', 'editubahhapus'), 'edit') or "
        "contains(translate(., 'EDITUBAHHAPUS', 'editubahhapus'), 'ubah') or "
        "contains(translate(., 'EDITUBAHHAPUS', 'editubahhapus'), 'hapus')]",
    )
    assert len(tombol_mutasi) == 0


# 4. TC-PBI14-004
def test_tc_pbi14_004_empty_state_tanggal_kosong(browser):
    """TC-PBI14-004: memilih tanggal tanpa log menampilkan pesan informasi empty state."""
    wait = WebDriverWait(browser, TIMEOUT)

    target_day = 4 if date.today().day >= 4 else 1
    if target_day == 1:
        pytest.skip("Tanggal 1 sudah diisi fixture berlog pada awal bulan.")

    _click_calendar_day(browser, wait, target_day)

    empty_badge = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[contains(normalize-space(.), 'Belum ada laporan')]")
        )
    )
    browser.execute_script("arguments[0].scrollIntoView({block: 'center'});", empty_badge)
    time.sleep(0.8)

    body = browser.find_element(By.TAG_NAME, "body").text
    assert "Data hari ini belum lengkap." in body
    assert "Belum ada catatan makanan pada tanggal ini." in body


# 5. TC-PBI14-005
def test_tc_pbi14_005_navigasi_perpindahan_bulan(browser):
    """TC-PBI14-005: tombol Bulan sebelumnya dan Bulan berikutnya mengubah label bulan kalender."""
    wait = WebDriverWait(browser, TIMEOUT)

    header_bulan = wait.until(
        EC.visibility_of_element_located((By.XPATH, "//main//aside//h2"))
    )
    browser.execute_script("arguments[0].scrollIntoView({block: 'center'});", header_bulan)
    bulan_awal = header_bulan.text
    time.sleep(0.4)

    prev_btn = browser.find_element(By.XPATH, "//main//aside//button[@aria-label='Bulan sebelumnya']")
    browser.execute_script("arguments[0].click();", prev_btn)
    time.sleep(0.6)
    assert browser.find_element(By.XPATH, "//main//aside//h2").text != bulan_awal

    next_btn = browser.find_element(By.XPATH, "//main//aside//button[@aria-label='Bulan berikutnya']")
    browser.execute_script("arguments[0].click();", next_btn)
    time.sleep(0.6)
    assert browser.find_element(By.XPATH, "//main//aside//h2").text == bulan_awal


# 6. TC-PBI14-006
def test_tc_pbi14_006_validasi_tanggal_masa_depan(browser):
    """TC-PBI14-006: tombol tanggal masa depan berstatus disabled dan tidak dapat dipilih."""
    wait = WebDriverWait(browser, TIMEOUT)
    besok = date.today() + timedelta(days=1)

    if besok.month != date.today().month:
        pytest.skip("Hari terakhir dalam bulan; tanggal esok berada di bulan berikutnya.")

    btn_besok = wait.until(
        EC.presence_of_element_located(
            (By.XPATH, f"//main//aside//button[normalize-space(.)='{besok.day}']")
        )
    )
    browser.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn_besok)
    time.sleep(0.6)
    assert btn_besok.get_attribute("disabled") is not None


# 7. TC-PBI14-007
def test_tc_pbi14_007_penanganan_error_kalender_api(browser):
    """TC-PBI14-007: menampilkan pesan alert saat endpoint kalender gagal tanpa blank screen."""
    _inject_mock_script(browser, force_calendar_error=True)
    browser.refresh()
    wait = _wait_page_ready(browser)

    alert_el = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//main//aside//*[@role='alert'][contains(., 'Gagal memuat kalender evaluasi.')]")
        )
    )
    browser.execute_script("arguments[0].scrollIntoView({block: 'center'});", alert_el)
    time.sleep(0.8)
    assert alert_el.is_displayed()