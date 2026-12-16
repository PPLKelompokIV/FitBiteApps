from datetime import date

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.activity_log import ActivityLog
from app.models.body_weight_log import BodyWeightLog
from app.models.calorie_target import CalorieTarget
from app.models.daily_evaluation import DailyEvaluation
from app.models.food_log import FoodLog
from app.models.health_profile import HealthProfile
from app.models.notification import Notification
from app.models.water_log import WaterLog
from app.routers import activity_logs, evaluations


def test_application_entrypoints_expose_integrated_apis():
    import main
    from app.main import app

    paths = app.openapi()["paths"]
    assert main.app is app
    assert "/api/food-logs" in paths
    assert "/api/water-logs/{id_user}" in paths
    assert "/api/activity-logs" in paths
    assert "/api/activities/log" in paths
    assert "/api/evaluations/trigger" in paths
    assert "/api/evaluations/scheduler/status" in paths


@pytest.fixture
def api():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = test_session()
        try:
            yield db
        finally:
            db.close()

    test_app = FastAPI()
    test_app.include_router(activity_logs.router)
    test_app.include_router(activity_logs.activities_router)
    test_app.include_router(evaluations.router)
    test_app.dependency_overrides[get_db] = override_get_db

    with TestClient(test_app) as client:
        yield client, test_session

    engine.dispose()


def test_manual_evaluation_aggregates_saved_logs_and_notifies(api):
    client, test_session = api
    target_date = date(2026, 10, 18)
    with test_session() as db:
        db.add(
            FoodLog(
                id_user=1,
                tanggal=target_date,
                slot_makan="Sarapan",
                metode_input="katalog",
                nama_makanan="Oat",
                kalori=1200,
                protein_g=45,
                karbo_g=130,
                lemak_g=30,
            )
        )
        db.add(
            FoodLog(
                id_user=1,
                tanggal=target_date,
                slot_makan="Camilan",
                metode_input="katalog",
                nama_makanan="Pisang",
                kalori=200,
                protein_g=3,
                karbo_g=50,
                lemak_g=1,
            )
        )
        db.add(
            FoodLog(
                id_user=1,
                tanggal=date(2026, 10, 19),
                slot_makan="Sarapan",
                metode_input="katalog",
                nama_makanan="Log tanggal lain",
                kalori=5000,
                protein_g=500,
                karbo_g=500,
                lemak_g=500,
            )
        )
        db.add(
            WaterLog(
                id_user=1,
                tanggal=target_date,
                waktu="09.00 WIB",
                jumlah_ml=1200,
            )
        )
        db.add(
            WaterLog(
                id_user=1,
                tanggal=target_date,
                waktu="12.00 WIB",
                jumlah_ml=500,
            )
        )
        db.add(
            ActivityLog(
                id_user=1,
                tanggal=target_date,
                nama_aktivitas="Bersepeda",
                durasi_menit=30,
                waktu_mulai="16:00",
                met=6,
                kalori_terbakar=250,
            )
        )
        db.commit()

    response = client.post(
        "/api/evaluations/trigger",
        json={"id_user": 1, "tanggal": target_date.isoformat()},
    )

    assert response.status_code == 200
    payload = response.json()
    evaluation = payload["data"]
    assert evaluation["detail"]["aktual_energi"] == 1400
    assert evaluation["detail"]["kalori_olahraga"] == 250
    assert evaluation["detail"]["target_energi"] == 1950
    assert evaluation["detail"]["aktual_air"] == 1700
    assert evaluation["detail"]["bonus_air_olahraga"] == 400
    assert evaluation["detail"]["jumlah_log_makan"] == 2
    assert evaluation["detail"]["jumlah_log_aktivitas"] == 1
    assert evaluation["detail"]["durasi_olahraga"] == 30
    assert evaluation["detail"]["jumlah_log_air"] == 2
    assert evaluation["ringkasan_tabel"][1]["aktual"] == "48 g"
    assert payload["notifikasi"]["tautan_tujuan"] == "/jurnal-evaluasi"

    with test_session() as db:
        assert db.query(DailyEvaluation).count() == 1
        assert db.query(Notification).count() == 1

    stored = client.get(
        f"/api/evaluations/1/{target_date.isoformat()}"
    )
    assert stored.status_code == 200
    assert stored.json()["data"]["skor_kepatuhan"] == evaluation["skor_kepatuhan"]


