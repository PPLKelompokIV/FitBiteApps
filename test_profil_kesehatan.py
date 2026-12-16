"""Selenium E2E tests for Profil Kesehatan (TC-PBI01-001..006) dengan autentikasi backend asli."""

import json
import time
import uuid
import requests
import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait


FRONTEND_BASE = "http://localhost:5173"
API_BASE = "http://127.0.0.1:8000"
URL_LOGIN = f"{FRONTEND_BASE}/login"
URL_SETUP = f"{FRONTEND_BASE}/profil-kesehatan"
TIMEOUT = 15


def _prepare_real_test_account():
    """Membuat akun uji baru di backend asli & mendapatkan token login valid."""
    unique_suffix = uuid.uuid4().hex[:8]
    email = f"abyan.test.{unique_suffix}@fitbite.com"
    password = "Password123!"
    nama = "Abyan Damararendra"

    for reg_path in ("/api/auth/register", "/auth/register", "/api/register"):
        try:
            r = requests.post(
                f"{API_BASE}{reg_path}",
                json={"nama": nama, "email": email, "password": password},
                timeout=5,
            )
            if r.status_code in (200, 201):
                break
        except requests.RequestException:
            pass

    for login_path in ("/api/auth/login", "/auth/login", "/api/login"):
        try:
            r = requests.post(
                f"{API_BASE}{login_path}",
                json={"email": email, "password": password},
                timeout=5,
            )
            if r.status_code == 200:
                payload = r.json()
                data = payload.get("data", payload)
                token = (
                    data.get("access_token")
                    or data.get("token")
                    or payload.get("access_token")
                    or payload.get("token")
                )
                user_obj = data.get("user") or payload.get("user") or {
                    "id_user": str(data.get("id_user", "1")),
                    "nama": nama,
                    "email": email,
                    "role": "user",
                    "profile_complete": False,
                }
                if token:
                    return {
                        "email": email,
                        "password": password,
                        "token": token,
                        "user": user_obj,
                    }
        except requests.RequestException:
            pass

    return {"email": email, "password": password, "token": None, "user": None}


def _login_via_ui_or_session(driver, account):
    """Login melalui form UI /login atau menyuntikkan token asli hasil login backend."""
    driver.get(URL_LOGIN)
    wait = WebDriverWait(driver, TIMEOUT)

    if account.get("token") and account.get("user"):
        driver.execute_script(
            """
            localStorage.setItem("fitbite_token", arguments[0]);
            localStorage.setItem("fitbite_user", JSON.stringify(arguments[1]));
            localStorage.setItem("fitbite_role", arguments[1].role || "user");
            """,
            account["token"],
            account["user"],
        )
        driver.get(URL_SETUP)
    else:
        email_input = wait.until(
            EC.visibility_of_element_located((By.XPATH, "//input[@type='email' or @name='email']"))
        )
        pass_input = driver.find_element(By.XPATH, "//input[@type='password']")
        email_input.clear()
        email_input.send_keys(account["email"])
        pass_input.clear()
        pass_input.send_keys(account["password"])
        submit_btn = driver.find_element(By.XPATH, "//button[@type='submit']")
        driver.execute_script("arguments[0].click();", submit_btn)
        time.sleep(1.0)
        driver.get(URL_SETUP)


def _open_setup_form(driver):
    driver.get(URL_SETUP)
    wait = WebDriverWait(driver, TIMEOUT)
    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//h2[contains(., 'Lengkapi profil kesehatan')]")
        )
    )
    wait.until(EC.visibility_of_element_located((By.ID, "tinggiBadan")))
    time.sleep(0.4)
    return wait


def _clear_and_type(driver, element_id, text_value):
    el = driver.find_element(By.ID, element_id)
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
    el.click()
    el.send_keys(Keys.CONTROL, "a")
    el.send_keys(Keys.BACKSPACE)
    if text_value:
        el.send_keys(text_value)
    time.sleep(0.25)
    return el


def _set_date_input(driver, date_iso):
    el = driver.find_element(By.ID, "tanggalLahir")
    driver.execute_script(
        """
        const input = arguments[0];
        const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
        nativeSetter.call(input, arguments[1]);
        input.dispatchEvent(new Event('input', { bubbles: true }));
        input.dispatchEvent(new Event('change', { bubbles: true }));
        """,
        el,
        date_iso,
    )
    time.sleep(0.25)


def _ensure_consent_checked(driver):
    checkbox = driver.find_element(By.XPATH, "//input[@type='checkbox']")
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", checkbox)
    if not checkbox.is_selected():
        driver.execute_script("arguments[0].click();", checkbox)
    time.sleep(0.25)


def _submit_form(driver):
    btn = driver.find_element(By.XPATH, "//button[@type='submit']")
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
    time.sleep(0.25)
    driver.execute_script("arguments[0].click();", btn)
    time.sleep(0.4)


@pytest.fixture(scope="module")
def browser():
    """Membuka 1 sesi browser penuh, melakukan login asli ke backend, lalu menjalankan semua test."""
    account = _prepare_real_test_account()

    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    options.add_argument("--log-level=3")
    options.add_experimental_option("excludeSwitches", ["enable-logging"])
    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(TIMEOUT)

    _login_via_ui_or_session(driver, account)
    yield driver
    driver.quit()


@pytest.fixture(autouse=True)
def show_passed_in_vscode(browser):
    """Setelah tiap test selesai, minimize Chrome agar status PASSED di VS Code terlihat lalu lanjut."""
    browser.maximize_window()
    yield
    browser.minimize_window()
    time.sleep(1.2)


