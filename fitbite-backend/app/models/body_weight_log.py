from datetime import date, datetime, timezone

from sqlalchemy import Column, Date, DateTime, Float, Integer, UniqueConstraint

from app.database import Base


class BodyWeightLog(Base):
    __tablename__ = "body_weight_logs"
    __table_args__ = (
        UniqueConstraint("id_user", "tanggal", name="uq_body_weight_logs_user_date"),
    )

    id_body_weight_log = Column(Integer, primary_key=True, index=True, autoincrement=True)
    id_user = Column(Integer, nullable=False)
    tanggal = Column(Date, nullable=False, default=date.today)
    berat_kg = Column(Float, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
