from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import save_meal_log
from app.models.calorie_target import CalorieTarget
from app.models.daily_evaluation import DailyEvaluation
from app.models.food_log import FoodLog
from app.models.health_profile import HealthProfile
from app.models.notification import Notification
from app.routers import dashboard, evaluations, food_logs, foods, menu_recommendations
from app.services.food_catalog_schema import ensure_food_catalog_schema


@pytest.fixture
def sync_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    ensure_food_catalog_schema(engine)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    test_app = FastAPI()
    test_app.include_router(food_logs.router)
    test_app.include_router(foods.router)
    test_app.include_router(menu_recommendations.router)
    test_app.include_router(evaluations.router)
    test_app.include_router(dashboard.router)
    test_app.add_api_route("/api/meals/log", save_meal_log, methods=["POST"])
    test_app.dependency_overrides[get_db] = override_get_db

    with TestClient(test_app) as client:
        yield client, session_factory

    engine.dispose()


def test_all_five_input_methods_persist_and_sync_across_evaluation_and_dashboard(sync_client):
    client, _ = sync_client
    user_id = 644345385
    target_date = "2026-12-05"

    # 1. Katalog (dengan alias slot "Makan Siang" -> "Makan siang")
    res_katalog = client.post(
        "/api/food-logs",
        json={
            "id_user": user_id,
            "id_catalog": None,
            "tanggal": target_date,
            "slot_makan": "Makan Siang",
            "metode_input": "katalog",
            "nama_makanan": "Nasi Merah",
            "jumlah_porsi": 1.5,
            "basis_gram": 100.0,
            "kalori_per_100g": 110.0,
            "protein_per_100g": 2.6,
            "karbo_per_100g": 23.0,
            "lemak_per_100g": 0.9,
        },
    )
    assert res_katalog.status_code == 201
    assert res_katalog.json()["data"]["slot_makan"] == "Makan siang"
    katalog_cal = res_katalog.json()["data"]["kalori"]  # 165.0

    # 2. Rekomendasi Menu
    res_rekom = client.post(
        "/api/menu-recommendations/log",
        json={
            "id_user": user_id,
            "tanggal": target_date,
            "slot_makan": "Makan malam",
            "nama_makanan": "Ikan Nila Bakar & Sayur Bening Bayam",
            "jumlah_porsi": 1,
            "berat_gram": 250,
            "kalori": 173,
            "protein_g": 28.8,
            "karbohidrat_g": 8.5,
            "lemak_g": 3.1,
        },
    )
    assert res_rekom.status_code == 201
    rekom_id = res_rekom.json()["data"]["id_food_log"]

    # 3. Quick Add (dengan alias slot "Snack" -> "Camilan")
    res_quick = client.post(
        "/api/food-logs/quick-add",
        json={
            "id_user": user_id,
            "tanggal": target_date,
            "slot_makan": "Snack",
            "nama_makanan": "Jus Alpukat Tanpa Gula",
            "kalori": 210,
            "protein_g": 4,
            "karbo_g": 16,
            "lemak_g": 15,
            "estimasi_gram": 250,
        },
    )
    assert res_quick.status_code == 201
    assert res_quick.json()["data"]["slot_makan"] == "Camilan"

    # 4. Barcode (dengan alias slot "Snack" -> "Camilan")
    res_barcode = client.post(
        "/api/foods/barcode/log",
        json={
            "id_user": user_id,
            "barcode": "8992753211012",
            "tanggal": target_date,
            "slot_makan": "Snack",
            "nama_makanan": "Ultra Milk Cokelat",
            "jumlah_porsi": 1,
            "berat_gram_per_sajian": 250,
            "kalori_per_sajian": 180,
            "protein_per_sajian": 7,
            "karbo_per_sajian": 27,
            "lemak_per_sajian": 5,
        },
    )
    assert res_barcode.status_code == 201
    assert res_barcode.json()["data"]["slot_makan"] == "Camilan"

    # 5. Foto AI (/api/meals/log) ke slot Sarapan
    res_foto = client.post(
        "/api/meals/log",
        json={
            "id_user": user_id,
            "date": target_date,
            "meal_slot": "Sarapan",
            "time": "07.30 WIB",
            "method": "foto_ai",
            "items": [
                {
                    "name": "Oatmeal & Telur",
                    "detail": "Menu pagi",
                    "portion": "200 g",
                    "calories": "300",
                    "nutrients": ["15", "35", "9"],
                }
            ],
        },
    )
    assert res_foto.status_code == 201 or res_foto.status_code == 200
    assert len(res_foto.json()["food_log_ids"]) == 1

    expected_total = katalog_cal + 173.0 + 210.0 + 180.0 + 300.0  # 1028.0

    # Verifikasi GET /api/food-logs/{user}?tanggal=...
    logs_res = client.get(f"/api/food-logs/{user_id}", params={"tanggal": target_date})
    assert logs_res.status_code == 200
    logs = logs_res.json()["data"]
    assert len(logs) == 5
    assert pytest.approx(sum(item["kalori"] for item in logs), 0.1) == expected_total

    # Verifikasi sinkron dengan Dashboard Today
    dash_res = client.get(
        "/api/dashboard/today",
        params={"id_user": user_id, "tanggal": target_date},
    )
    assert dash_res.status_code == 200
    assert pytest.approx(dash_res.json()["energi"]["kalori_masuk"], 0.1) == expected_total

    # Verifikasi sinkron dengan Evaluasi Harian
    trig_res = client.post(
        "/api/evaluations/trigger",
        json={"id_user": user_id, "tanggal": target_date},
    )
    assert trig_res.status_code == 200
    eval_data = trig_res.json()["data"]
    assert eval_data["detail"]["jumlah_log_makan"] == 5
    assert pytest.approx(eval_data["detail"]["aktual_energi"], 0.1) == expected_total

    # Verifikasi Inline Edit (PUT) & Delete (DELETE) tersinkron ulang ke seluruh sistem
    put_res = client.put(
        f"/api/food-logs/{rekom_id}",
        json={"kalori": 273.0, "protein_g": 35.0, "estimasi_gram": 300.0},
    )
    assert put_res.status_code == 200
    assert put_res.json()["data"]["kalori"] == 273.0

    expected_after_edit = expected_total + 100.0  # 1128.0
    trig_after_edit = client.post(
        "/api/evaluations/trigger",
        json={"id_user": user_id, "tanggal": target_date},
    )
    assert pytest.approx(
        trig_after_edit.json()["data"]["detail"]["aktual_energi"], 0.1
    ) == expected_after_edit

    del_res = client.delete(f"/api/food-logs/{rekom_id}")
    assert del_res.status_code == 200

    expected_after_delete = expected_after_edit - 273.0  # 855.0
    dash_after_del = client.get(
        "/api/dashboard/today",
        params={"id_user": user_id, "tanggal": target_date},
    )
    assert pytest.approx(
        dash_after_del.json()["energi"]["kalori_masuk"], 0.1
    ) == expected_after_delete


