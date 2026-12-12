from datetime import date, datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models.activity_log import ActivityLog
from app.models.body_weight_log import BodyWeightLog
from app.models.calorie_target import CalorieTarget
from app.models.daily_evaluation import DailyEvaluation
from app.models.food_log import FoodLog
from app.models.health_profile import HealthProfile
from app.models.water_log import WaterLog


@pytest.fixture
def analytics_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    previous_overrides = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    try:
        yield client, testing_session
    finally:
        app.dependency_overrides = previous_overrides
        engine.dispose()


def test_swagger_docs_and_openapi_expose_analytics_trends(analytics_client):
    client, _ = analytics_client

    docs_res = client.get("/docs")
    assert docs_res.status_code == 200
    assert "SwaggerUIBundle" in docs_res.text

    openapi_res = client.get("/openapi.json")
    assert openapi_res.status_code == 200
    schema = openapi_res.json()

    assert "/api/analytics/trends" in schema["paths"]
    get_op = schema["paths"]["/api/analytics/trends"]["get"]
    assert "Analytics & Progress" in get_op["tags"]
    assert "AnalyticsTrendsResponse" in schema["components"]["schemas"]

    param_names = {p["name"] for p in get_op["parameters"]}
    assert {"id_user", "period", "start_date", "end_date"}.issubset(param_names)


