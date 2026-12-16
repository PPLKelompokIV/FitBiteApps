from datetime import date
import re
import time
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator
import requests
from sqlalchemy import case, func
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.food_catalog import FoodCatalog
from app.models.food_log import FoodLog
from app.schemas.food_log import SLOT_NORMALIZATION_MAP

router = APIRouter(prefix="/api/foods", tags=["Katalog Makanan & Barcode (FIT-104 / FIT-153)"])

_BARCODE_PATTERN = re.compile(r"^[0-9]{4,32}$")
_VALID_SLOTS = {"Sarapan", "Makan siang", "Makan malam", "Camilan"}
_OFF_PRODUCT_URL = "https://world.openfoodfacts.org/api/v2/product/{barcode}.json"
_OFF_HEADERS = {"User-Agent": "FitBiteApps/1.0 (https://fitbite.local; contact@fitbite.local)"}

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


_CATEGORY_SEARCH_SYNONYMS: dict[str, str] = {
    "pokok": "makanan pokok",
    "lauk": "lauk pauk",
    "sayur": "sayuran",
    "buah": "buah-buahan",
    "camilan": "snack",
}


def _per_100g(raw_value: float, berat_gram: float) -> float:
    if berat_gram <= 0:
        return round(raw_value, 1)
    return round((raw_value * 100.0) / berat_gram, 1)


def _num_search_tokens(value: float, unit: str = "") -> list[str]:
    """Hasilkan representasi angka (titik, koma, bulat, dan dengan satuan) untuk pencarian."""
    rounded_1 = round(value, 1)
    rounded_0 = round(value)
    dot_1 = f"{rounded_1:.1f}"
    comma_1 = dot_1.replace(".", ",")
    int_str = str(rounded_0)

    tokens = [dot_1, comma_1, int_str]
    if float(int(rounded_1)) == rounded_1:
        tokens.append(str(int(rounded_1)))

    if unit:
        for num in (dot_1, comma_1, int_str):
            tokens.append(f"{num}{unit}")
            tokens.append(f"{num} {unit}")
    return tokens


def _build_catalog_search_haystack(row: FoodCatalog) -> tuple[str, str]:
    """Bangun teks pencarian multi-atribut untuk 1 baris food_catalog.

    Mengembalikan tuple (non_verif_haystack, full_haystack) agar kata kunci
    'terverifikasi' tidak salah mencocokkan item yang belum terverifikasi.
    """
    berat = float(row.berat_gram) if row.berat_gram and float(row.berat_gram) > 0 else 100.0
    kalori_sajian = float(row.kalori or 0.0)
    protein_sajian = float(row.protein_g or 0.0)
    karbo_sajian = float(row.karbohidrat_g or 0.0)
    lemak_sajian = float(row.lemak_g or 0.0)
    serat_sajian = float(row.serat_g or 0.0)

    kalori_100 = _per_100g(kalori_sajian, berat)
    protein_100 = _per_100g(protein_sajian, berat)
    karbo_100 = _per_100g(karbo_sajian, berat)
    lemak_100 = _per_100g(lemak_sajian, berat)
    serat_100 = _per_100g(serat_sajian, berat)

    kategori_str = (row.kategori or "").strip()
    kategori_syn = _CATEGORY_SEARCH_SYNONYMS.get(kategori_str.lower(), "")
    ukuran_str = (row.ukuran_sajian or f"{round(berat)} g").strip()
    sumber_label = "produk kemasan kemasan barcode" if row.barcode else "katalog lokal lokal"
    sumber_col = (getattr(row, "sumber", None) or "").strip()

    parts: list[str] = [
        row.nama_makanan or "",
        kategori_str,
        kategori_syn,
        ukuran_str,
        row.barcode or "",
        sumber_label,
        sumber_col,
        *_num_search_tokens(berat, "g"),
        *_num_search_tokens(kalori_100, "kkal"),
        *_num_search_tokens(kalori_sajian, "kkal"),
        "protein",
        *_num_search_tokens(protein_100, "g"),
        *_num_search_tokens(protein_sajian, "g"),
        "karbo karbohidrat",
        *_num_search_tokens(karbo_100, "g"),
        *_num_search_tokens(karbo_sajian, "g"),
        "lemak",
        *_num_search_tokens(lemak_100, "g"),
        *_num_search_tokens(lemak_sajian, "g"),
        "serat",
        *_num_search_tokens(serat_100, "g"),
        *_num_search_tokens(serat_sajian, "g"),
    ]
    non_verif_haystack = " ".join(p for p in parts if p).lower()
    verif_str = (row.verifikasi or "").strip()
    is_verified = verif_str == "Terverifikasi"
    verif_tokens = "terverifikasi verified" if is_verified else f"{verif_str} perlu tinjau unverified"
    full_haystack = f"{non_verif_haystack} {verif_tokens}".lower()
    return non_verif_haystack, full_haystack


