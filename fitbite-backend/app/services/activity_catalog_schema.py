from sqlalchemy import Engine, text


_DEFAULT_ACTIVITIES = (
    (
        "b0000001-0000-0000-0000-000000000001",
        "Jalan Santai (3.5 - 4 km/jam)",
        "Ringan",
        3.0,
        "Jalan perlahan santai di jalan datar atau sekitar rumah",
    ),
    (
        "b0000001-0000-0000-0000-000000000004",
        "Jalan Cepat (5.5 - 6 km/jam)",
        "Sedang",
        4.5,
        "Brisk walking dengan detak jantung stabil",
    ),
    (
        "b0000001-0000-0000-0000-000000000010",
        "Senam Aerobik Ringan 30 menit",
        "Sedang",
        3.5,
        "Gerakan aerobik berdampak rendah dengan tempo nyaman",
    ),
    (
        "b0000001-0000-0000-0000-000000000009",
        "Lari Santai / Jogging (8 km/jam)",
        "Berat",
        7.0,
        "Jogging stabil di luar ruangan atau treadmill",
    ),
)


def ensure_activity_catalog_schema(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS aktivitas_katalog (
                    id_aktivitas UUID PRIMARY KEY,
                    nama_aktivitas VARCHAR(150) NOT NULL,
                    kategori VARCHAR(50) NOT NULL,
                    nilai_met NUMERIC(4, 2) NOT NULL CHECK (nilai_met > 0),
                    deskripsi TEXT,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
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
                    (:id_aktivitas, :nama_aktivitas, :kategori, :nilai_met, :deskripsi)
                ON CONFLICT (id_aktivitas) DO NOTHING
                """
            ),
            [
                {
                    "id_aktivitas": activity[0],
                    "nama_aktivitas": activity[1],
                    "kategori": activity[2],
                    "nilai_met": activity[3],
                    "deskripsi": activity[4],
                }
                for activity in _DEFAULT_ACTIVITIES
            ],
        )
