from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.routers import admin_users
from app.routers.admin_users import require_admin, router as admin_users_router
from app.routers.foods import router as foods_router

WIB = timezone(timedelta(hours=7))


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch):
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
                    ukuran_sajian TEXT,
                    berat_gram REAL,
                    kalori REAL NOT NULL,
                    protein_g REAL NOT NULL,
                    karbohidrat_g REAL NOT NULL,
                    lemak_g REAL NOT NULL,
                    serat_g REAL,
                    barcode TEXT,
                    aktif BOOLEAN NOT NULL,
                    verifikasi TEXT NOT NULL,
                    sumber TEXT NOT NULL,
                    created_at TIMESTAMP
                )
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO food_catalog
                    (id_catalog, nama_makanan, kategori, ukuran_sajian, berat_gram,
                     kalori, protein_g, karbohidrat_g, lemak_g, serat_g,
                     barcode, aktif, verifikasi, sumber, created_at)
                VALUES
                    ('11111111-1111-1111-1111-111111111111', 'Dada Ayam Panggang', 'Lauk', '1 potong (100 g)', 100.0,
                     165.0, 31.0, 0.0, 3.6, 0.0,
                     NULL, TRUE, 'Terverifikasi', 'TKPI 2019', '2026-10-01 00:00:00'),
                    ('22222222-2222-2222-2222-222222222222', 'Nasi Merah Pulen', 'Pokok', '1 piring (150 g)', 150.0,
                     166.5, 3.9, 34.5, 1.35, 2.7,
                     NULL, TRUE, 'Terverifikasi', 'Katalog referensi', '2026-10-01 00:00:00'),
                    ('33333333-3333-3333-3333-333333333333', 'Greek Yogurt Plain', 'Camilan', '1 cup (150 g)', 150.0,
                     90.0, 15.0, 5.4, 0.6, 0.0,
                     '8992753211012', TRUE, 'Terverifikasi', 'OpenFoodFacts', '2026-10-01 00:00:00'),
                    ('44444444-4444-4444-4444-444444444444', 'Sop Sayur Bening', 'Sayur', '1 mangkuk (200 g)', 200.0,
                     72.0, 2.4, 12.0, 1.2, 4.0,
                     NULL, TRUE, 'Perlu tinjau', 'Input Admin', '2026-10-01 00:00:00'),
                    ('55555555-5555-5555-5555-555555555555', 'Menu Nonaktif Rahasia', 'Lauk', '1 porsi (100 g)', 100.0,
                     250.0, 20.0, 10.0, 12.0, 1.0,
                     NULL, FALSE, 'Terverifikasi', 'TKPI 2019', '2026-10-01 00:00:00')
                """
            )
        )

    sample_user_rows = [
        {
            "id_user": "u-admin-1",
            "nama": "Raka Pratama",
            "email": "raka@fitbite.id",
            "role": "admin",
            "status_akun": "active",
            "password_hash": "secret_hash_999",
            "created_at": datetime(2026, 10, 19, 8, 30, tzinfo=WIB),
            "updated_at": datetime(2026, 12, 10, 9, 0, tzinfo=WIB),
        },
        {
            "id_user": "u-user-1",
            "nama": "Nadia Putri",
            "email": "nadia@gmail.com",
            "role": "user",
            "status_akun": "active",
            "password_hash": "secret_hash_111",
            "created_at": datetime(2026, 11, 5, 10, 15, tzinfo=WIB),
            "updated_at": datetime(2026, 12, 12, 14, 20, tzinfo=WIB),
        },
        {
            "id_user": "u-user-2",
            "nama": "Budi Santoso",
            "email": "budi@yahoo.com",
            "role": "user",
            "status_akun": "inactive",
            "password_hash": "secret_hash_222",
            "created_at": datetime(2025, 8, 14, 7, 0, tzinfo=WIB),
            "updated_at": datetime(2025, 9, 1, 11, 0, tzinfo=WIB),
        },
    ]
    monkeypatch.setattr(
        admin_users,
        "_fetch_all_safe_users",
        lambda _db: [
            admin_users._build_user_item(row, idx)
            for idx, row in enumerate(sample_user_rows, start=1)
        ],
    )

    session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    app = FastAPI()
    app.include_router(admin_users_router)
    app.include_router(foods_router)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[require_admin] = lambda: {
        "sub": "u-admin-1",
        "email": "raka@fitbite.id",
        "role": "admin",
    }

    with TestClient(app) as client:
        yield client

    engine.dispose()


def test_admin_users_search_by_role_status_code_and_date(api: TestClient):
    # Cari berdasarkan peran
    res_admin = api.get("/api/admin/users", params={"search": "administrator"})
    assert res_admin.status_code == 200
    assert [u["nama"] for u in res_admin.json()["data"]] == ["Raka Pratama"]

    res_user = api.get("/api/admin/users", params={"search": "pengguna"})
    assert res_user.status_code == 200
    assert {u["nama"] for u in res_user.json()["data"]} == {"Nadia Putri", "Budi Santoso"}

    # Cari berdasarkan status: 'aktif' tidak boleh mencocokkan 'Nonaktif'
    res_aktif = api.get("/api/admin/users", params={"search": "aktif"})
    assert res_aktif.status_code == 200
    assert {u["nama"] for u in res_aktif.json()["data"]} == {"Raka Pratama", "Nadia Putri"}

    res_nonaktif = api.get("/api/admin/users", params={"search": "nonaktif"})
    assert res_nonaktif.status_code == 200
    assert [u["nama"] for u in res_nonaktif.json()["data"]] == ["Budi Santoso"]

    # Cari berdasarkan kode akun & multi-token
    res_kode = api.get("/api/admin/users", params={"search": "FB-U-0001"})
    assert res_kode.status_code == 200
    assert [u["nama"] for u in res_kode.json()["data"]] == ["Raka Pratama"]

    res_multi = api.get("/api/admin/users", params={"search": "pengguna nonaktif"})
    assert res_multi.status_code == 200
    assert [u["nama"] for u in res_multi.json()["data"]] == ["Budi Santoso"]

    # Cari berdasarkan tanggal dibuat (tahun & bulan)
    res_date = api.get("/api/admin/users", params={"search": "2025"})
    assert res_date.status_code == 200
    assert [u["nama"] for u in res_date.json()["data"]] == ["Budi Santoso"]

    res_month = api.get("/api/admin/users", params={"search": "Oktober"})
    assert res_month.status_code == 200
    assert [u["nama"] for u in res_month.json()["data"]] == ["Raka Pratama"]

    # NFR-03: data sensitif/pribadi tidak boleh bisa dicari atau bocor
    res_secret = api.get("/api/admin/users", params={"search": "secret_hash"})
    assert res_secret.status_code == 200
    assert res_secret.json()["data"] == []


def test_food_catalog_search_across_all_attributes(api: TestClient):
    # Cari berdasarkan kategori & sinonim
    res_cat = api.get("/api/foods/search", params={"q": "Lauk"})
    assert res_cat.status_code == 200
    assert [r["nama_makanan"] for r in res_cat.json()["data"]] == ["Dada Ayam Panggang"]

    res_snack = api.get("/api/foods/search", params={"q": "snack"})
    assert res_snack.status_code == 200
    assert [r["nama_makanan"] for r in res_snack.json()["data"]] == ["Greek Yogurt Plain"]

    res_pokok = api.get("/api/foods/search", params={"q": "makanan pokok"})
    assert res_pokok.status_code == 200
    assert [r["nama_makanan"] for r in res_pokok.json()["data"]] == ["Nasi Merah Pulen"]

    # Cari berdasarkan kalori & makro (titik dan koma)
    res_kal = api.get("/api/foods/search", params={"q": "165 kkal"})
    assert res_kal.status_code == 200
    assert [r["nama_makanan"] for r in res_kal.json()["data"]] == ["Dada Ayam Panggang"]

    res_macro_comma = api.get("/api/foods/search", params={"q": "2,6"})
    assert res_macro_comma.status_code == 200
    assert [r["nama_makanan"] for r in res_macro_comma.json()["data"]] == ["Nasi Merah Pulen"]

    # Cari berdasarkan ukuran sajian / porsi
    res_porsi = api.get("/api/foods/search", params={"q": "mangkuk"})
    assert res_porsi.status_code == 200
    assert [r["nama_makanan"] for r in res_porsi.json()["data"]] == ["Sop Sayur Bening"]

    # Cari berdasarkan barcode & sumber
    res_barcode = api.get("/api/foods/search", params={"q": "8992753211012"})
    assert res_barcode.status_code == 200
    assert [r["nama_makanan"] for r in res_barcode.json()["data"]] == ["Greek Yogurt Plain"]

    res_kemasan = api.get("/api/foods/search", params={"q": "kemasan"})
    assert res_kemasan.status_code == 200
    assert [r["nama_makanan"] for r in res_kemasan.json()["data"]] == ["Greek Yogurt Plain"]

    res_tkpi = api.get("/api/foods/search", params={"q": "TKPI 2019"})
    assert res_tkpi.status_code == 200
    assert [r["nama_makanan"] for r in res_tkpi.json()["data"]] == ["Dada Ayam Panggang"]

    # Cari berdasarkan status verifikasi
    res_tinjau = api.get("/api/foods/search", params={"q": "perlu tinjau"})
    assert res_tinjau.status_code == 200
    assert [r["nama_makanan"] for r in res_tinjau.json()["data"]] == ["Sop Sayur Bening"]

    res_verif = api.get("/api/foods/search", params={"q": "terverifikasi"})
    assert res_verif.status_code == 200
    names_verif = {r["nama_makanan"] for r in res_verif.json()["data"]}
    assert "Sop Sayur Bening" not in names_verif
    assert names_verif == {"Dada Ayam Panggang", "Nasi Merah Pulen", "Greek Yogurt Plain"}

    # Pencarian multi-token gabungan atribut
    res_multi = api.get("/api/foods/search", params={"q": "lauk 165 terverifikasi"})
    assert res_multi.status_code == 200
    assert [r["nama_makanan"] for r in res_multi.json()["data"]] == ["Dada Ayam Panggang"]

    # Wildcard tetap literal dan item nonaktif tidak muncul
    res_wild = api.get("/api/foods/search", params={"q": "100%_"})
    assert res_wild.status_code == 200
    assert res_wild.json()["total"] == 0

    res_inactive = api.get("/api/foods/search", params={"q": "Rahasia"})
    assert res_inactive.status_code == 200
    assert res_inactive.json()["total"] == 0
