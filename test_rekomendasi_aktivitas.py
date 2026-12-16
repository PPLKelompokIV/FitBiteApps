"""
Pengujian Selenium PBI-15: Rekomendasi Aktivitas FitBite.
Kasus: TC-PBI15-001 sampai TC-PBI15-005 pada Test_Case_FitBiteApps.xlsx.
Jalankan frontend di port 5173 dan backend di port 8000, lalu:
    python -m pytest test_rekomendasi_aktivitas.py -v
Jalankan tanpa jendela Chrome:
    $env:HEADLESS="1"; python -m pytest test_rekomendasi_aktivitas.py -v
"""

import json
import os
import re
import time
import urllib.error
import urllib.request

import pytest
from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


FRONTEND_BASE_URL = os.getenv(
    "FITBITE_FRONTEND_URL", "http://localhost:5173"
).rstrip("/")
API_BASE_URL = os.getenv("FITBITE_API_BASE", "http://localhost:8000").rstrip("/")
DASHBOARD_URL = f"{FRONTEND_BASE_URL}/dashboard-hari-ini"
LOGIN_URL = f"{FRONTEND_BASE_URL}/login"
TIMEOUT = int(os.getenv("FITBITE_WAIT", "15"))
TEST_USER = {
    "id_user": 1,
    "nama": "Penguji FitBite",
    "email": "penguji@fitbite.com",
    "role": "user",
    "status_akun": "active",
    "profile_complete": True,
}
TEST_TOKEN = "e2e-rekomendasi-aktivitas-session"
TEST_AUDIT = {
    "session_id": "e2e-rekomendasi-aktivitas",
    "login_at": "2026-12-14T00:00:00+00:00",
}


def _http_status(url):
    try:
        with urllib.request.urlopen(url, timeout=1) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except (urllib.error.URLError, TimeoutError, OSError):
        return None


@pytest.fixture(scope="session", autouse=True)
def local_app_is_running():
    deadline = time.monotonic() + TIMEOUT
    urls = (DASHBOARD_URL, f"{API_BASE_URL}/docs")
    while time.monotonic() < deadline:
        if all(_http_status(url) is not None for url in urls):
            return
        time.sleep(0.5)
    pytest.fail(
        "Frontend atau backend belum aktif. Jalankan Vite di port 5173 "
        "dan FastAPI di port 8000 terlebih dahulu."
    )


@pytest.fixture
def driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--window-size=1366,900")
    if os.getenv("HEADLESS") == "1":
        options.add_argument("--headless=new")

    try:
        browser = webdriver.Chrome(options=options)
    except WebDriverException as error:
        pytest.skip(f"Chrome WebDriver tidak tersedia: {error}")

    try:
        yield browser
    finally:
        browser.quit()


def buka_dashboard(driver, skor_energi=None):
    driver.get(LOGIN_URL)
    WebDriverWait(driver, TIMEOUT).until(
        lambda browser: browser.execute_script(
            "return document.readyState"
        ) == "complete"
    )
    driver.execute_script(
        """
        localStorage.setItem("fitbite_token", arguments[0]);
        localStorage.setItem("fitbite_user", arguments[1]);
        localStorage.setItem("fitbite_role", "user");
        localStorage.setItem("fitbite_session", arguments[2]);
        if (arguments[3] === null) {
          localStorage.removeItem("fitbite_energy_level");
          localStorage.removeItem("fitbite_bodycheck_time");
          localStorage.removeItem("fitbite_bodycheck_date");
        } else {
          localStorage.setItem("fitbite_energy_level", String(arguments[3]));
          localStorage.setItem("fitbite_bodycheck_time", "08.00");
          localStorage.setItem(
            "fitbite_bodycheck_date",
            new Intl.DateTimeFormat("en-CA", {
              timeZone: "Asia/Jakarta",
              year: "numeric",
              month: "2-digit",
              day: "2-digit"
            }).format(new Date())
          );
        }
        """,
        TEST_TOKEN,
        json.dumps(TEST_USER),
        json.dumps(TEST_AUDIT),
        skor_energi,
    )
    driver.get(DASHBOARD_URL)
    WebDriverWait(driver, TIMEOUT).until(
        EC.visibility_of_element_located(
            (By.XPATH, "//h2[normalize-space()='Saran Latihan Hari Ini']")
        )
    )


