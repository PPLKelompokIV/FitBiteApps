from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from app.database import get_db
from app.routers.auth import get_pg_connection, verify_access_token
from app.services.health_profile_store import (
    is_health_profile_complete,
    load_health_profile,
    save_health_profile,
)

router = APIRouter(
    prefix="/api/health-profile",
    tags=["Health Profile (PBI-01)"],
)
_bearer_scheme = HTTPBearer()


class HealthProfileRequest(BaseModel):
    tanggal_lahir: date
    jenis_kelamin: Literal["laki-laki", "perempuan"]
    tinggi_badan_cm: float = Field(ge=50, le=300, allow_inf_nan=False)
    berat_badan_awal_kg: float = Field(ge=20, le=500, allow_inf_nan=False)
    target_berat_badan_kg: float = Field(ge=20, le=500, allow_inf_nan=False)
    tujuan_kebugaran: Literal["lose", "maintain", "gain"]
    tingkat_aktivitas: Literal[
        "sedentari", "ringan", "sedang", "aktif", "sangat_aktif"
    ]
    persetujuan_personalisasi: bool

    @model_validator(mode="after")
    def validate_profile(self):
        today = date.today()
        if self.tanggal_lahir > today:
            raise ValueError("Tanggal lahir tidak boleh di masa depan.")
        age = (
            today.year
            - self.tanggal_lahir.year
            - (
                (today.month, today.day)
                < (self.tanggal_lahir.month, self.tanggal_lahir.day)
            )
        )
        if not 1 <= age <= 120:
            raise ValueError("Usia harus berada dalam rentang 1–120 tahun.")
        return self


def _current_user_id(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer_scheme),
) -> str:
    payload = verify_access_token(credentials.credentials)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sesi tidak valid atau telah kedaluwarsa. Silakan masuk kembali.",
        )
    return str(payload["sub"])


def _response_profile(profile: dict) -> dict:
    data = dict(profile)
    dob = data.get("tanggal_lahir")
    if isinstance(dob, str):
        dob = date.fromisoformat(dob)
        data["tanggal_lahir"] = dob.isoformat()

    data["usia"] = None
    if dob:
        today = date.today()
        data["usia"] = (
            today.year
            - dob.year
            - ((today.month, today.day) < (dob.month, dob.day))
        )

    height = data.get("tinggi_badan_cm")
    weight = data.get("berat_badan_awal_kg")
    data["bmi"] = None
    data["bmi_category"] = None
    if height and weight:
        bmi = round(weight / ((height / 100) ** 2), 1)
        data["bmi"] = bmi
        if bmi < 18.5:
            data["bmi_category"] = "Berat badan kurang"
        elif bmi < 25:
            data["bmi_category"] = "Rentang normal"
        elif bmi < 30:
            data["bmi_category"] = "Berat badan berlebih"
        else:
            data["bmi_category"] = "Obesitas"

    data["profile_complete"] = is_health_profile_complete(profile)
    return data


@router.get("/me")
def get_my_health_profile(
    user_id: str = Depends(_current_user_id),
    db: Session = Depends(get_db),
):
    profile = load_health_profile(
        user_id,
        connection_factory=get_pg_connection,
        db=db,
    )
    return {
        "status": "success",
        "data": _response_profile(profile),
    }


@router.put("/me")
def save_my_health_profile(
    payload: HealthProfileRequest,
    user_id: str = Depends(_current_user_id),
    db: Session = Depends(get_db),
):
    profile = save_health_profile(
        user_id,
        payload.model_dump(),
        connection_factory=get_pg_connection,
        db=db,
    )
    data = _response_profile(profile)
    return {
        "status": "success",
        "message": "Profil kesehatan berhasil disimpan.",
        "data": data,
    }
