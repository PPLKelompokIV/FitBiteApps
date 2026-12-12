from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.journal import JournalEntry
from app.schemas.journal import JournalHistoryResponse

router = APIRouter(prefix="/api/journal", tags=["Journal (FIT-118)"])


@router.get(
    "/history",
    response_model=JournalHistoryResponse,
    summary="Ambil riwayat jurnal berdasarkan user dan rentang tanggal",
    description=(
        "Mengambil daftar riwayat jurnal milik `id_user` dengan filter opsional "
        "rentang tanggal (`start_date` sampai `end_date`)."
    ),
)
def get_journal_history(
    id_user: int = Query(..., gt=0, description="ID pengguna (wajib)"),
    start_date: Optional[date] = Query(
        default=None,
        description="Tanggal awal (YYYY-MM-DD), contoh: 2026-12-01",
    ),
    end_date: Optional[date] = Query(
        default=None,
        description="Tanggal akhir (YYYY-MM-DD), contoh: 2026-12-07",
    ),
    db: Session = Depends(get_db),
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="start_date tidak boleh lebih besar dari end_date.",
        )

    query = db.query(JournalEntry).filter(JournalEntry.user_id == id_user)

    if start_date:
        query = query.filter(JournalEntry.entry_date >= start_date)

    if end_date:
        query = query.filter(JournalEntry.entry_date <= end_date)

    items = query.order_by(
        JournalEntry.entry_date.desc(),
        JournalEntry.id.desc(),
    ).all()

    return JournalHistoryResponse(
        success=True,
        user_id=id_user,
        start_date=start_date,
        end_date=end_date,
        total=len(items),
        items=items,
    )