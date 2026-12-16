from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.routers.admin_users import require_admin

router = APIRouter(prefix="/api/admin/foods", tags=["Pengelolaan Katalog Makanan Admin"])


class AdminFoodRequest(BaseModel):
    nama: str = Field(min_length=1, max_length=150)
    kategori: str = Field(min_length=1, max_length=50)
    basis: float = Field(gt=0, allow_inf_nan=False)
    kkal: float = Field(gt=0, allow_inf_nan=False)
    protein: float = Field(ge=0, allow_inf_nan=False)
    karbo: float = Field(ge=0, allow_inf_nan=False)
    lemak: float = Field(ge=0, allow_inf_nan=False)
    sumber: str = Field(default="Katalog referensi", max_length=150)
    verifikasi: Literal["Terverifikasi", "Perlu tinjau"] = "Perlu tinjau"


class AdminFoodStatusRequest(BaseModel):
    aktif: bool


def _serialize_food(food) -> dict:
    return {
        "id": str(food["id_catalog"]),
        "nama": food["nama_makanan"],
        "kategori": food["kategori"],
        "basis": float(food["berat_gram"] or 100),
        "kkal": float(food["kalori"]),
        "protein": float(food["protein_g"] or 0),
        "karbo": float(food["karbohidrat_g"] or 0),
        "lemak": float(food["lemak_g"] or 0),
        "sumber": food["sumber"],
        "verifikasi": food["verifikasi"],
        "aktif": bool(food["aktif"]),
    }


def _get_food(db: Session, food_id: UUID):
    food = db.execute(
        text(
            """
            SELECT id_catalog, nama_makanan, kategori, berat_gram, kalori,
                   protein_g, karbohidrat_g, lemak_g, sumber, verifikasi, aktif
            FROM food_catalog
            WHERE CAST(id_catalog AS TEXT) = :food_id
            """
        ),
        {"food_id": str(food_id)},
    ).mappings().first()
    if food is None:
        raise HTTPException(status_code=404, detail="Makanan tidak ditemukan.")
    return food


def _ensure_unique_name(db: Session, name: str, exclude_id: str | None = None) -> None:
    statement = "SELECT 1 FROM food_catalog WHERE lower(nama_makanan) = lower(:name)"
    params = {"name": name.strip()}
    if exclude_id is not None:
        statement += " AND CAST(id_catalog AS TEXT) != :exclude_id"
        params["exclude_id"] = exclude_id
    if db.execute(text(statement), params).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f'Makanan dengan nama "{name.strip()}" sudah ada di katalog.',
        )


@router.get("")
@router.get("/")
def get_all_foods(
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    foods = db.execute(
        text(
            """
            SELECT id_catalog, nama_makanan, kategori, berat_gram, kalori,
                   protein_g, karbohidrat_g, lemak_g, sumber, verifikasi, aktif
            FROM food_catalog
            ORDER BY nama_makanan ASC
            """
        )
    ).mappings().all()
    return {
        "message": "Daftar katalog makanan berhasil diambil",
        "data": [_serialize_food(food) for food in foods],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
@router.post("/", status_code=status.HTTP_201_CREATED)
def create_food(
    payload: AdminFoodRequest,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    values = payload.model_dump()
    values["nama"] = values["nama"].strip()
    values["kategori"] = values["kategori"].strip()
    values["sumber"] = values["sumber"].strip() or "Katalog referensi"
    if not values["nama"] or not values["kategori"]:
        raise HTTPException(status_code=422, detail="Nama dan kategori wajib diisi.")

    _ensure_unique_name(db, values["nama"])
    food_id = uuid4()
    db.execute(
        text(
            """
            INSERT INTO food_catalog (
                id_catalog, nama_makanan, kategori, berat_gram, kalori,
                protein_g, karbohidrat_g, lemak_g, sumber, verifikasi, aktif
            )
            VALUES (
                :food_id, :name, :category, :basis, :calories,
                :protein, :carbohydrates, :fat, :source, :verification, TRUE
            )
            """
        ),
        {
            "food_id": str(food_id),
            "name": values["nama"],
            "category": values["kategori"],
            "basis": values["basis"],
            "calories": values["kkal"],
            "protein": values["protein"],
            "carbohydrates": values["karbo"],
            "fat": values["lemak"],
            "source": values["sumber"],
            "verification": values["verifikasi"],
        },
    )
    db.commit()
    food = _get_food(db, food_id)
    return {
        "message": f'Makanan "{food["nama_makanan"]}" berhasil disimpan.',
        "data": _serialize_food(food),
    }


@router.put("/{food_id}")
def update_food(
    food_id: UUID,
    payload: AdminFoodRequest,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    _get_food(db, food_id)
    values = payload.model_dump()
    values["nama"] = values["nama"].strip()
    values["kategori"] = values["kategori"].strip()
    values["sumber"] = values["sumber"].strip() or "Katalog referensi"
    if not values["nama"] or not values["kategori"]:
        raise HTTPException(status_code=422, detail="Nama dan kategori wajib diisi.")

    _ensure_unique_name(db, values["nama"], str(food_id))
    db.execute(
        text(
            """
            UPDATE food_catalog
            SET nama_makanan = :name, kategori = :category,
                berat_gram = :basis, kalori = :calories,
                protein_g = :protein, karbohidrat_g = :carbohydrates,
                lemak_g = :fat, sumber = :source, verifikasi = :verification
            WHERE CAST(id_catalog AS TEXT) = :food_id
            """
        ),
        {
            "food_id": str(food_id),
            "name": values["nama"],
            "category": values["kategori"],
            "basis": values["basis"],
            "calories": values["kkal"],
            "protein": values["protein"],
            "carbohydrates": values["karbo"],
            "fat": values["lemak"],
            "source": values["sumber"],
            "verification": values["verifikasi"],
        },
    )
    db.commit()
    food = _get_food(db, food_id)
    return {
        "message": f'Perubahan makanan "{food["nama_makanan"]}" berhasil disimpan.',
        "data": _serialize_food(food),
    }


@router.patch("/{food_id}/status")
def update_food_status(
    food_id: UUID,
    payload: AdminFoodStatusRequest,
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    _get_food(db, food_id)
    db.execute(
        text(
            """
            UPDATE food_catalog
            SET aktif = :active
            WHERE CAST(id_catalog AS TEXT) = :food_id
            """
        ),
        {"food_id": str(food_id), "active": payload.aktif},
    )
    db.commit()
    food = _get_food(db, food_id)
    return {
        "message": f'Status "{food["nama_makanan"]}" berhasil diubah.',
        "data": _serialize_food(food),
    }
