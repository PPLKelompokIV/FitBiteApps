from datetime import date
from typing import Optional

from sqlalchemy.orm import Session

from app.models.body_check_detail import BodyCheckDetail
from app.models.body_weight_log import BodyWeightLog
from app.schemas.body_check import BodyCheckCreateRequest


def get_body_check(db: Session, id_user: int, tanggal: date) -> Optional[dict]:
    weight_log = (
        db.query(BodyWeightLog)
        .filter(BodyWeightLog.id_user == id_user, BodyWeightLog.tanggal == tanggal)
        .first()
    )
    detail = (
        db.query(BodyCheckDetail)
        .filter(BodyCheckDetail.id_user == id_user, BodyCheckDetail.tanggal == tanggal)
        .first()
    )
    if weight_log is None and detail is None:
        return None

    return {
        "id_body_weight_log": weight_log.id_body_weight_log if weight_log else None,
        "tanggal": tanggal.isoformat(),
        "weight": float(weight_log.berat_kg) if weight_log else None,
        "sleepDuration": float(detail.durasi_tidur_jam) if detail else 0.0,
        "sleepQuality": detail.kualitas_tidur if detail else "",
        "energyLevel": detail.level_energi if detail else 0,
        "plannedIntensity": detail.intensitas_rencana if detail else "",
    }


def save_body_check(
    db: Session,
    data: BodyCheckCreateRequest,
) -> BodyWeightLog:
    weight_log = (
        db.query(BodyWeightLog)
        .filter(
            BodyWeightLog.id_user == data.id_user,
            BodyWeightLog.tanggal == data.tanggal,
        )
        .first()
    )
    if weight_log is None:
        weight_log = BodyWeightLog(
            id_user=data.id_user,
            tanggal=data.tanggal,
            berat_kg=data.weight,
        )
        db.add(weight_log)
    else:
        weight_log.berat_kg = data.weight

    detail = (
        db.query(BodyCheckDetail)
        .filter(
            BodyCheckDetail.id_user == data.id_user,
            BodyCheckDetail.tanggal == data.tanggal,
        )
        .first()
    )
    values = {
        "durasi_tidur_jam": data.sleep_duration,
        "kualitas_tidur": data.sleep_quality,
        "level_energi": data.energy_level,
        "intensitas_rencana": data.planned_intensity,
    }
    if detail is None:
        detail = BodyCheckDetail(
            id_user=data.id_user,
            tanggal=data.tanggal,
            **values,
        )
        db.add(detail)
    else:
        for field, value in values.items():
            setattr(detail, field, value)

    db.commit()
    db.refresh(weight_log)
    return weight_log
