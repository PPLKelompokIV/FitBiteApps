import os

import psycopg2


def get_pg_connection():
    db_url = os.getenv("DATABASE_URL")
    if db_url:
        try:
            return psycopg2.connect(db_url, connect_timeout=3)
        except Exception:
            pass

    try:
        return psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=os.getenv("DB_PORT", "5432"),
            dbname=os.getenv("DB_NAME", "fitbite_db"),
            user=os.getenv("DB_USER", "postgres"),
            password=os.getenv("DB_PASSWORD", "102042400109"),
            connect_timeout=3,
        )
    except Exception:
        return None
