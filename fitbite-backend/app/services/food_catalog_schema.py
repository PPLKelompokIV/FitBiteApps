from sqlalchemy import Engine, inspect, text


_DEFAULT_FOOD_CATALOG = (
    # Makanan Pokok
    ("a0000001-0000-0000-0000-000000000002", "Nasi Merah", "Pokok", "1 piring sedang (100g)", 100.0, 111.0, 2.6, 23.0, 0.9, 1.8),
    ("a0000001-0000-0000-0000-000000000003", "Oatmeal Matang", "Pokok", "1 mangkuk (100g)", 100.0, 71.0, 2.5, 12.0, 1.5, 1.7),
    ("a0000001-0000-0000-0000-000000000004", "Kentang Rebus", "Pokok", "1 buah sedang (100g)", 100.0, 87.0, 1.9, 20.1, 0.1, 1.8),
    ("a0000001-0000-0000-0000-000000000005", "Roti Gandum Utuh", "Pokok", "1 lembar (40g)", 40.0, 95.0, 4.0, 17.0, 1.2, 2.5),
    ("a0000001-0000-0000-0000-000000000006", "Ubi Jalar Rebus", "Pokok", "1 buah sedang (100g)", 100.0, 86.0, 1.6, 20.1, 0.1, 3.0),
    # Lauk Protein Sehat
    ("a0000002-0000-0000-0000-000000000001", "Dada Ayam Rebus (Skinless)", "Lauk", "1 potong (100g)", 100.0, 165.0, 31.0, 0.0, 3.6, 0.0),
    ("a0000002-0000-0000-0000-000000000002", "Dada Ayam Panggang", "Lauk", "1 potong (100g)", 100.0, 195.0, 29.5, 1.2, 7.8, 0.0),
    ("a0000002-0000-0000-0000-000000000003", "Telur Ayam Rebus", "Lauk", "1 butir (50g)", 50.0, 78.0, 6.3, 0.6, 5.3, 0.0),
    ("a0000002-0000-0000-0000-000000000005", "Tempe Bacem", "Lauk", "1 potong (50g)", 50.0, 118.0, 7.5, 9.8, 4.8, 1.5),
    ("a0000002-0000-0000-0000-000000000007", "Tahu Putih Kukus", "Lauk", "1 potong besar (100g)", 100.0, 76.0, 8.1, 1.9, 4.8, 0.3),
    ("a0000002-0000-0000-0000-000000000008", "Ikan Nila Bakar", "Lauk", "1 ekor sedang (100g)", 100.0, 128.0, 26.0, 0.0, 2.7, 0.0),
    ("a0000002-0000-0000-0000-000000000009", "Ikan Salmon Panggang", "Lauk", "1 potong fillet (100g)", 100.0, 206.0, 22.0, 0.0, 12.3, 0.0),
    # Sayuran
    ("a0000003-0000-0000-0000-000000000001", "Sayur Bening Bayam Jagung", "Sayur", "1 mangkuk sedang (150g)", 150.0, 45.0, 2.8, 8.5, 0.4, 2.5),
    ("a0000003-0000-0000-0000-000000000002", "Sayur Asem Khas Jawa", "Sayur", "1 mangkuk sedang (150g)", 150.0, 60.0, 2.0, 11.0, 0.6, 2.1),
    ("a0000003-0000-0000-0000-000000000004", "Brokoli Kukus", "Sayur", "1 mangkuk (100g)", 100.0, 35.0, 2.4, 7.2, 0.4, 2.6),
    ("a0000003-0000-0000-0000-000000000005", "Capcay Kuah Komplit", "Sayur", "1 mangkuk (150g)", 150.0, 95.0, 5.0, 10.0, 4.0, 3.5),
    # Buah-buahan
    ("a0000004-0000-0000-0000-000000000001", "Pisang Cavendish", "Buah", "1 buah sedang (118g)", 118.0, 105.0, 1.3, 27.0, 0.3, 3.1),
    ("a0000004-0000-0000-0000-000000000002", "Apel Fuji Segar", "Buah", "1 buah sedang (150g)", 150.0, 95.0, 0.5, 25.0, 0.3, 4.4),
    ("a0000004-0000-0000-0000-000000000003", "Pepaya Potong Segar", "Buah", "1 mangkuk (150g)", 150.0, 62.0, 0.9, 15.0, 0.4, 2.5),
    ("a0000004-0000-0000-0000-000000000004", "Alpukat Mentega Matang", "Buah", "1/2 buah (100g)", 100.0, 160.0, 2.0, 8.5, 14.7, 6.7),
    ("a0000004-0000-0000-0000-000000000005", "Jeruk Manis Sunkist", "Buah", "1 buah sedang (130g)", 130.0, 62.0, 1.2, 15.4, 0.2, 3.1),
    # Camilan Sehat
    ("a0000005-0000-0000-0000-000000000001", "Almond Panggang Tanpa Garam", "Camilan", "1 genggam (30g)", 30.0, 170.0, 6.0, 6.0, 15.0, 3.5),
    ("a0000005-0000-0000-0000-000000000002", "Greek Yogurt Plain Low Fat", "Camilan", "1 cup (150g)", 150.0, 100.0, 15.0, 6.0, 1.5, 0.0),
    ("a0000005-0000-0000-0000-000000000003", "Edamame Rebus", "Camilan", "1 mangkuk kecil (100g)", 100.0, 122.0, 11.0, 10.0, 5.0, 5.2),
)