def test_evaluation_uses_calorie_target_and_body_check_weight_for_daily_targets(api):
    client, test_session = api
    user_id = 44
    target_date = date(2026, 10, 18)
    with test_session() as db:
        db.add(
            HealthProfile(
                id_user=str(user_id),
                tanggal_lahir=date(1996, 1, 1),
                jenis_kelamin="perempuan",
                tinggi_badan_cm=160,
                berat_badan_awal_kg=60,
                target_berat_badan_kg=55,
                tujuan_kebugaran="lose",
                tingkat_aktivitas="ringan",
                persetujuan_personalisasi=True,
            )
        )
        db.add(
            CalorieTarget(
                id_user=str(user_id),
                usia=30,
                jenis_kelamin="perempuan",
                tinggi_cm=160,
                berat_kg=60,
                tingkat_aktivitas="ringan",
                faktor_aktivitas=1.375,
                bmr_kcal_per_hari=1289,
                tdee_kcal_per_hari=1772.4,
                sasaran_kalori_kcal_per_hari=1958,
                tujuan_kebugaran="maintain",
            )
        )
        db.add(
            BodyWeightLog(
                id_user=user_id,
                tanggal=target_date,
                berat_kg=70,
            )
        )
        db.add(
            ActivityLog(
                id_user=user_id,
                tanggal=target_date,
                nama_aktivitas="Bersepeda",
                durasi_menit=30,
                waktu_mulai="16:00",
                met=6,
                kalori_terbakar=220.5,
            )
        )
        db.commit()

    response = client.post(
        "/api/evaluations/trigger",
        json={"id_user": user_id, "tanggal": target_date.isoformat()},
    )

    assert response.status_code == 200
    detail = response.json()["data"]["detail"]
    assert detail["target_energi_dasar"] == 1958
    assert detail["kalori_olahraga"] == 220.5
    assert detail["target_energi"] == 2178.5
    assert detail["target_air_dasar"] == 2450
    assert detail["bonus_air_olahraga"] == 400
    assert detail["target_air"] == 2850
    rows = {
        row["komponen"]: row["target"]
        for row in response.json()["data"]["ringkasan_tabel"]
    }
    assert rows["Protein"] == "100 g"
    assert rows["Karbohidrat"] == "190 g"
    assert rows["Lemak"] == "60 g"


def test_evaluation_uses_default_target_without_saved_calorie_target(api):
    client, test_session = api
    user_id = 45
    target_date = date(2026, 10, 18)
    with test_session() as db:
        db.add(
            HealthProfile(
                id_user=str(user_id),
                tanggal_lahir=date(1996, 1, 1),
                jenis_kelamin="perempuan",
                tinggi_badan_cm=160,
                berat_badan_awal_kg=60,
                target_berat_badan_kg=55,
                tujuan_kebugaran="lose",
                tingkat_aktivitas="ringan",
                persetujuan_personalisasi=True,
            )
        )
        db.commit()

    response = client.post(
        "/api/evaluations/trigger",
        json={"id_user": user_id, "tanggal": target_date.isoformat()},
    )

    assert response.status_code == 200
    detail = response.json()["data"]["detail"]
    assert detail["target_energi_dasar"] == 1510
    assert detail["target_energi"] == 1510
    assert detail["target_air_dasar"] == 2100
    assert detail["target_air"] == 2100


