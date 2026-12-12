from datetime import date
from sqlalchemy import func, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.models.health_profile import HealthProfile
from app.models.hydration_log import HydrationLog
from app.models.water_log import WaterLog

BONUS_OLAHRAGA_PER_30_MENIT_ML = 400
MET_INTENS_MINIMAL = 6.0
DURASI_INTENS_MINIMAL_MENIT = 30
DEFAULT_TARGET_DASAR_ML = 2000


def ensure_water_log_schema(engine: Engine) -> None:
    """Menambahkan kolom target_dinamis ke tabel water_logs jika belum ada."""
    inspector = inspect(engine)
    if "water_logs" not in inspector.get_table_names():
        return

    existing_columns = {col["name"] for col in inspector.get_columns("water_logs")}
    if "target_dinamis" not in existing_columns:
        with engine.begin() as conn:
            conn.execute(
                text("ALTER TABLE water_logs ADD COLUMN target_dinamis INTEGER")
            )


def hitung_bonus_aktivitas_ml(met: float, durasi_menit: int) -> int:
    """
    Menghitung bonus cairan (ml) untuk satu sesi aktivitas:
    +400 ml per kelipatan 30 menit jika MET >= 6.0 dan durasi >= 30 menit.
    """
    nilai_met = float(met or 0.0)
    durasi = int(durasi_menit or 0)
    if nilai_met < MET_INTENS_MINIMAL or durasi < DURASI_INTENS_MINIMAL_MENIT:
        return 0

    kelipatan_30_menit = durasi // DURASI_INTENS_MINIMAL_MENIT
    return kelipatan_30_menit * BONUS_OLAHRAGA_PER_30_MENIT_ML


def hitung_penambahan_cairan(activity_logs: list[ActivityLog]) -> int:
    """Menghitung total penambahan cairan (ml) dari seluruh aktivitas intens di activity_log."""
    return sum(
        hitung_bonus_aktivitas_ml(
            float(log.met or 0.0),
            int(log.durasi_menit or 0),
        )
        for log in activity_logs
    )


def tambahTargetAktif(
    db: Session,
    id_user: int,
    tanggal: date | None = None,
    target_dasar_ml: int | None = None,
) -> dict:
    """
    Menghitung penambahan cairan kelipatan 400 ml per 30 menit aktivitas intens
    di activity_log dan memperbarui target_dinamis pada hydration_log serta water_logs.
    """
    target_date = tanggal or date.today()

    if target_dasar_ml is None:
        health_profile = (
            db.query(HealthProfile)
            .filter(HealthProfile.id_user == str(id_user))
            .first()
        )
        if health_profile is not None and health_profile.berat_badan_awal_kg:
            target_dasar = round(35 * float(health_profile.berat_badan_awal_kg))
        else:
            target_dasar = DEFAULT_TARGET_DASAR_ML
    else:
        target_dasar = int(target_dasar_ml)

    activity_logs = (
        db.query(ActivityLog)
        .filter(ActivityLog.id_user == id_user, ActivityLog.tanggal == target_date)
        .all()
    )

    total_durasi_menit = sum(int(log.durasi_menit or 0) for log in activity_logs)
    durasi_intens_menit = sum(
        int(log.durasi_menit or 0)
        for log in activity_logs
        if hitung_bonus_aktivitas_ml(
            float(log.met or 0.0),
            int(log.durasi_menit or 0),
        )
        > 0
    )
    penambahan_cairan = hitung_penambahan_cairan(activity_logs)
    target_dinamis = target_dasar + penambahan_cairan

    total_diminum = int(
        db.query(func.coalesce(func.sum(WaterLog.jumlah_ml), 0))
        .filter(WaterLog.id_user == id_user, WaterLog.tanggal == target_date)
        .scalar()
        or 0
    )

    hydration_record = (
        db.query(HydrationLog)
        .filter(
            HydrationLog.id_user == id_user,
            HydrationLog.tanggal == target_date,
        )
        .first()
    )

    if hydration_record is None:
        hydration_record = HydrationLog(
            id_user=id_user,
            tanggal=target_date,
            target_dasar_ml=target_dasar,
            penambahan_cairan_ml=penambahan_cairan,
            target_dinamis=target_dinamis,
            total_diminum_ml=total_diminum,
        )
        db.add(hydration_record)
    else:
        hydration_record.target_dasar_ml = target_dasar
        hydration_record.penambahan_cairan_ml = penambahan_cairan
        hydration_record.target_dinamis = target_dinamis
        hydration_record.total_diminum_ml = total_diminum

    db.query(WaterLog).filter(
        WaterLog.id_user == id_user,
        WaterLog.tanggal == target_date,
    ).update({"target_dinamis": target_dinamis}, synchronize_session=False)

    db.commit()
    db.refresh(hydration_record)

    return {
        "id_hydration_log": hydration_record.id_hydration_log,
        "id_user": id_user,
        "tanggal": str(target_date),
        "target_dasar_ml": target_dasar,
        "penambahan_cairan_ml": penambahan_cairan,
        "target_dinamis": target_dinamis,
        "total_diminum_ml": total_diminum,
        "total_durasi_olahraga_menit": total_durasi_menit,
        "durasi_olahraga_intens_menit": durasi_intens_menit,
    }
