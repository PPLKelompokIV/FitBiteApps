import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.routers import auth, health_profiles
from app.routers.health_profiles import router
from app.services.health_profile_store import save_health_profile


@pytest.fixture
def health_profile_client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session_local = sessionmaker(
        autocommit=False, autoflush=False, bind=engine
    )
    app = FastAPI()
    app.include_router(router)
    def override_get_db():
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[health_profiles._current_user_id] = lambda: "test-user"
    monkeypatch.setattr(health_profiles, "get_pg_connection", lambda: None)

    with TestClient(app) as client:
        yield client
    engine.dispose()


def test_health_profile_can_be_saved_and_loaded_with_bmi(health_profile_client):
    client = health_profile_client
    response = client.put(
        "/api/health-profile/me",
        json={
            "tanggal_lahir": "1998-04-12",
            "jenis_kelamin": "perempuan",
            "tinggi_badan_cm": 160,
            "berat_badan_awal_kg": 64,
            "target_berat_badan_kg": 60,
            "tujuan_kebugaran": "lose",
            "tingkat_aktivitas": "ringan",
            "persetujuan_personalisasi": True,
        },
    )

    assert response.status_code == 200
    saved = response.json()["data"]
    assert saved["id_user"] == "test-user"
    assert saved["bmi"] == 25.0
    assert saved["bmi_category"] == "Berat badan berlebih"
    assert saved["profile_complete"] is True

    loaded = client.get("/api/health-profile/me")
    assert loaded.status_code == 200
    assert loaded.json()["data"]["target_berat_badan_kg"] == 60


def test_health_profile_rejects_future_birth_date(health_profile_client):
    response = health_profile_client.put(
        "/api/health-profile/me",
        json={
            "tanggal_lahir": "2999-01-01",
            "jenis_kelamin": "perempuan",
            "tinggi_badan_cm": 160,
            "berat_badan_awal_kg": 64,
            "target_berat_badan_kg": 60,
            "tujuan_kebugaran": "lose",
            "tingkat_aktivitas": "ringan",
            "persetujuan_personalisasi": True,
        },
    )

    assert response.status_code == 422


def test_health_profile_postgres_save_does_not_require_users_updated_at():
    class LegacySchemaCursor:
        rowcount = 1

        def execute(self, query, parameters):
            if query.lstrip().startswith("UPDATE"):
                assert "updated_at" not in query

        def fetchone(self):
            return (
                "test-user",
                "1998-04-12",
                "perempuan",
                160,
                64,
                60,
                "lose",
                "ringan",
                True,
            )

        def close(self):
            pass

    class LegacySchemaConnection:
        def cursor(self):
            return LegacySchemaCursor()

        def commit(self):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    saved = save_health_profile(
        "test-user",
        {
            "tanggal_lahir": "1998-04-12",
            "jenis_kelamin": "perempuan",
            "tinggi_badan_cm": 160,
            "berat_badan_awal_kg": 64,
            "target_berat_badan_kg": 60,
            "tujuan_kebugaran": "lose",
            "tingkat_aktivitas": "ringan",
            "persetujuan_personalisasi": True,
        },
        connection_factory=LegacySchemaConnection,
    )

    assert saved["id_user"] == "test-user"
    assert saved["target_berat_badan_kg"] == 60


@pytest.mark.parametrize(
    ("profile_complete", "redirect_url"),
    [
        (False, "/profil-kesehatan"),
        (True, "/bodycheckpagi"),
    ],
)
def test_login_redirect_depends_on_profile_completion(
    monkeypatch, profile_complete, redirect_url
):
    profile_fields = {
        "tanggal_lahir": "1998-04-12",
        "jenis_kelamin": "perempuan",
        "tinggi_badan_cm": 160,
        "berat_badan_awal_kg": 64,
        "target_berat_badan_kg": 60,
        "tujuan_kebugaran": "lose",
        "tingkat_aktivitas": "ringan",
        "persetujuan_personalisasi": True,
    }
    if not profile_complete:
        profile_fields["tanggal_lahir"] = None
    monkeypatch.setattr(auth, "get_pg_connection", lambda: None)
    monkeypatch.setattr(auth, "load_health_profile", lambda *args, **kwargs: profile_fields)

    response = auth.login_user(
        auth.LoginRequest(email="budi@fitbite.com", password="Budi123!")
    )

    assert response["user"]["profile_complete"] is profile_complete
    assert response["redirect_url"] == redirect_url
