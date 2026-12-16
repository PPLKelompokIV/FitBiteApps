import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.routers.activity_logs import activities_router
from app.services.activity_catalog_schema import ensure_activity_catalog_schema


@pytest.fixture
def api():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session_factory = sessionmaker(bind=engine)
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE aktivitas_katalog (
                    id_aktivitas TEXT PRIMARY KEY,
                    nama_aktivitas TEXT NOT NULL,
                    kategori TEXT NOT NULL,
                    nilai_met REAL NOT NULL,
                    deskripsi TEXT,
                    aktif BOOLEAN NOT NULL DEFAULT TRUE
                )
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO aktivitas_katalog
                    (id_aktivitas, nama_aktivitas, kategori, nilai_met, deskripsi)
                VALUES
                    ('light-1', 'Jalan santai', 'Ringan', 3.0, 'Jalan ringan'),
                    ('moderate-1', 'Jalan cepat', 'Sedang', 4.5, 'Jalan stabil'),
                    ('moderate-light-1', 'Senam Aerobik Ringan 30 menit', 'Sedang', 3.5, 'Aerobik ringan'),
                    ('vigorous-1', 'Jogging', 'Berat', 7.0, 'Lari santai')
                """
            )
        )

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    test_app = FastAPI()
    test_app.include_router(activities_router)
    test_app.dependency_overrides[get_db] = override_get_db
    test_app.state.session_factory = session_factory

    with TestClient(test_app) as client:
        yield client

    engine.dispose()


@pytest.mark.parametrize(
    ("score", "expected_category"),
    [(1, "Ringan"), (2, "Ringan"), (3, "Sedang"), (4, "Sedang"), (5, "Berat")],
)
def test_recommendations_match_energy_score_to_catalog_category(
    api, score, expected_category
):
    response = api.get(
        "/api/activities/recommendations",
        params={"skor_energi": score},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["skor_energi"] == score
    assert data["kategori_disarankan"] == expected_category
    assert data["aktivitas"]
    assert all(
        activity["kategori"] == expected_category
        for activity in data["aktivitas"]
    )


def test_score_three_and_four_recommend_different_moderate_activities(api):
    score_three = api.get(
        "/api/activities/recommendations",
        params={"skor_energi": 3},
    ).json()["data"]
    score_four = api.get(
        "/api/activities/recommendations",
        params={"skor_energi": 4},
    ).json()["data"]

    assert score_three["kategori_disarankan"] == "Sedang"
    assert score_four["kategori_disarankan"] == "Sedang"
    assert score_three["aktivitas"][0]["nama_aktivitas"] == (
        "Senam Aerobik Ringan 30 menit"
    )
    assert score_four["aktivitas"][0]["nama_aktivitas"] == "Jalan cepat"


@pytest.mark.parametrize("score", [0, 6])
def test_recommendations_reject_energy_scores_outside_valid_range(api, score):
    response = api.get(
        "/api/activities/recommendations",
        params={"skor_energi": score},
    )

    assert response.status_code == 422


def test_recommendations_report_when_catalog_has_no_matching_category(api):
    with api.app.state.session_factory() as db:
        db.execute(
            text("DELETE FROM aktivitas_katalog WHERE kategori = :kategori"),
            {"kategori": "Ringan"},
        )
        db.commit()

    response = api.get(
        "/api/activities/recommendations",
        params={"skor_energi": 1},
    )

    assert response.status_code == 404
    assert "kategori Ringan" in response.json()["detail"]


def test_catalog_initialization_seeds_missing_rows_without_overwriting_existing():
    engine = create_engine("sqlite://")
    ensure_activity_catalog_schema(engine)

    with engine.begin() as connection:
        connection.execute(
            text(
                """
                UPDATE aktivitas_katalog
                SET nama_aktivitas = 'Aktivitas yang sudah ada'
                WHERE id_aktivitas = :id_aktivitas
                """
            ),
            {"id_aktivitas": "b0000001-0000-0000-0000-000000000001"},
        )

    ensure_activity_catalog_schema(engine)
    with engine.connect() as connection:
        name = connection.execute(
            text(
                """
                SELECT nama_aktivitas
                FROM aktivitas_katalog
                WHERE id_aktivitas = :id_aktivitas
                """
            ),
            {"id_aktivitas": "b0000001-0000-0000-0000-000000000001"},
        ).scalar_one()

    assert name == "Aktivitas yang sudah ada"
    engine.dispose()
