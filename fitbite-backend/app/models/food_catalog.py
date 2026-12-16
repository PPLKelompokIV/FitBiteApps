from sqlalchemy import Boolean, Column, DateTime, Numeric, String, text
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class FoodCatalog(Base):
    """Model ORM untuk tabel referensi food_catalog di PostgreSQL."""

    __tablename__ = "food_catalog"

    id_catalog = Column(
        UUID(as_uuid=False),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    nama_makanan = Column(String(150), nullable=False)
    kategori = Column(String(50), nullable=False)
    ukuran_sajian = Column(String(100), nullable=True, default="100 g")
    berat_gram = Column(Numeric(6, 2), nullable=True, default=100.0)
    kalori = Column(Numeric(7, 2), nullable=False)
    protein_g = Column(Numeric(6, 2), nullable=False, default=0.0)
    karbohidrat_g = Column(Numeric(6, 2), nullable=False, default=0.0)
    lemak_g = Column(Numeric(6, 2), nullable=False, default=0.0)
    serat_g = Column(Numeric(6, 2), nullable=True, default=0.0)
    barcode = Column(String(50), unique=True, nullable=True)
    aktif = Column(Boolean, nullable=False, server_default=text("TRUE"))
    verifikasi = Column(
        String(30), nullable=False, server_default=text("'Terverifikasi'")
    )
    sumber = Column(
        String(150), nullable=False, server_default=text("'Katalog referensi'")
    )
    created_at = Column(DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"))
