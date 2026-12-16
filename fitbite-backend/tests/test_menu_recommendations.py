from datetime import date
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.calorie_target import CalorieTarget
from app.models.food_log import FoodLog
from app.routers.evaluations import router as evaluations_router
from app.routers.food_logs import router as food_logs_router
from app.routers.menu_recommendations import router as menu_recommendations_router
from app.services.food_catalog_schema import ensure_food_catalog_schema
from app.services.menu_recommendations import alokasiKaloriSlot, resolve_user_tdee_dinamis


@pytest.fixture
def api():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    ensure_food_catalog_schema(engine)
    session_factory = sessionmaker(bind=engine)

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    test_app = FastAPI()
    test_app.include_router(menu_recommendations_router)
    test_app.include_router(food_logs_router)
    test_app.include_router(evaluations_router)
    test_app.dependency_overrides[get_db] = override_get_db
    test_app.state.session_factory = session_factory
    test_app.state.engine = engine

    with TestClient(test_app) as client:
        yield client

    engine.dispose()


def test_alokasi_kalori_slot_divides_tdee_into_four_meals_correctly():
    hasil = alokasiKaloriSlot(2000.0)

    assert set(hasil.keys()) == {"Sarapan", "Makan siang", "Makan malam", "Camilan"}
    assert hasil["Sarapan"]["kuota_kalori_kkal"] == 500.0
    assert hasil["Makan siang"]["kuota_kalori_kkal"] == 700.0
    assert hasil["Makan malam"]["kuota_kalori_kkal"] == 500.0
    assert hasil["Camilan"]["kuota_kalori_kkal"] == 300.0
    assert hasil["Camilan"]["label"] == "Snack"
    assert sum(s["persentase_alokasi"] for s in hasil.values()) == 100


def test_alokasi_kalori_slot_subtracts_consumed_and_clamps_at_zero():
    hasil = alokasiKaloriSlot(
        2000.0,
        terpakai_per_slot={
            "Sarapan": {"kalori": 320.0, "protein_g": 15.0, "karbohidrat_g": 40.0, "lemak_g": 8.0},
            "Camilan": {"kalori": 450.0, "protein_g": 25.0, "karbohidrat_g": 50.0, "lemak_g": 20.0},
        },
    )

    assert hasil["Sarapan"]["sisa_kuota_kalori_kkal"] == 180.0
    assert hasil["Camilan"]["sisa_kuota_kalori_kkal"] == 0.0
    assert hasil["Camilan"]["sisa_protein_g"] == 0.0


@pytest.mark.parametrize("invalid_tdee", [0, -100.0])
def test_alokasi_kalori_slot_rejects_non_positive_tdee(invalid_tdee):
    with pytest.raises(ValueError, match="tdee_dinamis"):
        alokasiKaloriSlot(invalid_tdee)


