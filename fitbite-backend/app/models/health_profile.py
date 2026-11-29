from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, Date, DateTime, Float, String

from app.database import Base


class HealthProfile(Base):
    __tablename__ = "health_profiles"

    id_user = Column(String(64), primary_key=True)
    tanggal_lahir = Column(Date, nullable=True)
    jenis_kelamin = Column(String(20), nullable=True)
    tinggi_badan_cm = Column(Float, nullable=True)
    berat_badan_awal_kg = Column(Float, nullable=True)
    target_berat_badan_kg = Column(Float, nullable=True)
    tujuan_kebugaran = Column(String(20), nullable=True)
    tingkat_aktivitas = Column(String(20), nullable=True)
    persetujuan_personalisasi = Column(Boolean, nullable=False, default=False)
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