def test_strict_isolation_across_multiple_users_and_multiple_dates(sync_client):
    client, _ = sync_client
    users_and_dates = [
        (1, "2026-12-05", 410.0),
        (1, "2026-12-12", 520.0),
        (644345385, "2026-12-05", 630.0),
        (644345385, "2026-11-13", 740.0),
        (99887766, "2026-12-05", 850.0),
        (99887766, "2026-12-12", 290.0),
    ]

    for user_id, tanggal, cal in users_and_dates:
        r = client.post(
            "/api/food-logs/quick-add",
            json={
                "id_user": user_id,
                "tanggal": tanggal,
                "slot_makan": "Sarapan",
                "nama_makanan": f"Menu User {user_id} {tanggal}",
                "kalori": cal,
            },
        )
        assert r.status_code == 201

    # Verifikasi setiap pasangan (user, tanggal) tepat terisolasi di logs, evaluasi, kalender & dashboard
    for user_id, tanggal, expected_cal in users_and_dates:
        logs = client.get(f"/api/food-logs/{user_id}", params={"tanggal": tanggal}).json()["data"]
        assert len(logs) == 1
        assert logs[0]["kalori"] == expected_cal

        dash = client.get("/api/dashboard/today", params={"id_user": user_id, "tanggal": tanggal}).json()
        assert dash["energi"]["kalori_masuk"] == expected_cal

        ev = client.post(
            "/api/evaluations/trigger",
            json={"id_user": user_id, "tanggal": tanggal},
        ).json()["data"]
        assert ev["detail"]["jumlah_log_makan"] == 1
        assert ev["detail"]["aktual_energi"] == expected_cal

        fetched = client.get(f"/api/evaluations/{user_id}/{tanggal}")
        assert fetched.status_code == 200
        assert fetched.json()["data"]["detail"]["aktual_energi"] == expected_cal

    # Verifikasi kalender Desember 2026 untuk masing-masing user memiliki tepat tanggal yang dievaluasi
    cal_u1 = client.get("/api/evaluations/1/calendar", params={"year": 2026, "month": 12}).json()["data"]
    assert set(cal_u1.keys()) == {"5", "12"}

    cal_u2 = client.get("/api/evaluations/644345385/calendar", params={"year": 2026, "month": 12}).json()["data"]
    assert set(cal_u2.keys()) == {"5"}

    cal_u2_nov = client.get("/api/evaluations/644345385/calendar", params={"year": 2026, "month": 11}).json()["data"]
    assert set(cal_u2_nov.keys()) == {"13"}
