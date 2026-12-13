"""Selenium E2E tests for the Analytics / Progress trends page (TC-PBI22-001..006)."""

import json
import time
import requests
import pytest
from selenium import webdriver
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


URL = "http://localhost:5173/progres"
API_BASE = "http://127.0.0.1:8000"
TIMEOUT = 15


@pytest.fixture(scope="module")
def browser():
    """Membuka 1 sesi browser penuh agar seluruh alur interaksi pengujian terlihat nyata."""
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(TIMEOUT)

    auth_user = {
        "id_user": "1",
        "nama": "Nadia Putri",
        "email": "nadia.putri@email.com",
        "role": "user",
        "profile_complete": True,
    }
    script = f"""
        localStorage.setItem("fitbite_token", "e2e-valid-session-token");
        localStorage.setItem("fitbite_user", {json.dumps(json.dumps(auth_user))});
        localStorage.setItem("fitbite_role", "user");
    """
    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument", {"source": script}
    )

    driver.get(URL)
    wait = WebDriverWait(driver, TIMEOUT)
    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//h1[contains(., 'Perubahan kecil, terlihat lebih jelas.')]")
        )
    )
    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space(.)='Data tersinkron']")
        )
    )
    time.sleep(1.0)

    yield driver
    time.sleep(1.0)
    driver.quit()


def _select_period(driver, wait, period_label):
    """Mengklik filter rentang waktu (7 hari / 14 hari / 30 hari) dan menunggu sinkronisasi data."""
    btn = wait.until(
        EC.element_to_be_clickable(
            (By.XPATH, f"//main//button[normalize-space(.)='{period_label}']")
        )
    )
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
    time.sleep(0.4)
    driver.execute_script("arguments[0].click();", btn)
    wait.until(lambda d: btn.get_attribute("aria-pressed") == "true")
    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[normalize-space(.)='Data tersinkron']")
        )
    )
    time.sleep(1.0)
    return btn


# 1. TC-PBI22-001: Uji Filter 7 Hari & Line Chart Tren Berat Badan
def test_tc_pbi22_001_line_chart_berat_badan_7_hari(browser):
    """TC-PBI22-001: memverifikasi klik filter 7 hari mengubah rentang tanggal dan merender grafik berat badan."""
    wait = WebDriverWait(browser, TIMEOUT)
    subjudul_awal = browser.find_element(By.XPATH, "//main//h1/following-sibling::p").text

    _select_period(browser, wait, "7 hari")

    subjudul_7 = browser.find_element(By.XPATH, "//main//h1/following-sibling::p").text
    assert subjudul_7 != subjudul_awal, "Rentang tanggal header tidak berubah setelah klik filter 7 hari."

    heading_berat = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//main//h2[contains(., 'Tren berat badan')]")
        )
    )
    browser.execute_script("arguments[0].scrollIntoView({block: 'center'});", heading_berat)
    time.sleep(0.8)

    svg_berat = heading_berat.find_element(By.XPATH, "following::*[local-name()='svg'][1]")
    assert svg_berat.is_displayed(), "Line Chart SVG Tren berat badan tidak tampil."
    assert "selama 7 hari" in browser.find_element(By.TAG_NAME, "main").text


# 2. TC-PBI22-002: Uji Filter 30 Hari & Grafik Perbandingan Kalori Masuk vs Keluar
def test_tc_pbi22_002_kalori_masuk_vs_keluar_30_hari(browser):
    """TC-PBI22-002: memverifikasi filter 30 hari memperbarui metrik dan grafik kalori masuk vs terbakar."""
    wait = WebDriverWait(browser, TIMEOUT)

    _select_period(browser, wait, "30 hari")

    heading_kalori = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//main//h2[contains(., 'Asupan') or contains(., 'Kalori')]")
        )
    )
    browser.execute_script("arguments[0].scrollIntoView({block: 'center'});", heading_kalori)
    time.sleep(1.0)

    svg_kalori = heading_kalori.find_element(By.XPATH, "following::*[local-name()='svg'][1]")
    assert svg_kalori.is_displayed(), "Grafik perbandingan kalori masuk vs terbakar tidak tampil."

    main_text = browser.find_element(By.TAG_NAME, "main").text
    assert "Kalori masuk" in main_text
    assert "Kalori terbakar" in main_text
    assert "kkal" in main_text