def ensure_food_catalog_schema(engine: Engine) -> None:
    """Memastikan tabel food_catalog tersedia dan memiliki data referensi makanan sehat."""
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS food_catalog (
                    id_catalog UUID PRIMARY KEY,
                    nama_makanan VARCHAR(150) NOT NULL,
                    kategori VARCHAR(50) NOT NULL,
                    ukuran_sajian VARCHAR(100) DEFAULT '100 g',
                    berat_gram NUMERIC(6, 2) DEFAULT 100.0 CHECK (berat_gram > 0),
                    kalori NUMERIC(7, 2) NOT NULL CHECK (kalori >= 0),
                    protein_g NUMERIC(6, 2) NOT NULL DEFAULT 0 CHECK (protein_g >= 0),
                    karbohidrat_g NUMERIC(6, 2) NOT NULL DEFAULT 0 CHECK (karbohidrat_g >= 0),
                    lemak_g NUMERIC(6, 2) NOT NULL DEFAULT 0 CHECK (lemak_g >= 0),
                    serat_g NUMERIC(6, 2) DEFAULT 0 CHECK (serat_g >= 0),
                    barcode VARCHAR(50) UNIQUE,
                    aktif BOOLEAN NOT NULL DEFAULT TRUE,
                    verifikasi VARCHAR(30) NOT NULL DEFAULT 'Terverifikasi',
                    sumber VARCHAR(150) NOT NULL DEFAULT 'Katalog referensi',
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )
        columns = {column["name"] for column in inspect(connection).get_columns("food_catalog")}
        migrations = {
            "aktif": "BOOLEAN NOT NULL DEFAULT TRUE",
            "verifikasi": "VARCHAR(30) NOT NULL DEFAULT 'Terverifikasi'",
            "sumber": "VARCHAR(150) NOT NULL DEFAULT 'Katalog referensi'",
        }
        for column_name, definition in migrations.items():
            if column_name not in columns:
                connection.execute(
                    text(
                        f"ALTER TABLE food_catalog ADD COLUMN {column_name} {definition}"
                    )
                )
        connection.execute(
            text(
                """
                INSERT INTO food_catalog (
                    id_catalog, nama_makanan, kategori, ukuran_sajian,
                    berat_gram, kalori, protein_g, karbohidrat_g, lemak_g, serat_g
                )
                VALUES (
                    :id_catalog, :nama_makanan, :kategori, :ukuran_sajian,
                    :berat_gram, :kalori, :protein_g, :karbohidrat_g, :lemak_g, :serat_g
                )
                ON CONFLICT (id_catalog) DO NOTHING
                """
            ),
            [
                {
                    "id_catalog": item[0],
                    "nama_makanan": item[1],
                    "kategori": item[2],
                    "ukuran_sajian": item[3],
                    "berat_gram": item[4],
                    "kalori": item[5],
                    "protein_g": item[6],
                    "karbohidrat_g": item[7],
                    "lemak_g": item[8],
                    "serat_g": item[9],
                }
                for item in _DEFAULT_FOOD_CATALOG
            ],
        )
