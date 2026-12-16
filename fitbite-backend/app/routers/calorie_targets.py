import math
from datetime import date, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.calorie_target import CalorieTarget
from app.schemas.calorie_target import CalorieTargetCalculateRequest
from app.services.calorie_calculator import (
    FAKTOR_AKTIVITAS,
    hitungMifflinBMR,
    hitungSasaranKalori,
    hitungTDEEDinamis,
)


router = APIRouter(prefix="/api/calorie-targets", tags=["Calorie Targets"])


def _hitung_sasaran_dari_tdee(
    tdee: float,
    jenis_kelamin: str,
    tujuan_kebugaran: str,
) -> int:
    if tujuan_kebugaran == "lose":
        return hitungSasaranKalori(tdee, jenis_kelamin)
    return math.floor(tdee * (1.1 if tujuan_kebugaran == "gain" else 1) / 10 + 0.5) * 10


def _nilai_profil(profile: Any, *fields: str) -> Any:
    for field in fields:
        value = profile.get(field) if isinstance(profile, dict) else getattr(profile, field, None)
        if value is not None:
            return value
    return None


def _normalisasi_jenis_kelamin(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip().lower()
    return {
        "l": "laki-laki",
        "laki-laki": "laki-laki",
        "laki laki": "laki-laki",
        "male": "laki-laki",
        "p": "perempuan",
        "perempuan": "perempuan",
        "female": "perempuan",
    }.get(normalized)


def _normalisasi_tingkat_aktivitas(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip().lower()
    if "sangat" in normalized:
        return "sangat_aktif"
    if "berat" in normalized:
        return "berat"
    if "sedang" in normalized:
        return "sedang"
    if "ringan" in normalized:
        return "ringan"
    if "jarang" in normalized:
        return "jarang"

    normalized = normalized.replace("-", "_")
    return {
        "sedentari": "sedentari",
        "sedentary": "sedentari",
        "tidak aktif": "sedentari",
        "ringan": "ringan",
        "aktivitas ringan": "ringan",
        "lightly active": "ringan",
        "light": "ringan",
        "sedang": "sedang",
        "aktivitas sedang": "sedang",
        "cukup aktif": "sedang",
        "moderately active": "sedang",
        "moderate": "sedang",
        "aktif": "aktif",
        "active": "aktif",
        "sangat aktif": "sangat_aktif",
        "sangat_aktif": "sangat_aktif",
        "very active": "sangat_aktif",
        "very_active": "sangat_aktif",
    }.get(normalized)


def _normalisasi_tujuan(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip().lower().replace("_", " ")
    if "turun" in normalized:
        return "lose"
    if "otot" in normalized or "naik" in normalized:
        return "gain"
    if "pertahan" in normalized:
        return "maintain"

    return {
        "lose": "lose",
        "weight loss": "lose",
        "lose weight": "lose",
        "menurunkan berat badan": "lose",
        "menurunkan berat": "lose",
        "maintain": "maintain",
        "maintenance": "maintain",
        "maintain weight": "maintain",
        "menjaga": "maintain",
        "menjaga berat badan": "maintain",
        "mempertahankan": "maintain",
        "mempertahankan berat badan": "maintain",
        "gain": "gain",
        "weight gain": "gain",
        "muscle gain": "gain",
        "menambah berat badan": "gain",
        "menaikkan berat badan": "gain",
    }.get(normalized)


def hitung_sasaran_kalori_dari_profil(
    profile: Any,
    berat_kg: float | None,
    tanggal_acuan: date,
) -> int | None:
    """Hitung sasaran kalori dari tanggal lahir dan data profil kesehatan."""
    tanggal_lahir = _nilai_profil(profile, "tanggal_lahir")
    if isinstance(tanggal_lahir, str):
        tanggal_lahir = tanggal_lahir.strip()
        if tanggal_lahir:
            try:
                tanggal_lahir = date.fromisoformat(tanggal_lahir)
            except ValueError:
                try:
                    tanggal_lahir = datetime.strptime(
                        tanggal_lahir, "%d/%m/%Y"
                    ).date()
                except ValueError:
                    tanggal_lahir = None
    if isinstance(tanggal_lahir, datetime):
        tanggal_lahir = tanggal_lahir.date()
    if isinstance(tanggal_lahir, date):
        usia = (
            tanggal_acuan.year
            - tanggal_lahir.year
            - (
                (tanggal_acuan.month, tanggal_acuan.day)
                < (tanggal_lahir.month, tanggal_lahir.day)
            )
        )
    else:
        usia_value = _nilai_profil(profile, "usia")
        try:
            usia = int(usia_value) if usia_value is not None else None
        except (TypeError, ValueError, OverflowError):
            usia = None

    jenis_kelamin = _normalisasi_jenis_kelamin(
        _nilai_profil(profile, "jenis_kelamin")
    )
    tinggi_cm = _nilai_profil(profile, "tinggi_badan_cm", "tinggi_badan", "tinggi_cm")
    tingkat_aktivitas = _normalisasi_tingkat_aktivitas(
        _nilai_profil(profile, "tingkat_aktivitas")
    )
    tujuan = _normalisasi_tujuan(
        _nilai_profil(profile, "tujuan_kebugaran", "tujuan_utama") or "lose"
    )
    tingkat_aktivitas_kalkulasi = {
        "berat": "sangat_aktif",
        "jarang": "sedentari",
    }.get(tingkat_aktivitas, tingkat_aktivitas)
    berat_kg = berat_kg or _nilai_profil(
        profile, "berat_badan_awal_kg", "berat_badan", "berat_kg"
    )

    if (
        usia is None
        or jenis_kelamin not in ("laki-laki", "perempuan")
        or not tinggi_cm
        or not berat_kg
        or tingkat_aktivitas_kalkulasi not in FAKTOR_AKTIVITAS
        or tujuan not in ("lose", "maintain", "gain")
    ):
        return None

    bmr = hitungMifflinBMR(
        usia=usia,
        jenis_kelamin=jenis_kelamin,
        tinggi_cm=float(tinggi_cm),
        berat_kg=float(berat_kg),
    )
    tdee = hitungTDEEDinamis(
        bmr_kcal_per_hari=bmr,
        tingkat_aktivitas=tingkat_aktivitas_kalkulasi,
    )
    return _hitung_sasaran_dari_tdee(tdee, jenis_kelamin, tujuan)


def _calorie_target_data(record: CalorieTarget) -> dict:
    return {
        "id_calorie_target": record.id_calorie_target,
        "id_user": record.id_user,
        "usia": record.usia,
        "jenis_kelamin": record.jenis_kelamin,
        "tinggi_cm": record.tinggi_cm,
        "berat_kg": record.berat_kg,
        "tingkat_aktivitas": record.tingkat_aktivitas,
        "faktor_aktivitas": record.faktor_aktivitas,
        "bmr_kcal_per_hari": record.bmr_kcal_per_hari,
        "tdee_kcal_per_hari": record.tdee_kcal_per_hari,
        "sasaran_kalori_kcal_per_hari": record.sasaran_kalori_kcal_per_hari,
        "tujuan_kebugaran": record.tujuan_kebugaran,
        "tanggal_dibuat": record.tanggal_dibuat.isoformat(),
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def calculate_and_save_calorie_target(
    payload: CalorieTargetCalculateRequest,
    db: Session = Depends(get_db),
):
    profile_fields = {
        "usia": "usia",
        "jenis_kelamin": "jenis kelamin",
        "tinggi_cm": "tinggi badan",
        "berat_kg": "berat badan",
        "tingkat_aktivitas": "tingkat aktivitas",
    }
    missing_fields = [
        label
        for field, label in profile_fields.items()
        if getattr(payload, field) is None
    ]
    if missing_fields:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "PROFILE_INCOMPLETE",
                "message": (
                    "Profil fisik belum lengkap. Lengkapi data berikut "
                    "sebelum menghitung BMR dan TDEE."
                ),
                "missing_fields": missing_fields,
            },
        )

    bmr = hitungMifflinBMR(
        usia=payload.usia,
        jenis_kelamin=payload.jenis_kelamin,
        tinggi_cm=payload.tinggi_cm,
        berat_kg=payload.berat_kg,
    )
    tdee = hitungTDEEDinamis(
        bmr_kcal_per_hari=bmr,
        tingkat_aktivitas=payload.tingkat_aktivitas,
    )
    record = CalorieTarget(
        **payload.model_dump(exclude={"tujuan_kebugaran"}),
        faktor_aktivitas=FAKTOR_AKTIVITAS[payload.tingkat_aktivitas],
        bmr_kcal_per_hari=bmr,
        tdee_kcal_per_hari=tdee,
        sasaran_kalori_kcal_per_hari=_hitung_sasaran_dari_tdee(
            tdee,
            payload.jenis_kelamin,
            payload.tujuan_kebugaran,
        ),
        tujuan_kebugaran=payload.tujuan_kebugaran,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "status": "success",
        "message": "Hasil perhitungan BMR, TDEE, dan sasaran kalori berhasil disimpan.",
        "data": _calorie_target_data(record),
    }


@router.get("/{id_user}")
def get_latest_calorie_target(
    id_user: str = Path(min_length=1, max_length=64),
    db: Session = Depends(get_db),
):
    record = (
        db.query(CalorieTarget)
        .filter(CalorieTarget.id_user == id_user)
        .order_by(CalorieTarget.tanggal_dibuat.desc(), CalorieTarget.id_calorie_target.desc())
        .first()
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Hasil perhitungan kalori belum tersedia untuk pengguna ini.",
        )
    return {"status": "success", "data": _calorie_target_data(record)}
