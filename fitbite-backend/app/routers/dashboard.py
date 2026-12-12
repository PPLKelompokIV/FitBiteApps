from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.food_log import FoodLog
from app.models.activity_log import ActivityLog
from app.models.water_log import WaterLog
from app.models.calorie_target import CalorieTarget
from app.models.health_profile import HealthProfile

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard (PBI-10)"])


def _hitung_bonus_air_olahraga(activity_logs: list[ActivityLog]) -> int:
    has_intense = any(
        float(log.met or 0) >= 6.0 and int(log.durasi_menit or 0) >= 30
        for log in activity_logs
    )
    return 400 if has_intense else 0


@router.get("/today")
def get_dashboard_today(
    id_user: int = Query(default=1, ge=1),
    tanggal: Optional[date] = Query(default=None),
    target_kalori: float = Query(default=1560.0, gt=0),
    target_kalori_terbakar: float = Query(default=300.0, gt=0),
    target_air_dasar: int = Query(default=3115, ge=0),
    target_protein_g: float = Query(default=100.0, gt=0),
    target_karbo_g: float = Query(default=190.0, gt=0),
    target_lemak_g: float = Query(default=60.0, gt=0),
    db: Session = Depends(get_db),
):
    target_date = tanggal or date.today()

    latest_calorie_target = (
        db.query(CalorieTarget)
        .filter(CalorieTarget.id_user == str(id_user))
        .order_by(CalorieTarget.tanggal_dibuat.desc(), CalorieTarget.id_calorie_target.desc())
        .first()
    )
    if latest_calorie_target is not None:
        target_kalori = float(latest_calorie_target.sasaran_kalori_kcal_per_hari)

    health_profile = (
        db.query(HealthProfile)
        .filter(HealthProfile.id_user == str(id_user))
        .first()
    )
    if health_profile is not None and health_profile.berat_badan_awal_kg:
        target_air_dasar = round(35 * float(health_profile.berat_badan_awal_kg))

    food_agg = (
        db.query(
            func.coalesce(func.sum(FoodLog.kalori), 0.0).label("kalori_masuk"),
            func.coalesce(func.sum(FoodLog.protein_g), 0.0).label("protein_g"),
            func.coalesce(func.sum(FoodLog.karbo_g), 0.0).label("karbo_g"),
            func.coalesce(func.sum(FoodLog.lemak_g), 0.0).label("lemak_g"),
        )
        .filter(FoodLog.id_user == id_user, FoodLog.tanggal == target_date)
        .first()
    )

    kalori_masuk = float(food_agg.kalori_masuk or 0.0)
    protein_aktual = float(food_agg.protein_g or 0.0)
    karbo_aktual = float(food_agg.karbo_g or 0.0)
    lemak_aktual = float(food_agg.lemak_g or 0.0)

    act_agg = (
        db.query(
            func.coalesce(func.sum(ActivityLog.kalori_terbakar), 0.0).label("kalori_terbakar"),
            func.coalesce(func.sum(ActivityLog.durasi_menit), 0).label("durasi_menit"),
        )
        .filter(ActivityLog.id_user == id_user, ActivityLog.tanggal == target_date)
        .first()
    )

    kalori_terbakar = float(act_agg.kalori_terbakar or 0.0)
    durasi_menit = int(act_agg.durasi_menit or 0)

    water_agg = (
        db.query(
            func.coalesce(func.sum(WaterLog.jumlah_ml), 0).label("air_masuk"),
        )
        .filter(WaterLog.id_user == id_user, WaterLog.tanggal == target_date)
        .first()
    )

    food_logs = (
        db.query(FoodLog)
        .filter(FoodLog.id_user == id_user, FoodLog.tanggal == target_date)
        .order_by(FoodLog.id_food_log.asc())
        .all()
    )
    activity_logs = (
        db.query(ActivityLog)
        .filter(ActivityLog.id_user == id_user, ActivityLog.tanggal == target_date)
        .order_by(ActivityLog.waktu_mulai.asc(), ActivityLog.id_activity_log.asc())
        .all()
    )

    air_masuk = int(water_agg.air_masuk or 0)
    bonus_air = _hitung_bonus_air_olahraga(activity_logs)
    target_air_total = target_air_dasar + bonus_air

    # Sisa Kalori = Target + Terbakar - Masuk
    # Sisa Air = max(0, Target Air - Air Masuk)
    # Persentase = (Aktual / Target) * 100
    sisa_kalori = round(target_kalori + kalori_terbakar - kalori_masuk, 1)
    sisa_air = max(0, target_air_total - air_masuk)

    persen_kalori_masuk = round((kalori_masuk / target_kalori) * 100, 1) if target_kalori > 0 else 0.0
    persen_kalori_terbakar = (
        round((kalori_terbakar / target_kalori_terbakar) * 100, 1)
        if target_kalori_terbakar > 0
        else 0.0
    )
    persen_hidrasi = round((air_masuk / target_air_total) * 100, 1) if target_air_total > 0 else 0.0
    persen_protein = round((protein_aktual / target_protein_g) * 100, 1) if target_protein_g > 0 else 0.0
    persen_karbo = round((karbo_aktual / target_karbo_g) * 100, 1) if target_karbo_g > 0 else 0.0
    persen_lemak = round((lemak_aktual / target_lemak_g) * 100, 1) if target_lemak_g > 0 else 0.0

    return {
        "tanggal": str(target_date),
        "id_user": id_user,
        "empty_state": (
            kalori_masuk == 0
            and kalori_terbakar == 0
            and air_masuk == 0
            and protein_aktual == 0
            and karbo_aktual == 0
            and lemak_aktual == 0
        ),
        "empty_message": (
            "Belum ada catatan hari ini. Start logging!" if (
                kalori_masuk == 0
                and kalori_terbakar == 0
                and air_masuk == 0
            ) else None
        ),
        "energi": {
            "target_kalori": target_kalori,
            "kalori_masuk": kalori_masuk,
            "persentase_masuk": persen_kalori_masuk,
            "kalori_terbakar": kalori_terbakar,
            "target_kalori_terbakar": target_kalori_terbakar,
            "persentase_terbakar": persen_kalori_terbakar,
            "durasi_menit": durasi_menit,
            "sisa_kalori": sisa_kalori,
        },
        "hidrasi": {
            "target_dasar_ml": target_air_dasar,
            "bonus_olahraga_ml": bonus_air,
            "target_air_ml": target_air_total,
            "air_masuk_ml": air_masuk,
            "sisa_air_ml": sisa_air,
            "persentase": persen_hidrasi,
        },
        "makronutrien": {
            "protein": {
                "aktual_g": protein_aktual,
                "target_g": target_protein_g,
                "persentase": persen_protein,
            },
            "karbohidrat": {
                "aktual_g": karbo_aktual,
                "target_g": target_karbo_g,
                "persentase": persen_karbo,
            },
            "lemak": {
                "aktual_g": lemak_aktual,
                "target_g": target_lemak_g,
                "persentase": persen_lemak,
            },
        },
        "meals": [
            {
                "name": log.nama_makanan,
                "detail": f"{round(log.estimasi_gram)} g",
                "calories": float(log.kalori),
                "time": log.slot_makan,
                "icon": "snack",
            }
            for log in food_logs
        ],
        "activities": [
            {
                "name": log.nama_aktivitas,
                "detail": f"{log.durasi_menit} menit",
                "calories": float(log.kalori_terbakar),
            }
            for log in activity_logs
        ],
    }
