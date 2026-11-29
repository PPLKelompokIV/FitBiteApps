from sqlalchemy import text
from sqlalchemy.orm import Session


_ENERGY_ACTIVITY_CATEGORIES = {
    1: "Ringan",
    2: "Ringan",
    3: "Ringan",
    4: "Sedang",
    5: "Berat",
}


def sarankanAktivitas(db: Session, skor_energi: int) -> dict[str, object]:
    kategori = _ENERGY_ACTIVITY_CATEGORIES.get(skor_energi)
    if kategori is None:
        raise ValueError("Skor energi harus berada di antara 1 dan 5.")

    rows = db.execute(
        text(
            """
            SELECT id_aktivitas, nama_aktivitas, kategori, nilai_met, deskripsi
            FROM aktivitas_katalog
            WHERE kategori = :kategori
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
