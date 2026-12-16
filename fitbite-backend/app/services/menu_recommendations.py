import logging
from datetime import date
from typing import Any, Optional

from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.calorie_target import CalorieTarget
from app.models.food_log import FoodLog

logger = logging.getLogger(__name__)

DEFAULT_TDEE_DINAMIS = 1958.0

# Proporsi alokasi kalori 4 waktu makan (Total = 100%)
SLOT_PROPORTIONS: dict[str, dict[str, Any]] = {
    "Sarapan": {
        "label": "Sarapan",
        "proporsi": 0.25,
        "rentang_waktu": "06.00 – 10.00 WIB",
        "kategori_prioritas": ("Pokok", "Lauk", "Buah", "Camilan"),
    },
    "Makan siang": {
        "label": "Makan Siang",
        "proporsi": 0.35,
        "rentang_waktu": "11.30 – 14.30 WIB",
        "kategori_prioritas": ("Lauk", "Pokok", "Sayur", "Buah"),
    },
    "Makan malam": {
        "label": "Makan Malam",
        "proporsi": 0.25,
        "rentang_waktu": "17.30 – 20.00 WIB",
        "kategori_prioritas": ("Lauk", "Sayur", "Pokok", "Buah"),
    },
    "Camilan": {
        "label": "Snack",
        "proporsi": 0.15,
        "rentang_waktu": "15.00 – 17.00 WIB",
        "kategori_prioritas": ("Camilan", "Buah", "Sayur", "Pokok"),
    },
}

_SLOT_ALIASES: dict[str, str] = {
    "sarapan": "Sarapan",
    "pagi": "Sarapan",
    "breakfast": "Sarapan",
    "makan siang": "Makan siang",
    "siang": "Makan siang",
    "lunch": "Makan siang",
    "makan malam": "Makan malam",
    "malam": "Makan malam",
    "dinner": "Makan malam",
    "camilan": "Camilan",
    "snack": "Camilan",
}


def normalize_slot_makan(slot_makan: str) -> str:
    """Menormalisasi nama waktu makan ke salah satu dari 4 slot standar."""
    if not slot_makan or not slot_makan.strip():
        raise ValueError("Waktu makan wajib diisi.")
    normalized = _SLOT_ALIASES.get(slot_makan.strip().lower())
    if normalized is None:
        raise ValueError(
            "Waktu makan tidak valid. Pilih salah satu: Sarapan, Makan Siang, Makan Malam, atau Snack."
        )
    return normalized


def alokasiKaloriSlot(
    tdee_dinamis: float,
    terpakai_per_slot: Optional[dict[str, dict[str, float]]] = None,
) -> dict[str, dict[str, Any]]:
    """
    FIT-139: Membagi alokasi target kalori harian (tdee_dinamis) ke 4 waktu makan
    (Sarapan 25%, Makan Siang 35%, Makan Malam 25%, Snack/Camilan 15%) beserta
    target makronutrien (Protein 25%, Karbohidrat 50%, Lemak 25%) dan sisa kuota.
    """
    if tdee_dinamis is None or tdee_dinamis <= 0:
        raise ValueError("Nilai tdee_dinamis harus lebih besar dari 0 kkal.")

    # Target makronutrien harian proporsional dari tdee_dinamis (P 25% / 4, K 50% / 4, L 25% / 9)
    daily_protein_g = (tdee_dinamis * 0.25) / 4.0
    daily_karbo_g = (tdee_dinamis * 0.50) / 4.0
    daily_lemak_g = (tdee_dinamis * 0.25) / 9.0

    consumed_map = terpakai_per_slot or {}
    hasil_alokasi: dict[str, dict[str, Any]] = {}

    for slot_key, meta in SLOT_PROPORTIONS.items():
        share = float(meta["proporsi"])
        kuota_kalori = round(tdee_dinamis * share, 1)
        target_prot = round(daily_protein_g * share, 1)
        target_karbo = round(daily_karbo_g * share, 1)
        target_lemak = round(daily_lemak_g * share, 1)

        slot_usage = consumed_map.get(slot_key, {})
        terpakai_kal = max(0.0, float(slot_usage.get("kalori", 0.0)))
        terpakai_prot = max(0.0, float(slot_usage.get("protein_g", 0.0)))
        terpakai_karbo = max(0.0, float(slot_usage.get("karbohidrat_g", 0.0)))
        terpakai_lemak = max(0.0, float(slot_usage.get("lemak_g", 0.0)))

        hasil_alokasi[slot_key] = {
            "slot_makan": slot_key,
            "label": meta["label"],
            "proporsi": share,
            "persentase_alokasi": int(round(share * 100)),
            "rentang_waktu": meta["rentang_waktu"],
            "kuota_kalori_kkal": kuota_kalori,
            "terpakai_kalori_kkal": round(terpakai_kal, 1),
            "sisa_kuota_kalori_kkal": round(max(0.0, kuota_kalori - terpakai_kal), 1),
            "target_protein_g": target_prot,
            "terpakai_protein_g": round(terpakai_prot, 1),
            "sisa_protein_g": round(max(0.0, target_prot - terpakai_prot), 1),
            "target_karbohidrat_g": target_karbo,
            "terpakai_karbohidrat_g": round(terpakai_karbo, 1),
            "sisa_karbohidrat_g": round(max(0.0, target_karbo - terpakai_karbo), 1),
            "target_lemak_g": target_lemak,
            "terpakai_lemak_g": round(terpakai_lemak, 1),
            "sisa_lemak_g": round(max(0.0, target_lemak - terpakai_lemak), 1),
        }

    return hasil_alokasi


