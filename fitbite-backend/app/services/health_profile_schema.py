from sqlalchemy import Engine, inspect, text


_USER_PROFILE_COLUMNS = {
    "tanggal_lahir": "DATE",
    "jenis_kelamin": "VARCHAR(20)",
    "tinggi_badan_cm": "FLOAT",
    "berat_badan_awal_kg": "FLOAT",
    "target_berat_badan_kg": "FLOAT",
    "tujuan_kebugaran": "VARCHAR(20)",
    "tingkat_aktivitas": "VARCHAR(20)",
    "persetujuan_personalisasi": "BOOLEAN NOT NULL DEFAULT FALSE",
}


def ensure_health_profile_schema(engine: Engine) -> None:
    inspector = inspect(engine)
    if not inspector.has_table("users"):
        return

    existing_columns = {
        column["name"] for column in inspector.get_columns("users")
    }
    missing_columns = {
        name: definition
        for name, definition in _USER_PROFILE_COLUMNS.items()
        if name not in existing_columns
    }
    if not missing_columns:
        return

    with engine.begin() as connection:
        for name, definition in missing_columns.items():
            connection.execute(
                text(f"ALTER TABLE users ADD COLUMN {name} {definition}")
            )
