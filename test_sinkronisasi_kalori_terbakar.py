"""
Pengujian E2E PBI-16 / UC-19: Sinkronisasi Kalori Terbakar.
Halaman : /dashboard-hari-ini dan /aktivitas-hidrasi
Kasus   : TC-PBI16-001 sampai TC-PBI16-005

Jalankan frontend dan backend lokal, lalu:
    .venv\\Scripts\\python.exe -m pytest test_sinkronisasi_kalori_terbakar.py -v
"""

import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


FRONTEND_URL = "http://localhost:5173"
API_URL = "http://localhost:8000"
DASHBOARD_URL = f"{FRONTEND_URL}/dashboard-hari-ini"
ACTIVITY_URL = f"{FRONTEND_URL}/aktivitas-hidrasi"
TIMEOUT = 15
REPO_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = REPO_DIR / "fitbite-frontend"
BACKEND_DIR = REPO_DIR / "fitbite-backend"
INITIAL_REMAINING_CALORIES = 500
SWIMMING_CALORIES = 250
SWIMMING_WEIGHT_KG = 79.36507936507936


def _http_json(path, method="GET", payload=None):
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        f"{API_URL}{path}",
        data=body,
        headers={"Content-Type": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode("utf-8"))


def _require_success(path, method="GET", payload=None, expected_status=200):
    status_code, body = _http_json(path, method, payload)
    assert status_code == expected_status, (
        f"{method} {path} menghasilkan HTTP {status_code}: {body}"
    )
    return body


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
    started_processes = []
    try:
        if _http_status(FRONTEND_URL) != 200:
            node = shutil.which("node")
            vite = FRONTEND_DIR / "node_modules" / "vite" / "bin" / "vite.js"
            if not node or not vite.is_file():
                pytest.fail(
                    "Frontend belum aktif dan Node.js/Vite tidak ditemukan. "
                    "Pastikan fitbite-frontend/node_modules sudah terpasang."
                )
            process = subprocess.Popen(
                [
                    node,
                    str(vite),
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "5173",
                ],
                cwd=str(FRONTEND_DIR),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.STDOUT,
            )
            started_processes.append(("Vite", process))

        if _http_status(f"{API_URL}/docs") != 200:
            backend_python = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
            python = (
                str(backend_python)
                if backend_python.is_file()
                else sys.executable
            )
            process = subprocess.Popen(
                [
                    python,
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "8000",
                ],
                cwd=str(BACKEND_DIR),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.STDOUT,
            )
            started_processes.append(("FastAPI", process))

        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            for name, process in started_processes:
                if process.poll() is not None:
                    pytest.fail(
                        f"{name} berhenti saat startup (exit code "
                        f"{process.returncode}). Periksa konfigurasi backend "
                        "dan fitbite-backend/.env."
                    )

            if (
                _http_status(FRONTEND_URL) == 200
                and _http_status(f"{API_URL}/docs") == 200
            ):
                break
            time.sleep(0.5)
        else:
            pytest.fail(
                "Frontend/backend tidak siap setelah 45 detik. "
                "Periksa port 5173/8000 dan konfigurasi fitbite-backend/.env."
            )

        yield
    finally:
        for _, process in reversed(started_processes):
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


@pytest.fixture
def scenario():
    user_id = secrets.randbelow(1_500_000_000) + 500_000_000
    today = date.today()
    yesterday = today - timedelta(days=1)
    food = _require_success(
        "/api/food-logs/quick-add",
        method="POST",
        expected_status=201,
        payload={
            "id_user": user_id,
            "tanggal": today.isoformat(),
            "slot_makan": "Sarapan",
            "nama_makanan": "Baseline uji sinkronisasi kalori",
            "kalori": 1060,
            "estimasi_gram": 100,
        },
    )["data"]
    test_scenario = {
        "user_id": user_id,
        "today": today,
        "yesterday": yesterday,
        "activity_ids": [],
        "food_id": food["id_food_log"],
    }

    try:
        dashboard = _require_success(
            f"/api/dashboard/today?id_user={user_id}&tanggal={today.isoformat()}"
        )
        assert dashboard["energi"]["sisa_kalori"] == INITIAL_REMAINING_CALORIES
        yield test_scenario
    finally:
        for target_date in (today, yesterday):
            logs = _require_success(
                f"/api/activity-logs/{user_id}?tanggal={target_date.isoformat()}"
            )
            test_scenario["activity_ids"].extend(
                item["id_activity_log"] for item in logs["data"]
            )
        for activity_id in set(test_scenario["activity_ids"]):
            status_code, body = _http_json(
                f"/api/activity-logs/{activity_id}", method="DELETE"
            )
            assert status_code in (200, 404), (
                f"Gagal membersihkan aktivitas uji {activity_id}: {body}"
            )

        status_code, body = _http_json(
            f"/api/food-logs/{test_scenario['food_id']}", method="DELETE"
        )
        assert status_code in (200, 404), (
            f"Gagal membersihkan makanan uji: {body}"
        )