def _matches_catalog_search(row: FoodCatalog, keyword: str) -> bool:
    tokens = keyword.strip().lower().split()
    if not tokens:
        return True

    non_verif_haystack, full_haystack = _build_catalog_search_haystack(row)
    is_verified = (row.verifikasi or "").strip() == "Terverifikasi"

    for token in tokens:
        if token in ("terverifikasi", "verified"):
            if not (is_verified or token in non_verif_haystack):
                return False
            continue
        if token in ("unverified",):
            if not ((not is_verified) or token in non_verif_haystack):
                return False
            continue
        alt_comma = token.replace(".", ",")
        alt_dot = token.replace(",", ".")
        if (
            token not in full_haystack
            and alt_comma not in full_haystack
            and alt_dot not in full_haystack
        ):
            return False
    return True


def _catalog_search_priority(row: FoodCatalog, keyword: str) -> int:
    name_lower = (row.nama_makanan or "").lower()
    kw_lower = keyword.strip().lower()
    if name_lower.startswith(kw_lower):
        return 0
    if kw_lower in name_lower:
        return 1
    tokens = kw_lower.split()
    if tokens and all(t in name_lower for t in tokens):
        return 2
    return 3


@router.get("/search")
def search_food_catalog(
    q: Optional[str] = Query(
        default=None,
        max_length=120,
        description="Kata kunci pencarian (nama, kategori, kalori, makro, porsi, barcode, sumber, atau verifikasi)",
    ),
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

    query = db.query(FoodCatalog).filter(FoodCatalog.aktif.is_(True))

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
        candidate_rows = query.all()
        matched_rows = [row for row in candidate_rows if _matches_catalog_search(row, keyword)]
        if normalized_source == "sering_dicatat" and frequent_counts:
            matched_rows.sort(
                key=lambda row: (
                    -frequent_counts.get(row.nama_makanan.lower(), 0),
                    _catalog_search_priority(row, keyword),
                    row.nama_makanan.lower(),
                )
            )
        else:
            matched_rows.sort(
                key=lambda row: (
                    _catalog_search_priority(row, keyword),
                    row.nama_makanan.lower(),
                )
            )
        rows = matched_rows[:limit]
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
                "verified": row.verifikasi == "Terverifikasi",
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


def _safe_float(value: object, default: float = 0.0) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        parsed = float(value)
        return parsed if parsed >= 0 else default
    except (TypeError, ValueError):
        return None


def _serialize_catalog_barcode_item(row: FoodCatalog, source: str = "food_catalog") -> dict:
    berat = float(row.berat_gram) if row.berat_gram and float(row.berat_gram) > 0 else 100.0
    kalori_sajian = float(row.kalori or 0.0)
    protein_sajian = float(row.protein_g or 0.0)
    karbo_sajian = float(row.karbohidrat_g or 0.0)
    lemak_sajian = float(row.lemak_g or 0.0)
    serat_sajian = float(row.serat_g or 0.0)

    return {
        "id_catalog": str(row.id_catalog),
        "barcode": row.barcode,
        "nama_makanan": row.nama_makanan,
        "kategori": row.kategori,
        "ukuran_sajian": row.ukuran_sajian or f"{round(berat)} g",
        "berat_gram": round(berat, 1),
        "kalori_per_sajian": round(kalori_sajian, 1),
        "protein_per_sajian": round(protein_sajian, 1),
        "karbo_per_sajian": round(karbo_sajian, 1),
        "lemak_per_sajian": round(lemak_sajian, 1),
        "serat_per_sajian": round(serat_sajian, 1),
        "kalori_per_100g": _per_100g(kalori_sajian, berat),
        "protein_per_100g": _per_100g(protein_sajian, berat),
        "karbo_per_100g": _per_100g(karbo_sajian, berat),
        "lemak_per_100g": _per_100g(lemak_sajian, berat),
        "serat_per_100g": _per_100g(serat_sajian, berat),
        "source": source,
        "sumber": "Katalog Lokal" if source == "food_catalog" else "Open Food Facts",
        "verified": row.verifikasi == "Terverifikasi",
    }


def _fetch_open_food_facts(barcode: str) -> Optional[dict]:
    try:
        response = requests.get(
            _OFF_PRODUCT_URL.format(barcode=barcode),
            headers=_OFF_HEADERS,
            timeout=6,
        )
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Layanan Open Food Facts tidak dapat dihubungi saat ini. Silakan coba lagi atau gunakan Quick Add.",
        ) from exc

    if response.status_code == 404:
        return None
    if response.status_code >= 500:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Layanan Open Food Facts sedang mengalami gangguan.",
        )

    try:
        payload = response.json()
    except ValueError:
        return None

    if payload.get("status") != 1 or not isinstance(payload.get("product"), dict):
        return None

    product = payload["product"]
    raw_name = (
        product.get("product_name_id")
        or product.get("product_name")
        or product.get("generic_name_id")
        or product.get("generic_name")
        or ""
    ).strip()
    brand = (product.get("brands") or "").split(",")[0].strip()
    if raw_name and brand and brand.lower() not in raw_name.lower():
        nama_makanan = f"{raw_name} ({brand})"[:150]
    elif raw_name:
        nama_makanan = raw_name[:150]
    elif brand:
        nama_makanan = f"{brand} ({barcode})"[:150]
    else:
        return None

    nutriments = product.get("nutriments") or {}
    serving_qty = _safe_float(product.get("serving_quantity"))
    berat_gram = round(serving_qty, 1) if serving_qty and serving_qty > 0 else 100.0
    ukuran_sajian = (product.get("serving_size") or "").strip() or f"{round(berat_gram)} g"

    def _pick_nutrient(base_key: str, default_val: float = 0.0) -> float:
        per_serving = _safe_float(nutriments.get(f"{base_key}_serving"))
        if per_serving is not None and serving_qty and serving_qty > 0:
            return round(per_serving, 1)
        per_100 = _safe_float(nutriments.get(f"{base_key}_100g"))
        if per_100 is not None:
            return round((per_100 * berat_gram) / 100.0, 1)
        return default_val

    kalori_sajian = _pick_nutrient("energy-kcal", default_val=-1.0)
    if kalori_sajian < 0:
        # Fallback jika OFF hanya menyediakan energy-kj
        kj_serving = _safe_float(nutriments.get("energy-kj_serving"))
        if kj_serving is not None and serving_qty and serving_qty > 0:
            kalori_sajian = round(kj_serving / 4.184, 1)
        else:
            kj_100 = _safe_float(nutriments.get("energy-kj_100g"))
            kalori_sajian = round(((kj_100 / 4.184) * berat_gram) / 100.0, 1) if kj_100 is not None else 0.0

    protein_sajian = _pick_nutrient("proteins")
    karbo_sajian = _pick_nutrient("carbohydrates")
    lemak_sajian = _pick_nutrient("fat")
    serat_sajian = _pick_nutrient("fiber")

    return {
        "barcode": barcode,
        "nama_makanan": nama_makanan,
        "kategori": "Camilan",
        "ukuran_sajian": ukuran_sajian[:100],
        "berat_gram": berat_gram,
        "kalori_per_sajian": kalori_sajian,
        "protein_per_sajian": protein_sajian,
        "karbo_per_sajian": karbo_sajian,
        "lemak_per_sajian": lemak_sajian,
        "serat_per_sajian": serat_sajian,
    }


