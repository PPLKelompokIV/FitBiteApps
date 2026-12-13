"""Selenium E2E tests for the evaluation history calendar (TC-PBI14-001..007)."""

import json
from datetime import date, timedelta

import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


URL = "http://localhost:5173/jurnal-evaluasi"
TIMEOUT = 15


def _build_fixture():
    """Menyiapkan sesi user valid (profile_complete=True) dan data kalender/histori."""
    today = date.today()
    year, month = today.year, today.month

    d_tercapai = f"{year}-{month:02d}-01"
    d_kurang = f"{year}-{month:02d}-02"
    d_berlebih = f"{year}-{month:02d}-03"

    calendar_days = {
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
    }

    evaluation_day_1 = {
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
    }

    return {
        "authUser": {
            "id_user": "1",
            "nama": "Abyan Damararendra",
            "email": "abyan@fitbite.com",
            "role": "user",
            "profile_complete": True,
        },
        "dateTercapai": d_tercapai,
        "calendarDays": calendar_days,
        "evaluationDay1": evaluation_day_1,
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


def _mock_app(driver, force_calendar_error=False):
    """Menyuntikkan sesi login valid ke localStorage dan stub fetch API sesuai JournalEvaluationSection.tsx."""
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

    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument", {"source": script}
    )


@pytest.fixture
def driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    browser = webdriver.Chrome(options=options)
    browser.set_page_load_timeout(TIMEOUT)
    yield browser
    browser.quit()


def _open_page(driver, force_calendar_error=False):
    _mock_app(driver, force_calendar_error=force_calendar_error)
    driver.get(URL)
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


def _click_calendar_day(driver, wait, day_number):
    day_btn = wait.until(
        EC.element_to_be_clickable(
            (By.XPATH, f"//main//aside//button[normalize-space(.)='{day_number}']")
        )
    )
    driver.execute_script("arguments[0].click();", day_btn)
    return day_btn


# 1. TC-PBI14-001
def test_tc_pbi14_001_render_kalender_dan_indikator_warna(driver):
    """TC-PBI14-001: render kalender bulanan & kelas indikator warna Tercapai, Kurang, Berlebih."""
    wait = _open_page(driver)

    btn_1 = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//main//aside//button[normalize-space(.)='1']")
        )
    )
    btn_2 = driver.find_element(By.XPATH, "//main//aside//button[normalize-space(.)='2']")
    btn_3 = driver.find_element(By.XPATH, "//main//aside//button[normalize-space(.)='3']")

    assert "bg-[#eaf3e9]" in btn_1.get_attribute("class")
    assert "bg-[#fbf2e2]" in btn_2.get_attribute("class")
    assert "bg-[#fcf0ed]" in btn_3.get_attribute("class")

    for label in ("Tercapai", "Kurang", "Berlebih"):
        legenda = driver.find_element(
            By.XPATH, f"//main//aside//span[normalize-space(.)='{label}']"
        )
        assert legenda.is_displayed()


# 2. TC-PBI14-002
def test_tc_pbi14_002_integrasi_data_histori_harian(driver):
    """TC-PBI14-002: memuat rincian makanan, aktivitas, hidrasi, & evaluasi saat tanggal dipilih."""
    wait = _open_page(driver)
    _click_calendar_day(driver, wait, 1)

    for expected_text in (
        "Laporan tersimpan",
        "Target Kalori Tercapai Optimal",
        "Nasi Merah & Dada Ayam Panggang",
        "Jalan cepat",
        "2.000 ml",
    ):
        wait.until(
            EC.visibility_of_element_located(
                (By.XPATH, f"//*[contains(normalize-space(.), {json.dumps(expected_text)})]")
            )
        )


# 3. TC-PBI14-003
def test_tc_pbi14_003_rincian_log_harian_read_only(driver):
    """TC-PBI14-003: panel riwayat bersifat read-only tanpa tombol ubah atau hapus."""
    wait = _open_page(driver)
    _click_calendar_day(driver, wait, 1)

    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[contains(normalize-space(.), 'Nasi Merah & Dada Ayam Panggang')]")
        )
    )

    body_text = driver.find_element(By.TAG_NAME, "body").text
    assert "Halaman ini adalah ringkasan, bukan formulir pencatatan." in body_text

    tombol_mutasi = driver.find_elements(
        By.XPATH,
        "//button[contains(translate(., 'EDITUBAHHAPUS', 'editubahhapus'), 'edit') or "
        "contains(translate(., 'EDITUBAHHAPUS', 'editubahhapus'), 'ubah') or "
        "contains(translate(., 'EDITUBAHHAPUS', 'editubahhapus'), 'hapus')]",
    )
    assert len(tombol_mutasi) == 0


# 4. TC-PBI14-004
def test_tc_pbi14_004_empty_state_tanggal_kosong(driver):
    """TC-PBI14-004: memilih tanggal tanpa log menampilkan pesan informasi empty state."""
    wait = _open_page(driver)

    target_day = 4 if date.today().day >= 4 else 1
    if target_day == 1:
        pytest.skip("Tanggal 1 sudah diisi fixture berlog pada awal bulan.")

    _click_calendar_day(driver, wait, target_day)

    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[contains(normalize-space(.), 'Belum ada laporan')]")
        )
    )
    body = driver.find_element(By.TAG_NAME, "body").text
    assert "Data hari ini belum lengkap." in body
    assert "Belum ada catatan makanan pada tanggal ini." in body


# 5. TC-PBI14-005
def test_tc_pbi14_005_navigasi_perpindahan_bulan(driver):
    """TC-PBI14-005: tombol Bulan sebelumnya dan Bulan berikutnya mengubah label bulan kalender."""
    wait = _open_page(driver)

    header_bulan = wait.until(
        EC.visibility_of_element_located((By.XPATH, "//main//aside//h2"))
    )
    bulan_awal = header_bulan.text

    prev_btn = driver.find_element(By.XPATH, "//main//aside//button[@aria-label='Bulan sebelumnya']")
    driver.execute_script("arguments[0].click();", prev_btn)
    assert driver.find_element(By.XPATH, "//main//aside//h2").text != bulan_awal

    next_btn = driver.find_element(By.XPATH, "//main//aside//button[@aria-label='Bulan berikutnya']")
    driver.execute_script("arguments[0].click();", next_btn)
    assert driver.find_element(By.XPATH, "//main//aside//h2").text == bulan_awal


# 6. TC-PBI14-006
def test_tc_pbi14_006_validasi_tanggal_masa_depan(driver):
    """TC-PBI14-006: tombol tanggal masa depan berstatus disabled dan tidak dapat dipilih."""
    wait = _open_page(driver)
    besok = date.today() + timedelta(days=1)

    if besok.month != date.today().month:
        pytest.skip("Hari terakhir dalam bulan; tanggal esok berada di bulan berikutnya.")

    btn_besok = wait.until(
        EC.presence_of_element_located(
            (By.XPATH, f"//main//aside//button[normalize-space(.)='{besok.day}']")
        )
    )
    assert btn_besok.get_attribute("disabled") is not None, "Tanggal masa depan harus disabled."


# 7. TC-PBI14-007
def test_tc_pbi14_007_penanganan_error_kalender_api(driver):
    """TC-PBI14-007: menampilkan pesan alert saat endpoint kalender gagal tanpa blank screen."""
    wait = _open_page(driver, force_calendar_error=True)

    alert_el = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//main//aside//*[@role='alert'][contains(., 'Gagal memuat kalender evaluasi.')]")
        )
    )
    assert alert_el.is_displayed()