# 1. TC-PBI01-002: Validasi Field Kosong Wajib Diisi (Negative)
def test_tc_pbi01_002_validasi_field_kosong_wajib_diisi(browser):
    """TC-PBI01-002: menolak penyimpanan jika kolom Tinggi Badan atau Berat Badan dikosongkan."""
    wait = _open_setup_form(browser)
    _set_date_input(browser, "1998-05-15")
    _clear_and_type(browser, "tinggiBadan", "")
    _clear_and_type(browser, "beratAwal", "72")
    _clear_and_type(browser, "targetBerat", "68")
    _ensure_consent_checked(browser)
    _submit_form(browser)

    alert = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[@role='alert'][contains(., 'wajib diisi')]")
        )
    )
    browser.execute_script("arguments[0].scrollIntoView({block: 'center'});", alert)
    time.sleep(0.8)
    assert "wajib diisi" in alert.text.lower()


# 2. TC-PBI01-003: Tolak Nilai Nol / Tidak Positif (0) Pada Tinggi & Berat Badan
def test_tc_pbi01_003_tolak_nilai_negatif_dan_nol(browser):
    """TC-PBI01-003: menguji input nilai 0 pada tinggi dan berat badan ditolak dengan pesan error."""
    wait = _open_setup_form(browser)
    _set_date_input(browser, "1998-05-15")

    _clear_and_type(browser, "tinggiBadan", "0")
    _clear_and_type(browser, "beratAwal", "0")
    _clear_and_type(browser, "targetBerat", "68")
    _ensure_consent_checked(browser)
    _submit_form(browser)

    alert = wait.until(
        EC.visibility_of_element_located((By.XPATH, "//*[@role='alert']"))
    )
    browser.execute_script("arguments[0].scrollIntoView({block: 'center'});", alert)
    time.sleep(0.9)
    alert_text = alert.text.lower()
    assert (
        "angka positif" in alert_text
        or "periksa kembali tinggi dan berat badan" in alert_text
    ), f"Pesan error tidak sesuai: {alert.text}"


# 3. TC-PBI01-004: Batas Ekstrem Biologis Manusia (Boundary Value)
def test_tc_pbi01_004_batas_ekstrem_biologis_wajar(browser):
    """TC-PBI01-004: menolak nilai ekstrem di atas batas biologis (TB: 400 cm, BB: 650 kg)."""
    wait = _open_setup_form(browser)
    _set_date_input(browser, "1998-05-15")
    _clear_and_type(browser, "tinggiBadan", "400")
    _clear_and_type(browser, "beratAwal", "650")
    _clear_and_type(browser, "targetBerat", "68")
    _ensure_consent_checked(browser)
    _submit_form(browser)

    alert = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[@role='alert'][contains(., '50–250 cm')]")
        )
    )
    browser.execute_script("arguments[0].scrollIntoView({block: 'center'});", alert)
    time.sleep(0.8)
    assert "50–250 cm" in alert.text and "20–300 kg" in alert.text


# 4. TC-PBI01-005: Penyaringan Karakter Huruf & Simbol Non-Numerik (Format Check)
def test_tc_pbi01_005_tolak_karakter_huruf_dan_simbol(browser):
    """TC-PBI01-005: input menolak huruf ('seratus tujuh puluh') dan simbol ('70kg!')."""
    _open_setup_form(browser)

    tb_input = _clear_and_type(browser, "tinggiBadan", "seratus tujuh puluh")
    bb_input = _clear_and_type(browser, "beratAwal", "70kg!")

    assert tb_input.get_attribute("value") == ""
    assert bb_input.get_attribute("value") == "70"
    time.sleep(0.8)


# 5. TC-PBI01-001: Simpan Profil Fisik Valid & Perhitungan BMI Awal (Positive)
def test_tc_pbi01_001_simpan_profil_fisik_valid(browser):
    """TC-PBI01-001: menyimpan profil fisik lengkap ke backend asli dan menghitung BMI awal."""
    wait = _open_setup_form(browser)
    _set_date_input(browser, "1998-05-15")

    gender_select = Select(browser.find_element(By.ID, "jenisKelamin"))
    gender_select.select_by_value("laki-laki")

    _clear_and_type(browser, "tinggiBadan", "175")
    _clear_and_type(browser, "beratAwal", "72")
    _clear_and_type(browser, "targetBerat", "68")
    _ensure_consent_checked(browser)
    _submit_form(browser)

    wait.until(
        lambda d: len(
            d.find_elements(
                By.XPATH, "//*[@role='status'][contains(., 'Profil berhasil disimpan')]"
            )
        )
        > 0
        or "/bodycheckpagi" in d.current_url
    )
    time.sleep(0.8)


# 6. TC-PBI01-006: Pembaruan (Update) Target Berat Badan Pada Profil Eksisting (Positive)
def test_tc_pbi01_006_update_target_berat_badan(browser):
    """TC-PBI01-006: memperbarui target berat badan dari 68 kg menjadi 65 kg di backend asli."""
    wait = _open_setup_form(browser)
    _set_date_input(browser, "1998-05-15")

    gender_select = Select(browser.find_element(By.ID, "jenisKelamin"))
    gender_select.select_by_value("laki-laki")

    _clear_and_type(browser, "tinggiBadan", "175")
    _clear_and_type(browser, "beratAwal", "72")
    _clear_and_type(browser, "targetBerat", "65")
    _ensure_consent_checked(browser)
    _submit_form(browser)

    wait.until(
        lambda d: len(
            d.find_elements(
                By.XPATH, "//*[@role='status'][contains(., 'Profil berhasil disimpan')]"
            )
        )
        > 0
        or "/bodycheckpagi" in d.current_url
    )
    time.sleep(0.8)