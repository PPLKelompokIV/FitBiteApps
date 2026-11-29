import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

<<<<<<< HEAD
# Menggunakan koneksi lokal langsung (aman tanpa file .env)
SQLALCHEMY_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://postgres:Aqumiabi12!@localhost:5432/fitbite_db"
)
=======
load_dotenv()

SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL")
if not SQLALCHEMY_DATABASE_URL:
    # Fallback aman ke SQLite lokal jika DATABASE_URL PostgreSQL belum dikonfigurasi
    SQLALCHEMY_DATABASE_URL = "sqlite:///./fitbite.db"
>>>>>>> origin/main

if SQLALCHEMY_DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}
elif "postgresql" in SQLALCHEMY_DATABASE_URL:
    connect_args = {"connect_timeout": 2}
else:
    connect_args = {}

# SQLAlchemy 2.1 memilih driver ``psycopg`` untuk URL PostgreSQL polos,
# sedangkan requirements proyek memasang psycopg2-binary. Pakai driver yang
# memang tersedia agar environment `.venv` dapat menyalakan backend.
if SQLALCHEMY_DATABASE_URL.startswith("postgresql://"):
    SQLALCHEMY_DATABASE_URL = SQLALCHEMY_DATABASE_URL.replace(
        "postgresql://", "postgresql+psycopg2://", 1
    )

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args=connect_args,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