def test_analytics_trends_aggregates_weight_calories_and_hydration(analytics_client):
    client, session_factory = analytics_client

    with session_factory() as db:
        db.add(
            HealthProfile(
                id_user="1",
                berat_badan_awal_kg=66.0,
                target_berat_badan_kg=60.0,
                tujuan_kebugaran="lose",
                tingkat_aktivitas="sedang",
                persetujuan_personalisasi=True,
            )
        )
        db.add_all(
            [
                CalorieTarget(
                    id_user="1",
                    usia=24,
                    jenis_kelamin="perempuan",
                    tinggi_cm=162.0,
                    berat_kg=65.0,
                    tingkat_aktivitas="sedang",
                    faktor_aktivitas=1.55,
                    bmr_kcal_per_hari=1400.0,
                    tdee_kcal_per_hari=2170.0,
                    sasaran_kalori_kcal_per_hari=1800.0,
                    tujuan_kebugaran="lose",
                    tanggal_dibuat=datetime(2026, 10, 10, 1, 0, tzinfo=timezone.utc),
                ),
                CalorieTarget(
                    id_user="1",
                    usia=24,
                    jenis_kelamin="perempuan",
                    tinggi_cm=162.0,
                    berat_kg=64.2,
                    tingkat_aktivitas="sedang",
                    faktor_aktivitas=1.55,
                    bmr_kcal_per_hari=1390.0,
                    tdee_kcal_per_hari=2154.5,
                    sasaran_kalori_kcal_per_hari=1750.0,
                    tujuan_kebugaran="lose",
                    tanggal_dibuat=datetime(2026, 10, 12, 1, 0, tzinfo=timezone.utc),
                ),
            ]
        )
        db.add_all(
            [
                FoodLog(
                    id_user=1,
                    tanggal=date(2026, 10, 10),
                    slot_makan="Sarapan",
                    metode_input="katalog",
                    nama_makanan="Oatmeal",
                    kalori=500.0,
                    protein_g=20.0,
                    karbo_g=70.0,
                    lemak_g=12.0,
                ),
                FoodLog(
                    id_user=1,
                    tanggal=date(2026, 10, 10),
                    slot_makan="Makan siang",
                    metode_input="katalog",
                    nama_makanan="Ayam Bakar",
                    kalori=700.0,
                    protein_g=45.0,
                    karbo_g=60.0,
                    lemak_g=20.0,
                ),
                FoodLog(
                    id_user=1,
                    tanggal=date(2026, 10, 12),
                    slot_makan="Makan malam",
                    metode_input="quick_add",
                    nama_makanan="Salad",
                    kalori=600.0,
                    protein_g=30.0,
                    karbo_g=40.0,
                    lemak_g=18.0,
                ),
                # User 2 must be isolated
                FoodLog(
                    id_user=2,
                    tanggal=date(2026, 10, 10),
                    slot_makan="Sarapan",
                    metode_input="quick_add",
                    nama_makanan="Lain",
                    kalori=3000.0,
                    protein_g=100.0,
                    karbo_g=200.0,
                    lemak_g=90.0,
                ),
            ]
        )
        db.add_all(
            [
                ActivityLog(
                    id_user=1,
                    tanggal=date(2026, 10, 10),
                    nama_aktivitas="Lari Pagi",
                    durasi_menit=40,
                    waktu_mulai="07:00",
                    met=7.0,
                    kalori_terbakar=300.0,
                ),
                WaterLog(
                    id_user=1,
                    tanggal=date(2026, 10, 10),
                    waktu="08.00 WIB",
                    jumlah_ml=1500,
                ),
                WaterLog(
                    id_user=1,
                    tanggal=date(2026, 10, 10),
                    waktu="14.00 WIB",
                    jumlah_ml=1200,
                ),
                WaterLog(
                    id_user=1,
                    tanggal=date(2026, 10, 12),
                    waktu="09.00 WIB",
                    jumlah_ml=1000,
                ),
            ]
        )
        db.commit()

    res = client.get(
        "/api/analytics/trends",
        params={"id_user": 1, "start_date": "2026-10-10", "end_date": "2026-10-12"},
    )
    assert res.status_code == 200
    body = res.json()

    assert body["status"] == "success"
    assert body["id_user"] == 1
    assert body["period"] == "custom"
    assert body["total_days"] == 3
    assert body["has_data"] is True

    # Weight summary
    weight = body["ringkasan"]["berat_badan"]
    assert weight["berat_awal_kg"] == 66.0
    assert weight["berat_terakhir_kg"] == 66.0
    assert weight["target_berat_kg"] == 60.0
    assert weight["perubahan_periode_kg"] == -0.8
    assert weight["perubahan_dari_awal_kg"] == 0.0
    assert weight["sisa_menuju_target_kg"] == 6.0
    assert weight["persentase_progres_tujuan"] == 0.0
    assert weight["arah_tren"] == "menurun"
    assert weight["jumlah_catatan"] == 2
    assert len(body["riwayat_berat_badan"]) == 2

    # Calorie summary: Oct 10 (1200) and Oct 12 (600) => avg 900.0
    cal = body["ringkasan"]["kalori"]
    assert cal["total_kalori_masuk"] == 1800.0
    assert cal["rerata_kalori_masuk"] == 900.0
    assert cal["total_kalori_terbakar"] == 300.0
    assert cal["rerata_kalori_terbakar"] == 300.0
    assert cal["hari_tercatat"] == 2
    assert cal["hari_aktivitas_tercatat"] == 1

    # Daily breakdown check
    day10, day11, day12 = body["tren_harian"]
    assert day10["tanggal"] == "2026-10-10"
    assert day10["berat_badan_kg"] == 65.0
    assert day10["kalori_masuk"] == 1200.0
    assert day10["kalori_terbakar"] == 300.0
    assert day10["kalori_bersih"] == 900.0
    assert day10["target_kalori"] == 1800.0
    assert day10["air_masuk_ml"] == 2700
    assert day10["target_air_dasar_ml"] == round(35 * 66.0)
    assert day10["bonus_air_olahraga_ml"] == 400
    assert day10["target_air_ml"] == round(35 * 66.0) + 400
    assert day10["ada_catatan_aktivitas"] is True

    assert day11["tanggal"] == "2026-10-11"
    assert day11["berat_badan_kg"] is None
    assert day11["ada_catatan_berat"] is False
    assert day11["ada_catatan_aktivitas"] is False
    assert day11["kalori_masuk"] == 0.0
    assert day11["air_masuk_ml"] == 0

    assert day12["tanggal"] == "2026-10-12"
    assert day12["berat_badan_kg"] == 64.2
    assert day12["target_kalori"] == 1750.0
    assert day12["air_masuk_ml"] == 1000
    assert day12["target_air_dasar_ml"] == round(35 * 66.0)
    assert day12["bonus_air_olahraga_ml"] == 0


