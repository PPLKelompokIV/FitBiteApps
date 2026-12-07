from unittest.mock import Mock

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models.food_catalog import FoodCatalog

client = TestClient(app)


def test_cari_by_barcode_from_local_catalog(monkeypatch):
    def fail_if_called(*args, **kwargs):
        raise AssertionError("Open Food Facts tidak boleh dipanggil jika barcode ada di food_catalog")

    monkeypatch.setattr("app.routers.foods.requests.get", fail_if_called)

    resp = client.get("/api/foods/barcode/8992753211012")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "success"
    assert body["source"] == "food_catalog"
    data = body["data"]
    assert data["barcode"] == "8992753211012"
    assert "ultra milk" in data["nama_makanan"].lower()
    assert data["kalori_per_sajian"] == 180.0
    assert data["sumber"] == "Katalog Lokal"


def test_cari_by_barcode_open_food_facts_fallback_and_cache(monkeypatch):
    test_barcode = "9990001112223"
    fake_resp = Mock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {
        "status": 1,
        "product": {
            "product_name": "Oat Bar Madu",
            "brands": "FitSnack",
            "serving_size": "1 bar (35 g)",
            "serving_quantity": 35,
            "nutriments": {
                "energy-kcal_serving": 150,
                "proteins_serving": 4.5,
                "carbohydrates_serving": 20,
                "fat_serving": 5.5,
                "fiber_serving": 3,
            },
        },
    }
    monkeypatch.setattr("app.routers.foods.requests.get", lambda *a, **kw: fake_resp)

    try:
        resp = client.get(f"/api/foods/barcode/{test_barcode}")
        assert resp.status_code == 200
        body = resp.json()
        assert body["source"] == "open_food_facts"
        assert body["data"]["nama_makanan"] == "Oat Bar Madu (FitSnack)"
        assert body["data"]["kalori_per_sajian"] == 150.0
        assert body["data"]["berat_gram"] == 35.0
        assert body["data"]["sumber"] == "Open Food Facts"

        # Scan kedua harus langsung ambil dari cache food_catalog
        monkeypatch.setattr(
            "app.routers.foods.requests.get",
            lambda *a, **kw: (_ for _ in ()).throw(AssertionError("Harusnya hit cache lokal")),
        )
        cached_resp = client.get(f"/api/foods/barcode/{test_barcode}")
        assert cached_resp.status_code == 200
        assert cached_resp.json()["source"] == "food_catalog"
    finally:
        db = SessionLocal()
        try:
            db.query(FoodCatalog).filter(FoodCatalog.barcode == test_barcode).delete()
            db.commit()
        finally:
            db.close()


def test_cari_by_barcode_not_found_and_invalid_format(monkeypatch):
    bad = client.get("/api/foods/barcode/abc")
    assert bad.status_code == 400

    not_found_resp = Mock()
    not_found_resp.status_code = 404
    not_found_resp.json.return_value = {"status": 0}
    monkeypatch.setattr("app.routers.foods.requests.get", lambda *a, **kw: not_found_resp)

    resp = client.get("/api/foods/barcode/1234567890123")
    assert resp.status_code == 404


def test_catat_via_barcode_creates_food_log_and_scales_portion():
    payload = {
        "id_user": 1,
        "barcode": "8992753211012",
        "slot_makan": "Camilan",
        "nama_makanan": "Ultra Milk UHT Cokelat 250ml",
        "jumlah_porsi": 1.5,
        "berat_gram_per_sajian": 250.0,
        "kalori_per_sajian": 180.0,
        "protein_per_sajian": 7.0,
        "karbo_per_sajian": 27.0,
        "lemak_per_sajian": 5.0,
    }
    resp = client.post("/api/foods/barcode/log", json=payload)
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "success"
    data = body["data"]
    log_id = data["id_food_log"]
    try:
        assert data["metode_input"] == "barcode"
        assert data["slot_makan"] == "Camilan"
        assert data["estimasi_gram"] == 375.0
        assert data["kalori"] == 270.0
        assert data["protein_g"] == 10.5
        assert data["karbo_g"] == 40.5
        assert data["lemak_g"] == 7.5
    finally:
        client.delete(f"/api/food-logs/{log_id}")