@pytest.fixture
def driver(scenario):
    options = webdriver.ChromeOptions()
    if os.getenv("HEADLESS") == "1":
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1366,900")

    try:
        browser = webdriver.Chrome(options=options)
    except Exception as error:
        pytest.skip(f"Chrome WebDriver tidak tersedia: {error}")

    browser.get(FRONTEND_URL)
    browser.execute_script(
        """
        const userId = String(arguments[0]);
        localStorage.setItem("fitbite_token", "e2e-test-token");
        localStorage.setItem("fitbite_user", JSON.stringify({
          id_user: userId,
          nama: "Pengguna Uji",
          email: `test-${userId}@example.test`,
          role: "user",
          profile_complete: true
        }));
        localStorage.setItem("fitbite_role", "user");
        localStorage.setItem(
          `fitbite_berat_badan_kg_${userId}`,
          String(arguments[1])
        );
        """,
        scenario["user_id"],
        SWIMMING_WEIGHT_KG,
    )
    yield browser
    browser.quit()


def _open_dashboard(driver):
    driver.get(DASHBOARD_URL)
    WebDriverWait(driver, TIMEOUT).until(
        EC.visibility_of_element_located(
            (By.XPATH, "//strong[contains(., 'Hari ini')]")
        )
    )


def _open_activity(driver):
    driver.get(ACTIVITY_URL)
    WebDriverWait(driver, TIMEOUT).until(
        EC.visibility_of_element_located(
            (By.XPATH, "//h1[contains(., 'Bergerak cukup')]")
        )
    )


def _remaining_calories(driver):
    return driver.find_element(
        By.XPATH,
        "//span[normalize-space()='kkal tersisa']/preceding-sibling::strong[1]",
    ).text


def _burned_calories(driver):
    return driver.find_element(
        By.XPATH,
        "//p[normalize-space()='Terbakar']/following-sibling::p[1]",
    ).text


def _activity_burned_summary(driver):
    card = driver.find_element(
        By.XPATH,
        "//article[.//span[normalize-space()='Energi terbakar']]",
    )
    return card.find_element(By.TAG_NAME, "strong").text


def _create_swimming_log(driver, scenario):
    _open_activity(driver)
    previous_count = _require_success(
        f"/api/activity-logs/{scenario['user_id']}?tanggal={scenario['today'].isoformat()}"
    )["count"]

    swimming_button = driver.find_element(
        By.XPATH, "//button[.//span[normalize-space()='Berenang']]"
    )
    driver.execute_script(
        "arguments[0].scrollIntoView({block: 'center'});", swimming_button
    )
    swimming_button.click()

    duration = driver.find_element(
        By.XPATH, "//label[contains(., 'Durasi')]//input[@type='number']"
    )
    duration.clear()
    duration.send_keys("30")

    preview = WebDriverWait(driver, TIMEOUT).until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, "[role='status']"))
    )
    assert f"{SWIMMING_CALORIES} kkal" in preview.text

    driver.find_element(
        By.XPATH, "//button[contains(normalize-space(), 'Simpan aktivitas')]"
    ).click()

    def saved_log(_):
        logs = _require_success(
            f"/api/activity-logs/{scenario['user_id']}?tanggal={scenario['today'].isoformat()}"
        )
        return logs if logs["count"] == previous_count + 1 else False

    updated_logs = WebDriverWait(driver, TIMEOUT).until(saved_log)
    new_log = updated_logs["data"][-1]
    scenario["activity_ids"].append(new_log["id_activity_log"])
    assert new_log["nama_aktivitas"] == "Berenang"
    assert new_log["kalori_terbakar"] == pytest.approx(SWIMMING_CALORIES)
    return new_log


def _open_dashboard_tab(driver):
    driver.execute_script("window.open(arguments[0], '_blank');", DASHBOARD_URL)
    driver.switch_to.window(driver.window_handles[-1])
    WebDriverWait(driver, TIMEOUT).until(
        EC.visibility_of_element_located(
            (By.XPATH, "//strong[contains(., 'Hari ini')]")
        )
    )


def test_tc_pbi16_001_catat_olahraga_menambah_kuota_dashboard(driver, scenario):
    """Berenang 30 menit menambah sisa kuota harian dari 500 menjadi 750 kkal."""
    _create_swimming_log(driver, scenario)
    _open_dashboard(driver)

    WebDriverWait(driver, TIMEOUT).until(
        lambda browser: _remaining_calories(browser) == "750"
    )
    assert _burned_calories(driver) == "250"