def resolve_user_tdee_dinamis(
    db: Session,
    id_user: int = 1,
    target_date: Optional[date] = None,
) -> tuple[float, str]:
    """
    Mengambil tdee_dinamis pengguna dari:
    1. Tabel morning_checkin (tdee_dinamis_kkal terbaru jika tersedia), atau
    2. Tabel calorie_targets (sasaran_kalori_kcal_per_hari / tdee_kcal_per_hari), atau
    3. Nilai default aman (1958.0 kkal).
    """
    effective_date = target_date or date.today()

    # 1. Cek morning_checkin (jika tabel ada di PostgreSQL)
    try:
        if inspect(db.get_bind()).has_table("morning_checkin"):
            row = db.execute(
                text(
                    """
                    SELECT tdee_dinamis_kkal
                    FROM morning_checkin
                    WHERE tanggal <= :tanggal AND tdee_dinamis_kkal IS NOT NULL AND tdee_dinamis_kkal > 0
                    ORDER BY tanggal DESC, created_at DESC
                    LIMIT 1
                    """
                ),
                {"tanggal": effective_date},
            ).first()
            if row and float(row[0]) > 0:
                return float(row[0]), "morning_checkin"
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning(
            "Could not read optional morning_checkin data (%s); trying calorie_targets.",
            type(exc).__name__,
        )

    # 2. Cek CalorieTarget milik id_user
    try:
        record = (
            db.query(CalorieTarget)
            .filter(CalorieTarget.id_user == str(id_user))
            .order_by(CalorieTarget.tanggal_dibuat.desc(), CalorieTarget.id_calorie_target.desc())
            .first()
        )
        if record is not None:
            val = float(record.sasaran_kalori_kcal_per_hari or record.tdee_kcal_per_hari or 0)
            if val > 0:
                return val, "calorie_target"
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning(
            "Could not read calorie_targets (%s); using the default TDEE.",
            type(exc).__name__,
        )

    return DEFAULT_TDEE_DINAMIS, "default"


def collect_daily_slot_usage(
    db: Session,
    id_user: int,
    target_date: date,
) -> dict[str, dict[str, float]]:
    """Menghitung total kalori dan makronutrien yang sudah dicatat per slot makan pada tanggal tertentu."""
    usage: dict[str, dict[str, float]] = {
        slot_key: {
            "kalori": 0.0,
            "protein_g": 0.0,
            "karbohidrat_g": 0.0,
            "lemak_g": 0.0,
        }
        for slot_key in SLOT_PROPORTIONS
    }

    try:
        logs = (
            db.query(FoodLog)
            .filter(FoodLog.id_user == id_user, FoodLog.tanggal == target_date)
            .all()
        )
        for item in logs:
            try:
                slot_key = normalize_slot_makan(item.slot_makan)
            except ValueError:
                slot_key = "Makan siang"
            usage[slot_key]["kalori"] += max(0.0, float(item.kalori or 0.0))
            usage[slot_key]["protein_g"] += max(0.0, float(item.protein_g or 0.0))
            usage[slot_key]["karbohidrat_g"] += max(0.0, float(item.karbo_g or 0.0))
            usage[slot_key]["lemak_g"] += max(0.0, float(item.lemak_g or 0.0))
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning(
            "Could not read food logs for menu recommendations (%s); using zero daily usage.",
            type(exc).__name__,
        )

    return usage