@router.get("/barcode/{barcode}")
def cariByBarcode(barcode: str, db: Session = Depends(get_db)):
    """
    FIT-153: Mencari data nutrisi produk kemasan berdasarkan nomor barcode.
    Mengecek tabel PostgreSQL `food_catalog` terlebih dahulu, lalu fallback
    ke Open Food Facts API (dan melakukan cache hasil valid ke `food_catalog`).
    """
    kode = (barcode or "").strip()
    if not _BARCODE_PATTERN.match(kode):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Format barcode tidak valid. Masukkan 4 hingga 32 digit angka.",
        )

    local_item = db.query(FoodCatalog).filter(FoodCatalog.barcode == kode).first()
    if local_item is not None:
        if not local_item.aktif:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Produk dengan barcode ini sedang tidak aktif di katalog.",
            )
        return {
            "status": "success",
            "source": "food_catalog",
            "data": _serialize_catalog_barcode_item(local_item, source="food_catalog"),
        }

    off_data = _fetch_open_food_facts(kode)
    if off_data is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Produk dengan barcode {kode} tidak ditemukan di database lokal maupun Open Food Facts.",
        )

    cached_id_catalog: Optional[str] = None
    try:
        cached_row = FoodCatalog(
            id_catalog=str(uuid4()),
            nama_makanan=off_data["nama_makanan"],
            kategori=off_data["kategori"],
            ukuran_sajian=off_data["ukuran_sajian"],
            berat_gram=off_data["berat_gram"],
            kalori=off_data["kalori_per_sajian"],
            protein_g=off_data["protein_per_sajian"],
            karbohidrat_g=off_data["karbo_per_sajian"],
            lemak_g=off_data["lemak_per_sajian"],
            serat_g=off_data["serat_per_sajian"],
            barcode=kode,
            aktif=True,
            verifikasi="Terverifikasi",
            sumber="Open Food Facts",
        )
        db.add(cached_row)
        db.commit()
        db.refresh(cached_row)
        cached_id_catalog = str(cached_row.id_catalog)
    except SQLAlchemyError:
        db.rollback()

    berat = off_data["berat_gram"]
    return {
        "status": "success",
        "source": "open_food_facts",
        "data": {
            "id_catalog": cached_id_catalog,
            "barcode": kode,
            "nama_makanan": off_data["nama_makanan"],
            "kategori": off_data["kategori"],
            "ukuran_sajian": off_data["ukuran_sajian"],
            "berat_gram": berat,
            "kalori_per_sajian": off_data["kalori_per_sajian"],
            "protein_per_sajian": off_data["protein_per_sajian"],
            "karbo_per_sajian": off_data["karbo_per_sajian"],
            "lemak_per_sajian": off_data["lemak_per_sajian"],
            "serat_per_sajian": off_data["serat_per_sajian"],
            "kalori_per_100g": _per_100g(off_data["kalori_per_sajian"], berat),
            "protein_per_100g": _per_100g(off_data["protein_per_sajian"], berat),
            "karbo_per_100g": _per_100g(off_data["karbo_per_sajian"], berat),
            "lemak_per_100g": _per_100g(off_data["lemak_per_sajian"], berat),
            "serat_per_100g": _per_100g(off_data["serat_per_sajian"], berat),
            "source": "open_food_facts",
            "sumber": "Open Food Facts",
        },
    }


