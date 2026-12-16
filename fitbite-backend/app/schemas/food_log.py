from datetime import date
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator

VALID_SLOTS = {"Sarapan", "Makan siang", "Makan malam", "Camilan", "Snack"}

SLOT_NORMALIZATION_MAP = {
    "sarapan": "Sarapan",
    "pagi": "Sarapan",
    "makan siang": "Makan siang",
    "siang": "Makan siang",
    "makan malam": "Makan malam",
    "malam": "Makan malam",
    "camilan": "Camilan",
    "snack": "Camilan",
    "snack (camilan)": "Camilan",
    "camilan / snack": "Camilan",
}


class FoodLogCreateRequest(BaseModel):
    id_user: int = 1
    id_catalog: Optional[int] = None
    tanggal: date
    slot_makan: str
    metode_input: str = "katalog"
    nama_makanan: str
    jumlah_porsi: float = 1.0
    basis_gram: float = 100.0
    kalori_per_100g: float
    protein_per_100g: float = 0.0
    karbo_per_100g: float = 0.0
    lemak_per_100g: float = 0.0
    foto_url: Optional[str] = None

    @field_validator("nama_makanan")
    @classmethod
    def validasi_nama(cls, v: str):
        if not v or not v.strip():
            raise ValueError("Nama makanan wajib diisi.")
        return v.strip()

    @field_validator("slot_makan")
    @classmethod
    def validasi_slot(cls, v: str):
        key = (v or "").strip().lower()
        normalized = SLOT_NORMALIZATION_MAP.get(key)
        if not normalized:
            raise ValueError(
                "Slot makan harus salah satu dari: Sarapan, Makan siang, Makan malam, Camilan."
            )
        return normalized

    @field_validator("jumlah_porsi")
    @classmethod
    def validasi_porsi(cls, v: float):
        if v <= 0:
            raise ValueError("Jumlah porsi harus lebih besar dari 0.")
        return v

    @field_validator("kalori_per_100g", "protein_per_100g", "karbo_per_100g", "lemak_per_100g")
    @classmethod
    def validasi_nutrisi_positif(cls, v: float):
        if v < 0:
            raise ValueError("Nilai kalori dan makronutrien tidak boleh bernilai negatif.")
        return v


class QuickAddManualRequest(BaseModel):
    """
    FIT-146: Payload untuk endpoint POST quickAddManual() ke tabel food_log
    dengan id_catalog selalu NULL dan validasi kalori positif (> 0).
    """

    id_user: int = Field(default=1, gt=0)
    tanggal: Optional[date] = None
    slot_makan: str = Field(..., min_length=1)
    nama_makanan: str
    kalori: float
    protein_g: Optional[float] = 0.0
    karbo_g: Optional[float] = None
    karbohidrat_g: Optional[float] = None
    lemak_g: Optional[float] = 0.0
    estimasi_gram: float = Field(default=100.0, gt=0)
    catatan_porsi: Optional[str] = None

    @field_validator("nama_makanan")
    @classmethod
    def validasi_nama_quick_add(cls, v: str) -> str:
        cleaned = (v or "").strip()
        if not cleaned:
            raise ValueError("Nama makanan wajib diisi.")
        return cleaned[:120]

    @field_validator("slot_makan")
    @classmethod
    def validasi_dan_normalisasi_slot(cls, v: str) -> str:
        key = (v or "").strip().lower()
        normalized = SLOT_NORMALIZATION_MAP.get(key)
        if not normalized:
            raise ValueError(
                "Slot makan (Meal Type) harus salah satu dari: Sarapan, Makan siang, Makan malam, Camilan."
            )
        return normalized

    @field_validator("kalori")
    @classmethod
    def validasi_kalori_positif(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Kalori harus bernilai positif (lebih dari 0 kkal).")
        return float(v)

    @field_validator("protein_g", "karbo_g", "karbohidrat_g", "lemak_g")
    @classmethod
    def validasi_makro_non_negatif(cls, v: Optional[float]) -> Optional[float]:
        if v is None:
            return None
        if v < 0:
            raise ValueError("Nilai makronutrien (protein, karbohidrat, lemak) tidak boleh bernilai negatif.")
        return float(v)

    @model_validator(mode="after")
    def rapikan_makro_opsional(self):
        if self.protein_g is None:
            self.protein_g = 0.0
        if self.lemak_g is None:
            self.lemak_g = 0.0
        if self.karbo_g is None:
            self.karbo_g = self.karbohidrat_g if self.karbohidrat_g is not None else 0.0
        return self


class FoodLogUpdateRequest(BaseModel):
    """Payload untuk memperbarui catatan makanan (inline edit) di tabel food_logs."""

    nama_makanan: Optional[str] = None
    slot_makan: Optional[str] = None
    estimasi_gram: Optional[float] = None
    kalori: Optional[float] = None
    protein_g: Optional[float] = None
    karbo_g: Optional[float] = None
    lemak_g: Optional[float] = None

    @field_validator("nama_makanan")
    @classmethod
    def validasi_nama_update(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Nama makanan tidak boleh kosong.")
        return cleaned[:120]

    @field_validator("slot_makan")
    @classmethod
    def validasi_slot_update(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        normalized = SLOT_NORMALIZATION_MAP.get(v.strip().lower())
        if not normalized:
            raise ValueError(
                "Slot makan harus salah satu dari: Sarapan, Makan siang, Makan malam, Camilan."
            )
        return normalized

    @field_validator("estimasi_gram")
    @classmethod
    def validasi_gram_update(cls, v: Optional[float]) -> Optional[float]:
        if v is None:
            return None
        if v <= 0:
            raise ValueError("Estimasi gram harus lebih besar dari 0.")
        return float(v)

    @field_validator("kalori", "protein_g", "karbo_g", "lemak_g")
    @classmethod
    def validasi_nutrisi_update(cls, v: Optional[float]) -> Optional[float]:
        if v is None:
            return None
        if v < 0:
            raise ValueError("Nilai kalori dan makronutrien tidak boleh bernilai negatif.")
        return float(v)
