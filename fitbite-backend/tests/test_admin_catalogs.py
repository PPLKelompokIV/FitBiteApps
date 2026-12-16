import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.routers.admin_activities import router as admin_activities_router
from app.routers.admin_foods import router as admin_foods_router
from app.routers.admin_users import require_admin
from app.routers.activity_logs import activities_router
from app.services.activity_catalog_schema import ensure_activity_catalog_schema
from app.services.food_catalog_schema import ensure_food_catalog_schema


@pytest.fixture
def api():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE food_catalog (
                    id_catalog TEXT PRIMARY KEY,
                    nama_makanan TEXT NOT NULL,
                    kategori TEXT NOT NULL,
                    berat_gram REAL NOT NULL,
                    kalori REAL NOT NULL,
                    protein_g REAL NOT NULL,
                    karbohidrat_g REAL NOT NULL,
                    lemak_g REAL NOT NULL,
                    sumber TEXT NOT NULL,
                    verifikasi TEXT NOT NULL,
                    aktif BOOLEAN NOT NULL
                )
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO food_catalog
                    (id_catalog, nama_makanan, kategori, berat_gram, kalori,
                     protein_g, karbohidrat_g, lemak_g, sumber, verifikasi, aktif)
                VALUES
                    ('food-1', 'Nasi merah', 'Pokok', 100, 111, 2.6, 23, 0.9,
                     'Katalog referensi', 'Perlu tinjau', TRUE)
                """
            )
        )
        connection.execute(
            text(
                """
                CREATE TABLE aktivitas_katalog (
                    id_aktivitas TEXT PRIMARY KEY,
                    nama_aktivitas TEXT NOT NULL,
                    kategori_aktivitas TEXT NOT NULL,
                    kategori TEXT NOT NULL,
                    nilai_met REAL NOT NULL,
                    deskripsi TEXT,
                    aktif BOOLEAN NOT NULL
                )
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO aktivitas_katalog
                    (id_aktivitas, nama_aktivitas, kategori_aktivitas, kategori,
                     nilai_met, deskripsi, aktif)
                VALUES
                    ('activity-1', 'Jalan santai', 'Jalan kaki', 'Ringan',
                     3.0, 'Jalan ringan', TRUE)
                """
            )
        )

    session_factory = sessionmaker(bind=engine)

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    test_app = FastAPI()
    test_app.include_router(admin_foods_router)
    test_app.include_router(admin_activities_router)
    test_app.include_router(activities_router)
    test_app.dependency_overrides[get_db] = override_get_db
    test_app.dependency_overrides[require_admin] = lambda: {"role": "admin"}

    with TestClient(test_app) as client:
        yield client
    engine.dispose()


def test_food_admin_api_lists_and_persists_catalog_changes(api):
    initial = api.get("/api/admin/foods")
    assert initial.status_code == 200
    assert len(initial.json()["data"]) == 1

    created = api.post(
        "/api/admin/foods",
        json={
            "nama": "Tempe kukus",
            "kategori": "Lauk",
            "basis": 100,
            "kkal": 150,
            "protein": 15,
            "karbo": 10,
            "lemak": 5,
            "sumber": "Referensi internal",
            "verifikasi": "Terverifikasi",
        },
    )
    assert created.status_code == 201
    new_food = created.json()["data"]
    assert new_food["aktif"] is True
    assert len(api.get("/api/admin/foods").json()["data"]) == 2

    updated = api.put(
        f"/api/admin/foods/{new_food['id']}",
        json={
            "nama": "Tempe kukus khusus",
            "kategori": "Lauk",
            "basis": 100,
            "kkal": 155,
            "protein": 15,
            "karbo": 10,
            "lemak": 5,
            "sumber": "Referensi internal",
            "verifikasi": "Terverifikasi",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["nama"] == "Tempe kukus khusus"

    deactivated = api.patch(
        f"/api/admin/foods/{new_food['id']}/status",
        json={"aktif": False},
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["data"]["aktif"] is False


def test_activity_admin_api_lists_and_persists_catalog_changes(api):
    initial = api.get("/api/admin/activities")
    assert initial.status_code == 200
    assert len(initial.json()["data"]) == 1

    created = api.post(
        "/api/admin/activities",
        json={
            "nama": "Lari santai",
            "kategori": "Kardio",
            "kategoriEnergi": "Sedang",
            "met": 7,
        },
    )
    assert created.status_code == 201
    new_activity = created.json()["data"]
    assert new_activity["aktif"] is True
    assert len(api.get("/api/admin/activities").json()["data"]) == 2

    deactivated = api.patch(
        f"/api/admin/activities/{new_activity['id']}/status",
        json={"aktif": False},
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["data"]["aktif"] is False
    no_recommendations = api.get(
        "/api/activities/recommendations",
        params={"skor_energi": 4},
    )
    assert no_recommendations.status_code == 404


def test_admin_catalog_endpoints_require_admin_authentication(api):
    api.app.dependency_overrides.pop(require_admin)

    foods_response = api.get("/api/admin/foods")
    activities_response = api.get("/api/admin/activities")

    assert foods_response.status_code == 401
    assert activities_response.status_code == 401


def test_catalog_schema_migrations_add_metadata_to_existing_rows():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE food_catalog (
                    id_catalog TEXT PRIMARY KEY,
                    nama_makanan TEXT NOT NULL,
                    kategori TEXT NOT NULL,
                    ukuran_sajian TEXT,
                    berat_gram REAL,
                    kalori REAL NOT NULL,
                    protein_g REAL NOT NULL DEFAULT 0,
                    karbohidrat_g REAL NOT NULL DEFAULT 0,
                    lemak_g REAL NOT NULL DEFAULT 0,
                    serat_g REAL DEFAULT 0,
                    barcode TEXT UNIQUE,
                    created_at TEXT
                )
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO food_catalog
                    (id_catalog, nama_makanan, kategori, berat_gram, kalori)
                VALUES ('legacy-food', 'Makanan lama', 'Pokok', 100, 100)
                """
            )
        )
        connection.execute(
            text(
                """
                CREATE TABLE aktivitas_katalog (
                    id_aktivitas TEXT PRIMARY KEY,
                    nama_aktivitas TEXT NOT NULL,
                    kategori TEXT NOT NULL,
                    nilai_met REAL NOT NULL,
                    deskripsi TEXT
                )
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO aktivitas_katalog
                    (id_aktivitas, nama_aktivitas, kategori, nilai_met)
                VALUES ('legacy-activity', 'Jalan santai', 'Ringan', 3.0)
                """
            )
        )

    ensure_food_catalog_schema(engine)
    ensure_activity_catalog_schema(engine)
    ensure_activity_catalog_schema(engine)

    with engine.connect() as connection:
        food = connection.execute(
            text(
                """
                SELECT aktif, verifikasi, sumber
                FROM food_catalog
                WHERE id_catalog = 'legacy-food'
                """
            )
        ).mappings().one()
        activity = connection.execute(
            text(
                """
                SELECT aktif, kategori_aktivitas
                FROM aktivitas_katalog
                WHERE id_aktivitas = 'legacy-activity'
                """
            )
        ).mappings().one()

    assert bool(food["aktif"]) is True
    assert food["verifikasi"] == "Terverifikasi"
    assert food["sumber"] == "Katalog referensi"
    assert bool(activity["aktif"]) is True
    assert activity["kategori_aktivitas"] == "Jalan kaki"
    engine.dispose()