def _score_catalog_item(
    row: dict[str, Any],
    slot_key: str,
    slot_quota: dict[str, Any],
) -> float:
    """Memberikan skor kecocokan item food_catalog terhadap waktu makan, sisa kuota kalori, dan makronutrien."""
    priority_categories = SLOT_PROPORTIONS[slot_key]["kategori_prioritas"]
    kategori = str(row["kategori"])
    kalori = float(row["kalori"])
    protein = float(row["protein_g"])
    karbo = float(row["karbohidrat_g"])
    lemak = float(row["lemak_g"])
    serat = float(row.get("serat_g") or 0.0)

    sisa_kalori = float(slot_quota["sisa_kuota_kalori_kkal"])
    sisa_prot = float(slot_quota["sisa_protein_g"])
    sisa_karbo = float(slot_quota["sisa_karbohidrat_g"])

    # Skor kesesuaian kategori pada slot waktu makan
    if kategori in priority_categories:
        cat_bonus = (len(priority_categories) - priority_categories.index(kategori)) * 12.0
    else:
        cat_bonus = 0.0

    # Prioritas makanan segar tanpa barcode kemasan pabrik
    whole_food_bonus = 15.0 if not row.get("barcode") else 0.0

    # Skor kepadatan makronutrien sesuai sisa kebutuhan slot
    macro_score = 0.0
    if sisa_prot > 0:
        macro_score += min(protein / max(sisa_prot, 1.0), 1.2) * 20.0
    if sisa_karbo > 0 and slot_key in ("Sarapan", "Makan siang"):
        macro_score += min(karbo / max(sisa_karbo, 1.0), 1.0) * 10.0
    macro_score += serat * 2.5

    # Penalti lemak berlebih pada makan malam / camilan
    if slot_key in ("Makan malam", "Camilan") and lemak > 12.0:
        macro_score -= (lemak - 12.0) * 1.2

    # Kedekatan dengan porsi ideal di bawah sisa_kalori
    if sisa_kalori > 0 and kalori <= sisa_kalori:
        utilization = kalori / sisa_kalori
        quota_score = 25.0 - abs(0.55 - utilization) * 15.0
    else:
        quota_score = -kalori * 0.2

    return round(cat_bonus + whole_food_bonus + macro_score + quota_score, 4)


def _build_reason_tag(row: dict[str, Any], fits_quota: bool) -> str:
    protein = float(row["protein_g"])
    serat = float(row.get("serat_g") or 0.0)
    kalori = float(row["kalori"])

    if not fits_quota:
        return "Opsi kalori ringan"
    if protein >= 15.0:
        return "Tinggi protein"
    if serat >= 2.5:
        return "Tinggi serat"
    if kalori <= 100.0:
        return "Rendah kalori"
    return "Makro seimbang"


