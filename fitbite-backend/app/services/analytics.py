from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.models.body_weight_log import BodyWeightLog
from app.models.calorie_target import CalorieTarget
from app.models.daily_evaluation import DailyEvaluation
from app.models.food_log import FoodLog
from app.models.health_profile import HealthProfile
from app.models.water_log import WaterLog
from app.schemas.analytics import (
    AnalyticsSummary,
    AnalyticsTrendsResponse,
    CalorieSummary,
    DailyTrendPoint,
    HydrationSummary,
    WeightPoint,
    WeightSummary,
)

WIB = timezone(timedelta(hours=7))
DEFAULT_CALORIE_TARGET = 1700.0
DEFAULT_BASE_WATER_TARGET_ML = 2240
PERIOD_DAYS_MAP = {
    "7d": 7,
    "14d": 14,
    "30d": 30,
}


def _to_local_date(dt: datetime) -> date:
    """Convert timezone-aware timestamps to WIB date; keep naive dates as-is."""
    if dt.tzinfo is not None:
        return dt.astimezone(WIB).date()
    return dt.date()


def _compute_exercise_water_bonus(kalori_terbakar: float, durasi_menit: int) -> int:
    if durasi_menit >= 30 and kalori_terbakar >= 150:
        return 400
    return 0


def _calculate_goal_progress(
    current_weight: Optional[float],
    initial_weight: Optional[float],
    target_weight: Optional[float],
) -> float:
    if (
        current_weight is None
        or initial_weight is None
        or target_weight is None
        or target_weight == initial_weight
    ):
        return 0.0
    raw_progress = ((current_weight - initial_weight) / (target_weight - initial_weight)) * 100.0
    return round(max(0.0, min(100.0, raw_progress)), 1)


def _determine_weight_trend(
    weight_points: list[WeightPoint],
    initial_weight: Optional[float],
) -> str:
    if len(weight_points) >= 2:
        delta = weight_points[-1].berat_badan_kg - weight_points[0].berat_badan_kg
    elif (
        len(weight_points) == 1
        and initial_weight is not None
        and weight_points[0].berat_badan_kg != initial_weight
    ):
        delta = weight_points[0].berat_badan_kg - initial_weight
    else:
        return "belum_cukup_data"

    if delta <= -0.2:
        return "menurun"
    if delta >= 0.2:
        return "meningkat"
    return "stabil"


