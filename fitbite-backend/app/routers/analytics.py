from datetime import date, datetime, timedelta
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.analytics import AnalyticsTrendsResponse
from app.services.analytics import PERIOD_DAYS_MAP, WIB, get_analytics_trends

MAX_TREND_RANGE_DAYS = 365

router = APIRouter(
    prefix="/api/analytics",
    tags=["Analytics & Progress (FIT-167)"],
)


@router.get(
    "/trends",
    response_model=AnalyticsTrendsResponse,
    status_code=status.HTTP_200_OK,
    summary="Ambil agregasi tren historis berat badan, kalori, dan hidrasi",
    description=(
        "Mengambil data agregasi historis harian dan ringkasan statistik untuk "
        "**berat badan**, **kalori** (asupan, terbakar, makronutrien, dan target), "
        "serta **hidrasi** (asupan cairan, target dasar + bonus olahraga, dan persentase) "
        "berdasarkan preset periode (`7d`, `14d`, `30d`) atau rentang tanggal kustom "
        "(`start_date` hingga `end_date`). Endpoint ini terdokumentasi di Swagger UI (`/docs`)."
    ),
    responses={
        400: {
            "description": "Rentang tanggal tidak valid (start_date > end_date atau melebihi 365 hari).",
        },
        422: {
            "description": "Parameter query tidak valid.",
        },
    },
)
def get_analytics_trends_endpoint(
    id_user: int = Query(
        default=1,
        ge=1,
        description="ID pengguna yang ingin diambil data tren historisnya",
        examples=[1],
    ),
    profile_user_id: Optional[str] = Query(
        default=None,
        min_length=1,
        max_length=64,
        description="ID pengguna profil autentikasi untuk menyertakan target dan berat awal",
    ),
    period: Literal["7d", "14d", "30d"] = Query(
        default="14d",
        description="Preset rentang periode bila start_date tidak diisi (`7d`, `14d`, `30d`)",
        examples=["14d"],
    ),
    start_date: Optional[date] = Query(
        default=None,
        description="Tanggal awal rentang agregasi (YYYY-MM-DD). Jika diisi, menimpa preset period.",
        examples=["2026-10-06"],
    ),
    end_date: Optional[date] = Query(
        default=None,
        description="Tanggal akhir rentang agregasi (YYYY-MM-DD). Default: tanggal hari ini (WIB).",
        examples=["2026-10-19"],
    ),
    db: Session = Depends(get_db),
) -> AnalyticsTrendsResponse:
    resolved_end = end_date or datetime.now(WIB).date()

    if start_date is not None:
        resolved_start = start_date
        period_label = "custom"
    else:
        days_count = PERIOD_DAYS_MAP[period]
        resolved_start = resolved_end - timedelta(days=days_count - 1)
        period_label = period

    if resolved_start > resolved_end:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date tidak boleh lebih besar dari end_date.",
        )

    if (resolved_end - resolved_start).days + 1 > MAX_TREND_RANGE_DAYS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Rentang tanggal maksimal adalah {MAX_TREND_RANGE_DAYS} hari.",
        )

    return get_analytics_trends(
        db=db,
        id_user=id_user,
        profile_user_id=profile_user_id,
        start_date=resolved_start,
        end_date=resolved_end,
        period_label=period_label,
    )
