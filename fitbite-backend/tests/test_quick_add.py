from datetime import date

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.food_log import FoodLog
from app.routers.food_logs import quickAddManual, router as food_logs_router


@pytest.fixture
def api():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    test_app = FastAPI()
    test_app.include_router(food_logs_router)

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    test_app.dependency_overrides[get_db] = override_get_db
    test_app.state.session_factory = SessionLocal

    with TestClient(test_app) as client:
        yield client

    engine.dispose()


def test_quick_add_manual_function_is_registered_and_saves_with_null_id_catalog(api):
    assert callable(quickAddManual)
    target_date = "2026-12-11"
    res = api.post(
        "/api/food-logs/quick-add",
        json={
            "id_user": 1,
            "tanggal": target_date,
            "slot_makan": "Makan malam",
            "nama_makanan": "Jus Alpukat Tanpa Gula",
            "kalori": 215.5,
            "protein_g": 3.5,
            "karbo_g": 14.2,
            "lemak_g": 16.0,
            "estimasi_gram": 250,
            "catatan_porsi": "1 gelas",
        },
    )

    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "success"
    data = body["data"]
    assert data["id_catalog"] is None
    assert data["metode_input"] == "quick_add"
    assert data["slot_makan"] == "Makan malam"
    assert data["nama_makanan"] == "Jus Alpukat Tanpa Gula"
    assert data["kalori"] == 215.5
    assert data["protein_g"] == 3.5
    assert data["karbo_g"] == 14.2
    assert data["lemak_g"] == 16.0
    assert body["ringkasan_harian"]["total_kalori_kkal"] == 215.5
    assert body["ringkasan_harian"]["jumlah_catatan"] == 1

    with api.app.state.session_factory() as db:
        row = db.query(FoodLog).filter(FoodLog.id_food_log == data["id_food_log"]).first()
        assert row is not None
        assert row.id_catalog is None
        assert row.metode_input == "quick_add"
        assert row.kalori == 215.5


def test_quick_add_manual_allows_optional_macros_and_forces_null_catalog(api):
    res = api.post(
        "/api/food-logs/quick-add",
        json={
            "id_user": 2,
            "slot_makan": "Snack",
            "nama_makanan": "Pisang Goreng Hangat",
            "kalori": 140,
            # Meskipun client mengirim id_catalog, quickAddManual wajib tetap menyimpan NULL
            "id_catalog": 999,
        },
    )

    assert res.status_code == 201
    data = res.json()["data"]
    assert data["id_catalog"] is None
    assert data["slot_makan"] == "Camilan"
    assert data["tanggal"] == date.today().isoformat()
    assert data["protein_g"] == 0.0
    assert data["karbo_g"] == 0.0
    assert data["lemak_g"] == 0.0

    with api.app.state.session_factory() as db:
        row = db.query(FoodLog).filter(FoodLog.id_food_log == data["id_food_log"]).first()
        assert row is not None
        assert row.id_catalog is None


@pytest.mark.parametrize(
    ("raw_slot", "expected_slot"),
    [
        ("Sarapan", "Sarapan"),
        ("Pagi", "Sarapan"),
        ("Makan Siang", "Makan siang"),
        ("Makan malam", "Makan malam"),
        ("Snack", "Camilan"),
        ("Camilan", "Camilan"),
    ],
)
def test_quick_add_manual_normalizes_meal_type_slots(api, raw_slot, expected_slot):
    res = api.post(
        "/api/food-logs/quick-add",
        json={
            "id_user": 1,
            "slot_makan": raw_slot,
            "nama_makanan": "Kopi Susu Oat",
            "kalori": 120,
            "karbohidrat_g": 15,
        },
    )
    assert res.status_code == 201
    data = res.json()["data"]
    assert data["slot_makan"] == expected_slot
    assert data["karbo_g"] == 15.0
    assert data["id_catalog"] is None


@pytest.mark.parametrize("invalid_kalori", [0, -1, -150.5])
def test_quick_add_manual_rejects_non_positive_calories(api, invalid_kalori):
    res = api.post(
        "/api/food-logs/quick-add",
        json={
            "id_user": 1,
            "slot_makan": "Sarapan",
            "nama_makanan": "Menu Uji Kalori",
            "kalori": invalid_kalori,
        },
    )
    assert res.status_code == 422
    assert "positif" in str(res.json()).lower()


def test_quick_add_manual_rejects_empty_name_invalid_slot_and_negative_macros(api):
    # Nama kosong
    res_name = api.post(
        "/api/food-logs/quick-add",
        json={"id_user": 1, "slot_makan": "Sarapan", "nama_makanan": "   ", "kalori": 100},
    )
    assert res_name.status_code == 422

    # Slot tidak valid
    res_slot = api.post(
        "/api/food-logs/quick-add",
        json={"id_user": 1, "slot_makan": "Tengah Malam", "nama_makanan": "Roti", "kalori": 100},
    )
    assert res_slot.status_code == 422

    # Makro negatif
    res_macro = api.post(
        "/api/food-logs/quick-add",
        json={
            "id_user": 1,
            "slot_makan": "Sarapan",
            "nama_makanan": "Roti",
            "kalori": 100,
            "protein_g": -3,
        },
    )
    assert res_macro.status_code == 422