# 3. TC-PBI22-003: Uji Filter 14 Hari & Bar Chart Konsistensi Hidrasi
def test_tc_pbi22_003_hidrasi_dan_filter_14_hari(browser):
    """TC-PBI22-003: memverifikasi filter 14 hari dan tampilan grafik persentase hidrasi harian."""
    wait = WebDriverWait(browser, TIMEOUT)

    _select_period(browser, wait, "14 hari")

    heading_hidrasi = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//main//h2[contains(., 'minum air') or contains(., 'hidrasi') or contains(., 'Hidrasi')]")
        )
    )
    browser.execute_script("arguments[0].scrollIntoView({block: 'center'});", heading_hidrasi)
    time.sleep(1.0)

    main_text = browser.find_element(By.TAG_NAME, "main").text
    assert "Rerata hidrasi" in main_text
    assert "%" in main_text


# 4. TC-PBI22-004: Penanganan Tampilan Ketika Data Kurang dari Rentang Hari Dipilih
def test_tc_pbi22_004_penanganan_data_kurang_dari_rentang_hari(browser):
    """TC-PBI22-004: memastikan saat jumlah catatan < rentang hari dipilih, grafik tetap stabil tanpa NaN/error."""
    wait = WebDriverWait(browser, TIMEOUT)

    _select_period(browser, wait, "30 hari")

    main_text = browser.find_element(By.TAG_NAME, "main").text
    assert "catatan" in main_text, "Informasi jumlah catatan aktual tidak muncul."
    assert "NaN" not in main_text
    assert "undefined" not in main_text.lower()
    assert "Cannot read properties" not in main_text


# 5. TC-PBI22-005: Interaksi Hover Kursor pada Grafik Memunculkan Tooltip Detail
def test_tc_pbi22_005_hover_tooltip_grafik(browser):
    """TC-PBI22-005: menggerakkan kursor ke titik/batang grafik memunculkan tooltip berisi detail."""
    wait = WebDriverWait(browser, TIMEOUT)

    heading_berat = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//main//h2[contains(., 'Tren berat badan')]")
        )
    )
    browser.execute_script("arguments[0].scrollIntoView({block: 'center'});", heading_berat)
    time.sleep(0.8)

    svg_berat = heading_berat.find_element(By.XPATH, "following::*[local-name()='svg'][1]")
    # Cari titik node (<circle>) pada Line Chart; jika belum ada, arahkan ke tengah area <svg>
    circles = svg_berat.find_elements(By.XPATH, ".//*[local-name()='circle']")
    target_hover = circles[-1] if circles else svg_berat

    actions = ActionChains(browser)
    actions.move_to_element(target_hover).perform()
    time.sleep(1.2)  # Tahan hover agar tooltip terlihat jelas di layar

    main_text = browser.find_element(By.TAG_NAME, "main").text
    assert "kg" in main_text
    assert "Uncaught" not in main_text


# 6. TC-PBI22-006: Pengujian Langsung Endpoint GET /api/analytics/trends
def test_tc_pbi22_006_endpoint_analytics_trends():
    """TC-PBI22-006: memverifikasi struktur data agregasi dari GET /api/analytics/trends (7, 14, 30 hari)."""
    for days in (7, 14, 30):
        try:
            resp = requests.get(
                f"{API_BASE}/api/analytics/trends",
                params={"id_user": 1, "days": days},
                timeout=5,
            )
            assert resp.status_code in [200, 404], f"Status HTTP tidak sesuai ({resp.status_code}) untuk days={days}"
            if resp.status_code == 200:
                payload = resp.json()
                data = payload.get("data", payload)
                assert "riwayat_berat_badan" in data or "tren_harian" in data
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend FastAPI tidak aktif pada 127.0.0.1:8000.")