def rekomendasiMenu(
    db: Session,
    slot_makan: str = "Makan siang",
    tdee_dinamis: Optional[float] = None,
    id_user: int = 1,
    tanggal: Optional[date] = None,
    kalori_terpakai_slot: Optional[float] = None,
    limit: int = 4,
) -> dict[str, Any]:
    """
    FIT-139: Menghasilkan rekomendasi menu makanan sehat dari food_catalog
    berdasarkan alokasi kalori 4 waktu makan (tdee_dinamis), sisa kuota kalori slot,
    serta kebutuhan makronutrien pengguna (minimal 3 rekomendasi).
    """
    normalized_slot = normalize_slot_makan(slot_makan)
    effective_date = tanggal or date.today()
    effective_limit = max(3, int(limit))

    if tdee_dinamis is not None:
        if tdee_dinamis <= 0:
            raise ValueError("Nilai tdee_dinamis harus lebih besar dari 0 kkal.")
        resolved_tdee = float(tdee_dinamis)
        sumber_tdee = "parameter"
    else:
        resolved_tdee, sumber_tdee = resolve_user_tdee_dinamis(
            db=db,
            id_user=id_user,
            target_date=effective_date,
        )

    usage_per_slot = collect_daily_slot_usage(
        db=db,
        id_user=id_user,
        target_date=effective_date,
    )
    if kalori_terpakai_slot is not None:
        if kalori_terpakai_slot < 0:
            raise ValueError("Nilai kalori_terpakai_slot tidak boleh negatif.")
        usage_per_slot[normalized_slot]["kalori"] = float(kalori_terpakai_slot)

    alokasi_semua_slot = alokasiKaloriSlot(
        tdee_dinamis=resolved_tdee,
        terpakai_per_slot=usage_per_slot,
    )
    slot_aktif = alokasi_semua_slot[normalized_slot]
    sisa_kuota = float(slot_aktif["sisa_kuota_kalori_kkal"])

    rows = list(
        db.execute(
            text(
                """
                SELECT
                    id_catalog, nama_makanan, kategori, ukuran_sajian,
                    berat_gram, kalori, protein_g, karbohidrat_g, lemak_g,
                    COALESCE(serat_g, 0) AS serat_g, barcode
                FROM food_catalog
                WHERE kalori > 0
                  AND aktif = TRUE
                ORDER BY kalori ASC, nama_makanan ASC
                """
            )
        ).mappings()
    )

    if not rows:
        return {
            "id_user": id_user,
            "tanggal": effective_date.isoformat(),
            "tdee_dinamis_kkal": round(resolved_tdee, 1),
            "sumber_tdee": sumber_tdee,
            "slot_dipilih": normalized_slot,
            "slot_aktif": slot_aktif,
            "alokasi_slot": list(alokasi_semua_slot.values()),
            "rekomendasi_menu": [],
        }

    # Utamakan bahan makanan sehat utuh (tanpa barcode produk kemasan manis) bila mencukupi
    whole_food_rows = [r for r in rows if not r.get("barcode")]
    candidate_pool = whole_food_rows if len(whole_food_rows) >= 3 else rows

    def _select_menus_for_slot(target_slot: str) -> tuple[list[dict[str, Any]], int]:
        q_info = alokasi_semua_slot[target_slot]
        sisa_k = float(q_info["sisa_kuota_kalori_kkal"])

        fit_rows = [r for r in candidate_pool if float(r["kalori"]) <= sisa_k]
        fit_scored = sorted(
            fit_rows,
            key=lambda r: (
                -_score_catalog_item(dict(r), target_slot, q_info),
                float(r["kalori"]),
                str(r["nama_makanan"]),
            ),
        )
        fb_rows = [r for r in candidate_pool if float(r["kalori"]) > sisa_k]
        fb_sorted = sorted(
            fb_rows,
            key=lambda r: (float(r["kalori"]), -float(r["protein_g"]), str(r["nama_makanan"])),
        )

        selected = fit_scored[:effective_limit]
        if len(selected) < 3:
            selected.extend(fb_sorted[: 3 - len(selected)])

        formatted = []
        for row in selected:
            kal_val = round(float(row["kalori"]), 1)
            fits = kal_val <= sisa_k
            formatted.append(
                {
                    "id_catalog": str(row["id_catalog"]),
                    "nama_makanan": str(row["nama_makanan"]),
                    "kategori": str(row["kategori"]),
                    "ukuran_sajian": str(
                        row["ukuran_sajian"] or f"{round(float(row['berat_gram']))} g"
                    ),
                    "berat_gram": round(float(row["berat_gram"]), 1),
                    "kalori": kal_val,
                    "protein_g": round(float(row["protein_g"]), 1),
                    "karbohidrat_g": round(float(row["karbohidrat_g"]), 1),
                    "lemak_g": round(float(row["lemak_g"]), 1),
                    "serat_g": round(float(row["serat_g"]), 1),
                    "sesuai_sisa_kuota": fits,
                    "label_gizi": _build_reason_tag(dict(row), fits),
                }
            )
        return formatted, len(fit_rows)

    rekomendasi_per_slot: dict[str, list[dict[str, Any]]] = {}
    fitting_counts: dict[str, int] = {}
    for slot_key in SLOT_PROPORTIONS:
        menus_slot, fit_cnt = _select_menus_for_slot(slot_key)
        rekomendasi_per_slot[slot_key] = menus_slot
        fitting_counts[slot_key] = fit_cnt

    return {
        "id_user": id_user,
        "tanggal": effective_date.isoformat(),
        "tdee_dinamis_kkal": round(resolved_tdee, 1),
        "sumber_tdee": sumber_tdee,
        "slot_dipilih": normalized_slot,
        "jumlah_sesuai_kuota": fitting_counts[normalized_slot],
        "slot_aktif": slot_aktif,
        "alokasi_slot": list(alokasi_semua_slot.values()),
        "rekomendasi_menu": rekomendasi_per_slot[normalized_slot],
        "rekomendasi_per_slot": rekomendasi_per_slot,
    }