class BarcodeFoodLogRequest(BaseModel):
    id_user: int = Field(default=1, ge=1)
    id_catalog: Optional[str] = None
    barcode: Optional[str] = None
    tanggal: Optional[date] = None
    slot_makan: str = "Camilan"
    nama_makanan: str
    jumlah_porsi: float = Field(default=1.0, gt=0)
    berat_gram_per_sajian: float = Field(default=100.0, gt=0)
    kalori_per_sajian: float = Field(ge=0)
    protein_per_sajian: float = Field(default=0.0, ge=0)
    karbo_per_sajian: float = Field(default=0.0, ge=0)
    lemak_per_sajian: float = Field(default=0.0, ge=0)

    @field_validator("nama_makanan")
    @classmethod
    def validasi_nama(cls, v: str) -> str:
        cleaned = (v or "").strip()
        if not cleaned:
            raise ValueError("Nama makanan wajib diisi.")
        return cleaned[:120]

    @field_validator("slot_makan")
    @classmethod
    def validasi_slot(cls, v: str) -> str:
        normalized = SLOT_NORMALIZATION_MAP.get((v or "").strip().lower())
        if not normalized:
            raise ValueError(f"Slot makan harus salah satu dari: {', '.join(sorted(_VALID_SLOTS))}")
        return normalized


