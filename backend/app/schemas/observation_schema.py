from pydantic import BaseModel, ConfigDict, Field


class ObservationCreate(BaseModel):
    patient_id: int
    observation_hour: int = Field(ge=0)
    heart_rate: float | None = Field(default=None, ge=0, le=300)
    oxygen_saturation: float | None = Field(default=None, ge=0, le=100)
    temperature: float | None = Field(default=None, ge=25, le=45)
    systolic_bp: float | None = Field(default=None, ge=0, le=350)
    mean_arterial_pressure: float | None = Field(default=None, ge=0, le=300)
    diastolic_bp: float | None = Field(default=None, ge=0, le=250)
    respiratory_rate: float | None = Field(default=None, ge=0, le=100)


class ObservationOut(ObservationCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int