def catatMenuRekomendasi(
    db: Session,
    slot_makan: str,
    id_user: int = 1,
    tanggal: Optional[date] = None,
    id_catalog: Optional[str] = None,
    nama_makanan: Optional[str] = None,
    jumlah_porsi: float = 1.0,
    berat_gram: Optional[float] = None,
    kalori: Optional[float] = None,
    protein_g: float = 0.0,
    karbohidrat_g: float = 0.0,
    lemak_g: float = 0.0,
    tdee_dinamis: Optional[float] = None,
) -> dict[str, Any]:
    """
    FIT-140: Menyimpan menu pilihan dari kartu Rekomendasi Menu langsung ke tabel food_logs
    dengan metode_input='rekomendasi', lalu menghitung ulang sisa kuota kalori pada slot makan.
    """
    normalized_slot = normalize_slot_makan(slot_makan)
    if jumlah_porsi is None or jumlah_porsi <= 0:
        raise ValueError("Jumlah porsi harus lebih besar dari 0.")

    effective_date = tanggal or date.today()
    clean_catalog_id = id_catalog.strip() if isinstance(id_catalog, str) else None

    if clean_catalog_id:
        row = db.execute(
            text(
                """
                SELECT
                    id_catalog, nama_makanan, ukuran_sajian, berat_gram,
                    kalori, protein_g, karbohidrat_g, lemak_g
                FROM food_catalog
                WHERE CAST(id_catalog AS TEXT) = :id_catalog
                  AND aktif = TRUE
                LIMIT 1
                """
            ),
            {"id_catalog": clean_catalog_id},
        ).mappings().first()

        if row is None:
            raise LookupError(
                f"Menu dengan id_catalog '{clean_catalog_id}' tidak ditemukan di food_catalog."
            )

        nama = str(row["nama_makanan"])
        base_gram = float(row["berat_gram"] or 100.0)
        base_cal = float(row["kalori"])
        base_prot = float(row["protein_g"] or 0.0)
        base_carb = float(row["karbohidrat_g"] or 0.0)
        base_fat = float(row["lemak_g"] or 0.0)
        ukuran_sajian = str(row["ukuran_sajian"] or f"{round(base_gram)} g")
    else:
        if not nama_makanan or not nama_makanan.strip():
            raise ValueError("Nama makanan wajib diisi jika id_catalog tidak disertakan.")
        if kalori is None or kalori < 0:
            raise ValueError("Nilai kalori harus bernilai 0 atau positif.")
        if protein_g < 0 or karbohidrat_g < 0 or lemak_g < 0:
            raise ValueError("Nilai makronutrien tidak boleh bernilai negatif.")

        nama = nama_makanan.strip()
        base_gram = float(berat_gram) if (berat_gram is not None and berat_gram > 0) else 100.0
        base_cal = float(kalori)
        base_prot = float(protein_g)
        base_carb = float(karbohidrat_g)
        base_fat = float(lemak_g)
        ukuran_sajian = f"{round(base_gram)} g"

    estimasi_gram = round(base_gram * jumlah_porsi, 1)
    kalori_total = round(base_cal * jumlah_porsi, 1)
    protein_total = round(base_prot * jumlah_porsi, 1)
    karbo_total = round(base_carb * jumlah_porsi, 1)
    lemak_total = round(base_fat * jumlah_porsi, 1)

    numeric_catalog_id = (
        int(clean_catalog_id)
        if clean_catalog_id and clean_catalog_id.isdigit()
        else None
    )

    new_log = FoodLog(
        id_user=id_user,
        id_catalog=numeric_catalog_id,
        tanggal=effective_date,
        slot_makan=normalized_slot,
        metode_input="rekomendasi",
        nama_makanan=nama,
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

    if tdee_dinamis is not None:
        if tdee_dinamis <= 0:
            raise ValueError("Nilai tdee_dinamis harus lebih besar dari 0 kkal.")
        resolved_tdee = float(tdee_dinamis)
    else:
        resolved_tdee, _ = resolve_user_tdee_dinamis(
            db=db,
            id_user=id_user,
            target_date=effective_date,
        )

    usage_per_slot = collect_daily_slot_usage(
        db=db,
        id_user=id_user,
        target_date=effective_date,
    )
    alokasi = alokasiKaloriSlot(
        tdee_dinamis=resolved_tdee,
        terpakai_per_slot=usage_per_slot,
    )

    return {
        "food_log": {
            "id_food_log": new_log.id_food_log,
            "id_user": new_log.id_user,
            "id_catalog_ref": clean_catalog_id,
            "tanggal": str(new_log.tanggal),
            "slot_makan": new_log.slot_makan,
            "metode_input": new_log.metode_input,
            "nama_makanan": new_log.nama_makanan,
            "ukuran_sajian": ukuran_sajian,
            "estimasi_gram": new_log.estimasi_gram,
            "kalori": new_log.kalori,
            "protein_g": new_log.protein_g,
            "karbo_g": new_log.karbo_g,
            "lemak_g": new_log.lemak_g,
        },
        "slot_aktif": alokasi[normalized_slot],
        "tdee_dinamis_kkal": round(resolved_tdee, 1),
    }
