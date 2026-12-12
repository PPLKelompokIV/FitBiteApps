from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class WeightPoint(BaseModel):
    tanggal: date = Field(..., description="Tanggal pencatatan berat badan (YYYY-MM-DD)")
    berat_badan_kg: float = Field(..., description="Berat badan tercatat dalam kilogram (kg)")
    sumber: Literal["body_check", "calorie_target", "health_profile"] = Field(
        ...,
        description="Sumber catatan berat badan (Body Check atau data profil/target lama)",
    )


class DailyTrendPoint(BaseModel):
    tanggal: date = Field(..., description="Tanggal agregasi harian (YYYY-MM-DD)")
    berat_badan_kg: Optional[float] = Field(
        default=None,
        description="Berat badan tercatat pada tanggal ini (kg), null jika tidak ada catatan pada hari tersebut",
    )
    kalori_masuk: float = Field(..., description="Total kalori makanan yang dikonsumsi (kkal)")
    kalori_terbakar: float = Field(..., description="Total kalori terbakar dari aktivitas/olahraga (kkal)")
    kalori_bersih: float = Field(..., description="Selisih kalori masuk dikurangi kalori terbakar (kkal)")
    target_kalori: float = Field(..., description="Target asupan kalori harian (kkal)")
    protein_g: float = Field(..., description="Total asupan protein harian (gram)")
    karbo_g: float = Field(..., description="Total asupan karbohidrat harian (gram)")
    lemak_g: float = Field(..., description="Total asupan lemak harian (gram)")
    air_masuk_ml: int = Field(..., description="Total asupan cairan/air putih harian (ml)")
    target_air_dasar_ml: int = Field(..., description="Target kebutuhan cairan dasar harian 35 ml x berat badan (ml)")
    bonus_air_olahraga_ml: int = Field(..., description="Tambahan target cairan akibat aktivitas olahraga (ml)")
    target_air_ml: int = Field(..., description="Total target cairan harian dasar + bonus olahraga (ml)")
    persentase_hidrasi: float = Field(..., description="Persentase pencapaian target hidrasi harian (%)")
    ada_catatan_berat: bool = Field(..., description="Penanda apakah ada catatan berat badan pada tanggal ini")
    ada_catatan_kalori: bool = Field(..., description="Penanda apakah ada catatan asupan kalori pada tanggal ini")
    ada_catatan_aktivitas: bool = Field(..., description="Penanda apakah ada catatan aktivitas pada tanggal ini")
    ada_catatan_hidrasi: bool = Field(..., description="Penanda apakah ada catatan hidrasi pada tanggal ini")


class WeightSummary(BaseModel):
    berat_awal_kg: Optional[float] = Field(
        default=None,
        description="Berat badan awal dari profil kesehatan atau catatan paling awal (kg)",
    )
    berat_terakhir_kg: Optional[float] = Field(
        default=None,
        description="Berat badan terakhir yang tercatat hingga akhir periode (kg)",
    )
    target_berat_kg: Optional[float] = Field(
        default=None,
        description="Target berat badan dari profil kesehatan pengguna (kg)",
    )
    perubahan_periode_kg: Optional[float] = Field(
        default=None,
        description="Perubahan berat badan antara catatan pertama dan terakhir dalam periode (kg)",
    )
    perubahan_dari_awal_kg: Optional[float] = Field(
        default=None,
        description="Selisih berat terakhir terhadap berat badan awal pengguna (kg)",
    )
    sisa_menuju_target_kg: Optional[float] = Field(
        default=None,
        description="Jarak berat badan terakhir menuju target berat badan (kg)",
    )
    persentase_progres_tujuan: float = Field(
        ...,
        description="Persentase progres perjalanan berat badan menuju target (0-100%)",
    )
    arah_tren: Literal["menurun", "meningkat", "stabil", "belum_cukup_data"] = Field(
        ...,
        description="Arah kecenderungan perubahan berat badan",
    )
    jumlah_catatan: int = Field(
        ...,
        description="Jumlah hari yang memiliki catatan berat badan pada periode ini",
    )


class CalorieSummary(BaseModel):
    rerata_kalori_masuk: float = Field(
        ...,
        description="Rata-rata asupan kalori harian pada hari yang memiliki catatan makan (kkal)",
    )
    rerata_kalori_terbakar: float = Field(
        ...,
        description="Rata-rata kalori terbakar pada hari yang memiliki catatan aktivitas (kkal)",
    )
    rerata_target_kalori: float = Field(
        ...,
        description="Rata-rata target kalori harian selama periode (kkal)",
    )
    total_kalori_masuk: float = Field(..., description="Total akumulasi kalori masuk selama periode (kkal)")
    total_kalori_terbakar: float = Field(..., description="Total akumulasi kalori terbakar selama periode (kkal)")
    hari_tercatat: int = Field(..., description="Jumlah hari dengan catatan asupan kalori")
    hari_aktivitas_tercatat: int = Field(..., description="Jumlah hari dengan catatan kalori terbakar")