def test_analytics_trends_falls_back_to_daily_evaluation_when_no_raw_logs(analytics_client):
    client, session_factory = analytics_client

    with session_factory() as db:
        db.add(
            DailyEvaluation(
                id_user=5,
                tanggal_evaluasi=date(2026, 10, 15),
                target_energi_dasar=1850.0,
                kalori_olahraga=220.0,
                target_energi=2070.0,
                aktual_energi=1900.0,
                aktual_protein=110.0,
                aktual_karbo=200.0,
                aktual_lemak=55.0,
                target_air_dasar=2100.0,
                bonus_air_olahraga=400.0,
                target_air=2500.0,
                aktual_air=2250.0,
            )
        )
        db.commit()

    res = client.get(
        "/api/analytics/trends",
        params={"id_user": 5, "start_date": "2026-10-15", "end_date": "2026-10-15"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["has_data"] is True

    point = body["tren_harian"][0]
    assert point["kalori_masuk"] == 1900.0
    assert point["kalori_terbakar"] == 220.0
    assert point["target_kalori"] == 1850.0
    assert point["air_masuk_ml"] == 2250
    assert point["target_air_ml"] == 2500
    assert point["persentase_hidrasi"] == 90.0


def test_body_check_weight_is_aggregated_with_authenticated_profile(analytics_client):
    client, session_factory = analytics_client
    with session_factory() as db:
        db.add(
            HealthProfile(
                id_user="fitbite-user-uuid",
                berat_badan_awal_kg=72.0,
                target_berat_badan_kg=65.0,
                tujuan_kebugaran="lose",
                tingkat_aktivitas="sedang",
                persetujuan_personalisasi=True,
            )
        )
        db.commit()

    body_check_res = client.post(
        "/api/body-check",
        json={
            "id_user": 17,
            "tanggal": "2026-10-19",
            "weight": 70.5,
            "sleepDuration": 7.5,
            "sleepQuality": "Nyenyak",
            "energyLevel": 4,
            "plannedIntensity": "Tinggi",
        },
    )
    assert body_check_res.status_code == 200
    assert body_check_res.json()["id_body_weight_log"] > 0

    updated_body_check_res = client.post(
        "/api/body-check",
        json={"id_user": 17, "tanggal": "2026-10-19", "weight": 69.5},
    )
    assert updated_body_check_res.status_code == 200
    assert (
        updated_body_check_res.json()["id_body_weight_log"]
        == body_check_res.json()["id_body_weight_log"]
    )

    trends_res = client.get(
        "/api/analytics/trends",
        params={
            "id_user": 17,
            "profile_user_id": "fitbite-user-uuid",
            "start_date": "2026-10-19",
            "end_date": "2026-10-19",
        },
    )
    assert trends_res.status_code == 200
    body = trends_res.json()

    assert body["has_data"] is True
    assert body["ringkasan"]["berat_badan"]["target_berat_kg"] == 65.0
    assert body["tren_harian"][0]["berat_badan_kg"] == 69.5
    assert body["tren_harian"][0]["target_air_dasar_ml"] == round(35 * 69.5)
    assert body["riwayat_berat_badan"][0]["sumber"] == "body_check"


def test_body_check_loads_and_updates_all_fields_by_selected_date(analytics_client):
    client, _ = analytics_client
    payload = {
        "id_user": 21,
        "tanggal": "2026-10-19",
        "weight": 70.5,
        "sleepDuration": 7.5,
        "sleepQuality": "Nyenyak",
        "energyLevel": 4,
        "plannedIntensity": "Tinggi",
    }

    saved = client.post("/api/body-check", json=payload)
    assert saved.status_code == 200
    assert saved.json()["success"] is True

    loaded = client.get(
        "/api/body-check/21",
        params={"tanggal": "2026-10-19"},
    )
    assert loaded.status_code == 200
    assert loaded.json()["data"] == {
        "id_body_weight_log": saved.json()["id_body_weight_log"],
        "tanggal": "2026-10-19",
        "weight": 70.5,
        "sleepDuration": 7.5,
        "sleepQuality": "Nyenyak",
        "energyLevel": 4,
        "plannedIntensity": "Tinggi",
    }

    other_day = client.get(
        "/api/body-check/21",
        params={"tanggal": "2026-10-18"},
    )
    assert other_day.status_code == 200
    assert other_day.json()["data"] is None

    payload["weight"] = 69.5
    updated = client.post("/api/body-check", json=payload)
    assert updated.status_code == 200
    assert updated.json()["id_body_weight_log"] == saved.json()["id_body_weight_log"]

    loaded_updated = client.get(
        "/api/body-check/21",
        params={"tanggal": "2026-10-19"},
    )
    assert loaded_updated.json()["data"]["weight"] == 69.5


def test_analytics_uses_health_profile_weight_without_body_check(analytics_client):
    client, session_factory = analytics_client
    with session_factory() as db:
        db.add(
            HealthProfile(
                id_user="22",
                berat_badan_awal_kg=72.0,
                target_berat_badan_kg=65.0,
                tujuan_kebugaran="lose",
                tingkat_aktivitas="sedang",
                persetujuan_personalisasi=True,
            )
        )
        db.add(
            BodyWeightLog(
                id_user=22,
                tanggal=date(2026, 10, 10),
                berat_kg=68.5,
            )
        )
        db.commit()

    response = client.get(
        "/api/analytics/trends",
        params={
            "id_user": 22,
            "start_date": "2026-10-19",
            "end_date": "2026-10-19",
        },
    )
    assert response.status_code == 200
    body = response.json()

    weight_summary = body["ringkasan"]["berat_badan"]
    assert weight_summary["berat_terakhir_kg"] == 72.0
    assert weight_summary["persentase_progres_tujuan"] == 0.0
    assert body["tren_harian"][0]["berat_badan_kg"] is None
    assert body["tren_harian"][0]["target_air_dasar_ml"] == 2520
    assert body["tren_harian"][0]["ada_catatan_berat"] is False


def test_analytics_trends_period_preset_and_empty_user(analytics_client):
    client, _ = analytics_client

    res = client.get(
        "/api/analytics/trends",
        params={"id_user": 999, "period": "7d", "end_date": "2026-10-19"},
    )
    assert res.status_code == 200
    body = res.json()

    assert body["period"] == "7d"
    assert body["start_date"] == "2026-10-13"
    assert body["end_date"] == "2026-10-19"
    assert body["total_days"] == 7
    assert body["has_data"] is False
    assert body["riwayat_berat_badan"] == []
    assert body["ringkasan"]["berat_badan"]["arah_tren"] == "belum_cukup_data"
    assert body["ringkasan"]["kalori"]["rerata_kalori_masuk"] == 0.0
    assert body["ringkasan"]["hidrasi"]["rerata_persentase_hidrasi"] == 0.0


def test_analytics_trends_validation_errors(analytics_client):
    client, _ = analytics_client

    res_inverted = client.get(
        "/api/analytics/trends",
        params={"start_date": "2026-10-20", "end_date": "2026-10-10"},
    )
    assert res_inverted.status_code == 400

    res_too_long = client.get(
        "/api/analytics/trends",
        params={"start_date": "2025-01-01", "end_date": "2026-12-31"},
    )
    assert res_too_long.status_code == 400

    res_bad_period = client.get(
        "/api/analytics/trends",
        params={"period": "90d"},
    )
    assert res_bad_period.status_code == 422

    res_bad_user = client.get(
        "/api/analytics/trends",
        params={"id_user": 0},
    )
    assert res_bad_user.status_code == 422
