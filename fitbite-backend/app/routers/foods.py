import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.food_catalog import FoodCatalog
from app.models.food_log import FoodLog

router = APIRouter(prefix="/api/foods", tags=["Katalog Makanan (FIT-104)"])

_CATEGORY_ALIASES = {
    "makanan pokok": "Pokok",
    "pokok": "Pokok",
    "lauk": "Lauk",
    "lauk pauk": "Lauk",
    "daging": "Lauk",
    "sayur": "Sayur",
    "sayuran": "Sayur",
    "buah": "Buah",
    "camilan": "Camilan",
    "snack": "Camilan",
}

_CALORIE_RANGE_BOUNDS: dict[str, tuple[Optional[float], Optional[float]]] = {
    "low": (None, 99.99),
    "rendah": (None, 99.99),
    "<100": (None, 99.99),
    "medium": (100.0, 200.0),
    "sedang": (100.0, 200.0),
    "100-200": (100.0, 200.0),
    "high": (200.01, None),
    "tinggi": (200.01, None),
    ">200": (200.01, None),
}


def _escape_like(value: str) -> str:
    """Escape wildcard LIKE/ILIKE agar input khusus seperti '100%_' dicari secara literal."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _per_100g(raw_value: float, berat_gram: float) -> float:
    if berat_gram <= 0:
        return round(raw_value, 1)
    return round((raw_value * 100.0) / berat_gram, 1)


@router.get("/search")
def search_food_catalog(
    q: Optional[str] = Query(default=None, max_length=120, description="Kata kunci nama makanan"),
    kategori: Optional[str] = Query(default=None, max_length=50, description="Filter kategori makanan"),
    kalori_range: Optional[str] = Query(
        default=None,
        max_length=30,
        description="Preset rentang kalori per 100g: all, low (<100), medium (100-200), high (>200)",
    ),
    min_kalori: Optional[float] = Query(default=None, ge=0, description="Batas bawah kalori per 100g"),
    max_kalori: Optional[float] = Query(default=None, ge=0, description="Batas atas kalori per 100g"),
    sumber: Optional[str] = Query(
        default=None,
        max_length=30,
        description="Filter sumber katalog: semua, terverifikasi, sering_dicatat, lokal, kemasan",
    ),
    id_user: int = Query(default=1, ge=1, description="ID pengguna untuk filter sering dicatat"),
    limit: int = Query(default=50, ge=1, le=100, description="Batas maksimal jumlah hasil"),
    db: Session = Depends(get_db),
):
    """
    FIT-104: Pencarian & filter cepat pada tabel `food_catalog`.
    Mendukung kata kunci (case-insensitive), kategori, rentang kalori per 100g,
    dan sumber katalog dengan hasil terurut serta terparameterisasi.
    """
    started_at = time.perf_counter()

    if min_kalori is not None and max_kalori is not None and min_kalori > max_kalori:
        raise HTTPException(
            status_code=400,
            detail="Parameter min_kalori tidak boleh lebih besar dari max_kalori.",
        )

    keyword = (q or "").strip()
    normalized_category = (kategori or "").strip()
    if normalized_category.lower() in ("", "semua", "all"):
        normalized_category = ""
    else:
        normalized_category = _CATEGORY_ALIASES.get(
            normalized_category.lower(), normalized_category
        )

    effective_min = min_kalori
    effective_max = max_kalori
    normalized_range = (kalori_range or "").strip().lower()
    if normalized_range and normalized_range not in ("all", "semua"):
        if normalized_range not in _CALORIE_RANGE_BOUNDS:
            raise HTTPException(
                status_code=400,
                detail="Nilai kalori_range tidak valid. Gunakan all, low, medium, atau high.",
            )
        range_min, range_max = _CALORIE_RANGE_BOUNDS[normalized_range]
        if effective_min is None:
            effective_min = range_min
        if effective_max is None:
            effective_max = range_max

    normalized_source = (sumber or "").strip().lower()

    # Kalori per 100g dihitung langsung di query SQL agar konsisten dengan tampilan kartu katalog
    safe_gram = case(
        (FoodCatalog.berat_gram > 0, FoodCatalog.berat_gram),
        else_=100.0,
    )
    cal_per_100g_expr = (FoodCatalog.kalori * 100.0) / safe_gram

    query = db.query(FoodCatalog)

    if keyword:
        escaped_kw = _escape_like(keyword)
        query = query.filter(FoodCatalog.nama_makanan.ilike(f"%{escaped_kw}%", escape="\\"))

    if normalized_category:
        query = query.filter(func.lower(FoodCatalog.kategori) == normalized_category.lower())

    if effective_min is not None:
        query = query.filter(cal_per_100g_expr >= effective_min)

    if effective_max is not None:
        query = query.filter(cal_per_100g_expr <= effective_max)

    if normalized_source in ("lokal", "katalog"):
        query = query.filter(FoodCatalog.barcode.is_(None))
    elif normalized_source in ("kemasan", "barcode"):
        query = query.filter(FoodCatalog.barcode.is_not(None))

    frequent_counts: dict[str, int] = {}
    if normalized_source == "sering_dicatat":
        freq_rows = (
            db.query(
                func.lower(FoodLog.nama_makanan).label("food_key"),
                func.count(FoodLog.id_food_log).label("cnt"),
            )
            .filter(FoodLog.id_user == id_user)
            .group_by(func.lower(FoodLog.nama_makanan))
            .all()
        )
        frequent_counts = {row.food_key: int(row.cnt) for row in freq_rows if row.food_key}
        if frequent_counts:
            query = query.filter(func.lower(FoodCatalog.nama_makanan).in_(list(frequent_counts.keys())))
        else:
            # Jika belum ada riwayat log user, kembalikan kosong agar akurat (atau bisa fallback di UI)
            elapsed_ms = round((time.perf_counter() - started_at) * 1000, 2)
            return {
                "status": "success",
                "query": keyword,
                "filters": {
                    "kategori": normalized_category or "Semua",
                    "kalori_range": normalized_range or "all",
                    "min_kalori": effective_min,
                    "max_kalori": effective_max,
                    "sumber": normalized_source or "semua",
                },
                "total": 0,
                "elapsed_ms": elapsed_ms,
                "data": [],
            }

    if keyword:
        prefix_pattern = f"{_escape_like(keyword)}%"
        priority_expr = case(
            (FoodCatalog.nama_makanan.ilike(prefix_pattern, escape="\\"), 0),
            else_=1,
        )
        rows = (
            query.order_by(priority_expr.asc(), FoodCatalog.nama_makanan.asc())
            .limit(limit)
            .all()
        )
    else:
        rows = query.order_by(FoodCatalog.nama_makanan.asc()).limit(limit).all()

    if normalized_source == "sering_dicatat" and frequent_counts:
        rows = sorted(
            rows,
            key=lambda row: (-frequent_counts.get(row.nama_makanan.lower(), 0), row.nama_makanan.lower()),
        )

    results = []
    for row in rows:
        berat = float(row.berat_gram) if row.berat_gram and float(row.berat_gram) > 0 else 100.0
        kalori_sajian = float(row.kalori or 0.0)
        protein_sajian = float(row.protein_g or 0.0)
        karbo_sajian = float(row.karbohidrat_g or 0.0)
        lemak_sajian = float(row.lemak_g or 0.0)
        serat_sajian = float(row.serat_g or 0.0)

        results.append(
            {
                "id_catalog": str(row.id_catalog),
                "nama_makanan": row.nama_makanan,
                "kategori": row.kategori,
                "ukuran_sajian": row.ukuran_sajian or f"{round(berat)} g",
                "berat_gram": round(berat, 1),
                "kalori_per_sajian": round(kalori_sajian, 1),
                "kalori_per_100g": _per_100g(kalori_sajian, berat),
                "protein_per_100g": _per_100g(protein_sajian, berat),
                "karbo_per_100g": _per_100g(karbo_sajian, berat),
                "lemak_per_100g": _per_100g(lemak_sajian, berat),
                "serat_per_100g": _per_100g(serat_sajian, berat),
                "barcode": row.barcode,
                "sumber": "Produk Kemasan" if row.barcode else "Katalog Lokal",
                "verified": True,
            }
        )

    elapsed_ms = round((time.perf_counter() - started_at) * 1000, 2)
    return {
        "status": "success",
        "query": keyword,
        "filters": {
            "kategori": normalized_category or "Semua",
            "kalori_range": normalized_range or "all",
            "min_kalori": effective_min,
            "max_kalori": effective_max,
            "sumber": normalized_source or "semua",
        },
        "total": len(results),
        "elapsed_ms": elapsed_ms,
        "data": results,
    }
