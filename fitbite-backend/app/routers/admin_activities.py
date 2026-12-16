from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.routers.admin_users import require_admin

router = APIRouter(
    prefix="/api/admin/activities",
    tags=["Pengelolaan Katalog Aktivitas Admin"],
)


class AdminActivityRequest(BaseModel):
    nama: str = Field(min_length=1, max_length=150)
    kategori: str = Field(min_length=1, max_length=50)
    kategoriEnergi: Literal["Ringan", "Sedang", "Berat"]
    met: float = Field(gt=0, le=30, allow_inf_nan=False)


class AdminActivityStatusRequest(BaseModel):
    aktif: bool


def _serialize_activity(row) -> dict:
    return {
        "id": str(row["id_aktivitas"]),
        "nama": row["nama_aktivitas"],
        "kategori": row["kategori_aktivitas"],
        "kategoriEnergi": row["kategori"],
        "met": float(row["nilai_met"]),
        "aktif": bool(row["aktif"]),
    }


def _get_activity(db: Session, activity_id: UUID):
    row = db.execute(
        text(
            """
            SELECT id_aktivitas, nama_aktivitas, kategori_aktivitas, kategori,
                   nilai_met, aktif
            FROM aktivitas_katalog
            WHERE id_aktivitas = :activity_id
            """
        ),
        {"activity_id": str(activity_id)},
    ).mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="Aktivitas tidak ditemukan.")
    return row


@router.get("")
@router.get("/")
def get_all_activities(
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    rows = db.execute(
        text(
            """
            SELECT id_aktivitas, nama_aktivitas, kategori_aktivitas, kategori,
                   nilai_met, aktif
            FROM aktivitas_katalog
            ORDER BY nama_aktivitas ASC
            """
        )
    ).mappings().all()
    return {
        "message": "Daftar aktivitas berhasil diambil.",
        "data": [_serialize_activity(row) for row in rows],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
@router.post("/", status_code=status.HTTP_201_CREATED)
def create_activity(
    payload: AdminActivityRequest,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    name = payload.nama.strip()
    category = payload.kategori.strip()
    if not name or not category:
        raise HTTPException(status_code=422, detail="Nama dan kategori wajib diisi.")

    activity_id = uuid4()
    db.execute(
        text(
            """
            INSERT INTO aktivitas_katalog (
                id_aktivitas, nama_aktivitas, kategori_aktivitas,
                kategori, nilai_met, aktif
            )
            VALUES (
                :activity_id, :name, :activity_category,
                :energy_category, :met, TRUE
            )
            """
        ),
        {
            "activity_id": str(activity_id),
            "name": name,
            "activity_category": category,
            "energy_category": payload.kategoriEnergi,
            "met": payload.met,
        },
    )
    db.commit()
    return {
        "message": f'Aktivitas "{name}" berhasil disimpan.',
        "data": _serialize_activity(_get_activity(db, activity_id)),
    }


@router.put("/{activity_id}")
def update_activity(
    activity_id: UUID,
    payload: AdminActivityRequest,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    _get_activity(db, activity_id)
    name = payload.nama.strip()
    category = payload.kategori.strip()
    if not name or not category:
        raise HTTPException(status_code=422, detail="Nama dan kategori wajib diisi.")

    db.execute(
        text(
            """
            UPDATE aktivitas_katalog
            SET nama_aktivitas = :name,
                kategori_aktivitas = :activity_category,
                kategori = :energy_category,
                nilai_met = :met
            WHERE id_aktivitas = :activity_id
            """
        ),
        {
            "activity_id": str(activity_id),
            "name": name,
            "activity_category": category,
            "energy_category": payload.kategoriEnergi,
            "met": payload.met,
        },
    )
    db.commit()
    return {
        "message": f'Perubahan aktivitas "{name}" berhasil disimpan.',
        "data": _serialize_activity(_get_activity(db, activity_id)),
    }


@router.patch("/{activity_id}/status")
def update_activity_status(
    activity_id: UUID,
    payload: AdminActivityStatusRequest,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    _get_activity(db, activity_id)
    db.execute(
        text(
            """
            UPDATE aktivitas_katalog
            SET aktif = :active
            WHERE id_aktivitas = :activity_id
            """
        ),
        {"activity_id": str(activity_id), "active": payload.aktif},
    )
    db.commit()
    return {
        "message": "Status aktivitas berhasil diubah.",
        "data": _serialize_activity(_get_activity(db, activity_id)),
    }
