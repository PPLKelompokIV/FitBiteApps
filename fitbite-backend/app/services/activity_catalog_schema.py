from sqlalchemy import Engine, inspect, text


_DEFAULT_ACTIVITIES = (
    (
        "b0000001-0000-0000-0000-000000000001",
        "Jalan Santai (3.5 - 4 km/jam)",
        "Ringan",
        3.0,
        "Jalan perlahan santai di jalan datar atau sekitar rumah",
        "Jalan kaki",
    ),
    (
        "b0000001-0000-0000-0000-000000000004",
        "Jalan Cepat (5.5 - 6 km/jam)",
        "Sedang",
        4.5,
        "Brisk walking dengan detak jantung stabil",
        "Jalan kaki",
    ),
    (
        "b0000001-0000-0000-0000-000000000010",
        "Senam Aerobik Ringan 30 menit",
        "Sedang",
        3.5,
        "Gerakan aerobik berdampak rendah dengan tempo nyaman",
        "Kardio",
    ),
    (
        "b0000001-0000-0000-0000-000000000009",
        "Lari Santai / Jogging (8 km/jam)",
        "Berat",
        7.0,
        "Jogging stabil di luar ruangan atau treadmill",
        "Kardio",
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
                    kategori_aktivitas VARCHAR(50) NOT NULL DEFAULT 'Lainnya',
                    aktif BOOLEAN NOT NULL DEFAULT TRUE,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )
        columns = {
            column["name"]
            for column in inspect(connection).get_columns("aktivitas_katalog")
        }
        needs_activity_category_backfill = "kategori_aktivitas" not in columns
        migrations = {
            "kategori_aktivitas": "VARCHAR(50) NOT NULL DEFAULT 'Lainnya'",
            "aktif": "BOOLEAN NOT NULL DEFAULT TRUE",
        }
        for column_name, definition in migrations.items():
            if column_name not in columns:
                connection.execute(
                    text(
                        f"ALTER TABLE aktivitas_katalog ADD COLUMN {column_name} {definition}"
                    )
                )
        if needs_activity_category_backfill:
            connection.execute(
                text(
                    """
                    UPDATE aktivitas_katalog
                    SET kategori_aktivitas = CASE
                        WHEN lower(nama_aktivitas) LIKE '%jalan%' THEN 'Jalan kaki'
                        WHEN lower(nama_aktivitas) LIKE '%lari%'
                          OR lower(nama_aktivitas) LIKE '%jogging%'
                          OR lower(nama_aktivitas) LIKE '%aerobik%' THEN 'Kardio'
                        ELSE kategori_aktivitas
                    END
                    WHERE kategori_aktivitas = 'Lainnya'
                    """
                )
            )
        connection.execute(
            text(
                """
                INSERT INTO aktivitas_katalog
                    (id_aktivitas, nama_aktivitas, kategori, nilai_met, deskripsi, kategori_aktivitas)
                VALUES
                    (:id_aktivitas, :nama_aktivitas, :kategori, :nilai_met, :deskripsi, :kategori_aktivitas)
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
                    "kategori_aktivitas": activity[5],
                }
                for activity in _DEFAULT_ACTIVITIES
            ],
        )