def test_evaluation_uses_default_target_when_calorie_target_table_is_missing(api):
    client, test_session = api
    user_id = 46
    target_date = date(2026, 10, 18)
    with test_session() as db:
        db.add(
            HealthProfile(
                id_user=str(user_id),
                tanggal_lahir=date(2004, 10, 18),
                jenis_kelamin="perempuan",
                tinggi_badan_cm=160,
                berat_badan_awal_kg=60,
                target_berat_badan_kg=55,
                tujuan_kebugaran="maintain",
                tingkat_aktivitas="ringan",
                persetujuan_personalisasi=True,
            )
        )
        db.commit()
        CalorieTarget.__table__.drop(bind=db.get_bind())
        db.add(
            ActivityLog(
                id_user=user_id,
                tanggal=target_date,
                nama_aktivitas="Bersepeda",
                durasi_menit=30,
                waktu_mulai="16:00",
                met=6,
                kalori_terbakar=220.5,
            )
        )
        db.commit()

    created = client.post(
        "/api/evaluations/trigger",
        json={"id_user": user_id, "tanggal": target_date.isoformat()},
    )
    assert created.status_code == 200
    data = created.json()["data"]
    assert data["detail"]["target_energi_dasar"] == 1830
    assert data["detail"]["kalori_olahraga"] == 220.5
    assert data["detail"]["target_energi"] == 2050.5
    energy_row = next(
        row for row in data["ringkasan_tabel"] if row["komponen"] == "Energi"
    )
    assert energy_row["target"] == "2.050,5 kkal"
    assert data["detail"]["target_air_dasar"] == 2100

    fetched = client.get(f"/api/evaluations/{user_id}/{target_date.isoformat()}")
    assert fetched.status_code == 200
    assert fetched.json()["data"]["detail"]["target_energi_dasar"] == 1830


def test_evaluation_uses_calorie_target_when_health_profile_table_is_missing(api):
    client, test_session = api
    user_id = 47
    target_date = date(2026, 10, 18)
    with test_session() as db:
        db.add(
            CalorieTarget(
                id_user=str(user_id),
                usia=28,
                jenis_kelamin="perempuan",
                tinggi_cm=160,
                berat_kg=63.2,
                tingkat_aktivitas="ringan",
                faktor_aktivitas=1.375,
                bmr_kcal_per_hari=1331,
                tdee_kcal_per_hari=1830.1,
                sasaran_kalori_kcal_per_hari=1830,
                tujuan_kebugaran="maintain",
            )
        )
        db.commit()
        HealthProfile.__table__.drop(bind=db.get_bind())

    created = client.post(
        "/api/evaluations/trigger",
        json={"id_user": user_id, "tanggal": target_date.isoformat()},
    )
    assert created.status_code == 200
    assert created.json()["data"]["detail"]["target_energi_dasar"] == 1830

    fetched = client.get(f"/api/evaluations/{user_id}/{target_date.isoformat()}")
    assert fetched.status_code == 200
    assert fetched.json()["data"]["detail"]["target_energi_dasar"] == 1830


def test_manual_evaluation_uses_zero_for_missing_logs(api):
    client, test_session = api
    target_date = date(2026, 10, 19)

    response = client.post(
        "/api/evaluations/manual-trigger",
        json={"id_user": 1, "tanggal": target_date.isoformat()},
    )

    assert response.status_code == 200
    evaluation = response.json()["data"]
    detail = evaluation["detail"]
    assert detail["aktual_energi"] == 0
    assert detail["aktual_air"] == 0
    assert detail["kalori_olahraga"] == 0
    assert detail["jumlah_log_makan"] == 0
    assert detail["jumlah_log_aktivitas"] == 0
    assert detail["jumlah_log_air"] == 0
    assert evaluation["skor_kepatuhan"] == 0
    assert evaluation["status_energi"] == "kurang"

    with test_session() as db:
        stored = db.query(DailyEvaluation).one()
        assert stored.aktual_energi == 0
        assert stored.aktual_protein == 0
        assert stored.aktual_karbo == 0
        assert stored.aktual_lemak == 0


