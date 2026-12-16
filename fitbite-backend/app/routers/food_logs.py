from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.food_log import FoodLog
from app.schemas.food_log import (
    FoodLogCreateRequest,
    FoodLogUpdateRequest,
    QuickAddManualRequest,
)

router = APIRouter(prefix="/api/food-logs", tags=["Food Log (FIT-33 / FIT-35)"])


def _serialize_food_log(item: FoodLog) -> dict:
    return {
        "id_food_log": item.id_food_log,
        "id_user": item.id_user,
        "id_catalog": item.id_catalog,
        "tanggal": str(item.tanggal),
        "slot_makan": item.slot_makan,
        "metode_input": item.metode_input,
        "nama_makanan": item.nama_makanan,
        "estimasi_gram": item.estimasi_gram,
        "kalori": item.kalori,
        "protein_g": item.protein_g,
        "karbo_g": item.karbo_g,
        "lemak_g": item.lemak_g,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_food_log(payload: FoodLogCreateRequest, db: Session = Depends(get_db)):
    """
    FIT-35: Endpoint POST pencatatan makanan ke tabel food_log
    beserta kalkulasi makronutrien proporsional berdasarkan jumlah porsi.
    """
    # Kalkulasi gramasi dan makronutrien per porsi di sisi server
    estimasi_gram = round(payload.jumlah_porsi * payload.basis_gram, 1)
    kalori_total = round(payload.kalori_per_100g * payload.jumlah_porsi, 1)
    protein_total = round(payload.protein_per_100g * payload.jumlah_porsi, 1)
    karbo_total = round(payload.karbo_per_100g * payload.jumlah_porsi, 1)
    lemak_total = round(payload.lemak_per_100g * payload.jumlah_porsi, 1)

    new_log = FoodLog(
        id_user=payload.id_user,
        id_catalog=payload.id_catalog,
        tanggal=payload.tanggal,
        slot_makan=payload.slot_makan,
        metode_input=payload.metode_input,
        nama_makanan=payload.nama_makanan,
        estimasi_gram=estimasi_gram,
        kalori=kalori_total,
        protein_g=protein_total,
        karbo_g=karbo_total,
        lemak_g=lemak_total,
        foto_url=payload.foto_url,
    )

    db.add(new_log)
    db.commit()
    db.refresh(new_log)

    return {
        "status": "success",
        "message": f"{new_log.nama_makanan} ({round(new_log.kalori)} kkal) berhasil dicatat ke {new_log.slot_makan}.",
        "data": _serialize_food_log(new_log),
    }


@router.post("/quick-add", status_code=status.HTTP_201_CREATED)
def quickAddManual(payload: QuickAddManualRequest, db: Session = Depends(get_db)):
    """
    FIT-146: Endpoint POST fungsi quickAddManual() untuk mencatat makanan cepat
    secara manual ke tabel food_log dengan id_catalog = NULL, metode_input = 'quick_add',
    dan validasi kalori wajib bernilai positif (> 0).
    """
    if payload.kalori <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Kalori harus bernilai positif (lebih dari 0 kkal).",
        )

    effective_date = payload.tanggal or date.today()
    new_log = FoodLog(
        id_user=payload.id_user,
        id_catalog=None,  # FIT-146: Quick Add manual selalu id_catalog = NULL
        tanggal=effective_date,
        slot_makan=payload.slot_makan,
        metode_input="quick_add",
        nama_makanan=payload.nama_makanan,
        estimasi_gram=round(float(payload.estimasi_gram), 1),
        kalori=round(float(payload.kalori), 1),
        protein_g=round(float(payload.protein_g or 0.0), 1),
        karbo_g=round(float(payload.karbo_g or 0.0), 1),
        lemak_g=round(float(payload.lemak_g or 0.0), 1),
        foto_url=None,
    )

    db.add(new_log)
    db.commit()
    db.refresh(new_log)

    # Hitung akumulasi total kalori & makro harian terkini untuk ringkasan
    daily_logs = (
        db.query(FoodLog)
        .filter(FoodLog.id_user == new_log.id_user, FoodLog.tanggal == effective_date)
        .all()
    )
    ringkasan_harian = {
        "tanggal": str(effective_date),
        "total_kalori_kkal": round(sum(float(item.kalori or 0.0) for item in daily_logs), 1),
        "total_protein_g": round(sum(float(item.protein_g or 0.0) for item in daily_logs), 1),
        "total_karbo_g": round(sum(float(item.karbo_g or 0.0) for item in daily_logs), 1),
        "total_lemak_g": round(sum(float(item.lemak_g or 0.0) for item in daily_logs), 1),
        "jumlah_catatan": len(daily_logs),
    }

    return {
        "status": "success",
        "message": (
            f"{new_log.nama_makanan} ({round(new_log.kalori)} kkal) "
            f"berhasil dicatat cepat ke {new_log.slot_makan}."
        ),
        "data": _serialize_food_log(new_log),
        "ringkasan_harian": ringkasan_harian,
    }


@router.get("/{id_user}")
def get_daily_food_logs(
    id_user: int,
    tanggal: Optional[date] = None,
    db: Session = Depends(get_db),
):
    target_date = tanggal or date.today()
    logs = (
        db.query(FoodLog)
        .filter(FoodLog.id_user == id_user, FoodLog.tanggal == target_date)
        .order_by(FoodLog.id_food_log.asc())
        .all()
    )
    return {
        "status": "success",
        "data": [_serialize_food_log(item) for item in logs],
    }


@router.put("/{id_food_log}")
def update_food_log(
    id_food_log: int,
    payload: FoodLogUpdateRequest,
    db: Session = Depends(get_db),
):
    log_item = db.query(FoodLog).filter(FoodLog.id_food_log == id_food_log).first()
    if not log_item:
        raise HTTPException(status_code=404, detail="Catatan makanan tidak ditemukan.")

    if payload.nama_makanan is not None:
        log_item.nama_makanan = payload.nama_makanan
    if payload.slot_makan is not None:
        log_item.slot_makan = payload.slot_makan
    if payload.estimasi_gram is not None:
        log_item.estimasi_gram = round(float(payload.estimasi_gram), 1)
    if payload.kalori is not None:
        log_item.kalori = round(float(payload.kalori), 1)
    if payload.protein_g is not None:
        log_item.protein_g = round(float(payload.protein_g), 1)
    if payload.karbo_g is not None:
        log_item.karbo_g = round(float(payload.karbo_g), 1)
    if payload.lemak_g is not None:
        log_item.lemak_g = round(float(payload.lemak_g), 1)

    db.commit()
    db.refresh(log_item)

    return {
        "status": "success",
        "message": "Catatan makanan berhasil diperbarui.",
        "data": _serialize_food_log(log_item),
    }


@router.delete("/{id_food_log}")
def delete_food_log(id_food_log: int, db: Session = Depends(get_db)):
    log_item = db.query(FoodLog).filter(FoodLog.id_food_log == id_food_log).first()
    if not log_item:
        raise HTTPException(status_code=404, detail="Catatan makanan tidak ditemukan.")
    db.delete(log_item)
    db.commit()
    return {"status": "success", "message": "Catatan makanan berhasil dihapus."}
