from datetime import datetime
from pydantic import BaseModel, ConfigDict


class PatientCreate(BaseModel):
    patient_code: str
    age: int | None = None
    gender: int | None = None
    icu_admission_time: datetime | None = None
    icu_unit: str | None = None


class PatientUpdate(BaseModel):
    age: int | None = None
    gender: int | None = None
    icu_admission_time: datetime | None = None
    icu_unit: str | None = None


class PatientOut(PatientCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime | None = None


class PatientList(BaseModel):
    total: int
    items: list[PatientOut]