class HydrationSummary(BaseModel):
    rerata_air_masuk_ml: float = Field(
        ...,
        description="Rata-rata asupan air pada hari yang memiliki catatan hidrasi (ml)",
    )
    rerata_target_air_ml: float = Field(
        ...,
        description="Rata-rata target hidrasi harian selama periode (ml)",
    )
    rerata_persentase_hidrasi: float = Field(
        ...,
        description="Rata-rata persentase ketercapaian target hidrasi pada hari tercatat (%)",
    )
    total_air_masuk_ml: int = Field(..., description="Total akumulasi asupan air selama periode (ml)")
    hari_tercatat: int = Field(..., description="Jumlah hari dengan catatan hidrasi")
    hari_target_tercapai: int = Field(..., description="Jumlah hari yang mencapai >= 100% target hidrasi")


class AnalyticsSummary(BaseModel):
    berat_badan: WeightSummary
    kalori: CalorieSummary
    hidrasi: HydrationSummary


class AnalyticsTrendsResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "success",
                "id_user": 1,
                "period": "14d",
                "start_date": "2026-10-06",
                "end_date": "2026-10-19",
                "total_days": 14,
                "has_data": True,
                "ringkasan": {
                    "berat_badan": {
                        "berat_awal_kg": 65.0,
                        "berat_terakhir_kg": 64.2,
                        "target_berat_kg": 60.0,
                        "perubahan_periode_kg": -0.5,
                        "perubahan_dari_awal_kg": -0.8,
                        "sisa_menuju_target_kg": 4.2,
                        "persentase_progres_tujuan": 16.0,
                        "arah_tren": "menurun",
                        "jumlah_catatan": 2,
                    },
                    "kalori": {
                        "rerata_kalori_masuk": 1726.0,
                        "rerata_kalori_terbakar": 148.0,
                        "rerata_target_kalori": 1700.0,
                        "total_kalori_masuk": 24164.0,
                        "total_kalori_terbakar": 1480.0,
                        "hari_tercatat": 14,
                        "hari_aktivitas_tercatat": 10,
                    },
                    "hidrasi": {
                        "rerata_air_masuk_ml": 2150.0,
                        "rerata_target_air_ml": 2340.0,
                        "rerata_persentase_hidrasi": 92.0,
                        "total_air_masuk_ml": 30100,
                        "hari_tercatat": 14,
                        "hari_target_tercapai": 8,
                    },
                },
                "riwayat_berat_badan": [
                    {
                        "tanggal": "2026-10-06",
                        "berat_badan_kg": 64.7,
                        "sumber": "calorie_target",
                    },
                    {
                        "tanggal": "2026-10-19",
                        "berat_badan_kg": 64.2,
                        "sumber": "calorie_target",
                    },
                ],
                "tren_harian": [
                    {
                        "tanggal": "2026-10-06",
                        "berat_badan_kg": 64.7,
                        "kalori_masuk": 1700.0,
                        "kalori_terbakar": 200.0,
                        "kalori_bersih": 1500.0,
                        "target_kalori": 1700.0,
                        "protein_g": 95.0,
                        "karbo_g": 185.0,
                        "lemak_g": 55.0,
                        "air_masuk_ml": 2200,
                        "target_air_dasar_ml": 2265,
                        "bonus_air_olahraga_ml": 400,
                        "target_air_ml": 2665,
                        "persentase_hidrasi": 82.6,
                        "ada_catatan_berat": True,
                        "ada_catatan_kalori": True,
                        "ada_catatan_aktivitas": True,
                        "ada_catatan_hidrasi": True,
                    }
                ],
            }
        }
    )

    status: str = Field(default="success", description="Status respons API")
    id_user: int = Field(..., description="ID pengguna")
    period: str = Field(..., description="Preset periode (7d, 14d, 30d) atau custom")
    start_date: date = Field(..., description="Tanggal awal rentang agregasi (YYYY-MM-DD)")
    end_date: date = Field(..., description="Tanggal akhir rentang agregasi (YYYY-MM-DD)")
    total_days: int = Field(..., description="Jumlah total hari dalam rentang")
    has_data: bool = Field(..., description="True jika terdapat minimal satu data historis pada periode ini")
    ringkasan: AnalyticsSummary = Field(..., description="Ringkasan agregasi berat badan, kalori, dan hidrasi")
    riwayat_berat_badan: list[WeightPoint] = Field(
        ...,
        description="Daftar titik pencatatan berat badan yang tersedia dalam rentang tanggal",
    )
    tren_harian: list[DailyTrendPoint] = Field(
        ...,
        description="Deret waktu harian berisi agregasi berat badan, kalori, makronutrien, dan hidrasi",
    )