@pytest.mark.parametrize(
    ("target_energy", "actual_energy", "expected_status"),
    [
        (1700, 1529, "kurang"),
        (1700, 1530, "tercapai"),
        (1700, 1870, "tercapai"),
        (1700, 1871, "berlebih"),
        (2000, 1799, "kurang"),
        (2000, 1800, "tercapai"),
        (2000, 2200, "tercapai"),
        (2000, 2201, "berlebih"),
    ],
)
def test_energy_status_uses_exact_90_and_110_percent_thresholds(
    api, target_energy, actual_energy, expected_status
):
    client, _ = api
    response = client.post(
        "/api/evaluations/trigger",
        json={
            "id_user": 1,
            "tanggal": "2026-10-21",
            "target_energi": target_energy,
            "aktual_energi": actual_energy,
        },
    )

    assert response.status_code == 200
    assert response.json()["data"]["status_energi"] == expected_status


def test_activity_log_can_be_saved_and_counted_by_evaluation(api):
    client, _ = api
    target_date = date(2026, 10, 20)
    create_response = client.post(
        "/api/activity-logs",
        json={
            "id_user": 1,
            "tanggal": target_date.isoformat(),
            "nama_aktivitas": "Bersepeda",
            "durasi_menit": 35,
            "waktu_mulai": "16:30",
            "met": 6,
            "kalori_terbakar": 280,
        },
    )
    assert create_response.status_code == 201

    response = client.post(
        "/api/evaluations/trigger",
        json={"id_user": 1, "tanggal": target_date.isoformat()},
    )

    assert response.status_code == 200
    detail = response.json()["data"]["detail"]
    assert detail["kalori_olahraga"] == 280
    assert detail["jumlah_log_aktivitas"] == 1
    assert detail["durasi_olahraga"] == 35
    assert detail["bonus_air_olahraga"] == 400


def test_met_activity_endpoint_calculates_calories_and_saves_log(api):
    client, test_session = api
    response = client.post(
        "/api/activities/log",
        json={
            "id_user": 2,
            "tanggal": "2026-10-22",
            "nama_aktivitas": "Bersepeda",
            "durasi_menit": 30,
            "waktu_mulai": "16:30",
            "met": 6,
            "berat_kg": 70,
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["data"]["kalori_terbakar"] == 220.5

    with test_session() as db:
        log = db.query(ActivityLog).one()
        assert log.id_user == 2
        assert log.met == 6
        assert log.kalori_terbakar == 220.5


def test_activity_log_update_recalculates_calories(api):
    client, _ = api
    create_response = client.post(
        "/api/activities/log",
        json={
            "id_user": 1,
            "tanggal": "2026-10-22",
            "nama_aktivitas": "Lari",
            "durasi_menit": 30,
            "waktu_mulai": "16:30",
            "met": 7,
            "berat_kg": 70,
        },
    )
    assert create_response.status_code == 201
    log_id = create_response.json()["data"]["id_activity_log"]

    update_response = client.put(
        f"/api/activity-logs/{log_id}",
        json={"durasi_menit": 45, "berat_kg": 70},
    )

    assert update_response.status_code == 200
    assert update_response.json()["data"]["durasi_menit"] == 45
    assert update_response.json()["data"]["kalori_terbakar"] == 385.9


def test_met_activity_endpoint_rejects_nonpositive_weight(api):
    client, _ = api
    response = client.post(
        "/api/activities/log",
        json={
            "id_user": 2,
            "tanggal": "2026-10-22",
            "nama_aktivitas": "Bersepeda",
            "durasi_menit": 30,
            "waktu_mulai": "16:30",
            "met": 6,
            "berat_kg": 0,
        },
    )

    assert response.status_code == 422


def test_scheduler_status_and_simulation_routes_are_available(api):
    client, _ = api

    status_response = client.get("/api/evaluations/scheduler/status")
    assert status_response.status_code == 200
    assert status_response.json()["scheduled_time"] == "20:00"

    simulation_response = client.post(
        "/api/evaluations/scheduler/simulate-20-00?id_user=3"
    )
    assert simulation_response.status_code == 200
    assert simulation_response.json()["data"]["tipe_pemicu"] == "otomatis_20_00"
