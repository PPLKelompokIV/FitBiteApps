from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.food_log import FoodLog
from app.models.activity_log import ActivityLog
from app.models.water_log import WaterLog

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def _hitung_bonus_air_olahraga(total_kalori_terbakar: float, total_durasi_menit: int) -> int:
    if total_durasi_menit >= 30 and total_kalori_terbakar >= 150:
        return 400
    return 0


@router.get("/today")
def get_dashboard_today(
    id_user: int = Query(default=1, ge=1),
    tanggal: Optional[date] = Query(default=None),
    target_kalori: float = Query(default=1560.0, gt=0),
    target_air_dasar: int = Query(default=3115, ge=0),
    target_protein_g: float = Query(default=100.0, gt=0),
    target_karbo_g: float = Query(default=190.0, gt=0),
    target_lemak_g: float = Query(default=60.0, gt=0),
    db: Session = Depends(get_db),
):
    target_date = tanggal or date.today()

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

    air_masuk = int(water_agg.air_masuk or 0)
    bonus_air = _hitung_bonus_air_olahraga(kalori_terbakar, durasi_menit)
    target_air_total = target_air_dasar + bonus_air

    # Rumus Faiz:
    # Sisa Kalori = Target + Terbakar - Masuk
    # Sisa Air = max(0, Target Air - Air Masuk)
    # Persentase = (Aktual / Target) * 100
    sisa_kalori = round(target_kalori + kalori_terbakar - kalori_masuk, 1)
    sisa_air = max(0, target_air_total - air_masuk)

    persen_hidrasi = round((air_masuk / target_air_total) * 100, 1) if target_air_total > 0 else 0.0
    persen_protein = round((protein_aktual / target_protein_g) * 100, 1) if target_protein_g > 0 else 0.0
    persen_karbo = round((karbo_aktual / target_karbo_g) * 100, 1) if target_karbo_g > 0 else 0.0
    persen_lemak = round((lemak_aktual / target_lemak_g) * 100, 1) if target_lemak_g > 0 else 0.0

    return {
        "tanggal": str(target_date),
        "id_user": id_user,
        "energi": {
            "target_kalori": target_kalori,
            "kalori_masuk": kalori_masuk,
            "kalori_terbakar": kalori_terbakar,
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
    }