def kartu_rekomendasi(driver):
    heading = driver.find_element(
        By.XPATH, "//h2[normalize-space()='Saran Latihan Hari Ini']"
    )
    return heading.find_element(
        By.XPATH,
        "./ancestor::*[contains(@class, 'bg-[#eaf3e9]')][1]",
    )


def tunggu_rekomendasi(driver):
    return WebDriverWait(driver, TIMEOUT).until(
        lambda browser: (
            kartu_rekomendasi(browser)
            if kartu_rekomendasi(browser).find_elements(
                By.XPATH, ".//button[normalize-space()='Catat']"
            )
            else False
        )
    )


def test_tc_pbi15_001_skor_energi_2_merekomendasikan_aktivitas_ringan(driver):
    """Energi 2/5 menampilkan rekomendasi mobilitas ringan."""
    buka_dashboard(driver, skor_energi=2)
    card = tunggu_rekomendasi(driver)

    assert "Kategori Ringan" in card.text
    assert re.search(r"stretch|jalan santai", card.text, re.IGNORECASE)


def test_tc_pbi15_002_skor_energi_3_merekomendasikan_aktivitas_sedang(driver):
    """Energi 3/5 mengikuti ekspektasi spreadsheet: rekomendasi aktivitas sedang."""
    buka_dashboard(driver, skor_energi=3)
    card = tunggu_rekomendasi(driver)

    assert "Kategori Sedang" in card.text
    assert re.search(
        r"bersepeda santai|senam aerobik ringan",
        card.text,
        re.IGNORECASE,
    )


def test_tc_pbi15_003_skor_energi_5_merekomendasikan_aktivitas_intens(driver):
    """Energi 5/5 menampilkan rekomendasi aktivitas intens."""
    buka_dashboard(driver, skor_energi=5)
    card = tunggu_rekomendasi(driver)

    assert "Kategori Berat" in card.text
    assert re.search(r"lari cepat|jogging|latihan beban|hiit", card.text, re.IGNORECASE)


def test_tc_pbi15_004_checkin_belum_diisi_meminta_pengguna_checkin_dulu(driver):
    """Tanpa skor Body Check, dashboard meminta Morning Check-in sebelum memberi saran."""
    buka_dashboard(driver)
    card = kartu_rekomendasi(driver)

    assert re.search(
        r"isi morning check.in|check.in pagi.*terlebih dahulu",
        card.text,
        re.IGNORECASE,
    )
    assert not card.find_elements(
        By.XPATH, ".//button[normalize-space()='Lakukan' or normalize-space()='Catat']"
    )


@pytest.mark.parametrize("tombol", ["Lakukan", "Catat"])
def test_tc_pbi15_005_pintasan_mengisi_form_pencatatan_aktivitas(driver, tombol):
    """Pintasan Lakukan dan Catat membuka form dengan aktivitas, durasi, dan MET terisi."""
    buka_dashboard(driver, skor_energi=2)
    card = tunggu_rekomendasi(driver)
    nama_aktivitas = card.find_element(By.TAG_NAME, "h3").text
    met_match = re.search(r"([\d.,]+)\s*MET", card.text, re.IGNORECASE)
    assert met_match, f"Nilai MET tidak ditemukan pada kartu:\n{card.text}"
    met_rekomendasi = float(met_match.group(1).replace(",", "."))

    card.find_element(
        By.XPATH, f".//button[normalize-space()='{tombol}']"
    ).click()

    WebDriverWait(driver, TIMEOUT).until(
        lambda browser: "/aktivitas-hidrasi?" in browser.current_url
    )
    form = WebDriverWait(driver, TIMEOUT).until(
        EC.visibility_of_element_located((By.ID, "catat-aktivitas"))
    )
    selected_activity = WebDriverWait(driver, TIMEOUT).until(
        lambda _: form.find_element(
            By.XPATH, ".//button[@aria-pressed='true']"
        )
    )
    duration = form.find_element(
        By.XPATH, ".//label[contains(., 'Durasi')]//input[@type='number']"
    )
    selected_met_match = re.search(
        r"([\d.,]+)\s*MET", selected_activity.text, re.IGNORECASE
    )

    assert nama_aktivitas in selected_activity.text
    assert duration.get_attribute("value") == "20"
    assert selected_met_match
    assert float(selected_met_match.group(1).replace(",", ".")) == pytest.approx(
        met_rekomendasi
    )
