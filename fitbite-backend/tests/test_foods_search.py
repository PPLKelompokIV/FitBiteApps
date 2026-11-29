from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_search_foods_default_returns_ordered_catalog():
    resp = client.get("/api/foods/search")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "success"
    assert body["total"] > 0
    assert body["elapsed_ms"] < 300

    names = [item["nama_makanan"] for item in body["data"]]
    assert names == sorted(names, key=str.lower)

    first = body["data"][0]
    for field in (
        "id_catalog",
        "nama_makanan",
        "kategori",
        "kalori_per_100g",
        "protein_per_100g",
        "karbo_per_100g",
        "lemak_per_100g",
        "sumber",
        "verified",
    ):
        assert field in first


def test_search_foods_keyword_case_insensitive():
    resp = client.get("/api/foods/search", params={"q": "ayam"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] >= 2
    assert all("ayam" in item["nama_makanan"].lower() for item in body["data"])


def test_search_foods_category_and_calorie_range_filter():
    resp = client.get(
        "/api/foods/search",
        params={"kategori": "Lauk", "kalori_range": "medium"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] > 0
    for item in body["data"]:
        assert item["kategori"] == "Lauk"
        assert 100.0 <= item["kalori_per_100g"] <= 200.0


def test_search_foods_calorie_range_low_and_high():
    low_resp = client.get("/api/foods/search", params={"kalori_range": "low"})
    assert low_resp.status_code == 200
    assert all(item["kalori_per_100g"] < 100.0 for item in low_resp.json()["data"])

    high_resp = client.get("/api/foods/search", params={"kalori_range": "high"})
    assert high_resp.status_code == 200
    assert all(item["kalori_per_100g"] > 200.0 for item in high_resp.json()["data"])


def test_search_foods_source_filter_kemasan_and_lokal():
    kemasan = client.get("/api/foods/search", params={"sumber": "kemasan"})
    assert kemasan.status_code == 200
    assert kemasan.json()["total"] > 0
    assert all(item["barcode"] for item in kemasan.json()["data"])

    lokal = client.get("/api/foods/search", params={"sumber": "lokal"})
    assert lokal.status_code == 200
    assert lokal.json()["total"] > 0
    assert all(item["barcode"] is None for item in lokal.json()["data"])


def test_search_foods_escapes_wildcards_and_handles_empty_results():
    for payload in ("100%_", "<script>alert(1)</script>", "MakananAsingXYZ123"):
        resp = client.get("/api/foods/search", params={"q": payload})
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 0
        assert body["data"] == []


def test_search_foods_rejects_invalid_calorie_bounds():
    resp = client.get("/api/foods/search", params={"min_kalori": 300, "max_kalori": 100})
    assert resp.status_code == 400
    resp_range = client.get("/api/foods/search", params={"kalori_range": "invalid"})
    assert resp_range.status_code == 400
