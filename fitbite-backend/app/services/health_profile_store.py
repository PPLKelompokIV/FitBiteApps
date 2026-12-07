from datetime import date
from typing import Callable

from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.health_profile import HealthProfile

PROFILE_FIELDS = (
    "tanggal_lahir",
    "jenis_kelamin",
    "tinggi_badan_cm",
    "berat_badan_awal_kg",
    "target_berat_badan_kg",
    "tujuan_kebugaran",
    "tingkat_aktivitas",
    "persetujuan_personalisasi",
)


def _profile_from_row(row) -> dict:
    values = dict(zip(PROFILE_FIELDS, row[1:]))
    values["jenis_kelamin"] = _normalize_gender_value(values["jenis_kelamin"])
    return {
        "id_user": str(row[0]),
        **values,
    }


def _normalize_gender_value(value):
    return {"L": "laki-laki", "P": "perempuan"}.get(value, value)


def _profile_from_model(profile: HealthProfile) -> dict:
    values = {
        field: getattr(profile, field)
        for field in PROFILE_FIELDS
    }
    values["jenis_kelamin"] = _normalize_gender_value(values["jenis_kelamin"])
    return {
        "id_user": profile.id_user,
        **values,
    }


def _ensure_fallback_table(db: Session) -> None:
    HealthProfile.__table__.create(bind=db.get_bind(), checkfirst=True)


def load_health_profile(
    user_id: str,
    connection_factory: Callable = None,
    db: Session | None = None,
) -> dict:
    if connection_factory:
        connection = connection_factory()
        if connection:
            try:
                cursor = connection.cursor()
                cursor.execute(
                    """
                    SELECT id_user::text, tanggal_lahir, jenis_kelamin,
                           tinggi_badan_cm, berat_badan_awal_kg,
                           target_berat_badan_kg, tujuan_kebugaran,
                           tingkat_aktivitas, persetujuan_personalisasi
                    FROM users
                    WHERE id_user = %s;
                    """,
                    (user_id,),
                )
                row = cursor.fetchone()
                cursor.close()
                if row:
                    return _profile_from_row(row)
            except Exception:
                connection.rollback()
                raise
            finally:
                connection.close()

    own_session = db is None
    session = db or SessionLocal()
    try:
        _ensure_fallback_table(session)
        profile = (
            session.query(HealthProfile)
            .filter(HealthProfile.id_user == user_id)
            .first()
        )
        if profile:
            return _profile_from_model(profile)
        return {
            "id_user": user_id,
            **{field: None for field in PROFILE_FIELDS},
        }
    finally:
        if own_session:
            session.close()


def save_health_profile(
    user_id: str,
    values: dict,
    connection_factory: Callable = None,
    db: Session | None = None,
) -> dict:
    if connection_factory:
        connection = connection_factory()
        if connection:
            try:
                cursor = connection.cursor()
                cursor.execute(
                    """
                    UPDATE users
                    SET tanggal_lahir = %s,
                        jenis_kelamin = %s,
                        tinggi_badan_cm = %s,
                        berat_badan_awal_kg = %s,
                        target_berat_badan_kg = %s,
                        tujuan_kebugaran = %s,
                        tingkat_aktivitas = %s,
                        persetujuan_personalisasi = %s
                    WHERE id_user = %s;
                    """,
                    (
                        values["tanggal_lahir"],
                        values["jenis_kelamin"],
                        values["tinggi_badan_cm"],
                        values["berat_badan_awal_kg"],
                        values["target_berat_badan_kg"],
                        values["tujuan_kebugaran"],
                        values["tingkat_aktivitas"],
                        values["persetujuan_personalisasi"],
                        user_id,
                    ),
                )
                updated = cursor.rowcount > 0
                if updated:
                    connection.commit()
                    cursor.execute(
                        """
                        SELECT id_user::text, tanggal_lahir, jenis_kelamin,
                               tinggi_badan_cm, berat_badan_awal_kg,
                               target_berat_badan_kg, tujuan_kebugaran,
                               tingkat_aktivitas, persetujuan_personalisasi
                        FROM users
                        WHERE id_user = %s;
                        """,
                        (user_id,),
                    )
                    return _profile_from_row(cursor.fetchone())
                connection.rollback()
            except Exception:
                connection.rollback()
                raise
            finally:
                connection.close()

    own_session = db is None
    session = db or SessionLocal()
    try:
        _ensure_fallback_table(session)
        profile = (
            session.query(HealthProfile)
            .filter(HealthProfile.id_user == user_id)
            .first()
        )
        if profile is None:
            profile = HealthProfile(id_user=user_id)
            session.add(profile)

        for field in PROFILE_FIELDS:
            setattr(profile, field, values[field])
        session.commit()
        session.refresh(profile)
        return _profile_from_model(profile)
    finally:
        if own_session:
            session.close()


def is_health_profile_complete(profile: dict) -> bool:
    return all(profile.get(field) is not None for field in PROFILE_FIELDS)
