from datetime import date

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.activity_log import ActivityLog
from app.models.calorie_target import CalorieTarget
from app.models.food_log import FoodLog
from app.routers import activity_logs, dashboard


@pytest.fixture
def activity_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app = FastAPI()
    app.include_router(activity_logs.router)
    app.include_router(activity_logs.activities_router)
    app.include_router(dashboard.router)
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client, session_factory

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_activity_mutations_and_dashboard_share_recalculated_calorie_quota(
    activity_client,
):
    client, session_factory = activity_client
    user_id = 77
    target_date = date(2026, 12, 14)

    with session_factory() as db:
        db.add(
            CalorieTarget(
                id_user=str(user_id),
                usia=30,
                jenis_kelamin="perempuan",
                tinggi_cm=160,
                berat_kg=60,
                tingkat_aktivitas="ringan",
                faktor_aktivitas=1.375,
                bmr_kcal_per_hari=1400,
                tdee_kcal_per_hari=1925,
                sasaran_kalori_kcal_per_hari=1800,
            )
        )
        db.add_all(
            [
                FoodLog(
                    id_user=user_id,
                    tanggal=target_date,
                    slot_makan="Sarapan",
                    metode_input="quick_add",
                    nama_makanan="Roti",
                    estimasi_gram=100,
                    kalori=500,
                    protein_g=10,
                    karbo_g=50,
                    lemak_g=5,
                ),
                FoodLog(
                    id_user=user_id,
                    tanggal=date(2026, 12, 13),
                    slot_makan="Sarapan",
                    metode_input="quick_add",
                    nama_makanan="Catatan tanggal lain",
                    estimasi_gram=100,
                    kalori=4000,
                    protein_g=0,
                    karbo_g=0,
                    lemak_g=0,
                ),
                ActivityLog(
                    id_user=78,
                    tanggal=target_date,
                    nama_aktivitas="Aktivitas pengguna lain",
                    durasi_menit=30,
                    waktu_mulai="08:00",
                    met=5,
                    kalori_terbakar=6000,
                ),
            ]
        )
        db.commit()

    created = client.post(
        "/api/activities/log",
        json={
            "id_user": user_id,
            "tanggal": target_date.isoformat(),
            "nama_aktivitas": "Jalan kaki",
            "durasi_menit": 20,
            "waktu_mulai": "09:00",
            "met": 4,
            "berat_kg": 50,
        },
    )
    assert created.status_code == 201
    assert created.json()["kuota_kalori"] == {
        "sasaran_kalori": 1800.0,
        "kalori_terbakar": 70.0,
        "kalori_masuk": 500.0,
        "sisa_kalori": 1370.0,
    }

    activity_id = created.json()["data"]["id_activity_log"]
    updated = client.put(
        f"/api/activity-logs/{activity_id}",
        json={"durasi_menit": 30, "berat_kg": 70},
    )
    assert updated.status_code == 200
    assert updated.json()["kuota_kalori"]["kalori_terbakar"] == pytest.approx(147.0)
    assert updated.json()["kuota_kalori"]["sisa_kalori"] == pytest.approx(1447.0)

    patched = client.patch(
        f"/api/activity-logs/{activity_id}",
        json={"durasi_menit": 10},
    )
    assert patched.status_code == 200
    assert patched.json()["kuota_kalori"]["kalori_terbakar"] == pytest.approx(49.0)
    assert patched.json()["kuota_kalori"]["sisa_kalori"] == pytest.approx(1349.0)

    deleted = client.delete(f"/api/activity-logs/{activity_id}")
    assert deleted.status_code == 200
    assert deleted.json()["kuota_kalori"]["kalori_terbakar"] == 0
    assert deleted.json()["kuota_kalori"]["sisa_kalori"] == 1300

    dashboard_data = client.get(
        "/api/dashboard/today",
        params={"id_user": user_id, "tanggal": target_date.isoformat()},
    )
    assert dashboard_data.status_code == 200
    assert dashboard_data.json()["energi"]["kalori_terbakar"] == 0
    assert dashboard_data.json()["energi"]["sisa_kalori"] == 1300
