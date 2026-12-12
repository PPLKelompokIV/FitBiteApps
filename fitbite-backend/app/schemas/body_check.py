from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class BodyCheckCreateRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id_user: int = Field(..., ge=1)
    tanggal: date
    weight: float = Field(..., gt=0, allow_inf_nan=False)
    sleep_duration: float = Field(default=0.0, alias="sleepDuration", ge=0, le=24)
    sleep_quality: str = Field(default="", alias="sleepQuality", max_length=40)
    energy_level: int = Field(default=0, alias="energyLevel", ge=0, le=5)
    planned_intensity: str = Field(default="", alias="plannedIntensity", max_length=40)