@router.post("/barcode/log", status_code=status.HTTP_201_CREATED)
def catatViaBarcode(payload: BarcodeFoodLogRequest, db: Session = Depends(get_db)):
    """
    FIT-153: Mencatat produk hasil pemindaian barcode ke tabel `food_log`
    dengan kalkulasi porsi dan `metode_input='barcode'`.
    Catatan: kolom `food_log.id_catalog` bertipe integer nullable (FIT-35),
    sehingga ID catalog UUID disimpan aman sebagai None kecuali numerik.
    """
    numeric_catalog_id: Optional[int] = None
    if payload.id_catalog and str(payload.id_catalog).isdigit():
        numeric_catalog_id = int(payload.id_catalog)

    estimasi_gram = round(payload.jumlah_porsi * payload.berat_gram_per_sajian, 1)
    kalori_total = round(payload.kalori_per_sajian * payload.jumlah_porsi, 1)
    protein_total = round(payload.protein_per_sajian * payload.jumlah_porsi, 1)
    karbo_total = round(payload.karbo_per_sajian * payload.jumlah_porsi, 1)
    lemak_total = round(payload.lemak_per_sajian * payload.jumlah_porsi, 1)

    new_log = FoodLog(
        id_user=payload.id_user,
        id_catalog=numeric_catalog_id,
        tanggal=payload.tanggal or date.today(),
        slot_makan=payload.slot_makan,
        metode_input="barcode",
        nama_makanan=payload.nama_makanan,
        estimasi_gram=estimasi_gram,
        kalori=kalori_total,
        protein_g=protein_total,
        karbo_g=karbo_total,
        lemak_g=lemak_total,
        foto_url=None,
    )
    db.add(new_log)
    db.commit()
    db.refresh(new_log)

    return {
        "status": "success",
        "message": f"{new_log.nama_makanan} ({round(new_log.kalori)} kkal) berhasil dicatat ke {new_log.slot_makan}.",
        "data": {
            "id_food_log": new_log.id_food_log,
            "id_user": new_log.id_user,
            "tanggal": str(new_log.tanggal),
            "slot_makan": new_log.slot_makan,
            "metode_input": new_log.metode_input,
            "nama_makanan": new_log.nama_makanan,
            "estimasi_gram": new_log.estimasi_gram,
            "kalori": new_log.kalori,
            "protein_g": new_log.protein_g,
            "karbo_g": new_log.karbo_g,
            "lemak_g": new_log.lemak_g,
            "barcode": payload.barcode,
            "jumlah_porsi": payload.jumlah_porsi,
        },
    }