@pytest.mark.parametrize(
    ("slot_param", "expected_slot"),
    [
        ("Sarapan", "Sarapan"),
        ("Makan Siang", "Makan siang"),
        ("Makan Malam", "Makan malam"),
        ("Snack", "Camilan"),
        ("Camilan", "Camilan"),
    ],
)
def test_endpoint_rekomendasi_menu_returns_at_least_three_fitting_catalog_items(
    api, slot_param, expected_slot
):
    response = api.get(
        "/api/menu-recommendations",
        params={"slot_makan": slot_param, "tdee_dinamis": 2000.0},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    data = body["data"]
    assert data["slot_dipilih"] == expected_slot
    assert data["tdee_dinamis_kkal"] == 2000.0
    assert len(data["alokasi_slot"]) == 4

    sisa_kuota = data["slot_aktif"]["sisa_kuota_kalori_kkal"]
    menus = data["rekomendasi_menu"]
    assert len(menus) >= 3
    assert all(item["kalori"] <= sisa_kuota for item in menus)
    assert all(item["sesuai_sisa_kuota"] is True for item in menus)


def test_endpoint_rekomendasi_menu_subtracts_logged_food_items_in_slot(api):
    today = date(2026, 11, 28)
    with api.app.state.session_factory() as db:
        db.add(
            FoodLog(
                id_user=1,
                tanggal=today,
                slot_makan="Makan siang",
                metode_input="katalog",
                nama_makanan="Nasi & Ayam",
                estimasi_gram=250.0,
                kalori=550.0,
                protein_g=30.0,
                karbo_g=55.0,
                lemak_g=12.0,
            )
        )
        db.commit()

    response = api.get(
        "/api/menu-recommendations",
        params={
            "id_user": 1,
            "slot_makan": "Makan siang",
            "tdee_dinamis": 2000.0,
            "tanggal": today.isoformat(),
        },
    )

    assert response.status_code == 200
    data = response.json()["data"]
    # Kuota Makan siang = 35% x 2000 = 700; terpakai 550 -> sisa 150 kkal
    assert data["slot_aktif"]["kuota_kalori_kkal"] == 700.0
    assert data["slot_aktif"]["terpakai_kalori_kkal"] == 550.0
    assert data["slot_aktif"]["sisa_kuota_kalori_kkal"] == 150.0
    assert len(data["rekomendasi_menu"]) >= 3
    assert all(item["kalori"] <= 150.0 for item in data["rekomendasi_menu"])


def test_endpoint_resolves_tdee_from_morning_checkin_and_calorie_target(api):
    today = date(2026, 11, 28)
    with api.app.state.session_factory() as db:
        db.add(
            CalorieTarget(
                id_user=7,
                usia=25,
                jenis_kelamin="perempuan",
                tinggi_cm=162.0,
                berat_kg=58.0,
                tingkat_aktivitas="ringan",
                faktor_aktivitas=1.375,
                bmr_kcal_per_hari=1350.0,
                tdee_kcal_per_hari=1856.0,
                sasaran_kalori_kcal_per_hari=1600.0,
                tanggal_dibuat=today,
            )
        )
        db.commit()

    res_ct = api.get(
        "/api/menu-recommendations",
        params={"id_user": 7, "slot_makan": "Sarapan", "tanggal": today.isoformat()},
    )
    assert res_ct.status_code == 200
    assert res_ct.json()["data"]["sumber_tdee"] == "calorie_target"
    assert res_ct.json()["data"]["tdee_dinamis_kkal"] == 1600.0
    assert res_ct.json()["data"]["slot_aktif"]["kuota_kalori_kkal"] == 400.0

    # Sekarang tambahkan tabel morning_checkin dengan tdee_dinamis_kkal
    with api.app.state.engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE morning_checkin (
                    id_checkin TEXT PRIMARY KEY,
                    tanggal DATE NOT NULL,
                    tdee_dinamis_kkal REAL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO morning_checkin (id_checkin, tanggal, tdee_dinamis_kkal)
                VALUES ('chk-1', :tanggal, 2200.0)
                """
            ),
            {"tanggal": today.isoformat()},
        )

    res_mc = api.get(
        "/api/menu-recommendations",
        params={"id_user": 7, "slot_makan": "Sarapan", "tanggal": today.isoformat()},
    )
    assert res_mc.status_code == 200
    assert res_mc.json()["data"]["sumber_tdee"] == "morning_checkin"
    assert res_mc.json()["data"]["tdee_dinamis_kkal"] == 2200.0
    assert res_mc.json()["data"]["slot_aktif"]["kuota_kalori_kkal"] == 550.0


def test_tdee_resolution_rolls_back_if_optional_morning_checkin_query_fails(api, monkeypatch):
    today = date(2026, 11, 28)
    with api.app.state.session_factory() as db:
        db.add(
            CalorieTarget(
                id_user=7,
                usia=25,
                jenis_kelamin="perempuan",
                tinggi_cm=162.0,
                berat_kg=58.0,
                tingkat_aktivitas="ringan",
                faktor_aktivitas=1.375,
                bmr_kcal_per_hari=1350.0,
                tdee_kcal_per_hari=1856.0,
                sasaran_kalori_kcal_per_hari=1600.0,
                tanggal_dibuat=today,
            )
        )
        db.commit()

        execute = db.execute
        rollback = db.rollback
        rollback_calls = []

        def fail_morning_checkin_query(statement, *args, **kwargs):
            if "morning_checkin" in str(statement):
                raise OperationalError(
                    str(statement),
                    {},
                    Exception("optional table is unavailable"),
                )
            if "calorie_targets" in str(statement):
                assert statement.compile().params["id_user_1"] == "7"
            return execute(statement, *args, **kwargs)

        def track_rollback():
            rollback_calls.append(True)
            rollback()

        monkeypatch.setattr(
            "app.services.menu_recommendations.inspect",
            lambda bind: Mock(has_table=lambda table_name: True),
        )
        monkeypatch.setattr(db, "execute", fail_morning_checkin_query)
        monkeypatch.setattr(db, "rollback", track_rollback)

        tdee, source = resolve_user_tdee_dinamis(db, id_user=7, target_date=today)

    assert rollback_calls == [True]
    assert tdee == 1600.0
    assert source == "calorie_target"


def test_endpoint_rejects_invalid_slot_and_non_positive_tdee(api):
    res_slot = api.get("/api/menu-recommendations", params={"slot_makan": "Tengah Malam"})
    assert res_slot.status_code == 422

    res_tdee = api.get("/api/menu-recommendations", params={"tdee_dinamis": 0})
    assert res_tdee.status_code == 422


def test_endpoint_returns_404_when_food_catalog_is_empty(api):
    with api.app.state.session_factory() as db:
        db.execute(text("DELETE FROM food_catalog"))
        db.commit()

    res = api.get("/api/menu-recommendations", params={"slot_makan": "Sarapan"})
    assert res.status_code == 404
    assert "food_catalog" in res.json()["detail"]


def test_slot_allocations_endpoint_returns_four_meal_slots(api):
    res = api.get(
        "/api/menu-recommendations/slot-allocations",
        params={"tdee_dinamis": 1800.0},
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["tdee_dinamis_kkal"] == 1800.0
    slots = {s["slot_makan"]: s["kuota_kalori_kkal"] for s in data["alokasi_slot"]}
    assert slots == {
        "Sarapan": 450.0,
        "Makan siang": 630.0,
        "Makan malam": 450.0,
        "Camilan": 270.0,
    }


def test_food_catalog_schema_seeds_without_overwriting_existing():
    engine = create_engine("sqlite://")
    ensure_food_catalog_schema(engine)

    target_id = "a0000001-0000-0000-0000-000000000002"
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE food_catalog SET nama_makanan = 'Nasi Merah Organik' WHERE id_catalog = :id"),
            {"id": target_id},
        )

    ensure_food_catalog_schema(engine)
    with engine.connect() as conn:
        nama = conn.execute(
            text("SELECT nama_makanan FROM food_catalog WHERE id_catalog = :id"),
            {"id": target_id},
        ).scalar_one()

    assert nama == "Nasi Merah Organik"
    engine.dispose()


def test_post_log_recommendation_from_catalog_saves_to_food_log_and_updates_quota(api):
    target_date = "2026-12-06"
    res = api.post(
        "/api/menu-recommendations/log",
        json={
            "id_user": 1,
            "tanggal": target_date,
            "slot_makan": "Makan Siang",
            "id_catalog": "a0000002-0000-0000-0000-000000000008",
            "tdee_dinamis": 2000.0,
        },
    )

    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "success"
    data = body["data"]
    assert data["nama_makanan"] == "Ikan Nila Bakar"
    assert data["metode_input"] == "rekomendasi"
    assert data["slot_makan"] == "Makan siang"
    assert data["kalori"] == 128.0
    assert body["slot_aktif"]["terpakai_kalori_kkal"] == 128.0
    assert body["slot_aktif"]["sisa_kuota_kalori_kkal"] == 572.0

    with api.app.state.session_factory() as db:
        saved_row = (
            db.query(FoodLog)
            .filter(FoodLog.id_food_log == data["id_food_log"])
            .first()
        )
        assert saved_row is not None
        assert saved_row.nama_makanan == "Ikan Nila Bakar"
        assert saved_row.metode_input == "rekomendasi"


def test_post_log_recommendation_scales_portion_and_normalizes_snack(api):
    res = api.post(
        "/api/menu-recommendations/log",
        json={
            "id_user": 1,
            "tanggal": "2026-12-06",
            "slot_makan": "Snack",
            "id_catalog": "a0000005-0000-0000-0000-000000000002",
            "jumlah_porsi": 1.5,
            "tdee_dinamis": 2000.0,
        },
    )

    assert res.status_code == 201
    data = res.json()["data"]
    assert data["slot_makan"] == "Camilan"
    assert data["kalori"] == 150.0
    assert data["estimasi_gram"] == 225.0
    assert data["protein_g"] == 22.5


def test_post_log_recommendation_fallback_without_catalog_id(api):
    res = api.post(
        "/api/menu-recommendations/log",
        json={
            "id_user": 1,
            "tanggal": "2026-12-06",
            "slot_makan": "Sarapan",
            "nama_makanan": "Oatmeal & Pisang Spesial",
            "kalori": 250.0,
            "protein_g": 20.0,
            "karbohidrat_g": 25.0,
            "lemak_g": 8.0,
            "berat_gram": 200.0,
            "tdee_dinamis": 2000.0,
        },
    )

    assert res.status_code == 201
    data = res.json()["data"]
    assert data["nama_makanan"] == "Oatmeal & Pisang Spesial"
    assert data["slot_makan"] == "Sarapan"
    assert data["kalori"] == 250.0
    assert data["estimasi_gram"] == 200.0

    with api.app.state.session_factory() as db:
        saved_row = (
            db.query(FoodLog)
            .filter(FoodLog.id_food_log == data["id_food_log"])
            .first()
        )
        assert saved_row is not None


def test_post_log_recommendation_rejects_unknown_catalog_invalid_slot_or_portion(api):
    res_not_found = api.post(
        "/api/menu-recommendations/log",
        json={
            "slot_makan": "Sarapan",
            "id_catalog": "00000000-0000-0000-0000-000000009999",
        },
    )
    assert res_not_found.status_code == 404

    res_bad_slot = api.post(
        "/api/menu-recommendations/log",
        json={
            "slot_makan": "Tengah Malam",
            "nama_makanan": "Menu Test",
            "kalori": 100.0,
        },
    )
    assert res_bad_slot.status_code == 422

    res_bad_portion = api.post(
        "/api/menu-recommendations/log",
        json={
            "slot_makan": "Sarapan",
            "id_catalog": "a0000001-0000-0000-0000-000000000002",
            "jumlah_porsi": 0,
        },
    )
    assert res_bad_portion.status_code == 422


def test_recommendation_log_syncs_with_food_logs_and_evaluations_for_hashed_user_id(api):
    hashed_user_id = 482910345
    target_date = "2026-12-05"

    res_log = api.post(
        "/api/menu-recommendations/log",
        json={
            "id_user": hashed_user_id,
            "tanggal": target_date,
            "slot_makan": "Makan siang",
            "id_catalog": "a0000002-0000-0000-0000-000000000008",
        },
    )
    assert res_log.status_code == 201
    logged_data = res_log.json()["data"]
    assert logged_data["id_user"] == hashed_user_id

    res_food_logs = api.get(
        f"/api/food-logs/{hashed_user_id}",
        params={"tanggal": target_date},
    )
    assert res_food_logs.status_code == 200
    items = res_food_logs.json()["data"]
    assert len(items) == 1
    assert items[0]["nama_makanan"] == "Ikan Nila Bakar"
    assert items[0]["kalori"] == 128.0
    assert items[0]["metode_input"] == "rekomendasi"

    res_eval = api.post(
        "/api/evaluations/manual-trigger",
        json={"id_user": hashed_user_id, "tanggal": target_date},
    )
    assert res_eval.status_code == 200
    detail = res_eval.json()["data"]["detail"]
    assert detail["jumlah_log_makan"] == 1
    assert detail["aktual_energi"] == 128.0
