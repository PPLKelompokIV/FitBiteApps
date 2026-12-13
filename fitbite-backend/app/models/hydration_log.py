from datetime import date
from sqlalchemy import Column, Date, Integer
from app.database import Base


class HydrationLog(Base):
    __tablename__ = "hydration_logs"

    id_hydration_log = Column(Integer, primary_key=True, index=True, autoincrement=True)
    id_user = Column(Integer, nullable=False, default=1, index=True)
    tanggal = Column(Date, nullable=False, default=date.today, index=True)
    target_dasar_ml = Column(Integer, nullable=False, default=2000)
    penambahan_cairan_ml = Column(Integer, nullable=False, default=0)
    target_dinamis = Column(Integer, nullable=False, default=2000)
    total_diminum_ml = Column(Integer, nullable=False, default=0)
