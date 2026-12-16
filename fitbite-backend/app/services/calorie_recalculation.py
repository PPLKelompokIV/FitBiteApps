from datetime import date

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.models.calorie_target import CalorieTarget
from app.models.food_log import FoodLog

DEFAULT_CALORIE_TARGET = 1560.0


def hitung_kuota_kalori(
    db: Session,
    id_user: int,
    tanggal: date,
    target_kalori_default: float = DEFAULT_CALORIE_TARGET,
) -> dict[str, float]:
    latest_target = (
        db.query(CalorieTarget)
        .filter(CalorieTarget.id_user == str(id_user))
        .order_by(
            CalorieTarget.tanggal_dibuat.desc(),
            CalorieTarget.id_calorie_target.desc(),
        )
        .first()
    )
    sasaran_kalori = (
        float(latest_target.sasaran_kalori_kcal_per_hari)
        if latest_target is not None
        else float(target_kalori_default)
    )

    kalori_terbakar = float(
        db.query(func.coalesce(func.sum(ActivityLog.kalori_terbakar), 0.0))
        .filter(ActivityLog.id_user == id_user, ActivityLog.tanggal == tanggal)
        .scalar()
        or 0.0
    )
    kalori_masuk = float(
        db.query(func.coalesce(func.sum(FoodLog.kalori), 0.0))
        .filter(FoodLog.id_user == id_user, FoodLog.tanggal == tanggal)
        .scalar()
        or 0.0
    )

    return {
        "sasaran_kalori": sasaran_kalori,
        "kalori_terbakar": kalori_terbakar,
        "kalori_masuk": kalori_masuk,
        "sisa_kalori": round(
            sasaran_kalori + kalori_terbakar - kalori_masuk,
            1,
        ),
    }
