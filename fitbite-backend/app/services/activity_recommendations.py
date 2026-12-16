from sqlalchemy import text
from sqlalchemy.orm import Session


_ENERGY_ACTIVITY_CATEGORIES = {
    1: "Ringan",
    2: "Ringan",
    3: "Sedang",
    4: "Sedang",
    5: "Berat",
}


def sarankanAktivitas(db: Session, skor_energi: int) -> dict[str, object]:
    kategori = _ENERGY_ACTIVITY_CATEGORIES.get(skor_energi)
    if kategori is None:
        raise ValueError("Skor energi harus berada di antara 1 dan 5.")

    intensity_filter = ""
    if skor_energi == 3:
        intensity_filter = "AND nilai_met <= 4.0"
    elif skor_energi == 4:
        intensity_filter = "AND nilai_met > 4.0"

    rows = db.execute(
        text(
            f"""
            SELECT id_aktivitas, nama_aktivitas, kategori, nilai_met, deskripsi
            FROM aktivitas_katalog
            WHERE kategori = :kategori
              AND aktif = TRUE
            {intensity_filter}
            ORDER BY nilai_met, nama_aktivitas
            """
        ),
        {"kategori": kategori},
    ).mappings()

    return {
        "kategori_disarankan": kategori,
        "aktivitas": [
            {
                "id_aktivitas": str(row["id_aktivitas"]),
                "nama_aktivitas": row["nama_aktivitas"],
                "kategori": row["kategori"],
                "nilai_met": float(row["nilai_met"]),
                "deskripsi": row["deskripsi"],
            }
            for row in rows
        ],
    }