def get_analytics_trends(
    db: Session,
    id_user: int,
    start_date: date,
    end_date: date,
    period_label: str,
    profile_user_id: Optional[str] = None,
) -> AnalyticsTrendsResponse:
    """Aggregate historical weight, calorie, and hydration trends for a user."""
    food_rows = (
        db.query(
            FoodLog.tanggal.label("tanggal"),
            func.coalesce(func.sum(FoodLog.kalori), 0.0).label("kalori_masuk"),
            func.coalesce(func.sum(FoodLog.protein_g), 0.0).label("protein_g"),
            func.coalesce(func.sum(FoodLog.karbo_g), 0.0).label("karbo_g"),
            func.coalesce(func.sum(FoodLog.lemak_g), 0.0).label("lemak_g"),
            func.count(FoodLog.id_food_log).label("jumlah_log"),
        )
        .filter(
            FoodLog.id_user == id_user,
            FoodLog.tanggal >= start_date,
            FoodLog.tanggal <= end_date,
        )
        .group_by(FoodLog.tanggal)
        .all()
    )
    food_by_date = {row.tanggal: row for row in food_rows}

    activity_rows = (
        db.query(
            ActivityLog.tanggal.label("tanggal"),
            func.coalesce(func.sum(ActivityLog.kalori_terbakar), 0.0).label("kalori_terbakar"),
            func.coalesce(func.sum(ActivityLog.durasi_menit), 0).label("durasi_menit"),
            func.count(ActivityLog.id_activity_log).label("jumlah_log"),
        )
        .filter(
            ActivityLog.id_user == id_user,
            ActivityLog.tanggal >= start_date,
            ActivityLog.tanggal <= end_date,
        )
        .group_by(ActivityLog.tanggal)
        .all()
    )
    activity_by_date = {row.tanggal: row for row in activity_rows}

    water_rows = (
        db.query(
            WaterLog.tanggal.label("tanggal"),
            func.coalesce(func.sum(WaterLog.jumlah_ml), 0).label("air_masuk_ml"),
            func.count(WaterLog.id_water_log).label("jumlah_log"),
        )
        .filter(
            WaterLog.id_user == id_user,
            WaterLog.tanggal >= start_date,
            WaterLog.tanggal <= end_date,
        )
        .group_by(WaterLog.tanggal)
        .all()
    )
    water_by_date = {row.tanggal: row for row in water_rows}

    weight_rows = (
        db.query(BodyWeightLog)
        .filter(
            BodyWeightLog.id_user == id_user,
            BodyWeightLog.tanggal >= start_date,
            BodyWeightLog.tanggal <= end_date,
        )
        .order_by(
            BodyWeightLog.tanggal.asc(),
            BodyWeightLog.created_at.asc(),
            BodyWeightLog.id_body_weight_log.asc(),
        )
        .all()
    )
    weight_by_date = {row.tanggal: row for row in weight_rows}

    eval_rows = (
        db.query(DailyEvaluation)
        .filter(
            DailyEvaluation.id_user == id_user,
            DailyEvaluation.tanggal_evaluasi >= start_date,
            DailyEvaluation.tanggal_evaluasi <= end_date,
        )
        .all()
    )
    eval_by_date = {row.tanggal_evaluasi: row for row in eval_rows}

    profile_id = profile_user_id or str(id_user)
    calorie_targets = (
        db.query(CalorieTarget)
        .filter(CalorieTarget.id_user == profile_id)
        .order_by(CalorieTarget.tanggal_dibuat.asc(), CalorieTarget.id_calorie_target.asc())
        .all()
    )
    targets_by_date: dict[date, CalorieTarget] = {}
    for target in calorie_targets:
        target_date = _to_local_date(target.tanggal_dibuat)
        if target_date <= end_date:
            targets_by_date[target_date] = target

    sorted_target_dates = sorted(targets_by_date.keys())
    earliest_weight_log = (
        db.query(BodyWeightLog)
        .filter(BodyWeightLog.id_user == id_user, BodyWeightLog.tanggal <= end_date)
        .order_by(
            BodyWeightLog.tanggal.asc(),
            BodyWeightLog.created_at.asc(),
            BodyWeightLog.id_body_weight_log.asc(),
        )
        .first()
    )
    latest_weight_log = (
        db.query(BodyWeightLog)
        .filter(BodyWeightLog.id_user == id_user, BodyWeightLog.tanggal <= end_date)
        .order_by(
            BodyWeightLog.tanggal.desc(),
            BodyWeightLog.created_at.desc(),
            BodyWeightLog.id_body_weight_log.desc(),
        )
        .first()
    )
    prior_weight_log = (
        db.query(BodyWeightLog)
        .filter(BodyWeightLog.id_user == id_user, BodyWeightLog.tanggal < start_date)
        .order_by(
            BodyWeightLog.tanggal.desc(),
            BodyWeightLog.created_at.desc(),
            BodyWeightLog.id_body_weight_log.desc(),
        )
        .first()
    )

    health_profile = (
        db.query(HealthProfile)
        .filter(HealthProfile.id_user == profile_id)
        .first()
    )
    profile_initial_weight = (
        round(float(health_profile.berat_badan_awal_kg), 1)
        if health_profile and health_profile.berat_badan_awal_kg
        else None
    )
    profile_target_weight = (
        round(float(health_profile.target_berat_badan_kg), 1)
        if health_profile and health_profile.target_berat_badan_kg
        else None
    )

    daily_points: list[DailyTrendPoint] = []
    weight_history: list[WeightPoint] = []

    total_days = (end_date - start_date).days + 1
    active_target_idx = -1
    active_weight_log = prior_weight_log

    for offset in range(total_days):
        current_date = start_date + timedelta(days=offset)

        while (
            active_target_idx + 1 < len(sorted_target_dates)
            and sorted_target_dates[active_target_idx + 1] <= current_date
        ):
            active_target_idx += 1

        active_target_record = (
            targets_by_date[sorted_target_dates[active_target_idx]]
            if active_target_idx >= 0
            else None
        )
        recorded_today_target = (
            targets_by_date[current_date]
            if current_date in targets_by_date
            else None
        )

        recorded_weight: Optional[float] = None
        weight_log = weight_by_date.get(current_date)
        if weight_log is not None and weight_log.berat_kg > 0:
            active_weight_log = weight_log
            recorded_weight = round(float(weight_log.berat_kg), 1)
            weight_history.append(
                WeightPoint(
                    tanggal=current_date,
                    berat_badan_kg=recorded_weight,
                    sumber="body_check",
                )
            )
        elif recorded_today_target is not None and recorded_today_target.berat_kg > 0:
            recorded_weight = round(float(recorded_today_target.berat_kg), 1)
            weight_history.append(
                WeightPoint(
                    tanggal=current_date,
                    berat_badan_kg=recorded_weight,
                    sumber="calorie_target",
                )
            )

        food_row = food_by_date.get(current_date)
        act_row = activity_by_date.get(current_date)
        water_row = water_by_date.get(current_date)
        eval_row = eval_by_date.get(current_date)

        has_food_logs = food_row is not None and int(food_row.jumlah_log or 0) > 0
        has_act_logs = act_row is not None and int(act_row.jumlah_log or 0) > 0
        has_water_logs = water_row is not None and int(water_row.jumlah_log or 0) > 0
        has_activity_record = has_act_logs or (
            eval_row is not None
            and (eval_row.durasi_olahraga > 0 or eval_row.kalori_olahraga > 0)
        )

        if has_food_logs:
            kalori_masuk = round(float(food_row.kalori_masuk or 0.0), 1)
            protein_g = round(float(food_row.protein_g or 0.0), 1)
            karbo_g = round(float(food_row.karbo_g or 0.0), 1)
            lemak_g = round(float(food_row.lemak_g or 0.0), 1)
        elif eval_row is not None:
            kalori_masuk = round(float(eval_row.aktual_energi or 0.0), 1)
            protein_g = round(float(eval_row.aktual_protein or 0.0), 1)
            karbo_g = round(float(eval_row.aktual_karbo or 0.0), 1)
            lemak_g = round(float(eval_row.aktual_lemak or 0.0), 1)
        else:
            kalori_masuk = 0.0
            protein_g = 0.0
            karbo_g = 0.0
            lemak_g = 0.0

        if has_act_logs:
            kalori_terbakar = round(float(act_row.kalori_terbakar or 0.0), 1)
            durasi_menit = int(act_row.durasi_menit or 0)
        elif eval_row is not None:
            kalori_terbakar = round(float(eval_row.kalori_olahraga or 0.0), 1)
            durasi_menit = int(eval_row.durasi_olahraga or 0)
        else:
            kalori_terbakar = 0.0
            durasi_menit = 0

        if has_water_logs:
            air_masuk_ml = int(water_row.air_masuk_ml or 0)
        elif eval_row is not None:
            air_masuk_ml = int(round(float(eval_row.aktual_air or 0.0)))
        else:
            air_masuk_ml = 0

        if active_target_record is not None and active_target_record.sasaran_kalori_kcal_per_hari > 0:
            target_kalori = round(float(active_target_record.sasaran_kalori_kcal_per_hari), 1)
        elif eval_row is not None and eval_row.target_energi_dasar > 0:
            target_kalori = round(float(eval_row.target_energi_dasar), 1)
        else:
            target_kalori = DEFAULT_CALORIE_TARGET

        reference_weight = (
            profile_initial_weight
            if not weight_by_date and profile_initial_weight is not None
            else (
                float(active_weight_log.berat_kg)
                if active_weight_log is not None and active_weight_log.berat_kg > 0
                else (
                    float(active_target_record.berat_kg)
                    if active_target_record is not None and active_target_record.berat_kg > 0
                    else profile_initial_weight
                )
            )
        )
        if reference_weight is not None and reference_weight > 0:
            target_air_dasar_ml = round(35.0 * reference_weight)
        elif eval_row is not None and eval_row.target_air_dasar > 0:
            target_air_dasar_ml = int(round(float(eval_row.target_air_dasar)))
        else:
            target_air_dasar_ml = DEFAULT_BASE_WATER_TARGET_ML

        if has_act_logs:
            bonus_air_ml = _compute_exercise_water_bonus(kalori_terbakar, durasi_menit)
        elif eval_row is not None:
            bonus_air_ml = int(round(float(eval_row.bonus_air_olahraga or 0.0)))
        else:
            bonus_air_ml = 0

        target_air_ml = target_air_dasar_ml + bonus_air_ml
        persentase_hidrasi = (
            round((air_masuk_ml / target_air_ml) * 100.0, 1)
            if target_air_ml > 0
            else 0.0
        )

        ada_catatan_kalori = has_food_logs or (eval_row is not None and kalori_masuk > 0)
        ada_catatan_hidrasi = has_water_logs or (eval_row is not None and air_masuk_ml > 0)

        daily_points.append(
            DailyTrendPoint(
                tanggal=current_date,
                berat_badan_kg=recorded_weight,
                kalori_masuk=kalori_masuk,
                kalori_terbakar=kalori_terbakar,
                kalori_bersih=round(kalori_masuk - kalori_terbakar, 1),
                target_kalori=target_kalori,
                protein_g=protein_g,
                karbo_g=karbo_g,
                lemak_g=lemak_g,
                air_masuk_ml=air_masuk_ml,
                target_air_dasar_ml=target_air_dasar_ml,
                bonus_air_olahraga_ml=bonus_air_ml,
                target_air_ml=target_air_ml,
                persentase_hidrasi=persentase_hidrasi,
                ada_catatan_berat=recorded_weight is not None,
                ada_catatan_kalori=ada_catatan_kalori,
                ada_catatan_aktivitas=has_activity_record,
                ada_catatan_hidrasi=ada_catatan_hidrasi,
            )
        )

    latest_known_weight: Optional[float] = None
    if weight_by_date:
        latest_in_range_log = list(weight_by_date.values())[-1]
        latest_known_weight = round(float(latest_in_range_log.berat_kg), 1)
    elif profile_initial_weight is not None:
        latest_known_weight = profile_initial_weight
    elif latest_weight_log is not None:
        latest_known_weight = round(float(latest_weight_log.berat_kg), 1)
    elif sorted_target_dates:
        latest_known_weight = round(float(targets_by_date[sorted_target_dates[-1]].berat_kg), 1)

    earliest_known_weight = profile_initial_weight
    if earliest_known_weight is None and sorted_target_dates:
        earliest_known_weight = round(float(targets_by_date[sorted_target_dates[0]].berat_kg), 1)
    elif earliest_known_weight is None and earliest_weight_log is not None:
        earliest_known_weight = round(float(earliest_weight_log.berat_kg), 1)

    perubahan_periode = (
        round(weight_history[-1].berat_badan_kg - weight_history[0].berat_badan_kg, 1)
        if len(weight_history) >= 2
        else None
    )
    perubahan_dari_awal = (
        round(latest_known_weight - earliest_known_weight, 1)
        if latest_known_weight is not None and earliest_known_weight is not None
        else None
    )
    sisa_menuju_target = (
        round(abs(latest_known_weight - profile_target_weight), 1)
        if latest_known_weight is not None and profile_target_weight is not None
        else None
    )

    weight_summary = WeightSummary(
        berat_awal_kg=earliest_known_weight,
        berat_terakhir_kg=latest_known_weight,
        target_berat_kg=profile_target_weight,
        perubahan_periode_kg=perubahan_periode,
        perubahan_dari_awal_kg=perubahan_dari_awal,
        sisa_menuju_target_kg=sisa_menuju_target,
        persentase_progres_tujuan=_calculate_goal_progress(
            latest_known_weight,
            earliest_known_weight,
            profile_target_weight,
        ),
        arah_tren=_determine_weight_trend(weight_history, earliest_known_weight),
        jumlah_catatan=sum(1 for point in daily_points if point.ada_catatan_berat),
    )

    calorie_days = [p for p in daily_points if p.ada_catatan_kalori]
    activity_days = [p for p in daily_points if p.ada_catatan_aktivitas]
    total_kalori_masuk = round(sum(p.kalori_masuk for p in daily_points), 1)
    total_kalori_terbakar = round(sum(p.kalori_terbakar for p in daily_points), 1)

    calorie_summary = CalorieSummary(
        rerata_kalori_masuk=(
            round(sum(p.kalori_masuk for p in calorie_days) / len(calorie_days), 1)
            if calorie_days
            else 0.0
        ),
        rerata_kalori_terbakar=(
            round(sum(p.kalori_terbakar for p in activity_days) / len(activity_days), 1)
            if activity_days
            else 0.0
        ),
        rerata_target_kalori=round(
            sum(p.target_kalori for p in daily_points) / total_days, 1
        ),
        total_kalori_masuk=total_kalori_masuk,
        total_kalori_terbakar=total_kalori_terbakar,
        hari_tercatat=len(calorie_days),
        hari_aktivitas_tercatat=len(activity_days),
    )

    hydration_days = [p for p in daily_points if p.ada_catatan_hidrasi]
    total_air_ml = sum(p.air_masuk_ml for p in daily_points)

    hydration_summary = HydrationSummary(
        rerata_air_masuk_ml=(
            round(sum(p.air_masuk_ml for p in hydration_days) / len(hydration_days), 1)
            if hydration_days
            else 0.0
        ),
        rerata_target_air_ml=round(
            sum(p.target_air_ml for p in daily_points) / total_days, 1
        ),
        rerata_persentase_hidrasi=(
            round(sum(p.persentase_hidrasi for p in hydration_days) / len(hydration_days), 1)
            if hydration_days
            else 0.0
        ),
        total_air_masuk_ml=total_air_ml,
        hari_tercatat=len(hydration_days),
        hari_target_tercapai=sum(
            1 for p in hydration_days if p.target_air_ml > 0 and p.air_masuk_ml >= p.target_air_ml
        ),
    )

    has_data = bool(
        weight_history
        or calorie_days
        or activity_days
        or hydration_days
    )

    return AnalyticsTrendsResponse(
        status="success",
        id_user=id_user,
        period=period_label,
        start_date=start_date,
        end_date=end_date,
        total_days=total_days,
        has_data=has_data,
        ringkasan=AnalyticsSummary(
            berat_badan=weight_summary,
            kalori=calorie_summary,
            hidrasi=hydration_summary,
        ),
        riwayat_berat_badan=weight_history,
        tren_harian=daily_points,
    )
