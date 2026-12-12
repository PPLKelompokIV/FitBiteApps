from sqlalchemy import Column, Date, Float, Integer, String, UniqueConstraint

from app.database import Base


class BodyCheckDetail(Base):
    __tablename__ = "body_check_details"
    __table_args__ = (
        UniqueConstraint("id_user", "tanggal", name="uq_body_check_details_user_date"),
    )

    id_body_check_detail = Column(Integer, primary_key=True, index=True, autoincrement=True)
    id_user = Column(Integer, nullable=False, index=True)
    tanggal = Column(Date, nullable=False, index=True)
    durasi_tidur_jam = Column(Float, nullable=False, default=0.0)
    kualitas_tidur = Column(String(40), nullable=False, default="")
    level_energi = Column(Integer, nullable=False, default=0)
    intensitas_rencana = Column(String(40), nullable=False, default="")
