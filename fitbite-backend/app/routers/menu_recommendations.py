from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.menu_recommendations import (
    alokasiKaloriSlot,
    catatMenuRekomendasi,
    collect_daily_slot_usage,
    rekomendasiMenu,
    resolve_user_tdee_dinamis,
)

router = APIRouter(
    prefix="/api/menu-recommendations",
    tags=["Menu Recommendations (FIT-139)"],
)


class RecommendationLogRequest(BaseModel):
    id_user: int = Field(default=1, gt=0)
    tanggal: Optional[date] = None
    slot_makan: str = Field(..., min_length=1)
    id_catalog: Optional[str] = None
    nama_makanan: Optional[str] = None
    jumlah_porsi: float = Field(default=1.0, gt=0)
    berat_gram: Optional[float] = Field(default=None, gt=0)
    kalori: Optional[float] = Field(default=None, ge=0)
    protein_g: float = Field(default=0.0, ge=0)
    karbohidrat_g: float = Field(default=0.0, ge=0)
    lemak_g: float = Field(default=0.0, ge=0)
    tdee_dinamis: Optional[float] = Field(default=None, gt=0)


@router.get("")
def get_menu_recommendations(
    slot_makan: str = Query(
        default="Makan siang",
        description="Pilihan waktu makan: Sarapan, Makan siang, Makan malam, atau Camilan/Snack",
    ),
    id_user: int = Query(default=1, gt=0),
    tdee_dinamis: Optional[float] = Query(
        default=None,
        gt=0,
        description="Target kalori harian / TDEE dinamis dalam kkal",
    ),
    tanggal: Optional[date] = Query(default=None),
    kalori_terpakai_slot: Optional[float] = Query(default=None, ge=0),
    limit: int = Query(default=4, ge=3, le=12),
    db: Session = Depends(get_db),
):
    """
    FIT-139: Endpoint rekomendasiMenu() yang menghitung sisa kuota kalori pada slot makan
    dan mengembalikan minimal 3 rekomendasi menu makanan sehat dari food_catalog.
    """
    try:
        result = rekomendasiMenu(
            db=db,
            slot_makan=slot_makan,
            tdee_dinamis=tdee_dinamis,
            id_user=id_user,
            tanggal=tanggal,
            kalori_terpakai_slot=kalori_terpakai_slot,
            limit=limit,
        )
    except ValueError as err:
        raise HTTPException(
            status_code=422,
            detail=str(err),
        ) from err

    if not result["rekomendasi_menu"]:
        raise HTTPException(
            status_code=404,
            detail="Belum ada data menu sehat yang tersedia pada food_catalog.",
        )

    return {
        "status": "success",
        "data": result,
    }


@router.get("/slot-allocations")
def get_slot_calorie_allocations(
    id_user: int = Query(default=1, gt=0),
    tdee_dinamis: Optional[float] = Query(
        default=None,
        gt=0,
        description="Target kalori harian / TDEE dinamis dalam kkal",
    ),
    tanggal: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
):
    """
    FIT-139: Endpoint alokasiKaloriSlot() yang membagi tdee_dinamis ke 4 waktu makan
    (Sarapan, Makan Siang, Makan Malam, Snack) beserta sisa kuota kalori dan makronutrien.
    """
    effective_date = tanggal or date.today()
    if tdee_dinamis is not None:
        resolved_tdee = float(tdee_dinamis)
        sumber_tdee = "parameter"
    else:
        resolved_tdee, sumber_tdee = resolve_user_tdee_dinamis(
            db=db,
            id_user=id_user,
            target_date=effective_date,
        )

    usage = collect_daily_slot_usage(
        db=db,
        id_user=id_user,
        target_date=effective_date,
    )
    try:
        allocations = alokasiKaloriSlot(
            tdee_dinamis=resolved_tdee,
            terpakai_per_slot=usage,
        )
    except ValueError as err:
        raise HTTPException(status_code=422, detail=str(err)) from err

    return {
        "status": "success",
        "data": {
            "id_user": id_user,
            "tanggal": effective_date.isoformat(),
            "tdee_dinamis_kkal": round(resolved_tdee, 1),
            "sumber_tdee": sumber_tdee,
            "alokasi_slot": list(allocations.values()),
        },
    }


@router.post("/log", status_code=201)
def log_recommended_menu(
    payload: RecommendationLogRequest,
    db: Session = Depends(get_db),
):
    """
    FIT-140: Menyimpan menu yang dipilih dari kartu rekomendasi langsung ke food_log
    dan mengembalikan data tersimpan beserta sisa kuota kalori slot terbaru.
    """
    try:
        result = catatMenuRekomendasi(
            db=db,
            slot_makan=payload.slot_makan,
            id_user=payload.id_user,
            tanggal=payload.tanggal,
            id_catalog=payload.id_catalog,
            nama_makanan=payload.nama_makanan,
            jumlah_porsi=payload.jumlah_porsi,
            berat_gram=payload.berat_gram,
            kalori=payload.kalori,
            protein_g=payload.protein_g,
            karbohidrat_g=payload.karbohidrat_g,
            lemak_g=payload.lemak_g,
            tdee_dinamis=payload.tdee_dinamis,
        )
    except ValueError as err:
        raise HTTPException(status_code=422, detail=str(err)) from err
    except LookupError as err:
        raise HTTPException(status_code=404, detail=str(err)) from err

    saved = result["food_log"]
    return {
        "status": "success",
        "message": (
            f"{saved['nama_makanan']} ({round(saved['kalori'])} kkal) "
            f"berhasil dicatat ke jurnal ({saved['slot_makan']})."
        ),
        "data": saved,
        "slot_aktif": result["slot_aktif"],
        "tdee_dinamis_kkal": result["tdee_dinamis_kkal"],
    }