def test_tc_pbi16_002_hapus_log_mengembalikan_kuota_dashboard(driver, scenario):
    """Menghapus olahraga 250 kkal mengembalikan kuota dari 750 ke 500 kkal."""
    log = _create_swimming_log(driver, scenario)
    activity_tab = driver.current_window_handle
    _open_dashboard_tab(driver)
    WebDriverWait(driver, TIMEOUT).until(
        lambda browser: _remaining_calories(browser) == "750"
    )
    dashboard_tab = driver.current_window_handle

    driver.switch_to.window(activity_tab)
    row = driver.find_element(
        By.XPATH,
        "//section[.//h2[normalize-space()='Gerak hari ini']]"
        f"//div[.//strong[normalize-space()='{log['nama_aktivitas']}']]",
    )
    row.find_element(By.XPATH, ".//button[contains(., 'Hapus')]").click()
    WebDriverWait(driver, TIMEOUT).until(EC.alert_is_present()).accept()
    WebDriverWait(driver, TIMEOUT).until(
        lambda _: _require_success(
            f"/api/activity-logs/{scenario['user_id']}?tanggal={scenario['today'].isoformat()}"
        )["count"]
        == 0
    )

    driver.switch_to.window(dashboard_tab)
    WebDriverWait(driver, TIMEOUT).until(
        lambda browser: _remaining_calories(browser) == "500"
    )
    assert _burned_calories(driver) == "0"


def test_tc_pbi16_003_dashboard_memperbarui_kuota_tanpa_refresh(driver, scenario):
    """Dashboard yang sudah terbuka memperbarui kuota setelah olahraga dicatat."""
    _open_dashboard(driver)
    assert _remaining_calories(driver) == "500"
    dashboard_tab = driver.current_window_handle
    document_started = driver.execute_script("return performance.timeOrigin")

    driver.execute_script("window.open(arguments[0], '_blank');", ACTIVITY_URL)
    driver.switch_to.window(driver.window_handles[-1])
    _create_swimming_log(driver, scenario)
    driver.switch_to.window(dashboard_tab)

    WebDriverWait(driver, TIMEOUT).until(
        lambda browser: _remaining_calories(browser) == "750"
    )
    assert _burned_calories(driver) == "250"
    assert driver.execute_script("return performance.timeOrigin") == document_started


def test_tc_pbi16_004_akumulasi_aktivitas_desimal_tidak_drift(driver, scenario):
    """Akumulasi 125,5 + 200,2 + 74,3 tetap tepat 400 kkal."""
    for name, calories in (
        ("Aktivitas desimal A", 125.5),
        ("Aktivitas desimal B", 200.2),
        ("Aktivitas desimal C", 74.3),
    ):
        created = _require_success(
            "/api/activity-logs",
            method="POST",
            expected_status=201,
            payload={
                "id_user": scenario["user_id"],
                "tanggal": scenario["today"].isoformat(),
                "nama_aktivitas": name,
                "durasi_menit": 30,
                "waktu_mulai": "09:00",
                "met": 6,
                "kalori_terbakar": calories,
            },
        )
        scenario["activity_ids"].append(created["data"]["id_activity_log"])

    dashboard_data = _require_success(
        f"/api/dashboard/today?id_user={scenario['user_id']}&tanggal={scenario['today'].isoformat()}"
    )
    assert dashboard_data["energi"]["kalori_terbakar"] == pytest.approx(400.0)
    assert dashboard_data["energi"]["sisa_kalori"] == pytest.approx(900.0)

    _open_activity(driver)
    WebDriverWait(driver, TIMEOUT).until(
        lambda browser: _activity_burned_summary(browser) == "400 kkal"
    )
    _open_dashboard(driver)
    assert _burned_calories(driver) == "400"
    assert _remaining_calories(driver) == "900"


def test_tc_pbi16_005_log_hari_kemarin_tidak_mengubah_kuota_hari_ini(
    driver, scenario
):
    """Aktivitas tanggal kemarin tidak dihitung pada kuota kalori hari ini."""
    created = _require_success(
        "/api/activity-logs",
        method="POST",
        expected_status=201,
        payload={
            "id_user": scenario["user_id"],
            "tanggal": scenario["yesterday"].isoformat(),
            "nama_aktivitas": "Aktivitas tanggal kemarin",
            "durasi_menit": 30,
            "waktu_mulai": "09:00",
            "met": 6,
            "kalori_terbakar": 250,
        },
    )
    scenario["activity_ids"].append(created["data"]["id_activity_log"])

    _open_activity(driver)
    assert "Belum ada aktivitas tersimpan untuk tanggal ini." in driver.page_source
    _open_dashboard(driver)
    assert _remaining_calories(driver) == "500"
    assert _burned_calories(driver) == "0"

